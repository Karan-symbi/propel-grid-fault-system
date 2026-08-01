from pydantic import BaseModel, Field


class NetworkGenerationRequest(BaseModel):
    substations: int = Field(default=2, ge=1)
    feeders: int = Field(default=6, ge=1)
    transformers: int = Field(default=60, ge=1)
    avg_poles_per_transformer: int = Field(default=70, ge=5)
    branch_probability: float = Field(default=0.25, ge=0.0, le=1.0)
    device_coverage: float = Field(default=0.91, ge=0.0, le=1.0)