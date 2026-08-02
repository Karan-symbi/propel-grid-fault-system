from datetime import datetime

from app.models.incident import Incident
from app.models.enums import (
    TicketStatus,
    VerificationStatus,
)
from app.repository.incident_repository import IncidentRepository
from app.services.incident_summary_service import IncidentSummaryService


class TicketService:

    def __init__(self):
        self.repository = IncidentRepository()
        self.summary_service = IncidentSummaryService()
    def create_tickets(
        self,
        db,
        transformer,
        faults
    ):

        created_incidents = []

        for fault in faults:

            existing = self.repository.get_open_incident(
                db=db,
                upstream_pole_id=fault["upstream_pole_id"],
                downstream_pole_id=fault["downstream_pole_id"]
            )

            if existing:
                continue

            downstream_pole = self.repository.get_pole(
                db,
                fault["downstream_pole_id"]
            )

            ticket_number = (
                f"INC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-"
                f"{fault['downstream_pole_id']}"
            )

            incident = Incident(

                ticket_number=ticket_number,

                pin_code=(
                    downstream_pole.pincode
                    if downstream_pole and downstream_pole.pincode
                    else "UNKNOWN"
                ),

                fault_type=fault["fault_type"],

                transformer_id=transformer.id,

                upstream_pole_id=fault["upstream_pole_id"],

                downstream_pole_id=fault["downstream_pole_id"],

                confidence=fault["confidence"],

                status=TicketStatus.OPEN,

                verification_status=VerificationStatus.PENDING

            )

            incident = self.repository.create_incident(
                db,
                incident
            )

            summary = self.summary_service.generate_summary(
                {
                    "fault_type": fault["fault_type"],
                    "upstream_pole": fault["upstream_pole"],
                    "downstream_pole": fault["downstream_pole"],
                    "confidence": fault["confidence"],
                    "topology_source": transformer.topology_source.value,
                    "decision_source": "Deterministic localization engine"
                }
            )

            incident.summary = summary

            incident = self.repository.update_incident(
                db,
                incident
            )

            created_incidents.append(incident)
        return created_incidents

    def get_incidents(
        self,
        db
    ):

        return self.repository.get_incidents(db)

    def get_open_incidents(
        self,
        db,
        transformer
    ):

        return self.repository.get_open_incidents_by_transformer(
            db=db,
            transformer_id=transformer.id
        )

    def verify_incidents(
        self,
        db,
        transformer
    ):

        incidents = self.get_open_incidents(
            db=db,
            transformer=transformer
        )

        verified = []

        for incident in incidents:

            downstream_pole = self.repository.get_pole(
                db,
                incident.downstream_pole_id
            )

            if (
                downstream_pole
                and downstream_pole.is_energized
            ):

                incident = self.repository.verify_incident(
                    db,
                    incident
                )

                verified.append(incident)

        return verified