import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";

import type { Coordinates, UserPosition } from "../../types/location";
import { circlePolygon } from "./geo";
import { CAMPUS_CENTER, CAMPUS_ZOOM, MAP_STYLE_URL, USER_ZOOM } from "./mapConfig";

const ACCURACY_SOURCE = "user-accuracy";
const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

interface CampusMapProps {
  userPosition: UserPosition | null;
  /** When true, clicking the map sets a manual location. */
  pickingLocation: boolean;
  onPickLocation: (coords: Coordinates) => void;
  /** Increment to recenter the map on the user's position (or campus if none). */
  recenterToken: number;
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
}: CampusMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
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
    const applyAccuracy = () =>
      (map.getSource(ACCURACY_SOURCE) as maplibregl.GeoJSONSource | undefined)?.setData(accuracy);
    if (map.getSource(ACCURACY_SOURCE)) applyAccuracy();
    else map.once("load", applyAccuracy);
  }, [userPosition]);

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
