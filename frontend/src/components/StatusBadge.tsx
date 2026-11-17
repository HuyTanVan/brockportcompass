import { useEffect, useState } from "react";

import { getHealth, type HealthResponse } from "../services/api";

type HealthState =
  | { kind: "loading" }
  | { kind: "loaded"; data: HealthResponse }
  | { kind: "error" };

/** Small indicator of backend + database health. */
export default function StatusBadge() {
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((data) => setHealth({ kind: "loaded", data }))
      .catch(() => {
        if (!controller.signal.aborted) setHealth({ kind: "error" });
      });
    return () => controller.abort();
  }, []);

  let dot = "bg-slate-400";
  let label = "Checking backend…";
  if (health.kind === "error") {
    dot = "bg-red-500";
    label = "Backend unreachable";
  } else if (health.kind === "loaded") {
    const ok = health.data.status === "ok";
    dot = ok ? "bg-green-500" : "bg-amber-500";
    label = ok ? "Backend online" : "Database unavailable";
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-xs text-white/90 ring-1 ring-white/20" role="status">
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden="true" />
      {label}
    </span>
  );
}
