import type { WalkingRoute } from "../../types/route";

export function routeFeatureCollection(
  route: WalkingRoute | null,
): GeoJSON.FeatureCollection<GeoJSON.LineString> {
  return {
    type: "FeatureCollection",
    features: route
      ? [
          {
            type: "Feature",
            properties: {},
            geometry: route.geometry,
          },
        ]
      : [],
  };
}
