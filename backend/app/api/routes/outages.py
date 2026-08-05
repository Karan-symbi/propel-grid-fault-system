from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.repository.outage_repository import OutageRepository
from app.schemas.outage import ScheduledOutageResponse, ScheduledOutageCreate
from app.models.scheduled_outage import ScheduledOutage

router = APIRouter(
    prefix="/scheduled-outages",
    tags=["Scheduled Outages"]
)

repository = OutageRepository()


@router.get("/", response_model=list[ScheduledOutageResponse])
def get_scheduled_outages(
    from_: Optional[datetime] = Query(
        None,
        alias="from",
        description="Filter: outages that end after this time"
    ),
    to: Optional[datetime] = Query(
        None,
        description="Filter: outages that start before this time"
    ),
    db: Session = Depends(get_db)
):
    """
    List scheduled maintenance outage windows.

    Optional query parameters:
      - from: ISO-8601 datetime — exclude outages that ended before this.
      - to:   ISO-8601 datetime — exclude outages that start after this.
    """
    return repository.get_all_outages(db=db, from_dt=from_, to_dt=to)


@router.post("/", response_model=ScheduledOutageResponse, status_code=201)
def create_scheduled_outage(
    outage_in: ScheduledOutageCreate,
    db: Session = Depends(get_db)
):
    """
    Declare a new scheduled outage window.
    """
    new_outage = ScheduledOutage(
        scope=outage_in.scope,
        target_id=outage_in.target_id,
        start=outage_in.start,
        end=outage_in.end,
        reason=outage_in.reason,
    )
    return repository.create_outage(db=db, outage=new_outage)
