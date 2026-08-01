from app.models.enums import FaultType
from app.repository.network_repository import NetworkRepository


class LocalizationService:

    def __init__(self):
        self.network_repository = NetworkRepository()

    def localize(
        self,
        db,
        transformer_id: int
    ):

        poles = self.network_repository.get_poles_by_transformer(
            db,
            transformer_id
        )

        incidents = []

        previous_pole = None

        for pole in poles:

            if previous_pole is None:
                previous_pole = pole
                continue

            previous_live = previous_pole.is_energized
            current_live = pole.is_energized

            # -----------------------------------------
            # LIVE  -> OFF
            # Boundary Found
            # -----------------------------------------

            if previous_live and not current_live:

                incidents.append(
                    {
                        "fault_type": FaultType.SPAN_FAULT.value,
                        "upstream_pole_id": previous_pole.id,
                        "upstream_pole": previous_pole.pole_id,
                        "downstream_pole_id": pole.id,
                        "downstream_pole": pole.pole_id,
                        "confidence": 1.0
                    }
                )

            previous_pole = pole

        return incidents