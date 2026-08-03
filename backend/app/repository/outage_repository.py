from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.scheduled_outage import ScheduledOutage
from app.models.transformer import Transformer


GRACE_MINUTES = 30


class OutageRepository:

    def create_outage(
        self,
        db: Session,
        outage: ScheduledOutage
    ) -> ScheduledOutage:

        db.add(outage)
        db.commit()
        db.refresh(outage)

        return outage

    def get_all_outages(
        self,
        db: Session,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None
    ) -> list[ScheduledOutage]:

        query = db.query(ScheduledOutage)

        if from_dt:
            query = query.filter(ScheduledOutage.end >= from_dt)

        if to_dt:
            query = query.filter(ScheduledOutage.start <= to_dt)

        return query.order_by(ScheduledOutage.start).all()

    def is_scheduled_outage(
        self,
        db: Session,
        transformer_id: int,
        timestamp: datetime
    ) -> bool:
        """
        Returns True if `timestamp` falls within any active scheduled
        outage window (with 30-minute grace past the end time) that
        covers this transformer — either directly (scope="dt") or via
        its feeder (scope="feeder").
        """
        transformer = (
            db.query(Transformer)
            .filter(Transformer.id == transformer_id)
            .first()
        )

        if transformer is None:
            return False

        # grace window: outages overrun, allow 30 min past end
        effective_end_threshold = timestamp - timedelta(minutes=GRACE_MINUTES)

        outages = (
            db.query(ScheduledOutage)
            .filter(
                ScheduledOutage.start <= timestamp,
                ScheduledOutage.end >= effective_end_threshold,
            )
            .all()
        )

        for outage in outages:
            if outage.scope == "dt" and outage.target_id == transformer.dt_id:
                return True
            if outage.scope == "feeder" and outage.target_id == transformer.feeder_id:
                return True

        return False

    def count(self, db: Session) -> int:
        return db.query(ScheduledOutage).count()
