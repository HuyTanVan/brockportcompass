import { useCallback, useEffect, useMemo, useState } from "react";

import ChatPanel from "./components/Chat/ChatPanel";
import EventList from "./components/Events/EventList";
import LocationPanel from "./components/LocationPermission/LocationPanel";
import OutOfRangeDialog from "./components/LocationPermission/OutOfRangeDialog";
import CampusMap, { type MapPoint } from "./components/Map/CampusMap";
import { isInCampusRange } from "./components/Map/mapConfig";
import MenuCalendar from "./components/MenuCalendar/MenuCalendar";
import RecenterButton from "./components/NavigationControls/RecenterButton";
import DestinationList from "./components/RecommendationCard/DestinationList";
import { CalendarIcon, SparkleIcon, PinIcon } from "./components/icons";
import StatusBadge from "./components/StatusBadge";
import { useChat } from "./hooks/useChat";
import { useDestinations } from "./hooks/useDestinations";
import { useGeolocation } from "./hooks/useGeolocation";
import { useRoute } from "./hooks/useRoute";
import type { Coordinates, UserPosition } from "./types/location";

export default function App() {
  const gps = useGeolocation();
  const [manualPosition, setManualPosition] = useState<UserPosition | null>(null);
  const [pickingLocation, setPickingLocation] = useState(false);
  const [recenterToken, setRecenterToken] = useState(0);
  const [menuListRefreshToken, setMenuListRefreshToken] = useState(0);

  // GPS wins while it's active; otherwise fall back to a manually picked spot.
  // A GPS position outside the campus range is never used.
  const gpsOutOfRange = gps.position !== null && !isInCampusRange(gps.position);
  const position = gpsOutOfRange ? null : gps.position ?? manualPosition;
  const [outOfRangeOpen, setOutOfRangeOpen] = useState(false);
  const destinations = useDestinations(position);
  const allDestinations = useDestinations(null, position !== null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const route = useRoute(position);
  const chat = useChat();
  const [tab, setTab] = useState<"chat" | "nearby" | "events">("chat");
  const [menuCalendarLocationId, setMenuCalendarLocationId] = useState<string | null>(null);

  // Keep the sidebar's nearby query separate from the complete set of map markers.
  const chatPoints = useMemo<MapPoint[]>(
    () => chat.latestRecommendations.map((r) => ({ ...r, id: r.location_id })),
    [chat.latestRecommendations],
  );
  const showChatPoints = tab === "chat";
  const mapPoints = useMemo(() => {
    const points: MapPoint[] = [
      ...(position && allDestinations.status === "loaded" ? allDestinations.items : destinations.items),
    ];
    for (const point of showChatPoints ? chatPoints : []) {
      const index = points.findIndex((destination) => destination.id === point.id);
      if (index === -1) points.push(point);
      else points[index] = point;
    }
    return points;
  }, [allDestinations.items, allDestinations.status, destinations.items, position, showChatPoints, chatPoints]);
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

  // Stop sharing and tell the user as soon as the device is outside the campus range.
  useEffect(() => {
    if (!gpsOutOfRange) return;
    route.clear();
    gps.stop();
    setOutOfRangeOpen(true);
  }, [gpsOutOfRange, gps.stop, route.clear]);
  const closeOutOfRange = useCallback(() => setOutOfRangeOpen(false), []);

  const useGps = useCallback(() => {
    route.resetOrigin();
    setPickingLocation(false);
    setManualPosition(null);
    gps.start();
  }, [gps, route.resetOrigin]);

  const pickLocation = useCallback(
    (coords: Coordinates) => {
      route.resetOrigin();
      gps.stop();
      setManualPosition({ ...coords, source: "manual", accuracyMeters: null, timestamp: Date.now() });
      setPickingLocation(false);
    },
    [gps, route.resetOrigin],
  );

  return (
    <div className="flex h-dvh flex-col bg-slate-100 font-sans text-slate-900">
      <header className="relative z-20 flex items-center justify-between bg-gradient-to-r from-brand-800 via-brand-700 to-brand-600 px-4 py-3 text-white shadow-md">
        <div className="flex items-center gap-3">
          <span
            aria-hidden="true"
            className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gold-400 text-lg font-extrabold text-brand-900 shadow-sm ring-2 ring-white/30"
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
            className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1.5 text-sm font-medium text-white ring-1 ring-white/25 transition hover:bg-white/20 active:scale-95"
            aria-haspopup="dialog"
            onClick={() => setMenuCalendarLocationId("")}
          >
            <CalendarIcon />
            <span className="hidden sm:inline">Weekly menu</span>
            <span className="sm:hidden">Menus</span>
          </button>
          <StatusBadge />
        </div>
        <span aria-hidden="true" className="absolute inset-x-0 bottom-0 h-0.5 bg-gold-400" />
      </header>

      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <aside className="scroll-thin relative z-10 order-2 max-h-[45dvh] space-y-4 overflow-y-auto border-t border-slate-200 bg-gradient-to-b from-brand-50/70 to-white p-4 shadow-[4px_0_16px_-6px_rgba(0,0,0,0.15)] md:order-1 md:max-h-none md:w-[26rem] md:border-r md:border-t-0">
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
          <div role="tablist" aria-label="Sidebar" className="flex gap-1 rounded-full bg-white p-1 text-sm shadow-sm ring-1 ring-slate-200">
            {(["chat", "nearby", "events"] as const).map((t) => (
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
                className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-full px-2 py-2 font-medium transition ${tab === t ? "bg-brand-700 text-white shadow" : "text-brand-800 hover:bg-brand-50"}`}
              >
                {t === "chat" ? <SparkleIcon /> : t === "nearby" ? <PinIcon /> : <CalendarIcon />}
                <span>{t === "chat" ? "Chat" : t === "nearby" ? "Nearby" : "Events"}</span>
              </button>
            ))}
          </div>
          <div role="tabpanel" id="panel-chat" aria-labelledby="tab-chat" hidden={tab !== "chat"}>
            <ChatPanel chat={chat} location={position} selectedId={selectedId} onSelect={toggleSelected} />
          </div>
          <div role="tabpanel" id="panel-nearby" aria-labelledby="tab-nearby" hidden={tab !== "nearby"}>
            <DestinationList state={destinations} selectedId={selectedId} onSelect={toggleSelected} />
          </div>
          <div role="tabpanel" id="panel-events" aria-labelledby="tab-events" hidden={tab !== "events"}>
            {tab === "events" && <EventList onShowOnMap={selectDestination} />}
          </div>
        </aside>

        <main className="relative order-1 min-h-0 flex-1 md:order-2">
          <CampusMap
            userPosition={position}
            pickingLocation={pickingLocation}
            onPickLocation={pickLocation}
            recenterToken={recenterToken}
            menuListRefreshToken={menuListRefreshToken}
            destinations={mapPoints}
            destinationLoadError={
              position && allDestinations.status === "error" ? allDestinations.message : null
            }
            selectedId={selectedId}
            onSelectDestination={selectDestination}
            onOpenMenu={setMenuCalendarLocationId}
            origin={position}
            routeState={route.state}
            onFindRoute={(destinationId) => {
              if (position) route.findRoute(destinationId, position);
            }}
            onClearRoute={route.clear}
            route={route.state.status === "loaded" ? route.state.route : null}
            onClearSelection={() => {
              route.clear();
              setSelectedId(null);
            }}
          />
          <div className="absolute bottom-8 right-3">
            <RecenterButton hasPosition={position !== null} onRecenter={() => setRecenterToken((t) => t + 1)} />
          </div>
        </main>
      </div>
      {menuCalendarLocationId !== null && (
        <MenuCalendar
          initialLocationId={menuCalendarLocationId || undefined}
          onClose={() => {
            setMenuCalendarLocationId(null);
            setMenuListRefreshToken((token) => token + 1);
          }}
        />
      )}
      {outOfRangeOpen && (
        <OutOfRangeDialog
          onPickOnMap={() => {
            closeOutOfRange();
            setPickingLocation(true);
          }}
          onClose={closeOutOfRange}
        />
      )}
    </div>
  );
}
