from datetime import datetime


class OutageService:
    """
    Mock scheduled outage service.

    Later this can call the utility's maintenance API or
    check a database table.
    """

    def is_scheduled_outage(
        self,
        transformer_id: int,
        timestamp: datetime,
    ) -> bool:

        # Placeholder implementation.
        # For now, assume there are no scheduled outages.
        return False