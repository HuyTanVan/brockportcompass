"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import chat, events, health, locations, menus, recommendations, routes
from app.core.config import get_settings
from app.core.logging import configure_logging

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    # 1. configure logging + load settings(.env)
    configure_logging()
    settings = get_settings()

    # 2. create FastAPI app and configure CORS
    app = FastAPI(title="BrockportAI API", version="1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 3. register routers
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(locations.router, prefix=API_PREFIX)
    app.include_router(menus.router, prefix=API_PREFIX)
    app.include_router(recommendations.router, prefix=API_PREFIX)
    app.include_router(chat.router, prefix=API_PREFIX)
    app.include_router(events.router, prefix=API_PREFIX)
    app.include_router(routes.router, prefix=API_PREFIX)
    
    return app

# this returns a FastAPI instance that can be used by uvicorn to run the application
app = create_app()
