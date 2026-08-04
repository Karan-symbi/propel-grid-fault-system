"""
Scheduled outage suppression tests.

Covers Item 7 from the verification checklist in full:

  - Inject a fault INSIDE a scheduled outage window -> 0 tickets
  - Inject a fault OUTSIDE any scheduled outage window -> ticket IS created

The existing test_scheduled_outage_real_db in test_localization.py only
covers the inside-window case.  This file adds the outside-window control
arm and a feeder-scope outage variant.
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.pole import Pole
from app.models.connection import Connection
from app.models.scheduled_outage import ScheduledOutage
from app.models.transformer import Transformer
from app.models.enums import TicketStatus, TelemetryEvent
from app.repository.outage_repository import OutageRepository
from app.schemas.telemetry import TelemetryRequest
from app.services.telemetry_service import TelemetryService


# ------------------------------------------------------------------
# Local helper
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


# ==============================================================
# Item 7a - Fault INSIDE scheduled window -> 0 tickets
# ==============================================================

def test_fault_inside_scheduled_window_no_ticket(seeded_db: Session):
    """
    Declare a DT-scope outage window covering 'now'.
    Inject a fault inside that window.
    Assert exactly 0 tickets are created and 0 faults are reported.

    This is the primary suppression path.
    """
    db = seeded_db
    repo = OutageRepository()
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    transformer = db.query(Transformer).filter(
        Transformer.id == leaf.transformer_id
    ).first()

    now = datetime.now(timezone.utc)
    outage = ScheduledOutage(
        scope="dt",
        target_id=transformer.dt_id,
        start=now - timedelta(hours=1),
        end=now + timedelta(hours=1),
        reason="Planned maintenance - test inside window",
    )
    repo.create_outage(db, outage)

    result = _send_power_lost(db, leaf)

    assert result.get("tickets_created", 0) == 0, (
        f"Expected 0 tickets inside scheduled window, got "
        f"{result.get('tickets_created')}. Response: {result}"
    )
    assert result.get("faults_detected", 0) == 0, (
        f"Expected 0 faults inside scheduled window, got "
        f"{result.get('faults_detected')}. Response: {result}"
    )

    # Confirm no incident row was inserted
    incidents = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) == 0, (
        f"Found {len(incidents)} incident(s) in DB despite scheduled window"
    )


# ==============================================================
# Item 7b - Fault OUTSIDE any scheduled window -> ticket IS created
# ==============================================================

def test_fault_outside_scheduled_window_creates_ticket(seeded_db: Session):
    """
    Declare a DT-scope outage window that ENDED in the past (well
    outside the 30-minute grace period).
    Inject a fault AFTER that window has expired.
    Assert a ticket IS created - the expired window does not suppress.

    This is the control arm for the suppression test: it proves the
    suppression is window-bounded, not permanent.
    """
    db = seeded_db
    repo = OutageRepository()
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    transformer = db.query(Transformer).filter(
        Transformer.id == leaf.transformer_id
    ).first()

    now = datetime.now(timezone.utc)
    # Window that ended 2 hours ago (well past 30-minute grace)
    outage = ScheduledOutage(
        scope="dt",
        target_id=transformer.dt_id,
        start=now - timedelta(hours=4),
        end=now - timedelta(hours=2),
        reason="Old maintenance window - test outside window",
    )
    repo.create_outage(db, outage)

    result = _send_power_lost(db, leaf)

    # Fault should NOT be suppressed
    assert result.get("tickets_created", 0) >= 1, (
        f"Expected >= 1 ticket outside scheduled window, got "
        f"{result.get('tickets_created')}. Response: {result}"
    )

    # Confirm incident row was inserted
    incidents = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) >= 1, (
        "No incident found in DB even though fault was outside the scheduled window"
    )


# ==============================================================
# Item 7c - Feeder-scope outage window suppresses all DTs on feeder
# ==============================================================

def test_feeder_scope_outage_suppresses_fault(seeded_db: Session):
    """
    Declare a feeder-scope outage window.
    Inject a fault on a pole belonging to a transformer on that feeder.
    Assert 0 tickets are created - feeder-scope should cover all DTs.
    """
    db = seeded_db
    repo = OutageRepository()
    leaf = _get_leaf_pole(db)
    assert leaf is not None

    transformer = db.query(Transformer).filter(
        Transformer.id == leaf.transformer_id
    ).first()

    now = datetime.now(timezone.utc)
    outage = ScheduledOutage(
        scope="feeder",
        target_id=transformer.feeder_id,
        start=now - timedelta(hours=1),
        end=now + timedelta(hours=1),
        reason="Feeder-wide maintenance - test feeder scope",
    )
    repo.create_outage(db, outage)

    result = _send_power_lost(db, leaf)

    assert result.get("tickets_created", 0) == 0, (
        f"Expected 0 tickets under feeder-scope window, got "
        f"{result.get('tickets_created')}. Response: {result}"
    )

    incidents = db.query(Incident).filter(
        Incident.downstream_pole_id == leaf.id,
        Incident.status == TicketStatus.OPEN,
    ).all()
    assert len(incidents) == 0, (
        f"Found {len(incidents)} incident(s) despite feeder-scope window"
    )
