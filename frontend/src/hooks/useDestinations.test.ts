import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Coordinates } from "../types/location";
import { useDestinations } from "./useDestinations";

// Synthetic API payloads — not real destinations.
const item = { id: "1", name: "Synthetic Place", category: "food", latitude: 0, longitude: 0 };

function okJson(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
}

describe("useDestinations", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn((url: string) =>
      Promise.resolve(
        url.includes("/nearby")
          ? okJson({ items: [{ ...item, distance_meters: 42 }], radius_meters: 2000 })
          : okJson({ items: [item], total: 1 }),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => vi.unstubAllGlobals());

  it("lists all destinations when there is no origin", async () => {
    const { result } = renderHook(() => useDestinations(null));
    await waitFor(() => expect(result.current.status).toBe("loaded"));
    expect(result.current).toMatchObject({ mode: "all", items: [item] });
    expect(fetchMock.mock.calls[0][0]).toContain("/locations?limit=");
  });

  it("does not fetch when disabled", async () => {
    renderHook(() => useDestinations(null, false));
    await new Promise((r) => setTimeout(r, 20));
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("queries nearby when an origin is given, ignoring small movements", async () => {
    const start: Coordinates = { latitude: 43.2, longitude: -77.95 };
    const { result, rerender } = renderHook(({ origin }) => useDestinations(origin), {
      initialProps: { origin: start },
    });
    await waitFor(() => expect(result.current.status).toBe("loaded"));
    expect(result.current).toMatchObject({ mode: "nearby" });
    expect(fetchMock.mock.calls[0][0]).toContain("/locations/nearby?latitude=43.200000&longitude=-77.950000");

    // ~11 m move: below the refetch threshold.
    rerender({ origin: { latitude: 43.2001, longitude: -77.95 } });
    await new Promise((r) => setTimeout(r, 20));
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // ~111 m move: refetch.
    rerender({ origin: { latitude: 43.201, longitude: -77.95 } });
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  });

  it("reports errors", async () => {
    fetchMock.mockResolvedValueOnce(new Response("boom", { status: 500 }));
    const { result } = renderHook(() => useDestinations(null));
    await waitFor(() => expect(result.current.status).toBe("error"));
  });
});
