from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.connection import get_db
from app.models.transformer import Transformer
from app.models.pole import Pole
from app.models.incident import Incident
from app.models.telemetry import Telemetry
from app.models.enums import (
    TicketStatus,
    VerificationStatus,
    TopologySource,
)

router = APIRouter(
    prefix="/stats",
    tags=["Stats"],
)


@router.get("/")
def get_stats(
    db: Session = Depends(get_db),
):
    total_transformers = db.query(func.count(Transformer.id)).scalar() or 0
    total_poles = db.query(func.count(Pole.id)).scalar() or 0
    total_incidents = db.query(func.count(Incident.id)).scalar() or 0

    open_incidents = (
        db.query(func.count(Incident.id))
        .filter(Incident.status == TicketStatus.OPEN)
        .scalar() or 0
    )

    verified_incidents = (
        db.query(func.count(Incident.id))
        .filter(
            Incident.verification_status == VerificationStatus.VERIFIED
        )
        .scalar() or 0
    )

    telemetry_records = db.query(func.count(Telemetry.id)).scalar() or 0

    unknown_topology_count = (
        db.query(func.count(Transformer.id))
        .filter(
            Transformer.topology_source == TopologySource.UNKNOWN
        )
        .scalar() or 0
    )

    unknown_topology_percentage = (
        round((unknown_topology_count / total_transformers) * 100, 1)
        if total_transformers > 0
        else 0.0
    )

    device_count = (
        db.query(func.count(Pole.id))
        .filter(Pole.has_device == True)
        .scalar() or 0
    )

    device_coverage_percentage = (
        round((device_count / total_poles) * 100, 1)
        if total_poles > 0
        else 0.0
    )

    return {
        "total_transformers": total_transformers,
        "total_poles": total_poles,
        "total_incidents": total_incidents,
        "open_incidents": open_incidents,
        "verified_incidents": verified_incidents,
        "telemetry_records": telemetry_records,
        "unknown_topology_percentage": unknown_topology_percentage,
        "device_coverage_percentage": device_coverage_percentage,
    }
