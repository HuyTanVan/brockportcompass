"""Dining menu calendar endpoints."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.menu import (
    MenuCalendarOut,
    MenuDayEditIn,
    MenuItemEditorIn,
    MenuItemEditorOut,
    MenuLocationOut,
)
from app.services.menus import calendar, editor

router = APIRouter(prefix="/menus", tags=["menus"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/locations", response_model=list[MenuLocationOut])
def list_menu_locations(db: DbSession) -> list[MenuLocationOut]:
    return calendar.list_menu_locations(db)


@router.get("/editor/locations", response_model=list[MenuLocationOut])
def list_editor_locations(db: DbSession) -> list[MenuLocationOut]:
    return editor.list_editor_locations(db)


@router.get("/items", response_model=list[MenuItemEditorOut])
def list_menu_items(db: DbSession) -> list[MenuItemEditorOut]:
    return editor.list_menu_items(db)


@router.post("/items", response_model=MenuItemEditorOut, status_code=status.HTTP_201_CREATED)
def create_menu_item(item: MenuItemEditorIn, db: DbSession) -> MenuItemEditorOut:
    try:
        result = editor.save_menu_item(db, item)
        db.commit()
        if result is None:
            raise RuntimeError("New menu item was not returned after saving.")
        return result
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from error
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Menu item conflicts with existing catalog data.") from error


@router.put("/items/{item_id}", response_model=MenuItemEditorOut)
def update_menu_item(item_id: uuid.UUID, item: MenuItemEditorIn, db: DbSession) -> MenuItemEditorOut:
    try:
        result = editor.save_menu_item(db, item, item_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Menu item not found")
        db.commit()
        return result
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from error
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="Menu item conflicts with existing catalog data.") from error


@router.put("/{location_id}/{service_date}", response_model=MenuCalendarOut)
def save_menu_day_route(
    location_id: uuid.UUID,
    service_date: date,
    day: MenuDayEditIn,
    db: DbSession,
) -> MenuCalendarOut:
    try:
        saved = editor.save_menu_day(db, location_id, service_date, day)
        if not saved:
            db.rollback()
            raise HTTPException(status_code=404, detail="Location not found")
        db.commit()
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(error)) from error
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Menu data conflicts with an existing entry; reload and try again.",
        ) from error

    result = calendar.get_menu_calendar(db, location_id, service_date, service_date)
    if result is None:
        raise HTTPException(status_code=404, detail="Location not found")
    return result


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
