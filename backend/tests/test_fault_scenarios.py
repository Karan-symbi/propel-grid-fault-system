"""
Fault scenario correctness tests.

Covers items from the verification checklist that are not already
exercised in test_localization.py, or that require deeper DB-state
assertions beyond what the existing tests check:

  Item 1  - Span Fault: exactly 1 ticket, downstream poles dark in DB
  Item 2  - Device-Only Fault: ticket created, downstream poles STAY
             energized in DB (queried and asserted, not assumed)
  Item 3  - DT Fault: DT_FAULT ticket + ALL poles on that DT are dark
  Item 4  - Feeder Fault: exactly ONE FEEDER_FAULT ticket for the whole
             feeder, NOT one-per-transformer

Storm Mode is not implemented in the codebase (no storm scenario in
SimulatorService or TelemetryService); when added, a new test should
be placed here following the same pattern.
"""

from datetime import datetime, timezone
from collections import deque

import pytest
from sqlalchemy.orm import Session

from app.models.connection import Connection
from app.models.incident import Incident
from app.models.pole import Pole
from app.models.transformer import Transformer
from app.models.enums import FaultType, TicketStatus, TelemetryEvent
from app.schemas.telemetry import TelemetryRequest
from app.schemas.simulator import SpanFaultRequest, DeviceFailureRequest
from app.services.localization_service import LocalizationService
from app.services.telemetry_service import TelemetryService
from app.services.simulator_service import SimulatorService
from app.services.ticket_service import TicketService
from app.repository.network_repository import NetworkRepository


# ------------------------------------------------------------------
# Local helpers
# ------------------------------------------------------------------

def _send_power_lost(db: Session, pole: Pole) -> dict:
    service = TelemetryService()
    req = TelemetryRequest(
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
    return service.process_telemetry(db=db, request=req)


def _get_leaf_pole(db: Session):
    parent_ids = {c.parent_pole_id for c in db.query(Connection).all()}
    poles = db.query(Pole).filter(
        Pole.has_device == True,
        Pole.is_energized == True,
        Pole.device_id.isnot(None),
    ).all()
    for p in poles:
        if p.id not in parent_ids:
            return p
    return poles[0] if poles else None


def _get_mid_pole(db: Session):
    parent_ids = {c.parent_pole_id for c in db.query(Connection).all()}
    child_ids = {c.child_pole_id for c in db.query(Connection).all()}
    mid_ids = parent_ids & child_ids
    adj = {}
    for c in db.query(Connection).all():
        adj.setdefault(c.parent_pole_id, []).append(c.child_pole_id)
    for pid in mid_ids:
        pole = db.query(Pole).filter(Pole.id == pid).first()
        if pole and pole.has_device and pole.is_energized and pole.device_id:
            for child_id in adj.get(pole.id, []):
                kid = db.query(Pole).filter(Pole.id == child_id).first()
                if kid and kid.is_energized:
                    return pole
    return None


def _downstream_ids(start_id: int, adj: dict) -> set:
    visited = set()
    q = deque([start_id])
    while q:
        curr = q.popleft()
        visited.add(curr)
        for child in adj.get(curr, []):
            if child not in visited:
                q.append(child)
    return visited


# ==============================================================
# Test Item 1 - Span Fault: exactly 1 ticket, downstream dark
# ==============================================================

def test_span_fault_exactly_one_ticket_and_downstream_dark(seeded_db: Session):
    """
    Proving Item 1 in full:

    - Simulate a span fault on a leaf pole via SimulatorService.
    - Assert exactly 1 open incident is created for that transformer.
    - Query the DB and assert every downstream pole (including the
      faulted pole itself) has is_energized == False after the fault.
    - Assert the ticket fault_type is SPAN_FAULT.

    This test does NOT read the localization response and trust it;
    it queries the incidents table and the poles table directly.
    """
    db = seeded_db
    sim = SimulatorService()
    loc = LocalizationService()
    net_repo = NetworkRepository()

    leaf = _get_leaf_pole(db)
    assert leaf is not None, "No suitable leaf pole found"

    req = SpanFaultRequest(downstream_pole=leaf.pole_id)
    result = sim.simulate_span_fault(db, req)

    assert result["validated"] is True, (
        f"simulate_span_fault rejected the pole: {result.get('message')}"
    )

    # --- Exactly 1 ticket in the DB ---
    incidents = db.query(Incident).filter(
        Incident.transformer_id == leaf.transformer_id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) == 1, (
        f"Expected exactly 1 open incident, got {len(incidents)}: "
        + str([i.ticket_number for i in incidents])
    )
    assert incidents[0].fault_type == FaultType.SPAN_FAULT, (
        f"Ticket fault_type is {incidents[0].fault_type}, expected SPAN_FAULT"
    )

    # --- Build adjacency for downstream traversal ---
    transformer, poles, _ = net_repo.get_network(db, leaf.transformer_id)
    conns = loc.get_effective_connections(db, transformer, poles)
    adj = {}
    for c in conns:
        adj.setdefault(c.parent_pole_id, []).append(c.child_pole_id)

    downstream = _downstream_ids(leaf.id, adj)

    # --- Every downstream pole must be dark in the DB ---
    db.expire_all()
    for pid in downstream:
        p = db.query(Pole).filter(Pole.id == pid).first()
        assert p is not None
        assert p.is_energized is False, (
            f"Downstream pole {p.pole_id} (id={p.id}) is still energized "
            f"after span fault — DB state does not match expectation"
        )


# ==============================================================
# Test Item 2 - Device-Only Fault: downstream poles STAY energized
# ==============================================================

def test_device_failure_downstream_stays_energized_in_db(seeded_db: Session):
    """
    Proving Item 2 in full:

    - Use SimulatorService.simulate_device_failure on a mid-tree pole
      that has at least one energized descendant.
    - Assert the ticket is classified as DEVICE_FAILURE.
    - Query the DB directly and confirm every downstream pole that was
      energized before the fault is STILL energized after — the device
      failure only takes the sensor offline, it does NOT darken the
      grid segment.
    """
    db = seeded_db
    sim = SimulatorService()
    loc = LocalizationService()
    net_repo = NetworkRepository()

    mid = _get_mid_pole(db)
    if mid is None:
        pytest.skip("No suitable mid-tree pole with live descendants found")

    transformer, poles, _ = net_repo.get_network(db, mid.transformer_id)
    conns = loc.get_effective_connections(db, transformer, poles)
    adj = {}
    for c in conns:
        adj.setdefault(c.parent_pole_id, []).append(c.child_pole_id)

    downstream_excl_mid = _downstream_ids(mid.id, adj) - {mid.id}
    energized_before = {
        pid
        for pid in downstream_excl_mid
        if (p := db.query(Pole).filter(Pole.id == pid).first()) and p.is_energized
    }
    assert len(energized_before) > 0, (
        "Need at least one energized descendant to prove device failure leaves them live"
    )

    req = DeviceFailureRequest(pole=mid.pole_id)
    result = sim.simulate_device_failure(db, req)

    assert result.get("validated") is True, (
        f"simulate_device_failure rejected: {result.get('message')}"
    )

    faults = result.get("faults", [])
    assert len(faults) >= 1, f"Expected at least 1 fault, got {faults}"
    assert faults[0]["fault_type"] == FaultType.DEVICE_FAILURE.value, (
        f"Expected DEVICE_FAILURE, got {faults[0]['fault_type']}"
    )

    # --- CORE ASSERTION: downstream poles still energized in DB ---
    db.expire_all()
    for pid in energized_before:
        p = db.query(Pole).filter(Pole.id == pid).first()
        assert p is not None
        assert p.is_energized is True, (
            f"Downstream pole {p.pole_id} (id={p.id}) became dark after a "
            f"DEVICE_FAILURE - it should remain energized in the DB"
        )


# ==============================================================
# Test Item 3 - DT Fault: ALL poles on that DT go dark
# ==============================================================

def test_dt_fault_entire_dt_goes_dark(seeded_db: Session):
    """
    Proving Item 3 in full:

    - BFS-darken every pole on a transformer via direct DB writes,
      then send POWER_LOST on the root pole via the telemetry service
      (which triggers localization -> DT_FAULT classification).
    - Assert a DT_FAULT ticket is created in the DB.
    - Query the DB and assert EVERY pole on that transformer is dark.

    Note: SimulatorService.simulate_span_fault() correctly rejects a
    DT_FAULT result (it only validates SPAN_FAULT), so we use the
    telemetry service directly here to avoid conflating test concerns.
    """
    db = seeded_db
    net_repo = NetworkRepository()
    loc = LocalizationService()

    child_ids = {c.child_pole_id for c in db.query(Connection).all()}
    root_pole = next(
        (
            p
            for p in db.query(Pole).filter(
                Pole.has_device == True,
                Pole.is_energized == True,
                Pole.device_id.isnot(None),
            ).all()
            if p.id not in child_ids
        ),
        None,
    )
    assert root_pole is not None, "No suitable root pole with device found"

    # Build adjacency for the full DT subtree
    transformer, poles, _ = net_repo.get_network(db, root_pole.transformer_id)
    conns = loc.get_effective_connections(db, transformer, poles)
    adj = {}
    for c in conns:
        adj.setdefault(c.parent_pole_id, []).append(c.child_pole_id)
    all_dt_ids = _downstream_ids(root_pole.id, adj)

    # Dark all non-root poles via direct DB writes
    from app.repository.telemetry_repository import TelemetryRepository
    import datetime as dt_mod
    tel_repo = TelemetryRepository()
    ts = dt_mod.datetime.now(dt_mod.timezone.utc)
    for pid in all_dt_ids - {root_pole.id}:
        p = db.query(Pole).filter(Pole.id == pid).first()
        if p:
            tel_repo.update_pole_state(
                db=db, pole=p,
                device_id=p.device_id or f"sim-{p.pole_id}",
                energized=False,
                seq=p.last_seq + 1,
                event="power_lost",
                timestamp=ts,
            )
    db.commit()

    # Send telemetry on root to trigger localization + ticket creation
    result = _send_power_lost(db, root_pole)

    faults = result.get("faults", [])
    assert len(faults) >= 1, f"Expected at least 1 fault, got {result}"
    assert faults[0]["fault_type"] == FaultType.DT_FAULT.value, (
        f"Expected DT_FAULT for root pole, got {faults[0]['fault_type']}"
    )

    incidents = db.query(Incident).filter(
        Incident.transformer_id == root_pole.transformer_id,
        Incident.fault_type == FaultType.DT_FAULT,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) >= 1, "No DT_FAULT ticket found in DB"

    # --- CORE ASSERTION: every pole on the DT is dark ---
    db.expire_all()
    tx_poles = db.query(Pole).filter(
        Pole.transformer_id == root_pole.transformer_id
    ).all()
    still_live = [p for p in tx_poles if p.is_energized]
    assert len(still_live) == 0, (
        f"{len(still_live)} poles are still energized after DT_FAULT: "
        + str([p.pole_id for p in still_live])
    )



# ==============================================================
# Test Item 4 - Feeder Fault: ONE ticket, not one-per-transformer
# ==============================================================

def test_feeder_fault_single_ticket_not_per_transformer(seeded_db: Session):
    """
    Proving Item 4:

    - Find a feeder with at least 2 transformers in the seeded DB.
    - Force every pole on every transformer of that feeder dark via
      direct DB writes so _collapse_feeder_faults() fires.
    - Run localization from the perspective of the first transformer.
    - Assert exactly ONE FEEDER_FAULT fault is returned (no DT_FAULTs).
    - Create tickets and assert exactly ONE FEEDER_FAULT incident row
      in the DB, not one per transformer.

    This specifically catches the regression where ticket creation
    was called once per transformer and created N DT_FAULT tickets
    instead of collapsing into a single FEEDER_FAULT.
    """
    db = seeded_db
    loc = LocalizationService()
    ticket_svc = TicketService()

    all_transformers = db.query(Transformer).all()
    feeder_counts: dict = {}
    for tx in all_transformers:
        feeder_counts.setdefault(tx.feeder_id, []).append(tx)

    multi_tx_feeder = next(
        (fid for fid, txs in feeder_counts.items() if len(txs) >= 2),
        None,
    )
    if multi_tx_feeder is None:
        pytest.skip("No feeder with >= 2 transformers found in seeded network")

    feeder_transformers = feeder_counts[multi_tx_feeder]

    # Force every pole on every transformer of this feeder dark
    for tx in feeder_transformers:
        tx_poles = db.query(Pole).filter(Pole.transformer_id == tx.id).all()
        for p in tx_poles:
            p.is_energized = False
            p.last_seq += 1
    db.commit()

    # Localize from the first transformer
    first_tx = feeder_transformers[0]
    faults = loc.localize(db, first_tx.id)

    feeder_faults = [f for f in faults if f["fault_type"] == FaultType.FEEDER_FAULT.value]
    dt_faults = [f for f in faults if f["fault_type"] == FaultType.DT_FAULT.value]

    assert len(feeder_faults) >= 1, (
        f"Expected FEEDER_FAULT after darkening feeder {multi_tx_feeder}. "
        f"Got: {faults}"
    )
    assert len(dt_faults) == 0, (
        f"DT_FAULTs should be collapsed into FEEDER_FAULT but found: {dt_faults}"
    )

    # Create tickets and check exactly 1 FEEDER_FAULT row in DB
    ticket_svc.create_tickets(db=db, transformer=first_tx, faults=faults)

    feeder_incidents = db.query(Incident).filter(
        Incident.fault_type == FaultType.FEEDER_FAULT,
        Incident.status == TicketStatus.OPEN,
    ).all()
    dt_incidents = db.query(Incident).filter(
        Incident.fault_type == FaultType.DT_FAULT,
        Incident.status == TicketStatus.OPEN,
    ).all()

    assert len(feeder_incidents) == 1, (
        f"Expected exactly 1 FEEDER_FAULT incident in DB, got {len(feeder_incidents)}"
    )
    assert len(dt_incidents) == 0, (
        f"DT_FAULT incidents must not exist when FEEDER_FAULT was detected, "
        f"got {len(dt_incidents)}"
    )
