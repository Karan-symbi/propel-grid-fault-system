from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.enums import TicketStatus
from app.repository.incident_repository import IncidentRepository
from app.services.ticket_service import TicketService

router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"]
)

service = TicketService()
repository = IncidentRepository()

# Status values that may only be set by telemetry/auto-resolution —
# the manual PATCH endpoint must reject these.
_TELEMETRY_ONLY_STATUSES = {TicketStatus.RESOLVED}

# Status values allowed via manual PATCH
_MANUAL_ALLOWED = {TicketStatus.ACKNOWLEDGED, TicketStatus.CREW_ASSIGNED}


class StatusUpdateRequest(BaseModel):
    status: TicketStatus


@router.get("/")
def get_incidents(
    db: Session = Depends(get_db)
):
    return service.get_incidents(db)


@router.patch("/{incident_id}/status")
def update_incident_status(
    incident_id: int,
    body: StatusUpdateRequest,
    db: Session = Depends(get_db)
):
    """
    Manually transition an incident to ACKNOWLEDGED or CREW_ASSIGNED.

    - RESOLVED and VERIFIED transitions are telemetry-driven only
      (via TicketService.verify_incidents) and will be rejected here
      with HTTP 400.
    - Returns 404 if the incident does not exist.
    """
    if body.status in _TELEMETRY_ONLY_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Status '{body.status.value}' can only be set by the "
                "telemetry pipeline (power-restored event), not manually."
            )
        )

    if body.status not in _MANUAL_ALLOWED:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Status '{body.status.value}' is not a valid manual "
                f"transition. Allowed: {[s.value for s in _MANUAL_ALLOWED]}."
            )
        )

    incident = repository.get_incident_by_id(db, incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail=f"Incident {incident_id} not found."
        )

    return repository.update_status(db, incident, body.status)