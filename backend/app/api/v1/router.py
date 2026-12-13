"""API v1 router aggregating all modular route groups."""

from fastapi import APIRouter

from app.api.v1.routes import (
    ai,
    analytics,
    auth,
    counters,
    organizations,
    predictions,
    queues,
    services,
    staff_queues,
    users,
    ws,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(analytics.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(services.router)
api_router.include_router(counters.router)
api_router.include_router(queues.router)
api_router.include_router(staff_queues.router)
api_router.include_router(predictions.router)
api_router.include_router(ai.router)
api_router.include_router(ws.router)
