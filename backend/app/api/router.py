from fastapi import APIRouter
from app.api.routes.incidents import (
    router as incident_router
)
from app.api.routes.simulator import router as simulator_router
from app.api.routes.network import router as network_router
from app.api.routes.telemetry import router as telemetry_router
from app.api.routes.stats import router as stats_router
from app.api.routes.outages import router as outages_router

api_router = APIRouter()

api_router.include_router(network_router)
api_router.include_router(telemetry_router)
api_router.include_router(incident_router)
api_router.include_router(simulator_router)
api_router.include_router(stats_router)
api_router.include_router(outages_router)