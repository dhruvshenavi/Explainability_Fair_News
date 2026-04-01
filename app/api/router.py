from fastapi import APIRouter
from app.api.endpoints import explain,health

api_router = APIRouter()

api_router.include_router(explain.router, prefix="/explain", tags=["Explainability"])
api_router.include_router(health.router, prefix="/health", tags=["health"])