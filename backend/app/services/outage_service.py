from datetime import datetime

from app.repository.outage_repository import OutageRepository


class OutageService:
    """
    Scheduled outage service.

    Queries the scheduled_outages table to determine whether a
    given telemetry event falls inside a planned maintenance window,
    including a 30-minute grace period past the nominal end time
    (real shutdowns always overrun slightly).
    """

    def __init__(self):
        self.repository = OutageRepository()

    def is_scheduled_outage(
        self,
        db,
        transformer_id: int,
        timestamp: datetime,
    ) -> bool:

        return self.repository.is_scheduled_outage(
            db=db,
            transformer_id=transformer_id,
            timestamp=timestamp,
        )