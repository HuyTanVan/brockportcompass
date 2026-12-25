import { useEffect, useState } from "react";

import { ApiError, listEvents } from "../../services/api";
import type { CampusEvent } from "../../types/event";

interface EventListProps {
  onShowOnMap: (locationId: string) => void;
}

const DATE = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York", weekday: "short", month: "short", day: "numeric",
});
const TIME = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York", hour: "numeric", minute: "2-digit",
});

/** Campus time. Events longer than a day (such as exhibitions) show a date range. */
export function eventTime(event: CampusEvent): string {
  const start = new Date(event.starts_at);
  const end = new Date(event.ends_at);
  if (end.getTime() - start.getTime() > 24 * 60 * 60 * 1000) return `${DATE.format(start)} – ${DATE.format(end)}`;
  return `${DATE.format(start)}, ${TIME.format(start)} – ${TIME.format(end)}`;
}

export default function EventList({ onShowOnMap }: EventListProps) {
  const [events, setEvents] = useState<CampusEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    listEvents(controller.signal)
      .then(setEvents)
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiError && err.detail ? err.detail : "Couldn't load events. Please try again.");
      });
    return () => controller.abort();
  }, []);

  return (
    <section aria-labelledby="events-heading" className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="flex items-baseline justify-between">
        <h2 id="events-heading" className="text-base font-semibold text-brand-900">Upcoming events</h2>
        {events && events.length > 0 && <span className="text-xs text-slate-500">{events.length}</span>}
      </div>

      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {!events && !error && <p className="animate-pulse text-sm text-slate-500">Loading events…</p>}
      {events?.length === 0 && (
        <p className="rounded-xl bg-slate-50 p-3 text-sm text-slate-600">No upcoming events are listed.</p>
      )}

      {events && events.length > 0 && (
        <ul className="space-y-2">
          {events.map((event) => {
            const locationId = event.location_id;
            return (
              <li key={event.id} className="rounded-2xl border border-slate-200 bg-white p-3 text-sm shadow-sm">
                <p className="text-xs font-semibold text-brand-700">{eventTime(event)}</p>
                <h3 className="mt-0.5 font-semibold text-slate-900">{event.name}</h3>
                <p className="mt-0.5 text-xs text-slate-600">{event.place ?? "Place not listed"}</p>
                {event.organization && <p className="mt-0.5 text-xs text-slate-500">{event.organization}</p>}
                <div className="mt-2 flex items-center gap-3 text-xs">
                  {locationId && (
                    <button
                      type="button"
                      onClick={() => onShowOnMap(locationId)}
                      className="rounded-full bg-brand-700 px-3 py-1 font-medium text-white hover:bg-brand-800"
                    >
                      Show on map
                    </button>
                  )}
                  <a href={event.url} target="_blank" rel="noreferrer" className="text-brand-700 underline">
                    Details
                  </a>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
