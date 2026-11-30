"""API v1 router registration."""

from fastapi import APIRouter

from heh_api.api.v1.account import router as account_router
from heh_api.api.v1.health import router as health_router
from heh_api.api.v1.history import router as history_router
from heh_api.api.v1.search import router as search_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health_router)
api_v1_router.include_router(search_router)
api_v1_router.include_router(account_router)
api_v1_router.include_router(history_router)
