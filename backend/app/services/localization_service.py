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

        # adjacency: parent_pole_id -> list of (child_pole_id, connection)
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
                            "confidence": conn.confidence,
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

        return incidents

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