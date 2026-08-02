import math

from dataclasses import dataclass


@dataclass
class InferredConnection:
    parent_pole_id: int
    child_pole_id: int
    confidence: float
    inferred: bool = True


class TopologyInferenceService:

    @staticmethod
    def _distance(lat1, lon1, lat2, lon2):
        """
        Approximate distance in meters using Euclidean distance.
        Good enough for our synthetic network where poles are only
        a few hundred meters apart.
        """

        dx = (lat1 - lat2) * 111_320
        dy = (lon1 - lon2) * 111_320

        return math.sqrt(dx * dx + dy * dy)

    @staticmethod
    def _confidence(distance):

        if distance < 50:
            return 0.8

        if distance < 150:
            return 0.6

        return 0.4

    def infer_connections(
        self,
        transformer,
        poles
    ):

        if not poles:
            return []

        connected = []
        unconnected = poles.copy()

        inferred_connections = []

        # --------------------------------------------------
        # Step 1
        # Root = pole closest to transformer
        # --------------------------------------------------

        root = min(
            unconnected,
            key=lambda pole: self._distance(
                transformer.latitude,
                transformer.longitude,
                pole.latitude,
                pole.longitude
            )
        )

        connected.append(root)
        unconnected.remove(root)

        # --------------------------------------------------
        # Step 2
        # Keep attaching the nearest unconnected pole to
        # the nearest connected pole.
        # --------------------------------------------------

        while unconnected:

            best_parent = None
            best_child = None
            best_distance = float("inf")

            for parent in connected:

                for child in unconnected:

                    distance = self._distance(
                        parent.latitude,
                        parent.longitude,
                        child.latitude,
                        child.longitude
                    )

                    if distance < best_distance:

                        best_distance = distance

                        best_parent = parent

                        best_child = child

            inferred_connections.append(
                InferredConnection(
                    parent_pole_id=best_parent.id,
                    child_pole_id=best_child.id,
                    confidence=self._confidence(best_distance)
                )
            )

            connected.append(best_child)
            unconnected.remove(best_child)

        return inferred_connections