from sqlalchemy.orm import Session

from app.models.pole import Pole
from app.models.telemetry import Telemetry


class TelemetryRepository:

    def get_pole_by_pole_id(
        self,
        db: Session,
        pole_id: str
    ) -> Pole | None:

        return (
            db.query(Pole)
            .filter(Pole.pole_id == pole_id)
            .first()
        )

    def save_telemetry(
        self,
        db: Session,
        telemetry: Telemetry
    ) -> Telemetry:

        db.add(telemetry)
        db.commit()
        db.refresh(telemetry)

        return telemetry

    def update_pole_state(
        self,
        db: Session,
        pole: Pole,
        energized: bool,
        seq: int,
        event: str,
        timestamp
    ) -> Pole:

        pole.is_energized = energized
        pole.last_seq = seq
        pole.last_event = event
        pole.last_seen = timestamp

        db.commit()
        db.refresh(pole)

        return pole


    def get_latest_telemetry(
        self,
        db: Session,
        limit: int = 100
    ):

        return (
            db.query(Telemetry)
            .order_by(
                Telemetry.timestamp.desc()
            )
            .limit(limit)
            .all()
        )