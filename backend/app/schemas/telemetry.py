from datetime import datetime

from pydantic import BaseModel


class TelemetryRequest(BaseModel):

    device_id: str

    pole_id: str

    event: str

    energized: bool

    ts: datetime

    seq: int

    battery_mv: int

    rssi: int

    firmware: str