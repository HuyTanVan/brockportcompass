import type { RouteState } from "../../hooks/useRoute";
import type { Coordinates } from "../../types/location";

interface RoutePanelProps {
  destination: { id: string; name: string };
  origin: Coordinates | null;
  state: RouteState;
  onFindRoute: () => void;
  onClearRoute: () => void;
}

function formatDistance(meters: number): string {
  if (meters < 1000) return `${Math.round(meters / 10) * 10} m`;
  const miles = meters / 1609.344;
  return `${(meters / 1000).toFixed(1)} km (${miles.toFixed(1)} mi)`;
}

export default function RoutePanel({
  destination,
  origin,
  state,
  onFindRoute,
  onClearRoute,
}: RoutePanelProps) {
  const route = state.status === "loaded" ? state.route : null;
  const busy = state.status === "loading";

  return (
    <section
      aria-label={`Walking route to ${destination.name}`}
      className="w-full max-w-sm rounded-xl border border-slate-200 bg-white/95 p-3 shadow-lg backdrop-blur"
      aria-busy={busy}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-brand-900">Route to {destination.name}</h2>
          {route && (
            <>
              <p className="mt-1 text-sm text-slate-700" role="status" aria-live="polite">
                A* walking route · {formatDistance(route.distance_meters)}
              </p>
              <p className="mt-1 text-xs text-slate-500">Automatically updates as your location changes.</p>
            </>
          )}
        </div>
        <button
          type="button"
          onClick={onFindRoute}
          disabled={!origin || busy}
          className="shrink-0 rounded-lg bg-brand-700 px-3 py-2 text-sm font-medium text-white transition hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Finding route…" : route ? "Recalculate" : "Find route"}
        </button>
      </div>

      {!origin && (
        <p className="mt-2 text-xs text-slate-600" role="status">
          Share your location or pick a spot on the map to plan a route.
        </p>
      )}
      {state.status === "error" && (
        <p className="mt-2 rounded-md bg-amber-50 p-2 text-sm text-amber-800" role="alert">
          {state.message}
        </p>
      )}
      {route && (
        <>
          <p className="mt-2 text-xs text-slate-600">
            Path starts {formatDistance(route.origin_snap_distance_meters)} from your location and ends{" "}
            {formatDistance(route.destination_snap_distance_meters)} from the destination.
          </p>
          <div className="mt-2 flex items-center justify-between gap-3">
            <span className="text-xs text-slate-500">Explored {route.explored_nodes} nodes</span>
            <button type="button" onClick={onClearRoute} className="text-xs font-medium text-brand-700 underline">
              Clear route
            </button>
          </div>
        </>
      )}
      {state.status === "error" && (
        <div className="mt-2 text-right">
          <button type="button" onClick={onClearRoute} className="text-xs font-medium text-brand-700 underline">
            Dismiss
          </button>
        </div>
      )}
    </section>
  );
}
