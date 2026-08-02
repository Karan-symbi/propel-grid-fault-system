from datetime import datetime

from app.models.incident import Incident
from app.models.enums import (
    TicketStatus,
    VerificationStatus,
)
from app.repository.incident_repository import IncidentRepository


class TicketService:

    def __init__(self):
        self.repository = IncidentRepository()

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

            created_incidents.append(incident)

        return created_incidents