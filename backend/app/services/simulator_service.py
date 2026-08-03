from datetime import datetime, timezone

from app.models.enums import TelemetryEvent, FaultType
from app.repository.network_repository import NetworkRepository
from app.repository.telemetry_repository import TelemetryRepository
from app.schemas.simulator import (
    DeviceFailureRequest,
    RestoreRequest,
    SpanFaultRequest,
)
from app.schemas.telemetry import TelemetryRequest
from app.services.localization_service import LocalizationService
from app.services.telemetry_service import TelemetryService
from app.models.telemetry import Telemetry
from collections import deque


class SimulatorService:
    """
    Drives the existing telemetry -> localization -> ticket pipeline
    with realistic telemetry sequences, instead of bypassing it.
    """

    def __init__(self):

        self.telemetry_repository = TelemetryRepository()
        self.network_repository = NetworkRepository()
        self.telemetry_service = TelemetryService()
        self.localization_service = LocalizationService()

    # ==========================================================
    # Span Fault
    # ==========================================================

    def simulate_span_fault(
        self,
        db,
        request: SpanFaultRequest
    ):

        pole = self.telemetry_repository.get_pole_by_pole_id(
            db,
            request.downstream_pole
        )

        if pole is None:
            raise ValueError(
                f"Pole {request.downstream_pole} not found."
            )
        # ----------------------------------------------------------
# Device failure can only be simulated on poles that
# actually have a monitoring device.
# ----------------------------------------------------------

        if not pole.has_device or not pole.device_id:
            return {
                "message": (
                    f"Pole {pole.pole_id} has no monitoring device installed. "
                    "Choose a pole with a device."
                ),
                "scenario": "device_failure",
                "validated": False,
            }

        # ----------------------------------------------------------
# The simulator injects a POWER_LOST event.
# If the pole is already OFF, there is no new transition.
# ----------------------------------------------------------

        if not pole.is_energized:
            return {
                "message": (
                    f"Pole {pole.pole_id} is already de-energized. "
                    "Restore it first or choose another pole."
                ),
                "scenario": "device_failure",
                "validated": False,
            }

        # ----------------------------------------------------------
        # 1. Fetch effective connections for traversal
        # ----------------------------------------------------------

        transformer, poles, _ = self.network_repository.get_network(
            db, pole.transformer_id
        )

        connections = self.localization_service.get_effective_connections(
            db, transformer, poles
        )
        pole_lookup = {p.id: p for p in poles}

        adjacency = {}
        for conn in connections:
            adjacency.setdefault(conn.parent_pole_id, []).append(conn)

        # ----------------------------------------------------------
        # 2. Traverse downstream to find all affected poles
        # ----------------------------------------------------------

        downstream_poles = []
        queue = deque([pole])
        visited = {pole.id}

        while queue:
            current = queue.popleft()
            downstream_poles.append(current)

            for conn in adjacency.get(current.id, []):
                child = pole_lookup.get(conn.child_pole_id)
                if child and child.id not in visited:
                    visited.add(child.id)
                    queue.append(child)

        # ----------------------------------------------------------
        # 3. Apply telemetry to the entire subtree FIRST
        # ----------------------------------------------------------

        ts = datetime.now(timezone.utc)
        root_request = None
        root_telemetry_obj = None

        for p in downstream_poles:

            new_seq = p.last_seq + 1

            self.telemetry_repository.update_pole_state(
                db=db,
                pole=p,
                energized=False,
                seq=new_seq,
                event=TelemetryEvent.POWER_LOST.value,
                timestamp=ts
            )

            t_req = TelemetryRequest(
                device_id=p.device_id or f"sim-{p.pole_id}",
                pole_id=p.pole_id,
                event=TelemetryEvent.POWER_LOST.value,
                energized=False,
                ts=ts,
                seq=new_seq,
                battery_mv=3700,
                rssi=-65,
                firmware="simulator"
            )

            t_obj = Telemetry(
                pole_id=p.id,
                device_id=t_req.device_id,
                event=t_req.event,
                energized=t_req.energized,
                seq=t_req.seq,
                battery_mv=t_req.battery_mv,
                rssi=t_req.rssi,
                firmware=t_req.firmware,
                timestamp=t_req.ts
            )

            self.telemetry_repository.save_telemetry(db, t_obj)

            if p.id == pole.id:
                root_request = t_req
                root_telemetry_obj = t_obj

        # ----------------------------------------------------------
        # 4. Invoke localization pipeline ONCE after all updates
        # ----------------------------------------------------------

        result = self.telemetry_service._handle_fault_processing(
            db, pole, root_telemetry_obj, root_request
        )

        faults = result.get("faults", [])

        if not faults:
            return {
                "message": (
                    f"Pole {pole.pole_id} did not produce any fault - "
                    "it may already be dark, or there's no live "
                    "upstream pole for a boundary to form against."
                ),
                "pole": pole.pole_id,
                "scenario": "span_fault",
                "validated": False,
            }

        detected = faults[0]["fault_type"]

        if detected != FaultType.SPAN_FAULT.value:
            return {
                "message": (
                    f"Pole {pole.pole_id} did not produce a SPAN_FAULT "
                    f"- localization classified it as {detected} "
                    "instead (likely because a downstream pole is "
                    "still energized). Choose a different pole."
                ),
                "pole": pole.pole_id,
                "scenario": "span_fault",
                "validated": False,
                "actual_fault_type": detected,
            }

        return {
            **result,
            "scenario": "span_fault",
            "validated": True,
        }

    # ==========================================================
    # Restore
    # ==========================================================

    def simulate_restore(
        self,
        db,
        request: RestoreRequest
    ):

        pole = self.telemetry_repository.get_pole_by_pole_id(
            db,
            request.downstream_pole
        )

        if pole is None:
            raise ValueError(
                f"Pole {request.downstream_pole} not found."
            )

        telemetry = TelemetryRequest(

            device_id=pole.device_id,

            pole_id=pole.pole_id,

            event=TelemetryEvent.POWER_RESTORED.value,

            energized=True,

            ts=datetime.now(timezone.utc),

            seq=pole.last_seq + 1,

            battery_mv=3700,

            rssi=-65,

            firmware="simulator"

        )

        return self.telemetry_service.process_telemetry(
            db,
            telemetry
        )

    # ==========================================================
    # Device Failure
    # ==========================================================

    def simulate_device_failure(
        self,
        db,
        request: DeviceFailureRequest
    ):

        pole = self.telemetry_repository.get_pole_by_pole_id(
            db,
            request.pole
        )

        if pole is None:
            raise ValueError(
                f"Pole {request.pole} not found."
            )

        transformer, poles, _ = self.network_repository.get_network(
            db,
            pole.transformer_id
        )

        connections = self.localization_service.get_effective_connections(
            db,
            transformer,
            poles
        )

        # ----------------------------------------------------------
        # Device failures require a non-root pole.
        # Root poles have no upstream energized pole, so they cannot
        # create the LIVE -> OFF boundary the localization algorithm
        # detects.
        # ----------------------------------------------------------

        child_ids = {
            conn.child_pole_id
            for conn in connections
        }

        if pole.id not in child_ids:
            return {
                "message": (
                    f"{pole.pole_id} is the feeder root. "
                    "Choose a downstream pole for a device failure."
                ),
                "scenario": "device_failure",
                "validated": False,
            }

        adjacency = {}
        for conn in connections:
            adjacency.setdefault(
                conn.parent_pole_id, []
            ).append(conn.child_pole_id)

        pole_lookup = {p.id: p for p in poles}

        live_descendant = self._find_live_descendant(
            pole.id,
            adjacency,
            pole_lookup
        )

        if live_descendant is None:
            return {
                "message": (
                    f"Pole {pole.pole_id} has no energized pole "
                    "downstream of it in the current graph, so it "
                    "cannot produce a DEVICE_FAILURE scenario - the "
                    "algorithm would (correctly) read this as a "
                    "SPAN_FAULT instead. Choose a pole with at least "
                    "one live descendant."
                ),
                "pole": pole.pole_id,
                "scenario": "device_failure",
                "validated": False,
            }

        telemetry = TelemetryRequest(

            device_id=pole.device_id,

            pole_id=pole.pole_id,

            event=TelemetryEvent.POWER_LOST.value,

            energized=False,

            ts=datetime.now(timezone.utc),

            seq=pole.last_seq + 1,

            battery_mv=3700,

            rssi=-65,

            firmware="simulator"

        )


        result = self.telemetry_service.process_telemetry(
            db,
            telemetry
        )

        




        faults = result.get("faults", [])
        detected = faults[0]["fault_type"] if faults else None

        if detected != FaultType.DEVICE_FAILURE.value:
            return {
                "message": (
                    f"Expected DEVICE_FAILURE but localization "
                    f"produced {detected!r} for pole {pole.pole_id}. "
                    "This shouldn't happen given a validated live "
                    "descendant existed - worth investigating."
                ),
                "pole": pole.pole_id,
                "scenario": "device_failure",
                "validated": False,
                "actual_fault_type": detected,
            }

        return {
            **result,
            "scenario": "device_failure",
            "validated": True,
            "downstream_live_pole_used": live_descendant.pole_id,
        }

    def _find_live_descendant(self, pole_id, adjacency, pole_lookup):
        """
        BFS from pole_id downward through the effective connection
        graph, looking for the first pole that is currently
        energized. Returns that Pole object, or None if no live
        descendant exists.
        """

        stack = list(adjacency.get(pole_id, []))
        visited = set()

        while stack:
            current_id = stack.pop()

            if current_id in visited:
                continue

            visited.add(current_id)

            candidate = pole_lookup.get(current_id)

            if (
                candidate
                and candidate.is_energized
                and candidate.has_device
                and candidate.device_id
            ):
                return candidate
            stack.extend(adjacency.get(current_id, []))

        return None