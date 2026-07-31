from pydantic import BaseModel


class TransformerCreate(BaseModel):
    name: str
    latitude: float
    longitude: float


class TransformerResponse(TransformerCreate):
    id: int
    status: str

    class Config:
        from_attributes = True