"""Write menu calendar entries and maintain the reusable food-item catalog."""

import uuid
from datetime import date, datetime, time, timezone
from typing import TypeVar

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.location import Location
from app.models.menu import (
    Allergen,
    FoodCategory,
    Ingredient,
    MealPeriod,
    MenuItem,
    MenuItemAllergen,
    MenuItemIngredient,
    MenuOffering,
    MenuService,
    OfferingPrice,
)
from app.schemas.menu import (
    MenuDayEditIn,
    MenuItemEditorIn,
    MenuItemEditorOut,
    MenuLocationOut,
)

NamedModel = TypeVar("NamedModel", FoodCategory, Ingredient, Allergen)


def list_editor_locations(db: Session) -> list[MenuLocationOut]:
    locations = db.scalars(
        select(Location).where(Location.is_active.is_(True)).order_by(Location.name)
    ).all()
    return [MenuLocationOut(id=location.id, name=location.name) for location in locations]


def _named_record(db: Session, model: type[NamedModel], name: str) -> NamedModel:
    normalized = name.strip()
    record = db.scalar(
        select(model).where(func.lower(func.trim(model.name)) == normalized.casefold()).limit(1)
    )
    if record is None:
        record = model(name=normalized)
        db.add(record)
        db.flush()
    return record


def list_menu_items(db: Session) -> list[MenuItemEditorOut]:
    items = db.scalars(
        select(MenuItem).where(MenuItem.is_active.is_(True)).order_by(MenuItem.name)
    ).all()
    if not items:
        return []

    item_ids = [item.id for item in items]
    categories = {
        category.id: category.name
        for category in db.scalars(select(FoodCategory)).all()
    }
    ingredient_rows = db.execute(
        select(
            MenuItemIngredient.menu_item_id,
            Ingredient.name,
            MenuItemIngredient.quantity,
            MenuItemIngredient.unit,
        )
        .join(Ingredient, Ingredient.id == MenuItemIngredient.ingredient_id)
        .where(MenuItemIngredient.menu_item_id.in_(item_ids))
        .order_by(Ingredient.name)
    ).all()
    allergen_rows = db.execute(
        select(MenuItemAllergen.menu_item_id, Allergen.name, MenuItemAllergen.status)
        .join(Allergen, Allergen.id == MenuItemAllergen.allergen_id)
        .where(MenuItemAllergen.menu_item_id.in_(item_ids))
        .order_by(Allergen.name)
    ).all()
    ingredients: dict[uuid.UUID, list[dict[str, object]]] = {}
    allergens: dict[uuid.UUID, list[dict[str, str]]] = {}
    for item_id, name, quantity, unit in ingredient_rows:
        ingredients.setdefault(item_id, []).append(
            {"name": name, "quantity": quantity, "unit": unit}
        )
    for item_id, name, status in allergen_rows:
        allergens.setdefault(item_id, []).append({"name": name, "status": status})

    return [
        MenuItemEditorOut(
            id=item.id,
            name=item.name,
            category=categories.get(item.food_category_id),
            description=item.description,
            calories=item.calories,
            serving_size=item.serving_size,
            serving_unit=item.serving_unit,
            protein=item.protein,
            carbohydrates=item.carbohydrates,
            fat=item.fat,
            fiber=item.fiber,
            sugar=item.sugar,
            sodium=item.sodium,
            is_vegetarian=item.is_vegetarian,
            is_vegan=item.is_vegan,
            is_gluten_free=item.is_gluten_free,
            ingredients=ingredients.get(item.id, []),
            allergens=allergens.get(item.id, []),
        )
        for item in items
    ]


def save_menu_item(
    db: Session,
    item_data: MenuItemEditorIn,
    item_id: uuid.UUID | None = None,
) -> MenuItemEditorOut | None:
    item = db.get(MenuItem, item_id) if item_id is not None else None
    if item_id is not None and item is None:
        return None

    name = item_data.name.strip()
    duplicate_query = select(MenuItem.id).where(
        func.lower(func.trim(MenuItem.name)) == name.casefold(),
        MenuItem.is_active.is_(True),
    )
    if item is not None:
        duplicate_query = duplicate_query.where(MenuItem.id != item.id)
    if db.scalar(duplicate_query.limit(1)) is not None:
        raise ValueError(f"A menu item named {name!r} already exists.")

    ingredient_names = [ingredient.name.strip().casefold() for ingredient in item_data.ingredients]
    if len(ingredient_names) != len(set(ingredient_names)):
        raise ValueError("An ingredient may only be listed once per menu item.")
    allergen_names = [allergen.name.strip().casefold() for allergen in item_data.allergens]
    if len(allergen_names) != len(set(allergen_names)):
        raise ValueError("An allergen may only be listed once per menu item.")

    if item is None:
        item = MenuItem(name=name)
        db.add(item)
    item.name = name
    item.description = item_data.description.strip() if item_data.description else None
    item.calories = item_data.calories
    item.serving_size = item_data.serving_size
    item.serving_unit = item_data.serving_unit.strip() if item_data.serving_unit else None
    item.protein = item_data.protein
    item.carbohydrates = item_data.carbohydrates
    item.fat = item_data.fat
    item.fiber = item_data.fiber
    item.sugar = item_data.sugar
    item.sodium = item_data.sodium
    item.is_vegetarian = item_data.is_vegetarian
    item.is_vegan = item_data.is_vegan
    item.is_gluten_free = item_data.is_gluten_free
    item.is_active = True
    category_name = item_data.category.strip() if item_data.category else ""
    category = _named_record(db, FoodCategory, category_name) if category_name else None
    item.food_category_id = category.id if category else None
    db.flush()

    db.execute(delete(MenuItemIngredient).where(MenuItemIngredient.menu_item_id == item.id))
    for ingredient_data in item_data.ingredients:
        ingredient = _named_record(db, Ingredient, ingredient_data.name)
        db.add(
            MenuItemIngredient(
                menu_item_id=item.id,
                ingredient_id=ingredient.id,
                quantity=ingredient_data.quantity,
                unit=ingredient_data.unit.strip() if ingredient_data.unit else None,
            )
        )

    db.execute(delete(MenuItemAllergen).where(MenuItemAllergen.menu_item_id == item.id))
    for allergen_data in item_data.allergens:
        allergen = _named_record(db, Allergen, allergen_data.name)
        db.add(
            MenuItemAllergen(
                menu_item_id=item.id,
                allergen_id=allergen.id,
                status=allergen_data.status,
            )
        )

    db.flush()
    result = next((candidate for candidate in list_menu_items(db) if candidate.id == item.id), None)
    return result


def save_menu_day(
    db: Session,
    location_id: uuid.UUID,
    service_date: date,
    day_data: MenuDayEditIn,
) -> bool:
    location = db.get(Location, location_id)
    if location is None or not location.is_active:
        return False

    meal_names = [meal.name.strip().casefold() for meal in day_data.meals]
    if len(meal_names) != len(set(meal_names)):
        raise ValueError("Meal names must be unique for a date.")

    item_ids = {offering.item_id for meal in day_data.meals for offering in meal.offerings}
    active_item_ids = set(
        db.scalars(
            select(MenuItem.id).where(MenuItem.id.in_(item_ids), MenuItem.is_active.is_(True))
        ).all()
    ) if item_ids else set()
    if item_ids != active_item_ids:
        raise ValueError("One or more selected food items do not exist or are inactive.")

    periods = db.scalars(
        select(MealPeriod).where(MealPeriod.location_id == location_id)
    ).all()
    period_by_name = {period.name.strip().casefold(): period for period in periods}
    existing_services = db.scalars(
        select(MenuService)
        .join(MealPeriod, MealPeriod.id == MenuService.meal_period_id)
        .where(MealPeriod.location_id == location_id, MenuService.service_date == service_date)
    ).all()
    services_by_period = {service.meal_period_id: service for service in existing_services}
    saved_period_ids: set[uuid.UUID] = set()

    for meal_data in day_data.meals:
        meal_name = meal_data.name.strip()
        key = meal_name.casefold()
        period = period_by_name.get(key)
        if period is None:
            period = MealPeriod(name=meal_name, location_id=location_id)
            db.add(period)
            db.flush()
            period_by_name[key] = period
        else:
            period.name = meal_name
        period.start_time = meal_data.start_time
        period.end_time = meal_data.end_time
        saved_period_ids.add(period.id)

        service = services_by_period.get(period.id)
        if service is None:
            service = MenuService(meal_period_id=period.id, service_date=service_date)
            db.add(service)
            db.flush()
        service.is_available = True
        db.execute(delete(MenuOffering).where(MenuOffering.menu_service_id == service.id))

        offering_keys: set[tuple[uuid.UUID, str]] = set()
        for offering_data in meal_data.offerings:
            station = offering_data.station.strip() or "Uncategorized"
            offering_key = (offering_data.item_id, station.casefold())
            if offering_key in offering_keys:
                raise ValueError("A food item may only appear once per station in a meal.")
            offering_keys.add(offering_key)
            offering = MenuOffering(
                menu_service_id=service.id,
                menu_item_id=offering_data.item_id,
                station=station,
                display_order=offering_data.display_order,
            )
            db.add(offering)
            db.flush()
            if offering_data.price is not None:
                effective_date = datetime.combine(service_date, time.min, tzinfo=timezone.utc)
                end_date = datetime.combine(service_date, time.max, tzinfo=timezone.utc)
                db.add(
                    OfferingPrice(
                        offering_id=offering.id,
                        price=offering_data.price,
                        effective_date=effective_date,
                        end_date=end_date,
                    )
                )

    for service in existing_services:
        if service.meal_period_id not in saved_period_ids:
            db.delete(service)

    return True
