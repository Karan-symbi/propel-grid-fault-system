from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.enums import TicketStatus
from app.models.pole import Pole
from datetime import datetime

from app.models.enums import (
    TicketStatus,
    VerificationStatus
)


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

    def get_incidents(
        self,
        db: Session
    ):

        return (
            db.query(Incident)
            .order_by(
                Incident.detected_at.desc()
            )
            .all()
        )

    def get_open_incidents_by_transformer(
        self,
        db: Session,
        transformer_id: int
    ):

        return (
            db.query(Incident)
            .filter(
                Incident.transformer_id == transformer_id,
                Incident.status == TicketStatus.OPEN
            )
            .all()
        )

    def verify_incident(
        self,
        db: Session,
        incident: Incident
    ):

        incident.verification_status = VerificationStatus.VERIFIED
        incident.status = TicketStatus.RESOLVED
        incident.resolved_at = datetime.utcnow()

        db.commit()
        db.refresh(incident)

        return incident

    def update_incident(
        self,
        db: Session,
        incident: Incident
    ):

        db.commit()
        db.refresh(incident)

        return incident

    def get_incident_by_id(
        self,
        db: Session,
        incident_id: int
    ) -> Incident | None:

        return (
            db.query(Incident)
            .filter(Incident.id == incident_id)
            .first()
        )

    def update_status(
        self,
        db: Session,
        incident: Incident,
        new_status: TicketStatus
    ) -> Incident:

        incident.status = new_status
        db.commit()
        db.refresh(incident)

        return incident