import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useRoute } from "./useRoute";

const ORIGIN = { latitude: 43.2097, longitude: -77.9519 };
const ROUTE = {
  destination_id: "destination-1",
  geometry: { type: "LineString" as const, coordinates: [[-77.9519, 43.2097], [-77.9518, 43.2098]] as [number, number][] },
  distance_meters: 15,
  explored_nodes: 3,
  origin_snap_distance_meters: 2,
  destination_snap_distance_meters: 8,
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("useRoute", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn(() => Promise.resolve(json(ROUTE)));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => vi.unstubAllGlobals());

  it("requests a route from the current origin to the selected destination", async () => {
    const { result } = renderHook(() => useRoute());

    act(() => result.current.findRoute("destination-1", ORIGIN));
    expect(result.current.state.status).toBe("loading");
    await waitFor(() => expect(result.current.state.status).toBe("loaded"));

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/routes"),
      expect.objectContaining({ method: "POST" }),
    );
    const body = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(body).toEqual({ destination_id: "destination-1", origin: ORIGIN });
    expect(result.current.state).toMatchObject({ status: "loaded", route: ROUTE, origin: ORIGIN });
  });

  it("automatically requests an updated route after moving at least 75 meters", async () => {
    const { result, rerender } = renderHook(
      ({ position }) => useRoute(position),
      { initialProps: { position: ORIGIN } },
    );

    act(() => result.current.findRoute("destination-1", ORIGIN));
    await waitFor(() => expect(result.current.state.status).toBe("loaded"));
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const smallMove = { latitude: ORIGIN.latitude + 0.0003, longitude: ORIGIN.longitude };
    rerender({ position: smallMove });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const moved = { latitude: ORIGIN.latitude + 0.0008, longitude: ORIGIN.longitude };
    rerender({ position: moved });
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    const body = JSON.parse(fetchMock.mock.calls[1][1].body as string);
    expect(body).toEqual({ destination_id: "destination-1", origin: moved });
    expect(result.current.state).toMatchObject({ status: "loaded", origin: moved });
  });

  it("recalculates after the route origin is reset", async () => {
    const { result, rerender } = renderHook(
      ({ position }) => useRoute(position),
      { initialProps: { position: ORIGIN } },
    );
    act(() => result.current.findRoute("destination-1", ORIGIN));
    await waitFor(() => expect(result.current.state.status).toBe("loaded"));

    const newOrigin = { latitude: ORIGIN.latitude + 0.0001, longitude: ORIGIN.longitude };
    rerender({ position: newOrigin });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    act(() => result.current.resetOrigin());
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));

    const body = JSON.parse(fetchMock.mock.calls[1][1].body as string);
    expect(body).toEqual({ destination_id: "destination-1", origin: newOrigin });
  });

  it("shows the backend's no-route detail", async () => {
    fetchMock.mockResolvedValueOnce(json({ detail: "No walking route exists on the campus graph" }, 404));
    const { result } = renderHook(() => useRoute());

    act(() => result.current.findRoute("destination-1", ORIGIN));
    await waitFor(() => expect(result.current.state.status).toBe("error"));

    expect(result.current.state).toEqual({
      status: "error",
      message: "No walking route exists on the campus graph",
    });
  });

  it("aborts pending route requests when cleared", () => {
    let requestSignal: AbortSignal | undefined;
    fetchMock.mockImplementation((_url: string, init: RequestInit) => {
      requestSignal = init.signal ?? undefined;
      return new Promise<Response>(() => {});
    });
    const { result, rerender } = renderHook(({ position }) => useRoute(position), {
      initialProps: { position: ORIGIN },
    });

    act(() => result.current.findRoute("destination-1", ORIGIN));
    act(() => result.current.clear());
    rerender({ position: { latitude: ORIGIN.latitude + 0.001, longitude: ORIGIN.longitude } });

    expect(requestSignal?.aborted).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(result.current.state).toEqual({ status: "idle" });
  });
});
