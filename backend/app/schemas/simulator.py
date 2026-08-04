from pydantic import BaseModel


class SpanFaultRequest(BaseModel):
    downstream_pole: str


class RestoreRequest(BaseModel):
    downstream_pole: str


class DeviceFailureRequest(BaseModel):
    pole: str

class DuplicateTelemetryRequest(BaseModel):
    pole_id: str
    repeat_count: int = 5

class OutOfOrderTelemetryRequest(BaseModel):
    pole_id: str

class DtFaultRequest(BaseModel):
    """Trigger a DT-level fault by transformer dt_id (e.g. 'D-0001')."""
    dt_id: str

class FeederFaultRequest(BaseModel):
    """Trigger a feeder-level fault by feeder_id (e.g. 'F-001')."""
    feeder_id: str