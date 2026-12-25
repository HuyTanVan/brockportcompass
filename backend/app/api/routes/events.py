"""Campus events endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.event import EventOut
from app.services.events import service

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=list[EventOut])
def list_events(db: Annotated[Session, Depends(get_db)]) -> list[EventOut]:
    try:
        return service.list_upcoming_events(db)
    except service.EventsUnavailableError as exc:
        raise HTTPException(status_code=502, detail="Campus events are unavailable right now. Try again.") from exc
