import { useEffect, useMemo, useState } from "react";

import { ApiError, getMenuCalendar, listMenuLocations } from "../../services/api";
import type { MenuDay, MenuLocation } from "../../types/menu";

interface MenuCalendarProps {
  initialLocationId?: string;
  onClose: () => void;
}

function dateKey(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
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
  const [month, setMonth] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [selectedDate, setSelectedDate] = useState(() => dateKey(new Date()));
  const [days, setDays] = useState<MenuDay[]>([]);
  const [calendarLoading, setCalendarLoading] = useState(false);
  const [calendarError, setCalendarError] = useState<string | null>(null);

  const startDate = dateKey(new Date(month.getFullYear(), month.getMonth(), 1));
  const endDate = dateKey(new Date(month.getFullYear(), month.getMonth() + 1, 0));
  const monthLabel = new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric" }).format(month);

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
    if (locationsLoading) return;
    if (!locationId || !locations.some((location) => location.id === locationId)) {
      setDays([]);
      return;
    }

    const controller = new AbortController();
    setCalendarLoading(true);
    setCalendarError(null);
    getMenuCalendar(locationId, startDate, endDate, controller.signal)
      .then((result) => {
        setDays(result.days);
        setSelectedDate((current) =>
          result.days.some((day) => day.service_date === current)
            ? current
            : result.days[0]?.service_date ?? startDate,
        );
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setCalendarError(errorText(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setCalendarLoading(false);
      });
    return () => controller.abort();
  }, [locationId, locations, locationsLoading, startDate, endDate]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const calendarCells = useMemo(() => {
    const firstWeekday = new Date(month.getFullYear(), month.getMonth(), 1).getDay();
    const daysInMonth = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
    const cells: Array<number | null> = [
      ...Array.from({ length: firstWeekday }, () => null),
      ...Array.from({ length: daysInMonth }, (_, index) => index + 1),
    ];
    while (cells.length % 7 !== 0) cells.push(null);
    return cells;
  }, [month]);

  const daysByDate = useMemo(() => new Map(days.map((day) => [day.service_date, day])), [days]);
  const selectedDay = daysByDate.get(selectedDate);
  const selectedDateLabel = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date(`${selectedDate}T12:00:00`));
  const stationGroups = groupByStation(selectedDay);
  const mealsByName = new Map((selectedDay?.meals ?? []).map((meal) => [meal.name, meal]));

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-3"
      role="dialog"
      aria-modal="true"
      aria-labelledby="menu-calendar-title"
      onClick={onClose}
    >
      <section
        className="flex max-h-[92dvh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 id="menu-calendar-title" className="text-xl font-bold text-brand-900">
              Dining hall menus
            </h2>
            <p className="mt-1 text-sm text-slate-600">Browse menus by dining hall and date.</p>
          </div>
          <button
            type="button"
            className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100"
            onClick={onClose}
            aria-label="Close menu calendar"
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
          {!locationsLoading && !locationsError && locations.length > 0 && initialLocationId && !locationId && (
            <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
              Menus are not available for this location. Choose a dining hall to browse its menus.
            </p>
          )}

          {locations.length > 0 && (
            <>
              <div className="flex flex-wrap items-end justify-between gap-3">
                <label className="flex min-w-56 flex-1 flex-col gap-1 text-sm font-medium text-slate-700">
                  Dining hall
                  <select
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-200"
                    value={locationId}
                    onChange={(event) => setLocationId(event.target.value)}
                  >
                    {!locationId && <option value="">Choose a dining hall</option>}
                    {locations.map((location) => (
                      <option key={location.id} value={location.id}>{location.name}</option>
                    ))}
                  </select>
                </label>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    aria-label="Previous month"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-slate-700 hover:bg-slate-50"
                    onClick={() => {
                      const previous = new Date(month.getFullYear(), month.getMonth() - 1, 1);
                      setMonth(previous);
                      setSelectedDate(dateKey(previous));
                    }}
                  >
                    ‹
                  </button>
                  <h3 className="min-w-36 text-center font-semibold text-slate-900" aria-live="polite">
                    {monthLabel}
                  </h3>
                  <button
                    type="button"
                    aria-label="Next month"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-slate-700 hover:bg-slate-50"
                    onClick={() => {
                      const next = new Date(month.getFullYear(), month.getMonth() + 1, 1);
                      setMonth(next);
                      setSelectedDate(dateKey(next));
                    }}
                  >
                    ›
                  </button>
                </div>
              </div>

              {calendarError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{calendarError}</p>}

              <div className="grid gap-4 md:grid-cols-[minmax(0,1.05fr)_minmax(18rem,0.95fr)]">
                <div>
                  <div className="grid grid-cols-7 gap-1 text-center text-xs font-semibold text-slate-500">
                    {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((weekday) => (
                      <div key={weekday} className="py-2">{weekday}</div>
                    ))}
                  </div>
                  <div className="grid grid-cols-7 gap-1">
                    {calendarCells.map((day, index) => {
                      if (day === null) return <div key={`empty-${index}`} aria-hidden="true" />;
                      const key = dateKey(new Date(month.getFullYear(), month.getMonth(), day));
                      const hasMenu = daysByDate.has(key);
                      const selected = key === selectedDate;
                      return (
                        <button
                          key={key}
                          type="button"
                          aria-label={`${key}${hasMenu ? ", menu available" : ""}`}
                          aria-pressed={selected}
                          onClick={() => setSelectedDate(key)}
                          className={`flex min-h-16 flex-col items-center justify-start rounded-lg border px-1 py-2 text-sm transition ${
                            selected
                              ? "border-brand-700 bg-brand-700 font-semibold text-white"
                              : hasMenu
                                ? "border-brand-200 bg-brand-50 text-brand-900 hover:bg-brand-100"
                                : "border-transparent text-slate-600 hover:border-slate-200 hover:bg-slate-50"
                          }`}
                        >
                          <span>{day}</span>
                          {hasMenu && (
                            <span
                              aria-hidden="true"
                              className={`mt-1 h-1.5 w-1.5 rounded-full ${selected ? "bg-gold-300" : "bg-brand-600"}`}
                            />
                          )}
                        </button>
                      );
                    })}
                  </div>
                  {calendarLoading && <p role="status" className="mt-3 text-sm text-slate-500">Loading menus…</p>}
                  {!calendarLoading && !calendarError && (
                    <p className="mt-3 text-xs text-slate-500">A green dot marks a date with menu data.</p>
                  )}
                </div>

                <section className="min-h-64 rounded-xl border border-slate-200 bg-slate-50 p-4" aria-label="Selected date menu">
                  <h3 className="font-semibold text-brand-900">{selectedDateLabel}</h3>
                  {calendarLoading ? (
                    <p className="mt-3 text-sm text-slate-500">Loading menu…</p>
                  ) : calendarError ? null : !selectedDay ? (
                    <p className="mt-3 text-sm text-slate-600">No menu has been listed for this date.</p>
                  ) : (
                    <div className="mt-3 space-y-4">
                      {selectedDay.meals.map((meal) => {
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
                  {selectedDay && mealsByName.size === 0 && <p className="mt-3 text-sm text-slate-600">No menu items listed.</p>}
                </section>
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
