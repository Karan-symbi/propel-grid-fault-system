from sqlalchemy.orm import Session

from app.models.pole import Pole
from app.models.telemetry import Telemetry


class TelemetryRepository:

    def get_pole_by_pole_id(
        self,
        db: Session,
        pole_id: str
    ) -> Pole | None:

        print("Searching for:", repr(pole_id))

        print("\nFirst 5 poles in database:")
        poles = db.query(Pole).limit(5).all()

        for p in poles:
            print(f"id={p.id}, pole_id={p.pole_id}")

        pole = (
            db.query(Pole)
            .filter(Pole.pole_id == pole_id)
            .first()
        )

        print("\nQuery Result:", pole)

        return pole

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
        device_id: str,
        energized: bool,
        seq: int,
        event: str,
        timestamp
    ) -> Pole:

        pole.device_id = device_id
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