import { useCallback, useMemo, useState } from "react";

import ChatPanel from "./components/Chat/ChatPanel";

import LocationPanel from "./components/LocationPermission/LocationPanel";
import CampusMap, { type MapPoint } from "./components/Map/CampusMap";
import RecenterButton from "./components/NavigationControls/RecenterButton";
import DestinationList from "./components/RecommendationCard/DestinationList";
import StatusBadge from "./components/StatusBadge";
import { useChat } from "./hooks/useChat";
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
  const chat = useChat();
  const [tab, setTab] = useState<"chat" | "nearby">("chat");

  // On the chat tab the map shows the latest recommendations; otherwise (or before any) the nearby places.
  const chatPoints = useMemo<MapPoint[]>(
    () => chat.latestRecommendations.map((r) => ({ ...r, id: r.location_id })),
    [chat.latestRecommendations],
  );
  const mapPoints: MapPoint[] = tab === "chat" && chatPoints.length > 0 ? chatPoints : destinations.items;
  const toggleSelected = (id: string) => setSelectedId((current) => (current === id ? null : id));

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
        <aside className="order-2 max-h-[45dvh] overflow-y-auto border-t border-slate-200 bg-white p-4 md:order-1 md:max-h-none md:w-96 md:border-r md:border-t-0">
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
          <div role="tablist" aria-label="Sidebar" className="mb-3 flex gap-1 rounded-md bg-slate-100 p-1 text-sm">
            {(["chat", "nearby"] as const).map((t) => (
              <button
                key={t}
                type="button"
                role="tab"
                id={`tab-${t}`}
                aria-selected={tab === t}
                aria-controls={`panel-${t}`}
                onClick={() => {
                  setTab(t);
                  setSelectedId(null);
                }}
                className={`flex-1 rounded px-2 py-1 ${tab === t ? "bg-white font-medium shadow-sm" : "text-slate-600"}`}
              >
                {t === "chat" ? "Chat" : "Nearby"}
              </button>
            ))}
          </div>
          <div role="tabpanel" id="panel-chat" aria-labelledby="tab-chat" hidden={tab !== "chat"}>
            <ChatPanel chat={chat} location={position} selectedId={selectedId} onSelect={toggleSelected} />
          </div>
          <div role="tabpanel" id="panel-nearby" aria-labelledby="tab-nearby" hidden={tab !== "nearby"}>
            <DestinationList state={destinations} selectedId={selectedId} onSelect={toggleSelected} />
          </div>
        </aside>

        <main className="relative order-1 min-h-0 flex-1 md:order-2">
          <CampusMap
            userPosition={position}
            pickingLocation={pickingLocation}
            onPickLocation={pickLocation}
            recenterToken={recenterToken}
            destinations={mapPoints}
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
