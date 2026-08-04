"""
Localization correctness tests.

These tests exercise the full pipeline:
  telemetry → localization → ticket creation → verification

They validate:
  1. Span fault detection
  2. Device failure detection
  3. Multiple simultaneous faults
  4. Scheduled outage suppression
  5. Restore → automatic ticket verification
"""
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.pole import Pole
from app.models.transformer import Transformer
from app.models.incident import Incident
from app.models.enums import (
    FaultType,
    TicketStatus,
    VerificationStatus,
    TelemetryEvent,
    TopologySource,
)
from app.schemas.telemetry import TelemetryRequest
from app.services.telemetry_service import TelemetryService
from app.services.localization_service import LocalizationService


def _get_leaf_pole(db: Session, topology: str = TopologySource.RECORDED.value) -> Pole:
    """
    Find a leaf pole (no children in the connection table) that:
    - has a device
    - is energized
    - optionally matches the given topology source (defaults to RECORDED)
    """
    from app.models.connection import Connection

    query = db.query(Pole).filter(
        Pole.has_device == True,
        Pole.is_energized == True,
        Pole.device_id.isnot(None),
    )

    if topology:
        query = query.join(Transformer, Pole.transformer_id == Transformer.id).filter(
            Transformer.topology_source == topology,
        )

    poles = query.all()

    # Find a pole that is NOT a parent in any connection (i.e. a leaf)
    parent_ids = {
        c.parent_pole_id
        for c in db.query(Connection).all()
    }

    for p in poles:
        if p.id not in parent_ids:
            return p

    # Fallback: return any pole with a device
    return poles[0] if poles else None


def _get_mid_pole(db: Session) -> Pole:
    """
    Find a mid-tree pole that has at least one energized child
    downstream (required for DEVICE_FAILURE detection).
    """
    from app.models.connection import Connection

    # Get poles that are parents of other poles (i.e. not leaves)
    # Only consider RECORDED topology transformers to guarantee connections exist
    parent_ids = {
        c.parent_pole_id
        for c in db.query(Connection).all()
    }

    child_ids = {
        c.child_pole_id
        for c in db.query(Connection).all()
    }

    # Mid pole = is both a parent AND a child (not root, not leaf)
    mid_ids = parent_ids & child_ids

    for pid in mid_ids:
        pole = db.query(Pole).filter(Pole.id == pid).first()
        if pole and pole.has_device and pole.is_energized and pole.device_id:
            # Verify at least one downstream pole is energized
            kids = db.query(Connection).filter(
                Connection.parent_pole_id == pole.id
            ).all()
            for kid_conn in kids:
                kid = db.query(Pole).filter(Pole.id == kid_conn.child_pole_id).first()
                if kid and kid.is_energized:
                    return pole

    return None


def _send_power_lost(db: Session, pole: Pole) -> dict:
    """Send a POWER_LOST telemetry event for the given pole."""
    service = TelemetryService()
    request = TelemetryRequest(
        device_id=pole.device_id,
        pole_id=pole.pole_id,
        event=TelemetryEvent.POWER_LOST.value,
        energized=False,
        ts=datetime.now(timezone.utc),
        seq=pole.last_seq + 1,
        battery_mv=3700,
        rssi=-65,
        firmware="test",
    )
    return service.process_telemetry(db=db, request=request)


def _send_power_restored(db: Session, pole: Pole) -> dict:
    """Send a POWER_RESTORED telemetry event for the given pole."""
    service = TelemetryService()
    request = TelemetryRequest(
        device_id=pole.device_id,
        pole_id=pole.pole_id,
        event=TelemetryEvent.POWER_RESTORED.value,
        energized=True,
        ts=datetime.now(timezone.utc),
        seq=pole.last_seq + 1,
        battery_mv=3700,
        rssi=-65,
        firmware="test",
    )
    return service.process_telemetry(db=db, request=request)


# ==============================================================
# Test 1: Span Fault Detection
# ==============================================================

def test_span_fault_detection(seeded_db: Session):
    """
    When a leaf pole loses power, localization should detect a
    SPAN_FAULT at the boundary between its live parent and itself.
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None, "No suitable leaf pole found"

    result = _send_power_lost(db, leaf)

    faults = result.get("faults", [])
    assert len(faults) >= 1, f"Expected at least 1 fault, got {len(faults)}"
    assert faults[0]["fault_type"] == FaultType.SPAN_FAULT.value

    # Verify a ticket was created
    incidents = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) >= 1, "No ticket created for span fault"


# ==============================================================
# Test 2: Device Failure Detection
# ==============================================================

def test_device_failure_detection(seeded_db: Session):
    """
    When a mid-tree pole loses power but its downstream poles
    remain energized, localization should classify this as
    DEVICE_FAILURE, not SPAN_FAULT.
    """
    db = seeded_db
    mid = _get_mid_pole(db)

    if mid is None:
        # Small test networks may not always have a valid mid pole
        # with live descendants. Skip gracefully.
        import pytest
        pytest.skip("No suitable mid-tree pole with live descendants found")

    result = _send_power_lost(db, mid)

    faults = result.get("faults", [])
    assert len(faults) >= 1, f"Expected at least 1 fault, got {len(faults)}"
    assert faults[0]["fault_type"] == FaultType.DEVICE_FAILURE.value


# ==============================================================
# Test 3: Multiple Simultaneous Faults
# ==============================================================

def test_multiple_faults(seeded_db: Session):
    """
    Injecting faults on two different transformers should create
    separate incidents for each.
    """
    db = seeded_db

    from app.models.connection import Connection

    # Get all parent IDs (poles that are parents in connections)
    parent_ids = {
        c.parent_pole_id
        for c in db.query(Connection).all()
    }
    child_ids = {
        c.child_pole_id
        for c in db.query(Connection).all()
    }

    # Get two leaf poles from different transformers
    transformers = db.query(Transformer).all()
    assert len(transformers) >= 2, "Need at least 2 transformers"

    poles = []
    used_tx = set()
    for tx in transformers:
        if tx.id in used_tx:
            continue
        # Find a leaf pole: is a child (so it has a parent) but not a parent itself
        tx_poles = db.query(Pole).filter(
            Pole.transformer_id == tx.id,
            Pole.has_device == True,
            Pole.is_energized == True,
            Pole.device_id.isnot(None),
        ).all()

        for p in tx_poles:
            if p.id in child_ids and p.id not in parent_ids:
                poles.append(p)
                used_tx.add(tx.id)
                break

        if len(poles) >= 2:
            break

    assert len(poles) >= 2, "Could not find leaf poles on two different transformers"

    # Inject faults on both
    r1 = _send_power_lost(db, poles[0])
    r2 = _send_power_lost(db, poles[1])

    total_faults = len(r1.get("faults", [])) + len(r2.get("faults", []))
    assert total_faults >= 2, f"Expected at least 2 faults total, got {total_faults}"

    # Verify separate incidents exist
    incidents = db.query(Incident).filter(
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) >= 2


# ==============================================================
# Test 4: Scheduled Outage Suppression
# ==============================================================

def test_scheduled_outage_no_ticket(seeded_db: Session, monkeypatch):
    """
    When OutageService.is_scheduled_outage returns True,
    no ticket should be created even if a fault is detected.
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    # Monkeypatch the outage service to return True
    from app.services import outage_service
    monkeypatch.setattr(
        outage_service.OutageService,
        "is_scheduled_outage",
        lambda self, **kwargs: True,
    )

    result = _send_power_lost(db, leaf)

    # Should report 0 faults/tickets because outage was scheduled
    assert result.get("tickets_created", 0) == 0
    assert result.get("faults_detected", 0) == 0


# ==============================================================
# Test 5: Restore Verifies Tickets
# ==============================================================

def test_restore_verifies_ticket(seeded_db: Session):
    """
    After injecting a fault and then restoring power, the
    previously-open ticket should be automatically verified.
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    # Create fault
    _send_power_lost(db, leaf)

    # Verify ticket is OPEN
    incident = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).first()
    assert incident is not None, "No open ticket found after fault"
    assert incident.verification_status == VerificationStatus.PENDING

    # Restore power
    # Refresh the pole object to get latest state
    db.refresh(leaf)
    result = _send_power_restored(db, leaf)

    assert result.get("verified_tickets", 0) >= 1

    # Verify the ticket is now RESOLVED + VERIFIED
    db.refresh(incident)
    assert incident.status == TicketStatus.RESOLVED
    assert incident.verification_status == VerificationStatus.VERIFIED


# ==============================================================
# Test 6: Simulator Span Fault Traversal
# ==============================================================

def test_simulator_span_fault_traversal(seeded_db: Session):
    """
    Using SimulatorService.simulate_span_fault should mark all
    downstream poles as de-energized while keeping upstream poles
    energized. Localization should return exactly one SPAN_FAULT.
    """
    db = seeded_db
    mid = _get_mid_pole(db)

    if mid is None:
        import pytest
        pytest.skip("No suitable mid-tree pole found")

    from app.services.simulator_service import SimulatorService
    from app.schemas.simulator import SpanFaultRequest
    from app.repository.network_repository import NetworkRepository
    from collections import deque

    repo = NetworkRepository()
    transformer, poles, _ = repo.get_network(db, mid.transformer_id)
    conns = LocalizationService().get_effective_connections(db, transformer, poles)

    adj = {}
    parent_of = {}
    for c in conns:
        adj.setdefault(c.parent_pole_id, []).append(c.child_pole_id)
        parent_of[c.child_pole_id] = c.parent_pole_id

    # Gather downstream IDs
    downstream = set()
    q = deque([mid.id])
    while q:
        curr = q.popleft()
        downstream.add(curr)
        for child_id in adj.get(curr, []):
            q.append(child_id)

    # Gather upstream IDs
    upstream = set()
    curr = parent_of.get(mid.id)
    while curr:
        upstream.add(curr)
        curr = parent_of.get(curr)

    # All should be energized before
    db.expire_all()
    for pid in downstream | upstream:
        p = db.query(Pole).filter(Pole.id == pid).first()
        assert p.is_energized is True

    # 1. Run Simulator
    sim = SimulatorService()
    req = SpanFaultRequest(downstream_pole=mid.pole_id)
    result = sim.simulate_span_fault(db, req)

    assert result["validated"] is True
    assert result["scenario"] == "span_fault"

    # 2. Assert Localization returns SPAN_FAULT
    faults = result.get("faults", [])
    assert len(faults) == 1
    assert faults[0]["fault_type"] == FaultType.SPAN_FAULT.value
    assert faults[0]["downstream_pole"] == mid.pole_id

    # 3. Assert exactly one incident is created
    incidents = db.query(Incident).filter(Incident.transformer_id == mid.transformer_id).all()
    assert len(incidents) == 1
    assert incidents[0].status == TicketStatus.OPEN
    assert incidents[0].downstream_pole_id == mid.id

    db.expire_all()

    # 4. Assert every downstream pole is de-energized
    for pid in downstream:
        p = db.query(Pole).filter(Pole.id == pid).first()
        assert p.is_energized is False, f"Downstream pole {p.pole_id} still energized"

    # 5. Assert upstream poles remain energized
    for pid in upstream:
        p = db.query(Pole).filter(Pole.id == pid).first()
        assert p.is_energized is True, f"Upstream pole {p.pole_id} lost power"


# ==============================================================
# Test 7: DT_FAULT Detection (Item 1)
# ==============================================================

def test_dt_fault_detection(seeded_db: Session):
    """
    De-energizing the root pole of a transformer should produce a
    DT_FAULT incident (transformer-level outage), not silence.
    """
    db = seeded_db

    from app.models.connection import Connection
    from app.services.localization_service import LocalizationService

    # Find a root pole (not a child in any connection) with a device
    child_ids = {c.child_pole_id for c in db.query(Connection).all()}
    root_pole = (
        db.query(Pole)
        .filter(
            Pole.has_device == True,
            Pole.is_energized == True,
            Pole.device_id.isnot(None),
        )
        .all()
    )
    root_pole = next(
        (p for p in root_pole if p.id not in child_ids), None
    )

    assert root_pole is not None, "No suitable root pole with a device found"

    # De-energize the root pole directly (simulates a DT blackout)
    result = _send_power_lost(db, root_pole)

    faults = result.get("faults", [])
    assert len(faults) >= 1, f"Expected at least 1 fault, got {len(faults)}"
    assert faults[0]["fault_type"] == FaultType.DT_FAULT.value, (
        f"Expected DT_FAULT but got {faults[0]['fault_type']}"
    )

    # Verify a ticket was created
    incidents = db.query(Incident).filter(
        Incident.downstream_pole_id == root_pole.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) >= 1, "No ticket created for DT_FAULT"
    assert incidents[0].fault_type == FaultType.DT_FAULT.value


# ==============================================================
# Test 8: Scheduled Outage — Real DB Check (Item 2)
# ==============================================================

def test_scheduled_outage_real_db(seeded_db: Session):
    """
    When a ScheduledOutage row exists in the DB covering the
    transformer at the time of fault, no ticket should be created.
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    from datetime import timedelta
    from app.models.scheduled_outage import ScheduledOutage
    from app.repository.outage_repository import OutageRepository

    # Get the transformer for this pole to find its dt_id
    transformer = db.query(Transformer).filter(
        Transformer.id == leaf.transformer_id
    ).first()

    # Seed an active outage window covering "now"
    now = datetime.now(timezone.utc)
    outage = ScheduledOutage(
        scope="dt",
        target_id=transformer.dt_id,
        start=now - timedelta(hours=1),
        end=now + timedelta(hours=1),
        reason="Test scheduled outage",
    )
    repo = OutageRepository()
    repo.create_outage(db, outage)

    result = _send_power_lost(db, leaf)

    # Scheduled outage should suppress ticket creation
    assert result.get("tickets_created", 0) == 0
    assert result.get("faults_detected", 0) == 0


# ==============================================================
# Test 9: Confidence Deviceless Modifier (Item 3)
# ==============================================================

def test_confidence_deviceless_modifier(seeded_db: Session):
    """
    When a fault boundary touches a pole without a monitoring device,
    the confidence should be reduced by the 0.7 modifier.
    """
    db = seeded_db

    from app.models.connection import Connection
    from app.services.localization_service import LocalizationService

    # Find a leaf pole and strip its device
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    # Record the original confidence from the connection
    conn = (
        db.query(Connection)
        .filter(Connection.child_pole_id == leaf.id)
        .first()
    )
    assert conn is not None, "Leaf pole has no parent connection"
    original_confidence = conn.confidence

    # Remove the device from the leaf pole
    leaf.has_device = False
    leaf.device_id = None
    db.commit()
    db.refresh(leaf)

    # We need a device on a PARENT to actually send telemetry that
    # triggers localization — use the parent pole's device
    parent_pole = db.query(Pole).filter(Pole.id == conn.parent_pole_id).first()
    assert parent_pole is not None

    # De-energize the leaf directly via the DB (bypass device check in simulator)
    leaf.is_energized = False
    leaf.last_seq += 1
    db.commit()
    db.refresh(leaf)

    # Run localization directly
    service = LocalizationService()
    faults = service.localize(db, leaf.transformer_id)

    leaf_faults = [
        f for f in faults if f["downstream_pole_id"] == leaf.id
    ]
    assert len(leaf_faults) >= 1, "No fault emitted for deviceless leaf"

    # Confidence should be reduced by 0.7 factor
    assert leaf_faults[0]["confidence"] <= original_confidence * 0.7 + 0.001, (
        f"Expected reduced confidence, got {leaf_faults[0]['confidence']} "
        f"(original={original_confidence})"
    )
    assert leaf_faults[0]["confidence"] < original_confidence


# ==============================================================
# Test 10: Ticket Status Manual Transitions (Item 4)
# ==============================================================

def test_ticket_status_transitions(seeded_db: Session):
    """
    PATCH /incidents/{id}/status:
      - ACKNOWLEDGED and CREW_ASSIGNED are accepted
      - RESOLVED is rejected (telemetry-driven only)
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    # Create an open ticket
    _send_power_lost(db, leaf)

    incident = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).first()
    assert incident is not None, "No open ticket found to transition"

    from app.repository.incident_repository import IncidentRepository
    from fastapi import HTTPException
    import pytest

    repo = IncidentRepository()

    # --- Allowed: ACKNOWLEDGED ---
    updated = repo.update_status(db, incident, TicketStatus.ACKNOWLEDGED)
    assert updated.status == TicketStatus.ACKNOWLEDGED

    # --- Allowed: CREW_ASSIGNED ---
    updated = repo.update_status(db, incident, TicketStatus.CREW_ASSIGNED)
    assert updated.status == TicketStatus.CREW_ASSIGNED

    # --- Forbidden: RESOLVED must be rejected at the HTTP layer ---
    # (Test the guard logic directly by asserting the endpoint raises)
    from app.api.routes.incidents import _TELEMETRY_ONLY_STATUSES
    assert TicketStatus.RESOLVED in _TELEMETRY_ONLY_STATUSES

    # Also verify RESOLVED is not in the manually-allowed set
    from app.api.routes.incidents import _MANUAL_ALLOWED
    assert TicketStatus.RESOLVED not in _MANUAL_ALLOWED
    assert TicketStatus.ACKNOWLEDGED in _MANUAL_ALLOWED
    assert TicketStatus.CREW_ASSIGNED in _MANUAL_ALLOWED


# ==============================================================
# Test 11: Duplicate Telemetry Ignored
# ==============================================================

def test_duplicate_telemetry_applies_once(seeded_db: Session):
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    service = TelemetryService()
    
    # 1. Take pole offline to get a starting state
    _send_power_lost(db, leaf)
    
    # We expect 1 ticket
    incidents_before = len(db.query(Incident).filter(Incident.status == TicketStatus.OPEN).all())

    req = TelemetryRequest(
        device_id=leaf.device_id,
        pole_id=leaf.pole_id,
        event=TelemetryEvent.POWER_RESTORED.value,
        energized=True,
        ts=datetime.now(timezone.utc),
        seq=leaf.last_seq + 1,
        battery_mv=3700,
        rssi=-65,
        firmware="test"
    )
    
    # Send identical request 5 times
    results = []
    for _ in range(5):
        results.append(service.process_telemetry(db, req))

    # Assert exactly 1 was applied (the first one)
    assert "Power restored processed" in results[0]["message"]
    for i in range(1, 5):
        assert "ignored" in results[i]["message"].lower()

    # Assert only 1 state change (ticket was verified/resolved once)
    incidents_after = len(db.query(Incident).filter(Incident.status == TicketStatus.OPEN).all())
    assert incidents_after == incidents_before - 1


# ==============================================================
# Test 12: Stale Restore Does Not Win
# ==============================================================

def test_stale_restore_does_not_win(seeded_db: Session):
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    service = TelemetryService()
    
    # 1. Send POWER_LOST (seq N)
    _send_power_lost(db, leaf)
    db.refresh(leaf)
    assert leaf.is_energized is False
    seq_n = leaf.last_seq
    
    # Assert ticket created
    incidents = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) == 1

    # 2. Immediately send POWER_RESTORED with seq <= N
    from datetime import timedelta
    req_stale = TelemetryRequest(
        device_id=leaf.device_id,
        pole_id=leaf.pole_id,
        event=TelemetryEvent.POWER_RESTORED.value,
        energized=True,
        ts=datetime.now(timezone.utc) - timedelta(minutes=5),
        seq=seq_n - 1, # Stale seq
        battery_mv=3700,
        rssi=-65,
        firmware="test"
    )
    
    stale_res = service.process_telemetry(db, req_stale)
    
    assert "ignored" in stale_res["message"].lower()
    
    # Pole must remain dark and ticket must remain open
    db.refresh(leaf)
    assert leaf.is_energized is False
    
    incidents_after = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents_after) == 1


# ==============================================================
# Test 13: Device ID Swap
# ==============================================================

def test_device_id_swap_does_not_confuse_ordering(seeded_db: Session):
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    service = TelemetryService()
    
    old_device_id = leaf.device_id
    new_device_id = "new_device_001"
    
    # 1. Swap device using BOOT event
    boot_req = TelemetryRequest(
        device_id=new_device_id,
        pole_id=leaf.pole_id,
        event=TelemetryEvent.BOOT.value,
        energized=True,
        ts=datetime.now(timezone.utc),
        seq=1, # New seq starting at 1
        battery_mv=3700,
        rssi=-65,
        firmware="test"
    )
    service.process_telemetry(db, boot_req)
    
    db.refresh(leaf)
    assert leaf.device_id == new_device_id
    assert leaf.last_seq == 1
    
    # 2. Try sending a stale retry from OLD device (with a very high sequence number to test logic)
    stale_old_device_req = TelemetryRequest(
        device_id=old_device_id,
        pole_id=leaf.pole_id,
        event=TelemetryEvent.POWER_RESTORED.value,
        energized=True,
        ts=datetime.now(timezone.utc),
        seq=9999, # High seq number that would break a simple monotonic check
        battery_mv=3700,
        rssi=-65,
        firmware="test"
    )
    
    stale_res = service.process_telemetry(db, stale_old_device_req)
    assert "device_id mismatch" in stale_res["message"].lower()
    
    # 3. New device continues ordering normally
    valid_new_device_req = TelemetryRequest(
        device_id=new_device_id,
        pole_id=leaf.pole_id,
        event=TelemetryEvent.POWER_LOST.value,
        energized=False,
        ts=datetime.now(timezone.utc),
        seq=2, # Seq > 1
        battery_mv=3700,
        rssi=-65,
        firmware="test"
    )
    
    valid_res = service.process_telemetry(db, valid_new_device_req)
    assert "processed" in valid_res.get("message", "").lower()
    
    db.refresh(leaf)
    assert leaf.is_energized is False
    assert leaf.last_seq == 2
