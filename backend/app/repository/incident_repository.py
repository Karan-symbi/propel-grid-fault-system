from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.enums import TicketStatus
from app.models.pole import Pole


class IncidentRepository:

    def get_open_incident(
        self,
        db: Session,
        upstream_pole_id: int,
        downstream_pole_id: int
    ):

        return (
            db.query(Incident)
            .filter(
                Incident.upstream_pole_id == upstream_pole_id,
                Incident.downstream_pole_id == downstream_pole_id,
                Incident.status == TicketStatus.OPEN
            )
            .first()
        )

    def create_incident(
        self,
        db: Session,
        incident: Incident
    ):

        db.add(incident)
        db.commit()
        db.refresh(incident)

        return incident

    def get_pole(
        self,
        db: Session,
        pole_id: int
    ):

        return (
            db.query(Pole)
            .filter(Pole.id == pole_id)
            .first()
        )