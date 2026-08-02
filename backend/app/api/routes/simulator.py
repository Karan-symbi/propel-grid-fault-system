from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.simulator import (
    SpanFaultRequest,
    RestoreRequest,
    DeviceFailureRequest,
)
from app.services.simulator_service import SimulatorService

router = APIRouter(
    prefix="/simulate",
    tags=["Simulator"],
)

service = SimulatorService()


@router.post("/span-fault")
def simulate_span_fault(
    request: SpanFaultRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_span_fault(
        db=db,
        request=request
    )


@router.post("/restore")
def simulate_restore(
    request: RestoreRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_restore(
        db=db,
        request=request
    )


@router.post("/device-failure")
def simulate_device_failure(
    request: DeviceFailureRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_device_failure(
        db=db,
        request=request
    )