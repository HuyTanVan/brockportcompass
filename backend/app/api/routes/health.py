"""Health check endpoint."""

import logging
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    environment: str
    database: Literal["ok", "unavailable"]
    postgis_version: str | None = None

# check server and db health
@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    database_status: Literal["ok", "unavailable"]
    try:
        postgis_version = db.execute(text("SELECT postgis_lib_version()")).scalar_one()
        database_status = "ok"
    except Exception:  # noqa: BLE001 - report any DB failure as unavailable
        logger.warning("Database health check failed", exc_info=True)
        postgis_version = None
        database_status = "unavailable"

    return HealthResponse(
        status="ok" if database_status == "ok" else "degraded",
        environment=get_settings().app_env,
        database=database_status,
        postgis_version=postgis_version,
    )
