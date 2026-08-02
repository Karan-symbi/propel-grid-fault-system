from pydantic import BaseModel


class SpanFaultRequest(BaseModel):
    downstream_pole: str


class RestoreRequest(BaseModel):
    downstream_pole: str


class DeviceFailureRequest(BaseModel):
    pole: str