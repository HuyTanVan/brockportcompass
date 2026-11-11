export interface Coordinates {
  latitude: number;
  longitude: number;
}

/** Where the student's position came from. */
export type PositionSource = "gps" | "manual";

export interface UserPosition extends Coordinates {
  source: PositionSource;
  /** Accuracy radius in meters as reported by the device. Null for manual positions. */
  accuracyMeters: number | null;
  /** Epoch milliseconds when the position was obtained. */
  timestamp: number;
}

export type GeolocationErrorKind =
  | "permission_denied"
  | "position_unavailable"
  | "timeout"
  | "unsupported"
  | "insecure_context";

export type GeolocationStatus = "idle" | "requesting" | "tracking" | "error";
