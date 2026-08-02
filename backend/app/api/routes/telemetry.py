from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.telemetry import TelemetryRequest
from app.services.telemetry_service import TelemetryService

router = APIRouter(
    prefix="/telemetry",
    tags=["Telemetry"]
)

service = TelemetryService()


@router.post("/")
def receive_telemetry(
    request: TelemetryRequest,
    db: Session = Depends(get_db)
):
    try:
        return service.process_telemetry(
            db=db,
            request=request
        )

    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )

@router.get("/latest")
def get_latest_telemetry(
    db: Session = Depends(get_db)
):
    return service.get_latest_telemetry(db)