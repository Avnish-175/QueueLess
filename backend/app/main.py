"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.realtime.redis_manager import redis_manager
from app.realtime.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage Redis Pub/Sub connection lifecycle."""
    await redis_manager.connect(ws_manager.dispatch_message)
    try:
        yield
    finally:
        await redis_manager.disconnect()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.5.0",
        description="AI-powered smart queue management system",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    @app.get("/health", tags=["Health"])
    async def health_check():
        return {"status": "ok", "service": settings.APP_NAME}

    return app


app = create_app()
