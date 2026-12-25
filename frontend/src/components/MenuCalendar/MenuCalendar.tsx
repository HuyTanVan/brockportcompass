import { useEffect, useRef, useState } from "react";

import {
  ApiError,
  getMenuCalendar,
  listMenuEditorLocations,
  listMenuItems,
  listMenuLocations,
  saveMenuDay,
  saveMenuItem,
} from "../../services/api";
import type {
  MenuDay,
  MenuItemEditor,
  MenuItemEditorInput,
  MenuLocation,
  MenuMealEdit,
  MenuOfferingEdit,
} from "../../types/menu";
import FoodItemSearch from "./FoodItemSearch";
import MenuItemEditorForm from "./MenuItemEditorForm";

interface MenuCalendarProps {
  initialLocationId?: string;
  onClose: () => void;
}

interface OfferingDraft extends Omit<MenuOfferingEdit, "price"> {
  draftId: string;
  price: string;
}

interface MealDraft extends Omit<MenuMealEdit, "offerings"> {
  draftId: string;
  start_time: string;
  end_time: string;
  offerings: OfferingDraft[];
}

const EMPTY_ITEM: MenuItemEditorInput = {
  name: "",
  category: null,
  description: null,
  calories: null,
  serving_size: null,
  serving_unit: null,
  protein: null,
  carbohydrates: null,
  fat: null,
  fiber: null,
  sugar: null,
  sodium: null,
  is_vegetarian: null,
  is_vegan: null,
  is_gluten_free: null,
  ingredients: [],
  allergens: [],
};

// The menu is a fixed schedule: this one imported week is shown for every week.
// To use a different week, change these dates (Monday first).
const WEEK = [
  { label: "Monday", date: "2026-11-02" },
  { label: "Tuesday", date: "2026-11-03" },
  { label: "Wednesday", date: "2026-11-04" },
  { label: "Thursday", date: "2026-11-05" },
  { label: "Friday", date: "2026-11-06" },
  { label: "Saturday", date: "2026-11-07" },
  { label: "Sunday", date: "2026-11-08" },
];
const MEAL_ORDER = ["Breakfast", "Brunch", "Lunch", "Dinner"];

/** Known meals in day order, then meals with other names. */
function mealRank(name: string): number {
  const index = MEAL_ORDER.indexOf(name);
  return index === -1 ? MEAL_ORDER.length : index;
}

function todayIndex(): number {
  return (new Date().getDay() + 6) % 7; // getDay() starts on Sunday
}

function errorText(error: unknown): string {
  if (error instanceof ApiError && error.detail) return error.detail;
  return "The menu data could not be loaded. Please try again.";
}

function groupByStation(day: MenuDay | undefined) {
  const groups = new Map<string, string[]>();
  for (const meal of day?.meals ?? []) {
    for (const offering of meal.offerings) {
      const items = groups.get(`${meal.name}\u0000${offering.station}`) ?? [];
      items.push(offering.name);
      groups.set(`${meal.name}\u0000${offering.station}`, items);
    }
  }
  return groups;
}

export default function MenuCalendar({ initialLocationId, onClose }: MenuCalendarProps) {
  const [locations, setLocations] = useState<MenuLocation[]>([]);
  const [locationId, setLocationId] = useState(initialLocationId ?? "");
  const [locationsLoading, setLocationsLoading] = useState(true);
  const [locationsError, setLocationsError] = useState<string | null>(null);
  const [editorMode, setEditorMode] = useState(false);
  const [editorLocations, setEditorLocations] = useState<MenuLocation[]>([]);
  const [menuItems, setMenuItems] = useState<MenuItemEditor[]>([]);
  const [editorLoading, setEditorLoading] = useState(false);
  const [editorError, setEditorError] = useState<string | null>(null);
  const [editorMessage, setEditorMessage] = useState<string | null>(null);
  const [editingDay, setEditingDay] = useState(false);
  const [editorMeals, setEditorMeals] = useState<MealDraft[]>([]);
  const [daySaving, setDaySaving] = useState(false);
  const [itemEditorVisible, setItemEditorVisible] = useState(false);
  const [itemEditorId, setItemEditorId] = useState<string | undefined>();
  const [itemEditorInitial, setItemEditorInitial] = useState<MenuItemEditorInput>(EMPTY_ITEM);
  const [itemEditorTargetMealId, setItemEditorTargetMealId] = useState<string | null>(null);
  const [itemSaving, setItemSaving] = useState(false);
  const [selectedCatalogItemId, setSelectedCatalogItemId] = useState("");
  const [deleteDayConfirm, setDeleteDayConfirm] = useState(false);
  const draftIdRef = useRef(0);
  const [selectedIndex, setSelectedIndex] = useState(todayIndex);
  const { label: selectedLabel, date: selectedDate } = WEEK[selectedIndex];
  const [days, setDays] = useState<MenuDay[]>([]);
  const [calendarLoading, setCalendarLoading] = useState(false);
  const [calendarError, setCalendarError] = useState<string | null>(null);

  const activeLocations = editorMode ? editorLocations : locations;
  const activeLocationsLoading = editorMode ? editorLoading : locationsLoading;

  const requestClose = () => {
    if (editingDay || itemEditorVisible) {
      setEditorError("Save or cancel your changes before closing the weekly menu.");
      return;
    }
    onClose();
  };

  useEffect(() => {
    const controller = new AbortController();
    listMenuLocations(controller.signal)
      .then((result) => {
        setLocations(result);
        setLocationId((current) => {
          if (current && result.some((location) => location.id === current)) return current;
          return initialLocationId ? "" : result[0]?.id || "";
        });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setLocationsError(errorText(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLocationsLoading(false);
      });
    return () => controller.abort();
  }, [initialLocationId]);

  useEffect(() => {
    if (!editorMode) return;
    const controller = new AbortController();
    setEditorLoading(true);
    setEditorError(null);
    Promise.all([
      listMenuEditorLocations(controller.signal),
      listMenuItems(controller.signal),
    ])
      .then(([resultLocations, resultItems]) => {
        setEditorLocations(resultLocations);
        setMenuItems(resultItems);
        setLocationId((current) =>
          current && resultLocations.some((location) => location.id === current)
            ? current
            : resultLocations[0]?.id ?? "",
        );
        setSelectedCatalogItemId((current) =>
          current && resultItems.some((item) => item.id === current)
            ? current
            : resultItems[0]?.id ?? "",
        );
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setEditorError(errorText(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setEditorLoading(false);
      });
    return () => controller.abort();
  }, [editorMode]);

  useEffect(() => {
    if (activeLocationsLoading) return;
    if (!locationId || !activeLocations.some((location) => location.id === locationId)) {
      setDays([]);
      return;
    }

    const controller = new AbortController();
    setCalendarLoading(true);
    setCalendarError(null);
    getMenuCalendar(locationId, WEEK[0].date, WEEK[6].date, controller.signal)
      .then((result) => setDays(result.days))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setCalendarError(errorText(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setCalendarLoading(false);
      });
    return () => controller.abort();
  }, [locationId, activeLocations, activeLocationsLoading]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") requestClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose, editingDay, itemEditorVisible]);

  const selectedDay = days.find((day) => day.service_date === selectedDate);
  const sortedMeals = [...(selectedDay?.meals ?? [])].sort((a, b) => mealRank(a.name) - mealRank(b.name));
  const stationGroups = groupByStation(selectedDay);
  const selectedCatalogItem = menuItems.find((item) => item.id === selectedCatalogItemId);

  const newDraftId = () => `draft-${draftIdRef.current++}`;
  const makeMealDraft = (meal?: MenuDay["meals"][number]): MealDraft => ({
    draftId: newDraftId(),
    name: meal?.name ?? "",
    start_time: meal?.start_time?.slice(0, 5) ?? "",
    end_time: meal?.end_time?.slice(0, 5) ?? "",
    offerings: (meal?.offerings ?? []).map((offering) => ({
      draftId: newDraftId(),
      item_id: offering.item_id,
      station: offering.station,
      display_order: offering.display_order,
      price: offering.price ?? "",
    })),
  });

  const beginEditingDay = () => {
    setEditorError(null);
    setEditorMessage(null);
    setEditorMeals(sortedMeals.map((meal) => makeMealDraft(meal)));
    setDeleteDayConfirm(false);
    setEditingDay(true);
  };

  const updateMeal = (mealIndex: number, patch: Partial<MealDraft>) => {
    setEditorMeals((current) =>
      current.map((meal, index) => (index === mealIndex ? { ...meal, ...patch } : meal)),
    );
  };

  const updateOffering = (
    mealIndex: number,
    offeringIndex: number,
    patch: Partial<OfferingDraft>,
  ) => {
    setEditorMeals((current) =>
      current.map((meal, index) =>
        index === mealIndex
          ? {
              ...meal,
              offerings: meal.offerings.map((offering, entryIndex) =>
                entryIndex === offeringIndex ? { ...offering, ...patch } : offering,
              ),
            }
          : meal,
      ),
    );
  };

  const openNewItemEditor = (targetMealId: string | null = null) => {
    setItemEditorId(undefined);
    setItemEditorInitial({ ...EMPTY_ITEM, ingredients: [], allergens: [] });
    setItemEditorTargetMealId(targetMealId);
    setItemEditorVisible(true);
    setEditorError(null);
  };

  const openExistingItemEditor = (item: MenuItemEditor) => {
    const { id: _id, ...itemData } = item;
    setItemEditorId(item.id);
    setItemEditorInitial(itemData);
    setItemEditorTargetMealId(null);
    setItemEditorVisible(true);
    setEditorError(null);
  };

  const saveItem = async (itemData: MenuItemEditorInput) => {
    setItemSaving(true);
    setEditorError(null);
    try {
      const savedItem = await saveMenuItem(itemData, itemEditorId);
      setMenuItems((current) => {
        const next = current.filter((item) => item.id !== savedItem.id);
        next.push(savedItem);
        return next.sort((a, b) => a.name.localeCompare(b.name));
      });
      setSelectedCatalogItemId(savedItem.id);
      if (itemEditorTargetMealId !== null) {
        const newOfferingId = newDraftId();
        setEditorMeals((current) =>
          current.map((meal) =>
            meal.draftId === itemEditorTargetMealId
              ? {
                  ...meal,
                  offerings: [
                    ...meal.offerings,
                    {
                      draftId: newOfferingId,
                      item_id: savedItem.id,
                      station: "Uncategorized",
                      display_order: meal.offerings.length,
                      price: "",
                    },
                  ],
                }
              : meal,
          ),
        );
      }
      setItemEditorVisible(false);
      setEditorMessage("Food item saved.");
    } catch (error: unknown) {
      setEditorError(errorText(error));
    } finally {
      setItemSaving(false);
    }
  };

  const persistDay = async (meals: MealDraft[]) => {
    if (!locationId) return;
    if (meals.some((meal) => !meal.name.trim() || meal.offerings.some((offering) => !offering.item_id))) {
      setEditorError("Every meal needs a name, and every menu entry needs a food item.");
      return;
    }
    if (meals.some((meal) =>
      meal.offerings.some((offering) =>
        offering.price !== "" && (!Number.isFinite(Number(offering.price)) || Number(offering.price) < 0),
      ),
    )) {
      setEditorError("Prices must be valid non-negative amounts.");
      return;
    }
    setDaySaving(true);
    setEditorError(null);
    setEditorMessage(null);
    try {
      const result = await saveMenuDay(locationId, selectedDate, {
        meals: meals.map((meal) => ({
          name: meal.name.trim(),
          start_time: meal.start_time || null,
          end_time: meal.end_time || null,
          offerings: meal.offerings.map((offering, index) => ({
            item_id: offering.item_id,
            station: offering.station.trim() || "Uncategorized",
            display_order: offering.display_order ?? index,
            price: offering.price === "" ? null : Number(offering.price),
          })),
        })),
      });
      setDays((current) =>
        [...current.filter((day) => day.service_date !== selectedDate), ...result.days].sort((a, b) =>
          a.service_date.localeCompare(b.service_date),
        ),
      );
      setEditingDay(false);
      setEditorMeals([]);
      setDeleteDayConfirm(false);
      setEditorMessage("Menu saved.");
    } catch (error: unknown) {
      setEditorError(errorText(error));
    } finally {
      setDaySaving(false);
    }
  };

  const exitEditor = () => {
    setEditorMode(false);
    setEditingDay(false);
    setEditorMeals([]);
    setItemEditorVisible(false);
    setEditorError(null);
    setLocationId((current) =>
      current && locations.some((location) => location.id === current)
        ? current
        : locations[0]?.id ?? "",
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-3"
      role="dialog"
      aria-modal="true"
      aria-labelledby="menu-calendar-title"
      onClick={requestClose}
    >
      <section
        className="flex max-h-[92dvh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 id="menu-calendar-title" className="text-xl font-bold text-brand-900">
              Dining hall menus
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              {editorMode
                ? "Public editor: anyone can update the weekly menu, meals, food items, and dietary details."
                : "Typical weekly menu. The menu on a given day can be different."}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={editingDay || itemEditorVisible || daySaving || itemSaving}
              className="rounded-lg bg-brand-50 px-3 py-1.5 text-sm font-medium text-brand-800 ring-1 ring-brand-200 hover:bg-brand-100"
              onClick={() => {
                if (editorMode) exitEditor();
                else {
                  setEditorMode(true);
                  setEditorLoading(true);
                  setEditorError(null);
                }
              }}
            >
              {editorMode ? "Done editing" : "Edit menus"}
            </button>
            <button
              type="button"
              className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100"
              onClick={requestClose}
              aria-label="Close weekly menu"
            >
              Close
            </button>
          </div>
        </header>

        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4 md:p-5">
          {locationsLoading && <p role="status">Loading dining halls…</p>}
          {locationsError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{locationsError}</p>}
          {editorMode && editorLoading && <p role="status">Loading editor data…</p>}
          {editorMode && editorError && !editingDay && (
            <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{editorError}</p>
          )}
          {!editorMode && !locationsLoading && !locationsError && locations.length === 0 && (
            <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">No dining-hall menus are available.</p>
          )}
          {!editorMode && !locationsLoading && !locationsError && locations.length > 0 && initialLocationId && !locationId && (
            <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
              Menus are not available for this location. Choose a dining hall to browse its menus.
            </p>
          )}
          {editorMode && !editorLoading && editorLocations.length === 0 && !editorError && (
            <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">No active locations are available to edit.</p>
          )}

          {activeLocations.length > 0 && (
            <>
              <div className="flex flex-wrap items-end justify-between gap-3">
                <label className="flex min-w-56 flex-1 flex-col gap-1 text-sm font-medium text-slate-700">
                  {editorMode ? "Location" : "Dining hall"}
                  <select
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-200"
                    value={locationId}
                    disabled={editingDay}
                    onChange={(event) => {
                      setLocationId(event.target.value);
                      setDays([]);
                      setEditorMessage(null);
                    }}
                  >
                    {!locationId && <option value="">Choose a dining hall</option>}
                    {activeLocations.map((location) => (
                      <option key={location.id} value={location.id}>{location.name}</option>
                    ))}
                  </select>
                </label>
              </div>

              {calendarError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{calendarError}</p>}

              <div role="group" aria-label="Days" className="grid grid-cols-7 gap-1">
                {WEEK.map(({ label }, index) => (
                  <button
                    key={label}
                    type="button"
                    aria-label={label}
                    aria-pressed={index === selectedIndex}
                    disabled={editingDay}
                    onClick={() => {
                      setSelectedIndex(index);
                      setEditorMessage(null);
                    }}
                    className={`rounded-lg border py-2 text-sm font-medium transition ${
                      index === selectedIndex
                        ? "border-brand-700 bg-brand-700 text-white"
                        : "border-brand-200 bg-brand-50 text-brand-900 hover:bg-brand-100"
                    } disabled:cursor-not-allowed disabled:opacity-60`}
                  >
                    {label.slice(0, 3)}
                  </button>
                ))}
              </div>

              <section className="min-h-64 rounded-xl border border-slate-200 bg-slate-50 p-4" aria-label="Selected day menu">
                <h3 className="font-semibold text-brand-900">{selectedLabel}</h3>
                {editorMessage && !editingDay && (
                  <p role="status" className="mt-2 text-sm text-emerald-800">{editorMessage}</p>
                )}
                {editorMode && !editingDay && (
                  <button
                    type="button"
                    disabled={calendarLoading || !locationId}
                    className="mt-3 rounded-lg bg-brand-700 px-3 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-50"
                    onClick={beginEditingDay}
                  >
                    {selectedDay ? "Edit this day's menu" : "Add a menu for this day"}
                  </button>
                )}
                {calendarLoading ? (
                  <p className="mt-3 text-sm text-slate-500">Loading menu…</p>
                ) : calendarError ? null : editingDay ? (
                  <div className="mt-3 space-y-4">
                    {editorError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{editorError}</p>}
                    {editorMessage && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{editorMessage}</p>}

                    {editorMeals.map((meal, mealIndex) => (
                      <section key={meal.draftId} className="space-y-3 rounded-lg border border-slate-200 bg-white p-3">
                        <div className="grid grid-cols-2 gap-3">
                          <label className="col-span-2 flex flex-col gap-1 text-xs font-medium text-slate-600">
                            Mealtime
                            <input
                              required
                              maxLength={50}
                              className="rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
                              value={meal.name}
                              onChange={(event) => updateMeal(mealIndex, { name: event.target.value })}
                              placeholder="e.g. Lunch"
                            />
                          </label>
                          <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
                            Starts
                            <input
                              type="time"
                              className="w-full min-w-0 rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
                              value={meal.start_time}
                              onChange={(event) => updateMeal(mealIndex, { start_time: event.target.value })}
                            />
                          </label>
                          <label className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
                            Ends
                            <input
                              type="time"
                              className="w-full min-w-0 rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
                              value={meal.end_time}
                              onChange={(event) => updateMeal(mealIndex, { end_time: event.target.value })}
                            />
                          </label>
                          <button
                            type="button"
                            className="col-span-2 justify-self-end rounded-lg px-2 py-1.5 text-sm text-red-700 hover:bg-red-50"
                            onClick={() => setEditorMeals((current) => current.filter((_, index) => index !== mealIndex))}
                          >
                            Remove meal
                          </button>
                        </div>

                        <div className="space-y-2">
                          {meal.offerings.map((offering, offeringIndex) => (
                            <div key={offering.draftId} className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(8rem,0.7fr)_7rem_auto]">
                              <FoodItemSearch
                                items={menuItems}
                                selectedItemId={offering.item_id}
                                onSelect={(itemId) => updateOffering(mealIndex, offeringIndex, { item_id: itemId })}
                              />
                              <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
                                Station
                                <input
                                  maxLength={100}
                                  className="rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
                                  value={offering.station}
                                  onChange={(event) => updateOffering(mealIndex, offeringIndex, { station: event.target.value })}
                                />
                              </label>
                              <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
                                Price
                                <input
                                  type="number"
                                  min="0"
                                  step="0.01"
                                  className="rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
                                  value={offering.price}
                                  onChange={(event) => updateOffering(mealIndex, offeringIndex, { price: event.target.value })}
                                  placeholder="Optional"
                                />
                              </label>
                              <button
                                type="button"
                                aria-label={`Remove ${menuItems.find((item) => item.id === offering.item_id)?.name ?? "food item"}`}
                                className="self-end rounded-lg px-2 py-1.5 text-sm text-red-700 hover:bg-red-50"
                                onClick={() =>
                                  updateMeal(mealIndex, {
                                    offerings: meal.offerings.filter((_, index) => index !== offeringIndex),
                                  })
                                }
                              >
                                Remove
                              </button>
                            </div>
                          ))}
                        </div>
                        <div className="flex flex-wrap gap-3">
                          <button
                            type="button"
                            disabled={menuItems.length === 0}
                            className="text-xs font-semibold text-brand-700 underline disabled:opacity-50"
                            onClick={() =>
                              updateMeal(mealIndex, {
                                offerings: [
                                  ...meal.offerings,
                                  {
                                    draftId: newDraftId(),
                                    item_id: "",
                                    station: "Uncategorized",
                                    display_order: meal.offerings.length,
                                    price: "",
                                  },
                                ],
                              })
                            }
                          >
                            Add existing food item
                          </button>
                          <button
                            type="button"
                            className="text-xs font-semibold text-brand-700 underline"
                            onClick={() => openNewItemEditor(meal.draftId)}
                          >
                            Create food item for this meal
                          </button>
                        </div>
                      </section>
                    ))}

                    <button
                      type="button"
                      className="rounded-lg border border-brand-300 px-3 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-50"
                      onClick={() => setEditorMeals((current) => [...current, makeMealDraft()])}
                    >
                      Add mealtime
                    </button>

                    <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-3">
                      <h4 className="font-semibold text-slate-800">Food item catalog</h4>
                      <div className="flex flex-wrap items-end gap-2">
                        <label className="flex min-w-56 flex-1 flex-col gap-1 text-xs font-medium text-slate-600">
                          Select an item to edit its details
                          <select
                            className="rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
                            value={selectedCatalogItemId}
                            onChange={(event) => setSelectedCatalogItemId(event.target.value)}
                          >
                            {!selectedCatalogItemId && <option value="">No food items yet</option>}
                            {menuItems.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                          </select>
                        </label>
                        <button
                          type="button"
                          disabled={!selectedCatalogItem}
                          className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                          onClick={() => selectedCatalogItem && openExistingItemEditor(selectedCatalogItem)}
                        >
                          Edit details
                        </button>
                        <button
                          type="button"
                          className="rounded-lg bg-brand-50 px-3 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-100"
                          onClick={() => openNewItemEditor()}
                        >
                          Add new food item
                        </button>
                      </div>
                      {itemEditorVisible && (
                        <MenuItemEditorForm
                          key={itemEditorId ?? "new-item"}
                          initialItem={itemEditorInitial}
                          saving={itemSaving}
                          onSave={saveItem}
                          onCancel={() => setItemEditorVisible(false)}
                        />
                      )}
                    </section>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3">
                      {selectedDay && (
                        deleteDayConfirm ? (
                          <div className="flex items-center gap-2">
                            <span className="text-sm text-red-800">Remove this day’s entire menu?</span>
                            <button
                              type="button"
                              disabled={daySaving}
                              className="rounded-lg bg-red-700 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"
                              onClick={() => persistDay([])}
                            >
                              Confirm delete
                            </button>
                            <button
                              type="button"
                              className="px-2 py-2 text-sm text-slate-700 underline"
                              onClick={() => setDeleteDayConfirm(false)}
                            >
                              Keep menu
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            className="text-sm font-medium text-red-700 underline"
                            onClick={() => setDeleteDayConfirm(true)}
                          >
                            Delete menu for this day
                          </button>
                        )
                      )}
                      <div className="ml-auto flex gap-2">
                        <button
                          type="button"
                          disabled={daySaving || itemSaving}
                          className="rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                          onClick={() => {
                            setEditingDay(false);
                            setEditorMeals([]);
                            setEditorError(null);
                            setDeleteDayConfirm(false);
                            setItemEditorVisible(false);
                          }}
                        >
                          Cancel changes
                        </button>
                        <button
                          type="button"
                          disabled={daySaving || itemSaving}
                          className="rounded-lg bg-brand-700 px-3 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-50"
                          onClick={() => persistDay(editorMeals)}
                        >
                          {daySaving ? "Saving menu…" : "Save menu"}
                        </button>
                      </div>
                    </div>
                  </div>
                ) : !selectedDay ? (
                  <p className="mt-3 text-sm text-slate-600">
                    No menu is listed for this day.
                  </p>
                ) : (
                  <div className="mt-3 space-y-4">
                    {sortedMeals.map((meal) => {
                      const groups = Array.from(stationGroups.entries()).filter(([key]) =>
                        key.startsWith(`${meal.name}\u0000`),
                      );
                      return (
                        <section key={meal.name} className="border-t border-slate-200 pt-3 first:border-0 first:pt-0">
                          <h4 className="font-semibold text-slate-800">
                            {meal.name}
                            {(meal.start_time || meal.end_time) && (
                              <span className="ml-2 text-xs font-normal text-slate-500">
                                {meal.start_time?.slice(0, 5) ?? "—"}–{meal.end_time?.slice(0, 5) ?? "—"}
                              </span>
                            )}
                          </h4>
                          <div className="mt-2 space-y-3">
                            {groups.map(([key, items]) => {
                              const station = key.slice(meal.name.length + 1);
                              return (
                                <div key={key}>
                                  <h5 className="text-xs font-semibold uppercase tracking-wide text-brand-700">{station}</h5>
                                  <ul className="mt-1 list-inside list-disc space-y-0.5 text-sm text-slate-700">
                                    {items.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}
                                  </ul>
                                </div>
                              );
                            })}
                          </div>
                        </section>
                      );
                    })}
                  </div>
                )}
                {selectedDay && !editingDay && sortedMeals.length === 0 && <p className="mt-3 text-sm text-slate-600">No menu items listed.</p>}
              </section>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
