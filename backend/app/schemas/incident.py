from datetime import datetime
from pydantic import BaseModel, ConfigDict


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_number: str
    pin_code: str

    fault_type: str

    transformer_id: int

    upstream_pole_id: int
    downstream_pole_id: int

    # NEW
    upstream_pole: str
    downstream_pole: str

    confidence: float

    summary: str

    executive_summary: str | None = None
    probable_root_cause: str | None = None
    customer_impact: str | None = None
    recommended_action: str | None = None
    ai_priority: str | None = None

    status: str
    verification_status: str

    detected_at: datetime
    resolved_at: datetime | None = None