import { useEffect, useState } from "react";

import { ApiError, getMenuCalendar, listMenuLocations } from "../../services/api";
import type { MenuDay, MenuLocation } from "../../types/menu";

interface MenuCalendarProps {
  onClose: () => void;
}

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

export default function MenuCalendar({ onClose }: MenuCalendarProps) {
  const [locations, setLocations] = useState<MenuLocation[]>([]);
  const [locationId, setLocationId] = useState("");
  const [locationsLoading, setLocationsLoading] = useState(true);
  const [locationsError, setLocationsError] = useState<string | null>(null);
  const [selectedIndex, setSelectedIndex] = useState(todayIndex);
  const [days, setDays] = useState<MenuDay[]>([]);
  const [calendarLoading, setCalendarLoading] = useState(false);
  const [calendarError, setCalendarError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    listMenuLocations(controller.signal)
      .then((result) => {
        setLocations(result);
        setLocationId((current) => current || result[0]?.id || "");
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setLocationsError(errorText(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLocationsLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!locationId) {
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
  }, [locationId]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const selectedDay = days.find((day) => day.service_date === WEEK[selectedIndex].date);
  const meals = [...(selectedDay?.meals ?? [])].sort(
    (a, b) => MEAL_ORDER.indexOf(a.name) - MEAL_ORDER.indexOf(b.name),
  );
  const stationGroups = groupByStation(selectedDay);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-3"
      role="dialog"
      aria-modal="true"
      aria-labelledby="menu-calendar-title"
      onClick={onClose}
    >
      <section
        className="flex max-h-[92dvh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 id="menu-calendar-title" className="text-xl font-bold text-brand-900">
              Dining hall menus
            </h2>
            <p className="mt-1 text-sm text-slate-600">Typical weekly menu. The menu on a given day can be different.</p>
          </div>
          <button
            type="button"
            className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100"
            onClick={onClose}
            aria-label="Close weekly menu"
          >
            Close
          </button>
        </header>

        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-4 md:p-5">
          {locationsLoading && <p role="status">Loading dining halls…</p>}
          {locationsError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{locationsError}</p>}
          {!locationsLoading && !locationsError && locations.length === 0 && (
            <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">No dining-hall menus are available.</p>
          )}

          {locations.length > 0 && (
            <>
              <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
                Dining hall
                <select
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-200"
                  value={locationId}
                  onChange={(event) => setLocationId(event.target.value)}
                >
                  {locations.map((location) => (
                    <option key={location.id} value={location.id}>{location.name}</option>
                  ))}
                </select>
              </label>

              {calendarError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{calendarError}</p>}

              <div className="grid grid-cols-7 gap-1">
                {WEEK.map(({ label }, index) => (
                  <button
                    key={label}
                    type="button"
                    aria-label={label}
                    aria-pressed={index === selectedIndex}
                    onClick={() => setSelectedIndex(index)}
                    className={`rounded-lg border py-2 text-sm font-medium transition ${
                      index === selectedIndex
                        ? "border-brand-700 bg-brand-700 text-white"
                        : "border-brand-200 bg-brand-50 text-brand-900 hover:bg-brand-100"
                    }`}
                  >
                    {label.slice(0, 3)}
                  </button>
                ))}
              </div>

              <section className="min-h-64 rounded-xl border border-slate-200 bg-slate-50 p-4" aria-label="Selected day menu">
                <h3 className="font-semibold text-brand-900">{WEEK[selectedIndex].label}</h3>
                {calendarLoading ? (
                  <p className="mt-3 text-sm text-slate-500">Loading menu…</p>
                ) : calendarError ? null : !selectedDay ? (
                  <p className="mt-3 text-sm text-slate-600">No menu is listed for this day.</p>
                ) : (
                  <div className="mt-3 space-y-4">
                    {meals.map((meal) => {
                      const groups = Array.from(stationGroups.entries()).filter(([key]) =>
                        key.startsWith(`${meal.name}\u0000`),
                      );
                      return (
                        <section key={meal.name} className="border-t border-slate-200 pt-3 first:border-0 first:pt-0">
                          <h4 className="font-semibold text-slate-800">{meal.name}</h4>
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
              </section>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
