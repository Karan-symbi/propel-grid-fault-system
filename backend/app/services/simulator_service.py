import random
from datetime import datetime, timezone, timedelta

from app.models.enums import TelemetryEvent, FaultType
from app.repository.network_repository import NetworkRepository
from app.repository.telemetry_repository import TelemetryRepository
from app.schemas.simulator import (
    DeviceFailureRequest,
    RestoreRequest,
    SpanFaultRequest,
    DuplicateTelemetryRequest,
    OutOfOrderTelemetryRequest,
    DtFaultRequest,
    FeederFaultRequest,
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
                device_id=p.device_id or f"sim-{p.pole_id}",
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
        # 3. Apply RESTORE telemetry to the entire subtree
        # ----------------------------------------------------------
        ts = datetime.now(timezone.utc)
        
        for p in downstream_poles:
            if p.id == pole.id:
                continue

            # Only restore poles that are currently de-energized
            if not p.is_energized:
                new_seq = p.last_seq + 1
                device_id = p.device_id or f"sim-{p.pole_id}"

                self.telemetry_repository.update_pole_state(
                    db=db,
                    pole=p,
                    device_id=device_id,
                    energized=True,
                    seq=new_seq,
                    event=TelemetryEvent.POWER_RESTORED.value,
                    timestamp=ts
                )

                t_obj = Telemetry(
                    pole_id=p.id,
                    device_id=device_id,
                    event=TelemetryEvent.POWER_RESTORED.value,
                    energized=True,
                    seq=new_seq,
                    battery_mv=3700,
                    rssi=-65,
                    firmware="simulator",
                    timestamp=ts
                )
                self.telemetry_repository.save_telemetry(db, t_obj)

        telemetry = TelemetryRequest(

            device_id=pole.device_id,

            pole_id=pole.pole_id,

            event=TelemetryEvent.POWER_RESTORED.value,

            energized=True,

            ts=ts,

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

    def simulate_duplicate_telemetry(self, db, request: DuplicateTelemetryRequest):
        pole = self.telemetry_repository.get_pole_by_pole_id(db, request.pole_id)
        if pole is None:
            raise ValueError(f"Pole {request.pole_id} not found.")

        event = pole.last_event
        energized = pole.is_energized
        seq = pole.last_seq
        ts = pole.last_seen
        device_id = pole.device_id or f"sim-{pole.pole_id}"

        accepted_count = 0
        rejected_count = 0

        for _ in range(request.repeat_count):
            t_req = TelemetryRequest(
                device_id=device_id,
                pole_id=pole.pole_id,
                event=event,
                energized=energized,
                ts=ts,
                seq=seq,
                battery_mv=3700,
                rssi=-65,
                firmware="simulator"
            )
            result = self.telemetry_service.process_telemetry(db, t_req)
            if "ignored" in result.get("message", ""):
                rejected_count += 1
            else:
                accepted_count += 1

        return {
            "scenario": "duplicate_telemetry",
            "pole": pole.pole_id,
            "repeat_count": request.repeat_count,
            "accepted_count": accepted_count,
            "rejected_count": rejected_count
        }

    def simulate_out_of_order_telemetry(self, db, request: OutOfOrderTelemetryRequest):
        pole = self.telemetry_repository.get_pole_by_pole_id(db, request.pole_id)
        if pole is None:
            raise ValueError(f"Pole {request.pole_id} not found.")

        device_id = pole.device_id or f"sim-{pole.pole_id}"

        # 1. Send power_lost (seq N)
        seq_lost = pole.last_seq + 1
        ts_lost = datetime.now(timezone.utc)
        req_lost = TelemetryRequest(
            device_id=device_id,
            pole_id=pole.pole_id,
            event=TelemetryEvent.POWER_LOST.value,
            energized=False,
            ts=ts_lost,
            seq=seq_lost,
            battery_mv=3700,
            rssi=-65,
            firmware="simulator"
        )
        res_lost = self.telemetry_service.process_telemetry(db, req_lost)

        # 2. Immediately send power_restored with EQUAL seq (seq N) to simulate stale retry
        seq_restored = seq_lost
        ts_restored = ts_lost - timedelta(hours=1)
        req_restored = TelemetryRequest(
            device_id=device_id,
            pole_id=pole.pole_id,
            event=TelemetryEvent.POWER_RESTORED.value,
            energized=True,
            ts=ts_restored,
            seq=seq_restored,
            battery_mv=3700,
            rssi=-65,
            firmware="simulator"
        )
        res_restored = self.telemetry_service.process_telemetry(db, req_restored)

        db.refresh(pole)
        
        rejected = "ignored" in res_restored.get("message", "")
        
        return {
            "scenario": "out_of_order_telemetry",
            "pole": pole.pole_id,
            "rejected_stale_restore": rejected,
            "final_energized_state": pole.is_energized
        }

    # ==========================================================
    # DT Fault
    # ==========================================================

    def simulate_dt_fault(self, db, request: DtFaultRequest):
        """
        Simulate a full DT (transformer-level) blackout.

        Finds the transformer by dt_id, darkens every pole on it via
        direct state updates (all sensors report power_lost at the same
        time), then fires telemetry on the root pole to drive the
        localization pipeline -> DT_FAULT ticket.
        """
        from app.models.transformer import Transformer
        from app.models.connection import Connection
        from app.models.pole import Pole

        transformer = (
            db.query(Transformer)
            .filter(Transformer.dt_id == request.dt_id)
            .first()
        )
        if transformer is None:
            return {
                "message": f"Transformer '{request.dt_id}' not found.",
                "scenario": "dt_fault",
                "validated": False,
            }

        _, poles, _ = self.network_repository.get_network(db, transformer.id)
        if not poles:
            return {
                "message": f"Transformer '{request.dt_id}' has no poles.",
                "scenario": "dt_fault",
                "validated": False,
            }

        connections = self.localization_service.get_effective_connections(
            db, transformer, poles
        )
        child_ids = {c.child_pole_id for c in connections}
        root_poles = [p for p in poles if p.id not in child_ids]

        if not root_poles:
            return {
                "message": f"Transformer '{request.dt_id}' has no root pole (cyclic topology?).",
                "scenario": "dt_fault",
                "validated": False,
            }

        root_pole = root_poles[0]
        if not root_pole.has_device or not root_pole.device_id:
            return {
                "message": (
                    f"Root pole {root_pole.pole_id} on '{request.dt_id}' has no device. "
                    "DT fault telemetry requires a monitored root pole."
                ),
                "scenario": "dt_fault",
                "validated": False,
            }

        ts = datetime.now(timezone.utc)
        # Dark every non-root pole via direct state write first
        for p in poles:
            if p.id == root_pole.id:
                continue
            self.telemetry_repository.update_pole_state(
                db=db,
                pole=p,
                device_id=p.device_id or f"sim-{p.pole_id}",
                energized=False,
                seq=p.last_seq + 1,
                event=TelemetryEvent.POWER_LOST.value,
                timestamp=ts,
            )
        db.commit()

        # Fire telemetry on root to trigger localization + ticket creation
        telemetry = TelemetryRequest(
            device_id=root_pole.device_id,
            pole_id=root_pole.pole_id,
            event=TelemetryEvent.POWER_LOST.value,
            energized=False,
            ts=ts,
            seq=root_pole.last_seq + 1,
            battery_mv=3700,
            rssi=-65,
            firmware="simulator",
        )
        result = self.telemetry_service.process_telemetry(db, telemetry)

        faults = result.get("faults", [])
        detected = faults[0]["fault_type"] if faults else None

        if detected != FaultType.DT_FAULT.value:
            return {
                "message": (
                    f"Expected DT_FAULT but localization produced {detected!r} for "
                    f"transformer {request.dt_id}. This may mean a sibling root was "
                    "still live — try restoring other faults first."
                ),
                "scenario": "dt_fault",
                "validated": False,
                "actual_fault_type": detected,
            }

        return {
            **result,
            "scenario": "dt_fault",
            "validated": True,
        }

    # ==========================================================
    # Feeder Fault
    # ==========================================================

    def simulate_feeder_fault(self, db, request: FeederFaultRequest):
        """
        Simulate a feeder-level fault by darkening every pole on every
        transformer on the given feeder, then running localization from
        the first transformer to trigger the FEEDER_FAULT collapse.
        """
        from app.models.transformer import Transformer
        from app.models.pole import Pole
        from app.services.ticket_service import TicketService

        feeder_transformers = self.network_repository.get_transformers_by_feeder(
            db, request.feeder_id
        )
        if not feeder_transformers:
            return {
                "message": f"No transformers found for feeder '{request.feeder_id}'.",
                "scenario": "feeder_fault",
                "validated": False,
            }

        if len(feeder_transformers) < 2:
            return {
                "message": (
                    f"Feeder '{request.feeder_id}' has only {len(feeder_transformers)} "
                    "transformer(s). A FEEDER_FAULT requires >= 2 transformers to be dark."
                ),
                "scenario": "feeder_fault",
                "validated": False,
            }

        ts = datetime.now(timezone.utc)
        # Dark every pole on every transformer in the feeder
        for tx in feeder_transformers:
            _, tx_poles, _ = self.network_repository.get_network(db, tx.id)
            for p in tx_poles:
                self.telemetry_repository.update_pole_state(
                    db=db,
                    pole=p,
                    device_id=p.device_id or f"sim-{p.pole_id}",
                    energized=False,
                    seq=p.last_seq + 1,
                    event=TelemetryEvent.POWER_LOST.value,
                    timestamp=ts,
                )
        db.commit()

        # Run localization from the first transformer — collapse fires here
        first_tx = feeder_transformers[0]
        faults = self.localization_service.localize(db, first_tx.id)

        if not faults:
            return {
                "message": (
                    f"Localization produced no faults for feeder '{request.feeder_id}'. "
                    "The poles may already be dark or the topology has no root."
                ),
                "scenario": "feeder_fault",
                "validated": False,
            }

        feeder_faults = [f for f in faults if f["fault_type"] == FaultType.FEEDER_FAULT.value]
        if not feeder_faults:
            return {
                "message": (
                    f"Feeder fault collapse did not fire for '{request.feeder_id}'. "
                    f"Localization returned: {[f['fault_type'] for f in faults]}. "
                    "Not all transformer roots may be dark simultaneously."
                ),
                "scenario": "feeder_fault",
                "validated": False,
                "faults": faults,
            }

        # Create tickets
        ticket_svc = TicketService()
        tickets = ticket_svc.create_tickets(db=db, transformer=first_tx, faults=faults)

        return {
            "message": f"FEEDER_FAULT simulated on feeder '{request.feeder_id}'.",
            "scenario": "feeder_fault",
            "validated": True,
            "faults_detected": len(faults),
            "tickets_created": len(tickets),
            "feeder_id": request.feeder_id,
            "transformers_affected": len(feeder_transformers),
            "faults": faults,
        }

    # ==========================================================
    # Storm Mode
    # ==========================================================
    
    def simulate_storm_mode(self, db):
        transformers = self.network_repository.get_transformers(db)
        
        candidates_by_tx = {}
        topology_by_tx = {}
        
        for tx in transformers:
            tx_obj, poles, connections = self.network_repository.get_network(db, tx.id)
            valid_poles = [p for p in poles if p.is_energized and p.has_device and p.device_id]
            if not valid_poles:
                continue
                
            candidates_by_tx[tx.id] = valid_poles
            
            adj = {}
            for conn in connections:
                adj.setdefault(conn.parent_pole_id, []).append(conn.child_pole_id)
            
            ancestors = {p.id: set() for p in poles}
            
            child_ids = {conn.child_pole_id for conn in connections}
            roots = [p for p in poles if p.id not in child_ids]
            
            for root in roots:
                q = deque([(root.id, set())])
                while q:
                    curr, curr_ancs = q.popleft()
                    ancestors[curr] = curr_ancs
                    new_ancs = curr_ancs | {curr}
                    for child_id in adj.get(curr, []):
                        q.append((child_id, new_ancs))
            
            topology_by_tx[tx.id] = {
                "adj": adj,
                "ancestors": ancestors
            }

        selected_poles = []
        tx_ids = list(candidates_by_tx.keys())
        random.shuffle(tx_ids)
        
        while len(selected_poles) < 3 and candidates_by_tx:
            for tx_id in list(tx_ids):
                if len(selected_poles) >= 3:
                    break
                    
                if tx_id not in candidates_by_tx or not candidates_by_tx[tx_id]:
                    if tx_id in tx_ids:
                        tx_ids.remove(tx_id)
                    continue
                
                candidates = candidates_by_tx[tx_id]
                chosen = random.choice(candidates)
                selected_poles.append(chosen)
                
                topo = topology_by_tx[tx_id]
                adj = topo["adj"]
                ancs = topo["ancestors"].get(chosen.id, set())
                
                descendants = set()
                q = deque([chosen.id])
                while q:
                    curr = q.popleft()
                    descendants.add(curr)
                    for child_id in adj.get(curr, []):
                        q.append(child_id)
                
                invalid_ids = ancs | descendants
                
                new_candidates = [p for p in candidates if p.id not in invalid_ids]
                if new_candidates:
                    candidates_by_tx[tx_id] = new_candidates
                else:
                    del candidates_by_tx[tx_id]
                    tx_ids.remove(tx_id)

        total_tickets = 0
        all_faults = []
        
        for pole in selected_poles:
            req = SpanFaultRequest(downstream_pole=pole.pole_id)
            res = self.simulate_span_fault(db, req)
            if res.get("validated"):
                total_tickets += res.get("tickets_created", 0)
                all_faults.extend(res.get("faults", []))
                
        return {
            "scenario": "storm_mode",
            "faults_injected": len(selected_poles),
            "tickets_created": total_tickets,
            "faults": all_faults
        }
