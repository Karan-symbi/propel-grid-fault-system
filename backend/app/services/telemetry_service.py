from app.models.telemetry import Telemetry
from app.repository.telemetry_repository import TelemetryRepository
from app.schemas.telemetry import TelemetryRequest
from app.services.localization_service import LocalizationService
from app.services.outage_service import OutageService
from app.services.ticket_service import TicketService
from app.models.enums import TelemetryEvent

class TelemetryService:

    def __init__(self):
        self.repository = TelemetryRepository()
        self.localization_service = LocalizationService()
        self.outage_service = OutageService()
        self.ticket_service = TicketService()

    def process_telemetry(
        self,
        db,
        request: TelemetryRequest
    ):

        # ------------------------------------------------
        # Find Pole
        # ------------------------------------------------

        pole = self.repository.get_pole_by_pole_id(
            db,
            request.pole_id
        )

        if pole is None:
            raise ValueError(
                f"Pole {request.pole_id} not found."
            )

        # ------------------------------------------------
        # Duplicate / Out-of-order Detection
        # ------------------------------------------------

        if request.seq <= pole.last_seq:

            return {
                "message": "Duplicate or old telemetry ignored."
            }

        # ------------------------------------------------
        # Update Current Pole State
        # ------------------------------------------------

        self.repository.update_pole_state(
            db=db,
            pole=pole,
            energized=request.energized,
            seq=request.seq,
            event=request.event,
            timestamp=request.ts
        )

        # ------------------------------------------------
        # Store Telemetry History
        # ------------------------------------------------

        telemetry = Telemetry(

            pole_id=pole.id,

            device_id=request.device_id,

            event=request.event,

            energized=request.energized,

            seq=request.seq,

            battery_mv=request.battery_mv,

            rssi=request.rssi,

            firmware=request.firmware,

            timestamp=request.ts

        )

        self.repository.save_telemetry(
            db,
            telemetry
        )

        if request.event == TelemetryEvent.POWER_RESTORED:

            return self._handle_power_restored(
                db=db,
                pole=pole,
                request=request
            )

        return self._handle_fault_processing(
            db=db,
            pole=pole,
            telemetry=telemetry,
            request=request
        )

    def _handle_fault_processing(
        self,
        db,
        pole,
        telemetry,
        request
    ):

        faults = self.localization_service.localize(
            db=db,
            transformer_id=pole.transformer_id
        )

        if not faults:

            return {
                "message": "Telemetry processed successfully.",
                "pole": pole.pole_id,
                "event": request.event,
                "seq": request.seq,
                "faults_detected": 0,
                "tickets_created": 0,
                "faults": []
            }

        scheduled = self.outage_service.is_scheduled_outage(
            db=db,
            transformer_id=pole.transformer_id,
            timestamp=telemetry.timestamp,
        )

        if scheduled:

            return {
                "message": "Scheduled outage detected. Ticket creation skipped.",
                "pole": pole.pole_id,
                "event": request.event,
                "seq": request.seq,
                "faults_detected": 0,
                "tickets_created": 0,
                "faults": []
            }

        tickets = self.ticket_service.create_tickets(
            db=db,
            transformer=pole.transformer,
            faults=faults
        )

        return {
            "message": "Telemetry processed successfully.",
            "pole": pole.pole_id,
            "event": request.event,
            "seq": request.seq,
            "faults_detected": len(faults),
            "tickets_created": len(tickets),
            "faults": faults
        }

    def _handle_power_restored(
        self,
        db,
        pole,
        request
    ):

        verified = self.ticket_service.verify_incidents(
            db=db,
            transformer=pole.transformer
        )

        return {
            "message": "Power restored processed.",
            "pole": pole.pole_id,
            "event": request.event,
            "verified_tickets": len(verified)
        }

    def get_latest_telemetry(
        self,
        db
    ):

        return self.repository.get_latest_telemetry(db)