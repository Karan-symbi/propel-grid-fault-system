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
        
        # 1. Handle Device Swaps
        if request.device_id != pole.device_id:
            if request.event == TelemetryEvent.BOOT.value:
                # Accept BOOT from new device; resets sequence tracking to this new device's sequence
                pass
            else:
                return {
                    "message": f"Stale {request.event} ignored: device_id mismatch (old device)."
                }
        else:
            # 2. Sequence check for same device
            if request.seq <= pole.last_seq:
                return {
                    "message": f"Stale {request.event} ignored: older than last applied sequence."
                }

            # 3. Clock skew tolerance check
            # seq remains the source of truth for ordering, ts is informational/display only.
            # We explicitly do NOT reject a packet purely for having an out-of-order `ts`
            # if it's within a 90s tolerance and `seq` is genuinely newer.
            # Convert both to UTC timestamps for safe comparison
            request_ts = request.ts.timestamp() if request.ts.tzinfo else request.ts.timestamp()
            last_seen_ts = pole.last_seen.timestamp() if pole.last_seen.tzinfo else pole.last_seen.timestamp()
            
            skew = last_seen_ts - request_ts
            if skew > 90:
                return {
                    "message": f"Stale {request.event} ignored: timestamp older than last seen by > 90s despite newer seq."
                }

        # ------------------------------------------------
        # Update Current Pole State
        # ------------------------------------------------

        self.repository.update_pole_state(
            db=db,
            pole=pole,
            device_id=request.device_id,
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
                "faults_detected": len(faults),
                "tickets_created": 0,
                "faults": faults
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