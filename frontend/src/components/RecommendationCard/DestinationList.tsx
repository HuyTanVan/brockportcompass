import { useMemo, useState } from "react";

import { categoryEmoji } from "../icons";
import type { DestinationsState } from "../../hooks/useDestinations";
import type { Destination } from "../../types/destination";

interface DestinationListProps {
  state: DestinationsState;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

function formatDistance(meters: number): string {
  if (meters < 1000) return `${Math.round(meters / 10) * 10} m`;
  const miles = meters / 1609.344;
  return `${(meters / 1000).toFixed(1)} km (${miles.toFixed(1)} mi)`;
}

function label(value: string): string {
  return value.replace(/_/g, " ");
}

function DestinationItem({
  destination: d,
  selected,
  onSelect,
}: {
  destination: Destination;
  selected: boolean;
  onSelect: () => void;
}) {
  const cuisine = d.attributes.cuisine;
  return (
    <li>
      <article
        className={`pop-in rounded-2xl border p-3 text-sm shadow-sm transition ${selected ? "border-brand-600 bg-brand-50 ring-2 ring-brand-200" : "border-slate-200 bg-white hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-md"}`}
      >
        <button type="button" onClick={onSelect} className="block w-full text-left" aria-pressed={selected}>
          <div className="flex items-start gap-3">
            <span
              aria-hidden="true"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-lg ring-1 ring-brand-100"
            >
              {categoryEmoji(d.attributes.amenity ?? d.category)}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-start justify-between gap-2">
                <h3 className="font-semibold text-slate-900">{d.name}</h3>
                {d.distance_meters != null && (
                  <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                    {formatDistance(d.distance_meters)}
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-xs capitalize text-slate-500">
                {label(d.attributes.amenity ?? d.category)}
                {cuisine && cuisine.length > 0 && ` · ${cuisine.map(label).join(", ")}`}
              </p>
            </div>
          </div>
        </button>

        {selected && (
          <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 rounded-xl bg-white/70 p-2.5 text-xs ring-1 ring-slate-100">
            <dt className="text-slate-500">Hours</dt>
            <dd>{d.opening_hours?.raw ?? <span className="italic text-slate-500">Unknown</span>}</dd>
            <dt className="text-slate-500">Price</dt>
            <dd>
              {d.price_level != null ? "$".repeat(d.price_level) : <span className="italic text-slate-500">Unknown</span>}
            </dd>
            {d.attributes.wheelchair && (
              <>
                <dt className="text-slate-500">Wheelchair</dt>
                <dd>{d.attributes.wheelchair}</dd>
              </>
            )}
            {Array.isArray(d.attributes.services_offered) && d.attributes.services_offered.length > 0 && (
              <>
                <dt className="text-slate-500">Inside</dt>
                <dd>{(d.attributes.services_offered as string[]).join(" · ")}</dd>
              </>
            )}
            {typeof d.attributes.study_notes === "string" && (
              <>
                <dt className="text-slate-500">Study</dt>
                <dd>{d.attributes.study_notes}</dd>
              </>
            )}
            {typeof d.attributes.accessibility_notes === "string" && (
              <>
                <dt className="text-slate-500">Access</dt>
                <dd>{d.attributes.accessibility_notes}</dd>
              </>
            )}
            {typeof d.attributes.notes === "string" && (
              <>
                <dt className="text-slate-500">Notes</dt>
                <dd>{d.attributes.notes}</dd>
              </>
            )}
            {typeof d.attributes.checked_source === "string" && (
              <>
                <dt className="text-slate-500">Checked</dt>
                <dd>
                  {d.attributes.checked_source}
                  {d.verified_at && ` (${new Date(d.verified_at).toLocaleDateString()})`}
                </dd>
              </>
            )}
            <dt className="text-slate-500">Map data</dt>
            <dd>
              {d.source_url ? (
                <a href={d.source_url} target="_blank" rel="noreferrer" className="text-brand-700 underline">
                  {d.source_name}
                </a>
              ) : (
                d.source_name
              )}
            </dd>
          </dl>
        )}

        <p className="mt-2">
          {d.verified ? (
            <span className="rounded-full bg-green-100 px-2 py-0.5 text-xs text-green-800">Verified</span>
          ) : (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-800">
              Unverified · from {d.source_name}
            </span>
          )}
        </p>
      </article>
    </li>
  );
}

/** Categories in the list, with counts, in the order they first appear (the list is sorted by distance). */
export function categoryCounts(items: Destination[]): [string, number][] {
  const counts = new Map<string, number>();
  for (const d of items) counts.set(d.category, (counts.get(d.category) ?? 0) + 1);
  return [...counts.entries()];
}

function CategoryFilter({
  categories,
  total,
  active,
  onChange,
}: {
  categories: [string, number][];
  total: number;
  active: string | null;
  onChange: (category: string | null) => void;
}) {
  const chip = (key: string | null, text: string, count: number) => {
    const on = active === key;
    return (
      <button
        key={key ?? "__all"}
        type="button"
        onClick={() => onChange(key)}
        aria-pressed={on}
        className={`shrink-0 rounded-full border px-3 py-1 text-xs capitalize transition ${on ? "border-brand-600 bg-brand-600 text-white shadow-sm" : "border-slate-200 bg-white text-slate-700 hover:border-brand-300 hover:bg-brand-50"}`}
      >
        {text} <span className={on ? "text-brand-100" : "text-slate-400"}>{count}</span>
      </button>
    );
  };
  return (
    <div role="group" aria-label="Filter by category" className="flex flex-wrap gap-1.5">
      {chip(null, "All", total)}
      {categories.map(([c, n]) => chip(c, label(c), n))}
    </div>
  );
}

export default function DestinationList({ state, selectedId, onSelect }: DestinationListProps) {
  const heading = state.status === "loaded" && state.mode === "nearby" ? "Nearby places" : "Places";
  const [category, setCategory] = useState<string | null>(null);
  const categories = useMemo(() => categoryCounts(state.items), [state.items]);
  // A category can disappear when the location changes; then show all.
  const active = category !== null && categories.some(([c]) => c === category) ? category : null;
  const shown = active === null ? state.items : state.items.filter((d) => d.category === active);

  return (
    <section aria-labelledby="destinations-heading" className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <div className="flex items-baseline justify-between">
        <h2 id="destinations-heading" className="text-base font-semibold text-brand-900">
          {heading}
        </h2>
        {state.items.length > 0 && (
          <span className="text-xs text-slate-500">
            {active === null ? state.items.length : `${shown.length} of ${state.items.length}`}
          </span>
        )}
      </div>

      {state.status === "loading" && state.items.length === 0 && (
        <p className="animate-pulse text-sm text-slate-500">Loading places…</p>
      )}
      {state.status === "error" && (
        <p className="rounded-xl bg-red-50 p-3 text-sm text-red-700" role="alert">
          Couldn't load places: {state.message}
        </p>
      )}
      {state.status === "loaded" && state.items.length === 0 && (
        <p className="rounded-xl bg-slate-50 p-3 text-sm text-slate-600">
          {state.mode === "nearby"
            ? "No places in the database within 2 km of this location."
            : "No places in the database yet. Import data with the steps in the README."}
        </p>
      )}

      {categories.length > 1 && (
        <CategoryFilter categories={categories} total={state.items.length} active={active} onChange={setCategory} />
      )}

      {shown.length > 0 && (
        <ul className="space-y-2">
          {shown.map((d) => (
            <DestinationItem key={d.id} destination={d} selected={d.id === selectedId} onSelect={() => onSelect(d.id)} />
          ))}
        </ul>
      )}
    </section>
  );
}
