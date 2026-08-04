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

            # ----------------------------------------------------------
            # Build enriched context for IncidentSummaryService.
            # All values sourced from already-computed data — nothing new
            # is computed here that affects fault location or confidence.
            # ----------------------------------------------------------
            import json as _json
            incident_data = {
                "fault_type":          fault["fault_type"],
                "dt_id":               transformer.dt_id,
                "feeder_id":           transformer.feeder_id,
                "upstream_pole":       fault["upstream_pole"],
                "downstream_pole":     fault["downstream_pole"],
                "confidence":          fault["confidence"],
                "topology_source":     transformer.topology_source.value,
                "households_served":   transformer.households_served,
                "timestamp":           datetime.utcnow().isoformat(),
                "verification_status": VerificationStatus.PENDING.value,
                "decision_source":     "Deterministic localization engine",
            }

            raw_summary = self.summary_service.generate_summary(incident_data)

            # Try to extract structured AI fields from the response.
            # generate_summary returns a JSON string when Gemini succeeds,
            # or the plain-text fallback string when it fails.
            # In both cases Incident.summary stores the raw value.
            incident.summary = raw_summary
            try:
                parsed = _json.loads(raw_summary)
                if isinstance(parsed, dict) and "executive_summary" in parsed:
                    incident.executive_summary  = parsed.get("executive_summary")
                    incident.probable_root_cause = parsed.get("probable_root_cause")
                    incident.customer_impact     = parsed.get("customer_impact")
                    incident.recommended_action  = parsed.get("recommended_action")
                    incident.ai_priority         = parsed.get("priority")
            except (_json.JSONDecodeError, TypeError):
                # Fallback path — leave structured fields as None
                pass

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