from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.simulator import (
    SpanFaultRequest,
    RestoreRequest,
    DeviceFailureRequest,
    DuplicateTelemetryRequest,
    OutOfOrderTelemetryRequest,
    DtFaultRequest,
    FeederFaultRequest,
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

@router.post("/duplicate-telemetry")
def simulate_duplicate_telemetry(
    request: DuplicateTelemetryRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_duplicate_telemetry(
        db=db,
        request=request
    )

@router.post("/out-of-order-telemetry")
def simulate_out_of_order_telemetry(
    request: OutOfOrderTelemetryRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_out_of_order_telemetry(
        db=db,
        request=request
    )

@router.post("/dt-fault")
def simulate_dt_fault(
    request: DtFaultRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_dt_fault(
        db=db,
        request=request
    )

@router.post("/feeder-fault")
def simulate_feeder_fault(
    request: FeederFaultRequest,
    db: Session = Depends(get_db),
):
    return service.simulate_feeder_fault(
        db=db,
        request=request
    )

@router.post("/storm-mode")
def simulate_storm_mode(
    db: Session = Depends(get_db),
):
    return service.simulate_storm_mode(
        db=db
    )