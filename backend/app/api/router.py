from fastapi import APIRouter

from app.api.routes.network import router as network_router

api_router = APIRouter()

api_router.include_router(network_router)