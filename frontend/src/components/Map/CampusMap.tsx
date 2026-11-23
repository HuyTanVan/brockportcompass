import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";

import type { Destination } from "../../types/destination";
import type { WalkingRoute } from "../../types/route";

/** What the map needs to draw a destination; full Destination records and chat recommendations both fit. */
export type MapPoint = Pick<Destination, "id" | "name" | "category" | "latitude" | "longitude">;
import type { Coordinates, UserPosition } from "../../types/location";
import { circlePolygon } from "./geo";
import { CAMPUS_CENTER, CAMPUS_ZOOM, MAP_STYLE_URL, USER_ZOOM } from "./mapConfig";
import { routeFeatureCollection } from "./routeGeoJson";

const ACCURACY_SOURCE = "user-accuracy";
const ROUTE_SOURCE = "walking-route";
const DEST_SOURCE = "destinations";
const DEST_LAYER = "destinations-circle";
const ROUTE_LAYER = "walking-route-line";
const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

interface CampusMapProps {
  userPosition: UserPosition | null;
  /** When true, clicking the map sets a manual location. */
  pickingLocation: boolean;
  onPickLocation: (coords: Coordinates) => void;
  /** Increment to recenter the map on the user's position (or campus if none). */
  recenterToken: number;
  destinations: MapPoint[];
  selectedId: string | null;
  onSelectDestination: (id: string) => void;
  route: WalkingRoute | null;
}

function destinationsGeoJson(destinations: MapPoint[], selectedId: string | null): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: destinations.map((d) => ({
      type: "Feature",
      id: d.id,
      properties: { id: d.id, name: d.name, category: d.category, selected: d.id === selectedId },
      geometry: { type: "Point", coordinates: [d.longitude, d.latitude] },
    })),
  };
}

/** Runs fn now if the map's sources are ready, otherwise once the style loads. */
function whenReady(map: maplibregl.Map, sourceId: string, fn: () => void): void {
  if (map.getSource(sourceId)) fn();
  else map.once("load", fn);
}

function markerElement(source: UserPosition["source"]): HTMLElement {
  const el = document.createElement("div");
  el.className =
    source === "gps"
      ? "h-4 w-4 rounded-full border-2 border-white bg-blue-600 shadow-md"
      : "h-5 w-5 rounded-full border-2 border-white bg-orange-500 shadow-md";
  el.setAttribute("role", "img");
  el.setAttribute("aria-label", source === "gps" ? "Your current location" : "Your chosen location");
  return el;
}

export default function CampusMap({
  userPosition,
  pickingLocation,
  onPickLocation,
  recenterToken,
  destinations,
  selectedId,
  onSelectDestination,
  route,
}: CampusMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const onSelectRef = useRef(onSelectDestination);
  onSelectRef.current = onSelectDestination;
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<{ marker: maplibregl.Marker; source: UserPosition["source"] } | null>(null);
  const hadPositionRef = useRef(false);
  const onPickRef = useRef(onPickLocation);
  const pickingRef = useRef(pickingLocation);
  const [loadError, setLoadError] = useState<string | null>(null);

  onPickRef.current = onPickLocation;
  pickingRef.current = pickingLocation;

  // Create the map once.
  useEffect(() => {
    if (!containerRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: MAP_STYLE_URL,
      center: [CAMPUS_CENTER.longitude, CAMPUS_CENTER.latitude],
      zoom: CAMPUS_ZOOM,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "imperial" }), "bottom-left");

    map.on("load", () => {
      map.addSource(ACCURACY_SOURCE, { type: "geojson", data: EMPTY });
      map.addLayer({
        id: "user-accuracy-fill",
        type: "fill",
        source: ACCURACY_SOURCE,
        paint: { "fill-color": "#2563eb", "fill-opacity": 0.12 },
      });
      map.addLayer({
        id: "user-accuracy-line",
        type: "line",
        source: ACCURACY_SOURCE,
        paint: { "line-color": "#2563eb", "line-opacity": 0.4, "line-width": 1 },
      });

      map.addSource(ROUTE_SOURCE, { type: "geojson", data: EMPTY });
      map.addLayer({
        id: ROUTE_LAYER,
        type: "line",
        source: ROUTE_SOURCE,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#00533e", "line-opacity": 0.9, "line-width": 5 },
      });

      map.addSource(DEST_SOURCE, { type: "geojson", data: EMPTY });
      map.addLayer({
        id: DEST_LAYER,
        type: "circle",
        source: DEST_SOURCE,
        paint: {
          "circle-radius": ["case", ["get", "selected"], 10, 7],
          "circle-color": [
            "match",
            ["get", "category"],
            "library", "#7c3aed",
            "service", "#2563eb",
            "recreation", "#ea580c",
            "campus_building", "#00533e",
            "residence", "#64748b",
            "#dc2626", // food and anything else
          ],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": ["case", ["get", "selected"], 3, 2],
        },
      });
    });
    map.on("click", DEST_LAYER, (e) => {
      const id = e.features?.[0]?.properties?.id;
      if (!pickingRef.current && typeof id === "string") onSelectRef.current(id);
    });
    map.on("mouseenter", DEST_LAYER, () => {
      if (!pickingRef.current) map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", DEST_LAYER, () => {
      if (!pickingRef.current) map.getCanvas().style.cursor = "";
    });
    map.on("error", (e) => {
      // Style/tile failures surface here; keep the app usable and say so.
      if (!map.isStyleLoaded()) setLoadError(e.error?.message ?? "Map failed to load");
    });
    map.on("click", (e) => {
      if (pickingRef.current) {
        onPickRef.current({ latitude: e.lngLat.lat, longitude: e.lngLat.lng });
      }
    });

    mapRef.current = map;
    return () => {
      popupRef.current?.remove();
      popupRef.current = null;
      markerRef.current?.marker.remove();
      markerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Crosshair cursor while picking.
  useEffect(() => {
    const canvas = mapRef.current?.getCanvas();
    if (canvas) canvas.style.cursor = pickingLocation ? "crosshair" : "";
  }, [pickingLocation]);

  // Sync the user marker and accuracy circle.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (!userPosition) {
      markerRef.current?.marker.remove();
      markerRef.current = null;
      hadPositionRef.current = false;
    } else {
      const lngLat: [number, number] = [userPosition.longitude, userPosition.latitude];
      if (!markerRef.current || markerRef.current.source !== userPosition.source) {
        markerRef.current?.marker.remove();
        markerRef.current = {
          marker: new maplibregl.Marker({ element: markerElement(userPosition.source) })
            .setLngLat(lngLat)
            .addTo(map),
          source: userPosition.source,
        };
      } else {
        markerRef.current.marker.setLngLat(lngLat);
      }
      // Fly to the first fix only; later updates just move the marker.
      if (!hadPositionRef.current) {
        map.flyTo({ center: lngLat, zoom: Math.max(map.getZoom(), USER_ZOOM) });
        hadPositionRef.current = true;
      }
    }

    const accuracy: GeoJSON.FeatureCollection =
      userPosition?.accuracyMeters != null
        ? { type: "FeatureCollection", features: [circlePolygon(userPosition, userPosition.accuracyMeters)] }
        : EMPTY;
    whenReady(map, ACCURACY_SOURCE, () =>
      (map.getSource(ACCURACY_SOURCE) as maplibregl.GeoJSONSource | undefined)?.setData(accuracy),
    );
  }, [userPosition]);

  // Sync destination markers.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const data = destinationsGeoJson(destinations, selectedId);
    whenReady(map, DEST_SOURCE, () =>
      (map.getSource(DEST_SOURCE) as maplibregl.GeoJSONSource | undefined)?.setData(data),
    );
  }, [destinations, selectedId]);

  // Draw the A* route above the map and fit the camera to its full geometry.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const data = routeFeatureCollection(route);
    whenReady(map, ROUTE_SOURCE, () => {
      (map.getSource(ROUTE_SOURCE) as maplibregl.GeoJSONSource | undefined)?.setData(data);
      if (!route || route.geometry.coordinates.length === 0) return;

      const [first, ...rest] = route.geometry.coordinates;
      if (!first) return;
      const bounds = new maplibregl.LngLatBounds(first, first);
      for (const coordinate of rest) bounds.extend(coordinate);
      map.fitBounds(bounds, { padding: 48, maxZoom: 18 });
    });
  }, [route]);

  // Show the selected destination: fly to it and open a popup with its name.
  useEffect(() => {
    const map = mapRef.current;
    popupRef.current?.remove();
    popupRef.current = null;
    const selected = destinations.find((d) => d.id === selectedId);
    if (!map || !selected) return;

    const lngLat: [number, number] = [selected.longitude, selected.latitude];
    const content = document.createElement("div");
    content.className = "text-sm font-medium";
    content.textContent = selected.name; // textContent: never inject source data as HTML
    popupRef.current = new maplibregl.Popup({ offset: 12, closeButton: false })
      .setLngLat(lngLat)
      .setDOMContent(content)
      .addTo(map);
    map.easeTo({ center: lngLat, zoom: Math.max(map.getZoom(), 16) });
    // Only when the selection changes, not on every destination refresh.
  }, [selectedId]);

  // Recenter on request.
  useEffect(() => {
    if (recenterToken === 0) return;
    const map = mapRef.current;
    if (!map) return;
    if (userPosition) {
      map.flyTo({ center: [userPosition.longitude, userPosition.latitude], zoom: USER_ZOOM });
    } else {
      map.flyTo({ center: [CAMPUS_CENTER.longitude, CAMPUS_CENTER.latitude], zoom: CAMPUS_ZOOM });
    }
    // Intentionally only depends on recenterToken: react to explicit requests, not position changes.
  }, [recenterToken]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" aria-label="Campus map" />
      {pickingLocation && (
        <div className="pointer-events-none absolute left-1/2 top-3 -translate-x-1/2 rounded-full bg-orange-500 px-4 py-1.5 text-sm font-medium text-white shadow">
          Tap the map to set your location
        </div>
      )}
      {loadError && (
        <div className="absolute inset-x-3 top-3 rounded-md bg-red-50 p-3 text-sm text-red-700 shadow">
          The map could not be loaded ({loadError}). Location features still work.
        </div>
      )}
    </div>
  );
}
