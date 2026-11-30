import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { RouteState } from "../../hooks/useRoute";
import RoutePanel from "./RoutePanel";

const destination = { id: "destination-1", name: "Synthetic Library" };

describe("RoutePanel", () => {
  it("requires a current location before requesting a route", () => {
    render(
      <RoutePanel
        destination={destination}
        origin={null}
        state={{ status: "idle" }}
        onFindRoute={vi.fn()}
        onClearRoute={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Find route" }).hasAttribute("disabled")).toBe(true);
    expect(screen.getByText(/pick a spot on the map/i)).toBeTruthy();
  });

  it("shows route details and can clear the route", () => {
    const onClearRoute = vi.fn();
    const state: RouteState = {
      status: "loaded",
      origin: { latitude: 43.2, longitude: -77.9 },
      route: {
        destination_id: destination.id,
        geometry: { type: "LineString", coordinates: [[-77.9, 43.2], [-77.89, 43.21]] },
        distance_meters: 1250,
        explored_nodes: 18,
        origin_snap_distance_meters: 12,
        destination_snap_distance_meters: 31,
      },
    };

    render(
      <RoutePanel
        destination={destination}
        origin={{ latitude: 43.2, longitude: -77.9 }}
        state={state}
        onFindRoute={vi.fn()}
        onClearRoute={onClearRoute}
      />,
    );

    expect(screen.getByText(/A\* walking route · 1\.3 km/)).toBeTruthy();
    expect(screen.getByText(/Explored 18 nodes/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear route" }));
    expect(onClearRoute).toHaveBeenCalledOnce();
  });

  it("shows backend route errors", () => {
    render(
      <RoutePanel
        destination={destination}
        origin={{ latitude: 43.2, longitude: -77.9 }}
        state={{ status: "error", message: "No walking route exists" }}
        onFindRoute={vi.fn()}
        onClearRoute={vi.fn()}
      />,
    );

    expect(screen.getByRole("alert").textContent).toBe("No walking route exists");
  });
});
