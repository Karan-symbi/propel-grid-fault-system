from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.repository.outage_repository import OutageRepository
from app.schemas.outage import ScheduledOutageResponse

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
