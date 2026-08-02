from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.network import NetworkGenerationRequest
from app.services.network_service import NetworkService

router = APIRouter(
    prefix="/network",
    tags=["Network"],
)

service = NetworkService()


@router.post("/generate")
def generate_network(
    request: NetworkGenerationRequest,
    db: Session = Depends(get_db),
):
    return service.generate_network(
        db=db,
        config=request
    )

@router.get("/transformers")
def get_transformers(
    db: Session = Depends(get_db)
):
    return service.get_transformers(db)

@router.get("/{transformer_id}")
def get_network(
    transformer_id: int,
    db: Session = Depends(get_db)
):
    return service.get_network(
        db,
        transformer_id
    )