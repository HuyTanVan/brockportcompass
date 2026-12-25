import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { getNearbyLocations } from "./services/api";
import { installFakeGeolocation } from "./test/fakeGeolocation";

// The real map needs WebGL.
vi.mock("./components/Map/CampusMap", () => ({ default: () => null }));
vi.mock("./services/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./services/api")>()),
  getHealth: vi.fn(async () => ({ status: "ok", environment: "test", database: "ok", postgis_version: null })),
  listLocations: vi.fn(async () => ({ items: [], total: 0 })),
  getNearbyLocations: vi.fn(async () => ({ items: [], radius_meters: 2000 })),
}));

describe("campus range check", () => {
  let geo: ReturnType<typeof installFakeGeolocation>;

  beforeEach(() => {
    vi.clearAllMocks();
    geo = installFakeGeolocation();
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Use my location" }));
  });
  afterEach(cleanup);

  it("accepts a location on campus", async () => {
    await act(async () => geo.emit(43.2097, -77.9519));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.getByText("Tracking your location.")).toBeTruthy();
    expect(getNearbyLocations).toHaveBeenCalled();
  });

  it("rejects a location outside the range and offers the map", async () => {
    await act(async () => geo.emit(43.1566, -77.6088)); // Rochester
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect(geo.clearWatch).toHaveBeenCalled();
    expect(getNearbyLocations).not.toHaveBeenCalled();

    const dialog = screen.getByRole("alertdialog");
    fireEvent.click([...dialog.querySelectorAll("button")].find((b) => b.textContent === "Pick on map")!);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.getByText("Tap anywhere on the map to set your spot.")).toBeTruthy();
  });

  it("shows the popup when a tracked user leaves the range", async () => {
    await act(async () => geo.emit(43.2097, -77.9519));
    await act(async () => geo.emit(43.1566, -77.6088));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Use my location" })).toBeTruthy();
  });
});
