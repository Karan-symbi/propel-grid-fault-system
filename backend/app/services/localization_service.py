from collections import deque

from app.repository.network_repository import NetworkRepository
from app.models.enums import (
    FaultType,
    TopologySource
)

from app.services.topology_inference_service import (
    TopologyInferenceService
)


class LocalizationService:
    """
    Finds LIVE -> OFF boundaries by traversing the actual network
    graph (Connection table) via BFS, instead of scanning poles in
    seq_on_line order.

    Why BFS over DFS: the network is a tree, so both find the same
    boundary edges - but BFS naturally processes the graph level by
    level (matches how electrical feeders actually radiate outward
    from the transformer), and gives us level/depth-order traversal
    for free, which is useful for future features (outage
    propagation, distance-based reasoning) without extra code.

    Root is identified mathematically (a pole that is never a
    child in any Connection row), not by trusting seq_on_line==1 or
    any other convention - this keeps the algorithm correct even if
    generation logic changes later.

    DT_FAULT / FEEDER_FAULT (Item 1):
    If a root pole is dark (no live upstream pole in the BFS tree),
    the Transformer is treated as a virtual always-live parent.
    A root-goes-dark event is a DT_FAULT. If every transformer on
    the same feeder simultaneously shows DT_FAULT, the set is
    collapsed into a single FEEDER_FAULT.
    """

    def __init__(self):
        self.network_repository = NetworkRepository()
        self.topology_service = TopologyInferenceService()

    def get_effective_connections(
        self,
        db,
        transformer,
        poles
    ):
        """
        Returns the graph used for localization.

        RECORDED topology:
            persisted Connection rows

        UNKNOWN topology:
            inferred geometric connections

        This is the single source of truth for graph selection and
        is shared with SimulatorService, so both agree on what the
        graph looks like for UNKNOWN-topology transformers.
        """

        if transformer.topology_source == TopologySource.UNKNOWN:

            return self.topology_service.infer_connections(
                transformer,
                poles
            )

        return self.network_repository.get_connections_by_transformer(
            db,
            transformer.id
        )

    def localize(self, db, transformer_id: int):

        transformer, poles, _ = (
            self.network_repository.get_network(
                db,
                transformer_id
            )
        )

        if not poles:
            return []

        # -------------------------------------------------
        # Effective topology
        # -------------------------------------------------
        # Uses recorded Connection rows for RECORDED
        # transformers and inferred connections for
        # UNKNOWN transformers.
        #
        # This is the single source of truth for graph
        # selection and is shared with SimulatorService.
        # -------------------------------------------------

        connections = self.get_effective_connections(
            db,
            transformer,
            poles
        )

        pole_lookup = {pole.id: pole for pole in poles}

        # adjacency: parent_pole_id -> list of connections
        adjacency = {}
        child_ids = set()

        for conn in connections:
            adjacency.setdefault(conn.parent_pole_id, []).append(conn)
            child_ids.add(conn.child_pole_id)

        # Root = any pole in this transformer that never appears as
        # a child in any connection. Normally exactly one, but we
        # defensively handle zero/multiple to avoid a silent crash
        # on malformed data.
        roots = [p for p in poles if p.id not in child_ids]

        if not roots:
            # No root found - malformed/cyclic data. Don't crash the
            # whole pipeline; return no faults and let this surface
            # via logging/monitoring rather than a 500 error.
            return []

        incidents = []
        visited = set()

        for root in roots:

            # -------------------------------------------------
            # Item 1: DT_FAULT blind spot check
            # -------------------------------------------------
            # Treat the transformer as a virtual always-live node.
            # If the root pole itself is dark, no BFS can find a
            # LIVE->OFF edge inside the tree, so we'd emit nothing.
            # Detect that boundary explicitly here.
            # -------------------------------------------------
            if not root.is_energized:
                incidents.append(self._make_dt_fault(root, transformer))
                # Mark the entire subtree visited so the BFS below
                # doesn't double-report edges inside a dark DT.
                visited.add(root.id)
                self._mark_subtree_visited(root.id, adjacency, visited)
                continue

            queue = deque([root])
            visited.add(root.id)

            while queue:
                current = queue.popleft()

                for conn in adjacency.get(current.id, []):

                    child = pole_lookup.get(conn.child_pole_id)

                    if child is None or child.id in visited:
                        continue

                    visited.add(child.id)

                    # -----------------------------------------
                    # LIVE -> OFF boundary found
                    # -----------------------------------------
                    if current.is_energized and not child.is_energized:

                        # Item 3: sensor-ambiguity confidence modifier
                        confidence = conn.confidence
                        if not current.has_device or not child.has_device:
                            confidence = round(confidence * 0.7, 4)

                        fault_type = self._detect_fault_type(
                            child.id,
                            adjacency,
                            pole_lookup
                        )
                        incidents.append({
                            "fault_type": fault_type,
                            "upstream_pole_id": current.id,
                            "upstream_pole": current.pole_id,
                            "downstream_pole_id": child.id,
                            "downstream_pole": child.pole_id,
                            "confidence": confidence,
                        })

                        # Don't traverse further down a branch that's
                        # already dark past this boundary - everything
                        # downstream of a fault is *expected* to be
                        # dark as a consequence, not a separate fault.
                        # We still mark it visited so it's not queued.
                        self._mark_subtree_visited(
                            child.id, adjacency, visited
                        )
                        continue

                    queue.append(child)

        # -------------------------------------------------
        # Item 1: FEEDER_FAULT collapse
        # -------------------------------------------------
        # If every transformer on the same feeder_id is
        # simultaneously dark (all roots produced DT_FAULT),
        # collapse into a single FEEDER_FAULT.
        # -------------------------------------------------
        incidents = self._collapse_feeder_faults(
            db, transformer, incidents
        )

        return incidents

    # ----------------------------------------------------------
    # Item 1 helpers
    # ----------------------------------------------------------

    def _make_dt_fault(self, root_pole, transformer):
        """
        Synthetic incident for a dark root pole.
        The transformer is the virtual upstream node; the root
        pole is both the first (and only) dark pole we know about.
        upstream_pole_id == downstream_pole_id is the sentinel
        that means 'the boundary is at the transformer itself'.
        """
        return {
            "fault_type": FaultType.DT_FAULT.value,
            "upstream_pole_id": root_pole.id,
            "upstream_pole": root_pole.pole_id,
            "downstream_pole_id": root_pole.id,
            "downstream_pole": root_pole.pole_id,
            "confidence": 0.9,
            "feeder_id": transformer.feeder_id,
            "_dt_id": transformer.dt_id,
        }

    def _collapse_feeder_faults(self, db, transformer, incidents):
        """
        After localization, check whether every transformer on the
        same feeder is simultaneously dark. If so, promote all
        DT_FAULTs for that feeder into a single FEEDER_FAULT.

        Only runs when the current transformer produced at least one
        DT_FAULT — avoids a DB query on every normal fault cycle.
        """
        dt_faults = [i for i in incidents
                     if i.get("fault_type") == FaultType.DT_FAULT.value]

        if not dt_faults:
            return incidents

        feeder_id = transformer.feeder_id

        # Fetch all transformers on the same feeder
        all_on_feeder = (
            self.network_repository.get_transformers_by_feeder(
                db, feeder_id
            )
        )

        if not all_on_feeder:
            return incidents

        # Check whether every OTHER transformer on the feeder also
        # has a dark root at this moment.
        for sibling in all_on_feeder:
            if sibling.id == transformer.id:
                continue

            _, sibling_poles, _ = self.network_repository.get_network(
                db, sibling.id
            )

            if not sibling_poles:
                continue

            sibling_connections = self.get_effective_connections(
                db, sibling, sibling_poles
            )
            sibling_child_ids = {c.child_pole_id for c in sibling_connections}
            sibling_roots = [p for p in sibling_poles
                             if p.id not in sibling_child_ids]

            # If any sibling root is still live, not a feeder fault
            if any(r.is_energized for r in sibling_roots):
                return incidents

        # Every transformer on this feeder is dark -> FEEDER_FAULT
        non_dt = [i for i in incidents
                  if i.get("fault_type") != FaultType.DT_FAULT.value]

        feeder_incident = {
            "fault_type": FaultType.FEEDER_FAULT.value,
            "upstream_pole_id": dt_faults[0]["upstream_pole_id"],
            "upstream_pole": dt_faults[0]["upstream_pole"],
            "downstream_pole_id": dt_faults[0]["downstream_pole_id"],
            "downstream_pole": dt_faults[0]["downstream_pole"],
            "confidence": 0.95,
        }

        return non_dt + [feeder_incident]

    # ----------------------------------------------------------
    # Core traversal helpers (unchanged from original)
    # ----------------------------------------------------------

    def _mark_subtree_visited(self, pole_id, adjacency, visited):
        """Iterative (non-recursive) traversal to mark every pole
        downstream of a detected fault as visited, so we don't
        double-report the same outage as multiple separate faults
        further down the same dark branch."""

        stack = [pole_id]

        while stack:
            current_id = stack.pop()

            for conn in adjacency.get(current_id, []):
                if conn.child_pole_id not in visited:
                    visited.add(conn.child_pole_id)
                    stack.append(conn.child_pole_id)

    def _detect_fault_type(
        self,
        pole_id,
        adjacency,
        pole_lookup
    ):
        """
        If any pole downstream of the boundary is energized,
        then this cannot be a real span fault.

        LIVE
        |
        OFF
        |
        LIVE

        => DEVICE_FAILURE
        """

        stack = [pole_id]
        visited = set()

        while stack:

            current_id = stack.pop()

            if current_id in visited:
                continue

            visited.add(current_id)

            pole = pole_lookup[current_id]

            if pole.is_energized:
                return FaultType.DEVICE_FAILURE.value

            for conn in adjacency.get(current_id, []):

                stack.append(conn.child_pole_id)

        return FaultType.SPAN_FAULT.value