"""Dining menu calendar endpoints."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.menu import MenuCalendarOut, MenuLocationOut
from app.services.menus import calendar

router = APIRouter(prefix="/menus", tags=["menus"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/locations", response_model=list[MenuLocationOut])
def list_menu_locations(db: DbSession) -> list[MenuLocationOut]:
    return calendar.list_menu_locations(db)


@router.get("/{location_id}", response_model=MenuCalendarOut)
def get_menu_calendar(
    db: DbSession,
    location_id: uuid.UUID,
    start_date: date,
    end_date: date,
) -> MenuCalendarOut:
    if end_date < start_date:
        raise HTTPException(status_code=422, detail="end_date must be on or after start_date")
    if (end_date - start_date).days > 62:
        raise HTTPException(status_code=422, detail="Date range cannot exceed 63 days")

    result = calendar.get_menu_calendar(db, location_id, start_date, end_date)
    if result is None:
        raise HTTPException(status_code=404, detail="Location not found")
    return result
