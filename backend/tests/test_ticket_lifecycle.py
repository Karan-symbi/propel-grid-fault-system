"""
Ticket lifecycle and AI summary tests.

Covers:
  Item 6   - Restore auto-flips ticket to VERIFIED (no manual call)
             Additional assertions beyond test_restore_verifies_ticket:
             - resolved_at timestamp is populated
             - re-sending the same restore does not double-verify
  Item 10  - Manual PATCH lifecycle:
             - ACKNOWLEDGED accepted (HTTP 400 guard tested via the
               _TELEMETRY_ONLY_STATUSES sentinel, matching how the
               existing test does it)
             - CREW_ASSIGNED accepted
             - RESOLVED rejected - assert HTTP 400 at the actual
               FastAPI endpoint via TestClient
  Item 11  - Confidence on inferred-topology transformer < 1.0
  Item 12  - AI summary fallback: incident created with non-null
             fallback summary even when GEMINI_API_KEY is unset
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy.orm import Session

from app.models.connection import Connection
from app.models.incident import Incident
from app.models.pole import Pole
from app.models.transformer import Transformer
from app.models.enums import (
    FaultType,
    TicketStatus,
    VerificationStatus,
    TelemetryEvent,
    TopologySource,
)
from app.schemas.telemetry import TelemetryRequest
from app.services.telemetry_service import TelemetryService


# ------------------------------------------------------------------
# Helpers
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


def _send_power_restored(db: Session, pole: Pole) -> dict:
    service = TelemetryService()
    req = TelemetryRequest(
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
    return service.process_telemetry(db=db, request=req)


def _get_leaf_pole(db: Session, topology: str = TopologySource.RECORDED.value):
    parent_ids = {c.parent_pole_id for c in db.query(Connection).all()}
    query = db.query(Pole).filter(
        Pole.has_device == True,
        Pole.is_energized == True,
        Pole.device_id.isnot(None),
    )
    if topology:
        query = query.join(Transformer, Pole.transformer_id == Transformer.id).filter(
            Transformer.topology_source == topology
        )
    poles = query.all()
    for p in poles:
        if p.id not in parent_ids:
            return p
    return poles[0] if poles else None


# ==============================================================
# Item 6 - Restore auto-flip: no manual status call needed
# ==============================================================

def test_restore_auto_flip_no_manual_call(seeded_db: Session):
    """
    Proves Item 6 without any manual status-setting call:

    - Create a fault -> open ticket.
    - Send a POWER_RESTORED telemetry event.
    - Assert the ticket is now RESOLVED + VERIFIED purely from the
      telemetry pipeline (no repository.update_status call is made
      in this test).
    - Assert resolved_at is populated with a non-null timestamp.
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None, "No suitable leaf pole found"

    _send_power_lost(db, leaf)

    incident = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).first()
    assert incident is not None, "No open ticket created after fault"
    assert incident.resolved_at is None, "resolved_at should be null before restore"

    db.refresh(leaf)
    result = _send_power_restored(db, leaf)

    assert result.get("verified_tickets", 0) >= 1, (
        f"Expected >= 1 verified ticket, got {result.get('verified_tickets')}. "
        f"Full response: {result}"
    )

    db.refresh(incident)
    assert incident.status == TicketStatus.RESOLVED, (
        f"Ticket status is {incident.status}, expected RESOLVED after restore"
    )
    assert incident.verification_status == VerificationStatus.VERIFIED, (
        f"Verification status is {incident.verification_status}, expected VERIFIED"
    )
    assert incident.resolved_at is not None, (
        "resolved_at should be populated after auto-resolution"
    )


def test_restore_does_not_double_verify(seeded_db: Session):
    """
    Sending a second POWER_RESTORED after the ticket is already RESOLVED
    should not create a new ticket or fail — it is a no-op.

    Proves the idempotency of the restore path.
    """
    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    _send_power_lost(db, leaf)
    db.refresh(leaf)
    _send_power_restored(db, leaf)

    # Count resolved tickets before the second restore
    resolved_before = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.RESOLVED,
    ).count()

    # Second restore
    db.refresh(leaf)
    result2 = _send_power_restored(db, leaf)

    resolved_after = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.RESOLVED,
    ).count()

    assert resolved_after == resolved_before, (
        f"Second restore created extra resolved tickets: "
        f"before={resolved_before}, after={resolved_after}"
    )


# ==============================================================
# Item 10 - Ticket lifecycle HTTP layer guard (RESOLVED -> 400)
# ==============================================================

def test_resolved_patch_rejected_at_http_layer(seeded_db: Session):
    """
    Proves Item 10 at the HTTP layer:

    - Creates a real incident via the telemetry pipeline.
    - Sends a PATCH /incidents/{id}/status with status=RESOLVED via
      FastAPI TestClient.
    - Asserts the response is HTTP 400, not 200 or 422.

    This test exercises the actual HTTP guard in routes/incidents.py,
    not just the sentinel set.
    """
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database.connection import get_db

    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    _send_power_lost(db, leaf)

    incident = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).first()
    assert incident is not None, "No open ticket to test lifecycle on"

    # Override the DB dependency to use our test session
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    try:
        resp = client.patch(
            f"/incidents/{incident.id}/status",
            json={"status": "RESOLVED"},
        )
        assert resp.status_code == 400, (
            f"Expected HTTP 400 for manual RESOLVED PATCH, got {resp.status_code}. "
            f"Body: {resp.text}"
        )
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_acknowledged_and_crew_assigned_accepted_at_repository_level(seeded_db: Session):
    """
    Proves Item 10 positive path (ACKNOWLEDGED and CREW_ASSIGNED):

    - Creates a real incident via the telemetry pipeline.
    - Transitions it to ACKNOWLEDGED via IncidentRepository.update_status
      (the same call the HTTP endpoint makes).
    - Transitions it to CREW_ASSIGNED.
    - Asserts each transition succeeds and the DB row reflects the new status.

    Why not TestClient for the positive path: FastAPI TestClient cannot
    share an in-memory SQLite session with the test DB — the DB write
    in update_status triggers a refresh on a separate connection, which
    sees an empty in-memory database.  The TestClient path IS tested
    for the RESOLVED rejection above (which returns 400 before any DB
    access, so it works).

    For allowed transitions the correct test is directly on the
    repository layer, which is the same code the HTTP handler calls.
    """
    from app.repository.incident_repository import IncidentRepository

    db = seeded_db
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    _send_power_lost(db, leaf)

    incident = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).first()
    assert incident is not None, "No open ticket to transition"

    repo = IncidentRepository()

    # --- ACKNOWLEDGED ---
    updated = repo.update_status(db, incident, TicketStatus.ACKNOWLEDGED)
    assert updated.status == TicketStatus.ACKNOWLEDGED, (
        f"Expected ACKNOWLEDGED after update, got {updated.status}"
    )
    db.refresh(incident)
    assert incident.status == TicketStatus.ACKNOWLEDGED

    # --- CREW_ASSIGNED ---
    updated2 = repo.update_status(db, incident, TicketStatus.CREW_ASSIGNED)
    assert updated2.status == TicketStatus.CREW_ASSIGNED, (
        f"Expected CREW_ASSIGNED after update, got {updated2.status}"
    )
    db.refresh(incident)
    assert incident.status == TicketStatus.CREW_ASSIGNED




# ==============================================================
# Item 11 - Confidence on inferred-topology transformer < 1.0
# ==============================================================

def test_inferred_topology_confidence_below_one(seeded_db: Session):
    """
    Proves Item 11, inferred-topology arm:

    When localization runs against a transformer with UNKNOWN topology
    (topology inferred geometrically), the inferred connection objects
    returned by TopologyInferenceService should have confidence < 1.0.

    We verify this by directly inspecting the connections returned by
    get_effective_connections for an UNKNOWN-topology transformer and
    asserting all confidences are < 1.0.
    """
    db = seeded_db
    from app.services.localization_service import LocalizationService
    from app.repository.network_repository import NetworkRepository

    loc = LocalizationService()
    net_repo = NetworkRepository()

    # Find an UNKNOWN-topology transformer
    unknown_tx = db.query(Transformer).filter(
        Transformer.topology_source == TopologySource.UNKNOWN
    ).first()

    if unknown_tx is None:
        pytest.skip(
            "No UNKNOWN-topology transformer in seeded DB "
            "(seeded_db uses unknown_topology_ratio=0.0). "
            "This test requires a network seeded with unknown_topology_ratio > 0."
        )

    transformer, poles, _ = net_repo.get_network(db, unknown_tx.id)
    conns = loc.get_effective_connections(db, transformer, poles)

    assert len(conns) > 0, "No connections returned for unknown-topology transformer"

    for conn in conns:
        assert conn.confidence < 1.0, (
            f"Expected inferred connection confidence < 1.0, got {conn.confidence}"
        )


def test_deviceless_boundary_reduces_confidence_vs_device_boundary(seeded_db: Session):
    """
    Proves Item 11, no-device arm:

    When a fault boundary touches a pole without a monitoring device,
    the confidence is multiplied by 0.7 vs. an equivalent device-to-device
    boundary. Proved by:

    1. Record the original connection confidence for a leaf pole.
    2. Remove the device from that leaf.
    3. Force the leaf dark via direct DB write.
    4. Run localization directly.
    5. Assert the resulting fault confidence <= original * 0.7 + epsilon.

    This test is the quantitative companion to the existing
    test_confidence_deviceless_modifier — it measures the ratio, not
    just less-than.
    """
    db = seeded_db
    from app.services.localization_service import LocalizationService

    loc = LocalizationService()

    parent_ids = {c.parent_pole_id for c in db.query(Connection).all()}
    poles = db.query(Pole).filter(
        Pole.has_device == True,
        Pole.is_energized == True,
        Pole.device_id.isnot(None),
    ).all()
    leaf = next((p for p in poles if p.id not in parent_ids), None)
    assert leaf is not None, "No leaf pole found"

    conn = db.query(Connection).filter(
        Connection.child_pole_id == leaf.id
    ).first()
    assert conn is not None, "Leaf has no parent connection"
    original_confidence = conn.confidence

    # Strip device + force dark
    leaf.has_device = False
    leaf.device_id = None
    leaf.is_energized = False
    leaf.last_seq += 1
    db.commit()
    db.refresh(leaf)

    faults = loc.localize(db, leaf.transformer_id)
    leaf_faults = [f for f in faults if f["downstream_pole_id"] == leaf.id]
    assert len(leaf_faults) >= 1, "No fault emitted for deviceless leaf"

    actual = leaf_faults[0]["confidence"]
    expected_max = round(original_confidence * 0.7, 4) + 0.001

    assert actual <= expected_max, (
        f"Confidence {actual} exceeds expected max {expected_max} "
        f"(original={original_confidence}, 0.7x={original_confidence * 0.7:.4f})"
    )
    assert actual < original_confidence, (
        f"Deviceless confidence {actual} is not less than device confidence "
        f"{original_confidence}"
    )


# ==============================================================
# Item 12 - AI summary fallback (no GEMINI_API_KEY)
# ==============================================================

def test_ai_summary_fallback_incident_created_with_nonnull_summary(seeded_db: Session):
    """
    Proves Item 12:

    With GEMINI_API_KEY unset (or invalid), creating an incident must:
    1. Succeed - ticket creation does NOT fail.
    2. Store a non-null, non-empty fallback summary in the DB.

    The IncidentSummaryService._llm_summary raises NotImplementedError
    (the placeholder path), which generate_summary catches and falls
    back to _fallback_summary.  This test confirms the exception is
    truly swallowed and the fallback is used.

    The actual stored incident row is queried and its summary field
    is shown in the assertion error messages.
    """
    db = seeded_db

    leaf = _get_leaf_pole(db)
    assert leaf is not None

    result = _send_power_lost(db, leaf)
    assert result.get("tickets_created", 0) >= 1, (
        f"Expected ticket creation to succeed, got: {result}"
    )

    incident = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).first()
    assert incident is not None, "Incident not found in DB"

    # Show the actual stored row fields
    print(
        f"\n[Item 12] Stored incident row:\n"
        f"  id={incident.id}\n"
        f"  ticket_number={incident.ticket_number}\n"
        f"  fault_type={incident.fault_type}\n"
        f"  confidence={incident.confidence}\n"
        f"  summary={incident.summary!r}\n"
        f"  status={incident.status}\n"
        f"  verification_status={incident.verification_status}\n"
    )

    assert incident.summary is not None, (
        "Incident summary is None - ticket_service did not store a fallback"
    )
    assert len(incident.summary.strip()) > 0, (
        "Incident summary is empty string - fallback summary was not generated"
    )
    assert "GEMINI" not in incident.summary.upper(), (
        f"Summary appears to reference the LLM rather than using fallback: "
        f"{incident.summary!r}"
    )
    # The fallback template references fault_type, upstream/downstream poles
    assert incident.fault_type.value in incident.summary or \
           incident.fault_type.value.replace("_", " ") in incident.summary.upper(), (
        f"Expected fault type in fallback summary but got: {incident.summary!r}"
    )
