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
        className={`rounded-md border p-3 text-sm transition ${selected ? "border-blue-500 bg-blue-50" : "border-slate-200 bg-white hover:border-slate-300"}`}
      >
        <button type="button" onClick={onSelect} className="block w-full text-left" aria-pressed={selected}>
          <div className="flex items-start justify-between gap-2">
            <h3 className="font-medium">{d.name}</h3>
            {d.distance_meters != null && (
              <span className="shrink-0 text-xs text-slate-500">{formatDistance(d.distance_meters)}</span>
            )}
          </div>
          <p className="mt-0.5 text-xs capitalize text-slate-500">
            {label(d.attributes.amenity ?? d.category)}
            {cuisine && cuisine.length > 0 && ` · ${cuisine.map(label).join(", ")}`}
          </p>
        </button>

        {selected && (
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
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
            <dt className="text-slate-500">Source</dt>
            <dd>
              {d.source_url ? (
                <a href={d.source_url} target="_blank" rel="noreferrer" className="text-blue-700 underline">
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
            <span className="rounded bg-green-100 px-1.5 py-0.5 text-xs text-green-800">Verified</span>
          ) : (
            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-800">
              Unverified · from {d.source_name}
            </span>
          )}
        </p>
      </article>
    </li>
  );
}

export default function DestinationList({ state, selectedId, onSelect }: DestinationListProps) {
  const heading = state.status === "loaded" && state.mode === "nearby" ? "Nearby places" : "Places";

  return (
    <section aria-labelledby="destinations-heading" className="space-y-3">
      <div className="flex items-baseline justify-between">
        <h2 id="destinations-heading" className="text-base font-semibold">
          {heading}
        </h2>
        {state.items.length > 0 && <span className="text-xs text-slate-500">{state.items.length}</span>}
      </div>

      {state.status === "loading" && state.items.length === 0 && (
        <p className="text-sm text-slate-500">Loading places…</p>
      )}
      {state.status === "error" && (
        <p className="rounded-md bg-red-50 p-3 text-sm text-red-700" role="alert">
          Couldn't load places: {state.message}
        </p>
      )}
      {state.status === "loaded" && state.items.length === 0 && (
        <p className="rounded-md bg-slate-100 p-3 text-sm text-slate-600">
          {state.mode === "nearby"
            ? "No places in the database within 2 km of this location."
            : "No places in the database yet. Import data with the steps in the README."}
        </p>
      )}

      {state.items.length > 0 && (
        <ul className="space-y-2">
          {state.items.map((d) => (
            <DestinationItem key={d.id} destination={d} selected={d.id === selectedId} onSelect={() => onSelect(d.id)} />
          ))}
        </ul>
      )}
    </section>
  );
}
