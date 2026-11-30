import { describe, expect, it } from "vitest";

import type { WalkingRoute } from "../../types/route";
import { routeFeatureCollection } from "./routeGeoJson";

const route: WalkingRoute = {
  destination_id: "destination-1",
  geometry: {
    type: "LineString",
    coordinates: [
      [-77.9519, 43.2097],
      [-77.9518, 43.2098],
    ],
  },
  distance_meters: 15,
  explored_nodes: 3,
  origin_snap_distance_meters: 2,
  destination_snap_distance_meters: 8,
};

describe("routeFeatureCollection", () => {
  it("wraps route geometry as a GeoJSON feature", () => {
    expect(routeFeatureCollection(route)).toEqual({
      type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: route.geometry }],
    });
  });

  it("returns no features when there is no route", () => {
    expect(routeFeatureCollection(null)).toEqual({ type: "FeatureCollection", features: [] });
  });
});
