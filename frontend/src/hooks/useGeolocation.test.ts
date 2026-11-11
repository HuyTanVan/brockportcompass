import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { installFakeGeolocation } from "../test/fakeGeolocation";
import { useGeolocation } from "./useGeolocation";

describe("useGeolocation", () => {
  let geo: ReturnType<typeof installFakeGeolocation>;

  beforeEach(() => {
    geo = installFakeGeolocation();
  });

  it("does not request location until start() is called", () => {
    const { result } = renderHook(() => useGeolocation());
    expect(result.current.status).toBe("idle");
    expect(geo.watchPosition).not.toHaveBeenCalled();
  });

  it("tracks position updates after start()", () => {
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    expect(result.current.status).toBe("requesting");

    act(() => geo.emit(43.21, -77.95, 12));
    expect(result.current.status).toBe("tracking");
    expect(result.current.position).toMatchObject({
      latitude: 43.21,
      longitude: -77.95,
      accuracyMeters: 12,
      source: "gps",
    });

    act(() => geo.emit(43.22, -77.96));
    expect(result.current.position?.latitude).toBe(43.22);
  });

  it("reports permission denied and stops watching", () => {
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    act(() => geo.fail(1));
    expect(result.current.status).toBe("error");
    expect(result.current.error).toBe("permission_denied");
    expect(geo.clearWatch).toHaveBeenCalledWith(42);
  });

  it("ignores a timeout once a fix exists", () => {
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    act(() => geo.emit(43.21, -77.95));
    act(() => geo.fail(3));
    expect(result.current.status).toBe("tracking");
    expect(result.current.error).toBeNull();
  });

  it("reports a timeout before the first fix", () => {
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    act(() => geo.fail(3));
    expect(result.current.error).toBe("timeout");
  });

  it("stop() clears the watch and the position", () => {
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    act(() => geo.emit(43.21, -77.95));
    act(() => result.current.stop());
    expect(geo.clearWatch).toHaveBeenCalledWith(42);
    expect(result.current.status).toBe("idle");
    expect(result.current.position).toBeNull();
  });

  it("clears the watch on unmount", () => {
    const { result, unmount } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    unmount();
    expect(geo.clearWatch).toHaveBeenCalledWith(42);
  });

  it("reports an insecure context without calling the API", () => {
    Object.defineProperty(window, "isSecureContext", { configurable: true, value: false });
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.start());
    expect(result.current.error).toBe("insecure_context");
    expect(geo.watchPosition).not.toHaveBeenCalled();
  });
});
