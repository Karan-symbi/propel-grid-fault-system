from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ScheduledOutageCreate(BaseModel):
    scope: Literal["feeder", "dt"]
    target_id: str
    start: datetime
    end: datetime
    reason: str = ""


class ScheduledOutageResponse(BaseModel):
    id: int
    scope: str
    target_id: str
    start: datetime
    end: datetime
    reason: str

    class Config:
        from_attributes = True
