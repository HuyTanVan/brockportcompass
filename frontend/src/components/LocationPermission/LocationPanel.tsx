import { GEOLOCATION_ERROR_MESSAGES } from "../../services/geolocation";
import type { GeolocationErrorKind, GeolocationStatus, UserPosition } from "../../types/location";

interface LocationPanelProps {
  gpsStatus: GeolocationStatus;
  gpsError: GeolocationErrorKind | null;
  position: UserPosition | null;
  pickingLocation: boolean;
  onUseGps: () => void;
  onStopGps: () => void;
  onTogglePick: () => void;
  onClearManual: () => void;
}

const button =
  "rounded-lg px-3 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50";

function formatCoord(value: number): string {
  return value.toFixed(5);
}

export default function LocationPanel({
  gpsStatus,
  gpsError,
  position,
  pickingLocation,
  onUseGps,
  onStopGps,
  onTogglePick,
  onClearManual,
}: LocationPanelProps) {
  const tracking = gpsStatus === "tracking" || gpsStatus === "requesting";

  return (
    <section aria-labelledby="location-heading" className="space-y-3">
      <h2 id="location-heading" className="text-base font-semibold text-brand-900">
        Your location
      </h2>

      <p className="text-sm text-slate-600" role="status" aria-live="polite">
        {gpsStatus === "requesting" && "Waiting for your browser's location permission…"}
        {gpsStatus === "tracking" && position?.source === "gps" && "Tracking your location."}
        {gpsStatus === "idle" && position?.source === "manual" && "Using the location you picked on the map."}
        {gpsStatus === "idle" && !position && "Location is off. Share it or pick a spot on the map."}
        {gpsStatus === "error" && "Location unavailable."}
      </p>

      {gpsError && (
        <p className="rounded-md bg-amber-50 p-3 text-sm text-amber-800" role="alert">
          {GEOLOCATION_ERROR_MESSAGES[gpsError]}
        </p>
      )}

      {position && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
          <dt className="text-slate-500">Source</dt>
          <dd>{position.source === "gps" ? "Device GPS" : "Picked on map"}</dd>
          <dt className="text-slate-500">Coordinates</dt>
          <dd className="font-mono text-xs leading-5">
            {formatCoord(position.latitude)}, {formatCoord(position.longitude)}
          </dd>
          {position.accuracyMeters != null && (
            <>
              <dt className="text-slate-500">Accuracy</dt>
              <dd>±{Math.round(position.accuracyMeters)} m (reported by device)</dd>
            </>
          )}
        </dl>
      )}

      <div className="flex flex-wrap gap-2">
        {tracking ? (
          <button type="button" onClick={onStopGps} className={`${button} bg-slate-200 hover:bg-slate-300`}>
            Stop sharing location
          </button>
        ) : (
          <button type="button" onClick={onUseGps} className={`${button} bg-brand-700 text-white hover:bg-brand-800`}>
            {gpsStatus === "error" ? "Try again" : "Use my location"}
          </button>
        )}
        <button
          type="button"
          onClick={onTogglePick}
          aria-pressed={pickingLocation}
          className={`${button} ${pickingLocation ? "bg-orange-500 text-white hover:bg-orange-600" : "bg-white ring-1 ring-slate-300 hover:bg-slate-50"}`}
        >
          {pickingLocation ? "Cancel picking" : "Pick on map"}
        </button>
        {position?.source === "manual" && (
          <button type="button" onClick={onClearManual} className={`${button} text-slate-600 hover:underline`}>
            Clear
          </button>
        )}
      </div>
    </section>
  );
}
