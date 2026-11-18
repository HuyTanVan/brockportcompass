import { useCallback, useState } from "react";

import LocationPanel from "./components/LocationPermission/LocationPanel";
import CampusMap from "./components/Map/CampusMap";
import RecenterButton from "./components/NavigationControls/RecenterButton";
import DestinationList from "./components/RecommendationCard/DestinationList";
import StatusBadge from "./components/StatusBadge";
import { useDestinations } from "./hooks/useDestinations";
import { useGeolocation } from "./hooks/useGeolocation";
import type { Coordinates, UserPosition } from "./types/location";

export default function App() {
  const gps = useGeolocation();
  const [manualPosition, setManualPosition] = useState<UserPosition | null>(null);
  const [pickingLocation, setPickingLocation] = useState(false);
  const [recenterToken, setRecenterToken] = useState(0);

  // GPS wins while it's active; otherwise fall back to a manually picked spot.
  const position = gps.position ?? manualPosition;
  const destinations = useDestinations(position);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const useGps = useCallback(() => {
    setPickingLocation(false);
    setManualPosition(null);
    gps.start();
  }, [gps]);

  const pickLocation = useCallback(
    (coords: Coordinates) => {
      gps.stop();
      setManualPosition({ ...coords, source: "manual", accuracyMeters: null, timestamp: Date.now() });
      setPickingLocation(false);
    },
    [gps],
  );

  return (
    <div className="flex h-dvh flex-col bg-slate-50 text-slate-900">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
        <div>
          <h1 className="text-lg font-bold leading-tight">BrockportAI</h1>
          <p className="text-xs text-slate-500">Your Campus. Your AI. Your Way.</p>
        </div>
        <StatusBadge />
      </header>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <aside className="order-2 max-h-[45dvh] overflow-y-auto border-t border-slate-200 bg-white p-4 md:order-1 md:max-h-none md:w-80 md:border-r md:border-t-0">
          <LocationPanel
            gpsStatus={gps.status}
            gpsError={gps.error}
            position={position}
            pickingLocation={pickingLocation}
            onUseGps={useGps}
            onStopGps={gps.stop}
            onTogglePick={() => setPickingLocation((p) => !p)}
            onClearManual={() => setManualPosition(null)}
          />
          <hr className="my-4 border-slate-200" />
          <DestinationList
            state={destinations}
            selectedId={selectedId}
            onSelect={(id) => setSelectedId((current) => (current === id ? null : id))}
          />
        </aside>

        <main className="relative order-1 min-h-0 flex-1 md:order-2">
          <CampusMap
            userPosition={position}
            pickingLocation={pickingLocation}
            onPickLocation={pickLocation}
            recenterToken={recenterToken}
            destinations={destinations.items}
            selectedId={selectedId}
            onSelectDestination={setSelectedId}
          />
          <div className="absolute bottom-8 right-3">
            <RecenterButton hasPosition={position !== null} onRecenter={() => setRecenterToken((t) => t + 1)} />
          </div>
        </main>
      </div>
    </div>
  );
}
