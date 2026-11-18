import { describe, expect, it } from "vitest";

import { circlePolygon, distanceMeters } from "./geo";

const center = { latitude: 43.21, longitude: -77.95 };

describe("circlePolygon", () => {
  it("produces a closed ring whose points are ~radius from the center", () => {
    const ring = circlePolygon(center, 50, 32).geometry.coordinates[0];
    expect(ring).toHaveLength(33);
    expect(ring[0]).toEqual(ring[ring.length - 1]);
    for (const [lng, lat] of ring) {
      expect(distanceMeters(center, { latitude: lat, longitude: lng })).toBeCloseTo(50, 0);
    }
  });
});

describe("distanceMeters", () => {
  it("is zero for the same point", () => {
    expect(distanceMeters(center, center)).toBe(0);
  });

  it("matches ~111.2 km per degree of latitude", () => {
    const d = distanceMeters({ latitude: 0, longitude: 0 }, { latitude: 1, longitude: 0 });
    expect(d).toBeGreaterThan(111_000);
    expect(d).toBeLessThan(111_400);
  });
});
