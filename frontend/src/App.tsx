import { useCallback, useEffect, useMemo, useState } from "react";

import ChatPanel from "./components/Chat/ChatPanel";
import DebugFiltersPanel from "./components/DebugFilters/DebugFiltersPanel";

import LocationPanel from "./components/LocationPermission/LocationPanel";
import CampusMap, { type MapPoint } from "./components/Map/CampusMap";
import MenuCalendar from "./components/MenuCalendar/MenuCalendar";
import { distanceMeters } from "./components/Map/geo";
import RecenterButton from "./components/NavigationControls/RecenterButton";
import RoutePanel from "./components/NavigationControls/RoutePanel";
import DestinationList from "./components/RecommendationCard/DestinationList";
import StatusBadge from "./components/StatusBadge";
import { useChat } from "./hooks/useChat";
import { useDestinations } from "./hooks/useDestinations";
import { useGeolocation } from "./hooks/useGeolocation";
import { useRoute } from "./hooks/useRoute";
import type { Coordinates, UserPosition } from "./types/location";
import type { RecommendationResponse } from "./types/recommendation";

export default function App() {
  const gps = useGeolocation();
  const [manualPosition, setManualPosition] = useState<UserPosition | null>(null);
  const [pickingLocation, setPickingLocation] = useState(false);
  const [recenterToken, setRecenterToken] = useState(0);

  // GPS wins while it's active; otherwise fall back to a manually picked spot.
  const position = gps.position ?? manualPosition;
  const destinations = useDestinations(position);
  const allDestinations = useDestinations(null, position !== null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const route = useRoute();
  const chat = useChat();
  const [tab, setTab] = useState<"chat" | "nearby">("chat");
  const [menuCalendarOpen, setMenuCalendarOpen] = useState(false);
  const [debugOpen, setDebugOpen] = useState(false);
  const [debugResults, setDebugResults] = useState<RecommendationResponse | null>(null);

  // Keep the sidebar's nearby query separate from the complete set of map markers.
  const chatPoints = useMemo<MapPoint[]>(
    () => chat.latestRecommendations.map((r) => ({ ...r, id: r.location_id })),
    [chat.latestRecommendations],
  );
  const debugPoints = useMemo<MapPoint[]>(
    () => (debugResults?.recommendations ?? []).map((r) => ({ ...r, id: r.location_id })),
    [debugResults],
  );
  const recommendationPoints: MapPoint[] = debugOpen && debugResults
    ? debugPoints
    : tab === "chat" && chatPoints.length > 0 ? chatPoints : [];
  const mapPoints = useMemo(() => {
    const points: MapPoint[] = [
      ...(position && allDestinations.status === "loaded" ? allDestinations.items : destinations.items),
    ];
    for (const point of recommendationPoints) {
      const index = points.findIndex((destination) => destination.id === point.id);
      if (index === -1) points.push(point);
      else points[index] = point;
    }
    return points;
  }, [allDestinations.items, allDestinations.status, destinations.items, position, recommendationPoints]);
  const selectedDestination = mapPoints.find((point) => point.id === selectedId) ?? null;

  const toggleSelected = useCallback(
    (id: string) => {
      route.clear();
      setSelectedId((current) => (current === id ? null : id));
    },
    [route.clear],
  );
  const selectDestination = useCallback(
    (id: string) => {
      route.clear();
      setSelectedId(id);
    },
    [route.clear],
  );

  const routeOrigin = route.state.status === "loaded" ? route.state.origin : null;
  useEffect(() => {
    if (routeOrigin && (!position || distanceMeters(routeOrigin, position) >= 75)) route.clear();
  }, [position?.latitude, position?.longitude, routeOrigin?.latitude, routeOrigin?.longitude, route.clear]);

  const useGps = useCallback(() => {
    route.clear();
    setPickingLocation(false);
    setManualPosition(null);
    gps.start();
  }, [gps, route.clear]);

  const pickLocation = useCallback(
    (coords: Coordinates) => {
      route.clear();
      gps.stop();
      setManualPosition({ ...coords, source: "manual", accuracyMeters: null, timestamp: Date.now() });
      setPickingLocation(false);
    },
    [gps, route.clear],
  );

  return (
    <div className="flex h-dvh flex-col bg-slate-100 text-slate-900">
      <header className="relative flex items-center justify-between bg-brand-700 px-4 py-3 text-white shadow-md">
        <div className="flex items-center gap-3">
          <span
            aria-hidden="true"
            className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/10 text-lg font-extrabold text-gold-300 ring-1 ring-white/25"
          >
            B
          </span>
          <div>
            <h1 className="text-lg font-bold leading-tight tracking-tight">BrockportAI</h1>
            <p className="text-xs text-brand-100">Your Campus. Your AI. Your Way.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="rounded-lg bg-white/10 px-3 py-1.5 text-sm font-medium text-white ring-1 ring-white/25 transition hover:bg-white/20"
            onClick={() => {
              setDebugResults(null);
              setSelectedId(null);
              route.clear();
              setDebugOpen(true);
            }}
          >
            <span className="hidden sm:inline">Debug filters</span>
            <span className="sm:hidden">Debug</span>
          </button>
          <button
            type="button"
            className="rounded-lg bg-white/10 px-3 py-1.5 text-sm font-medium text-white ring-1 ring-white/25 transition hover:bg-white/20"
            aria-haspopup="dialog"
            onClick={() => setMenuCalendarOpen(true)}
          >
            <span className="hidden sm:inline">Menu calendar</span>
            <span className="sm:hidden">Menus</span>
          </button>
          <StatusBadge />
        </div>
        <span aria-hidden="true" className="absolute inset-x-0 bottom-0 h-0.5 bg-gold-400" />
      </header>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <aside className="scroll-thin order-2 max-h-[45dvh] overflow-y-auto border-t border-slate-200 bg-white p-4 shadow-[4px_0_12px_-6px_rgba(0,0,0,0.12)] md:order-1 md:max-h-none md:w-[26rem] md:border-r md:border-t-0">
          <LocationPanel
            gpsStatus={gps.status}
            gpsError={gps.error}
            position={position}
            pickingLocation={pickingLocation}
            onUseGps={useGps}
            onStopGps={() => {
              route.clear();
              gps.stop();
            }}
            onTogglePick={() => setPickingLocation((p) => !p)}
            onClearManual={() => {
              route.clear();
              setManualPosition(null);
            }}
          />
          <hr className="my-5 border-slate-200" />
          <div role="tablist" aria-label="Sidebar" className="mb-4 flex gap-1 rounded-xl bg-brand-50 p-1 text-sm ring-1 ring-brand-100">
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
                  route.clear();
                }}
                className={`flex-1 rounded-lg px-2 py-1.5 font-medium transition ${tab === t ? "bg-brand-700 text-white shadow-sm" : "text-brand-800 hover:bg-brand-100"}`}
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
            destinationLoadError={
              position && allDestinations.status === "error" ? allDestinations.message : null
            }
            selectedId={selectedId}
            onSelectDestination={selectDestination}
            route={route.state.status === "loaded" ? route.state.route : null}
            onClearSelection={() => {
              route.clear();
              setSelectedId(null);
            }}
          />
          {selectedDestination && (
            <div className="absolute bottom-8 left-3 right-16 z-10">
              <RoutePanel
                destination={selectedDestination}
                origin={position}
                state={route.state}
                onFindRoute={() => {
                  if (position) route.findRoute(selectedDestination.id, position);
                }}
                onClearRoute={route.clear}
              />
            </div>
          )}
          <div className="absolute bottom-8 right-3">
            <RecenterButton hasPosition={position !== null} onRecenter={() => setRecenterToken((t) => t + 1)} />
          </div>
        </main>
      </div>
      {menuCalendarOpen && <MenuCalendar onClose={() => setMenuCalendarOpen(false)} />}
      {debugOpen && (
        <DebugFiltersPanel
          location={position}
          selectedId={selectedId}
          onSelect={toggleSelected}
          onClose={() => setDebugOpen(false)}
          onResults={setDebugResults}
        />
      )}
    </div>
  );
}
