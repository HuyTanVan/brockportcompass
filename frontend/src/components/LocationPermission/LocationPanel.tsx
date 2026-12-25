import { GEOLOCATION_ERROR_MESSAGES } from "../../services/geolocation";
import { CrosshairIcon, PinIcon } from "../icons";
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
  "inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-medium transition active:scale-95 disabled:cursor-not-allowed disabled:opacity-50";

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

  const on = position !== null;

  return (
    <section
      aria-labelledby="location-heading"
      className="space-y-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200"
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden="true"
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${on ? "bg-brand-100 text-brand-700" : "bg-slate-100 text-slate-400"}`}
        >
          <PinIcon className="h-5 w-5" />
        </span>
        <div className="min-w-0">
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
        </div>
      </div>

      {gpsError && (
        <p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800 ring-1 ring-amber-200" role="alert">
          {GEOLOCATION_ERROR_MESSAGES[gpsError]}
        </p>
      )}

      {pickingLocation && (
        <p className="rounded-xl bg-orange-50 p-3 text-sm text-orange-800 ring-1 ring-orange-200">
          Tap anywhere on the map to set your spot.
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {tracking ? (
          <button type="button" onClick={onStopGps} className={`${button} bg-slate-100 text-slate-700 hover:bg-slate-200`}>
            Stop sharing location
          </button>
        ) : (
          <button
            type="button"
            onClick={onUseGps}
            className={`${button} bg-brand-700 text-white shadow-sm hover:bg-brand-800`}
          >
            <CrosshairIcon />
            {gpsStatus === "error" ? "Try again" : "Use my location"}
          </button>
        )}
        <button
          type="button"
          onClick={onTogglePick}
          aria-pressed={pickingLocation}
          className={`${button} ${pickingLocation ? "bg-orange-500 text-white hover:bg-orange-600" : "bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"}`}
        >
          <PinIcon />
          {pickingLocation ? "Cancel picking" : "Pick on map"}
        </button>
        {position?.source === "manual" && (
          <button type="button" onClick={onClearManual} className={`${button} text-slate-500 hover:text-slate-800`}>
            Clear
          </button>
        )}
      </div>
    </section>
  );
}
