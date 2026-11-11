import { vi } from "vitest";

type Success = (pos: GeolocationPosition) => void;
type Failure = (err: GeolocationPositionError) => void;

/** Installs a controllable fake navigator.geolocation for tests. */
export function installFakeGeolocation() {
  let success: Success | null = null;
  let failure: Failure | null = null;
  const watchPosition = vi.fn((s: Success, f?: Failure) => {
    success = s;
    failure = f ?? null;
    return 42;
  });
  const clearWatch = vi.fn();

  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { watchPosition, clearWatch, getCurrentPosition: vi.fn() },
  });
  Object.defineProperty(window, "isSecureContext", { configurable: true, value: true });

  return {
    watchPosition,
    clearWatch,
    emit(latitude: number, longitude: number, accuracy = 10) {
      success?.({
        coords: { latitude, longitude, accuracy } as GeolocationCoordinates,
        timestamp: 1_000,
      } as GeolocationPosition);
    },
    fail(code: 1 | 2 | 3) {
      failure?.({ code, message: "fake" } as GeolocationPositionError);
    },
  };
}
