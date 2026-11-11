import { useEffect, useState } from "react";

import { getHealth, type HealthResponse } from "./services/api";

type HealthState =
  | { kind: "loading" }
  | { kind: "loaded"; data: HealthResponse }
  | { kind: "error"; message: string };

export default function App() {
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((data) => setHealth({ kind: "loaded", data }))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setHealth({ kind: "error", message: err instanceof Error ? err.message : String(err) });
      });
    return () => controller.abort();
  }, []);

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-12 text-slate-900">
      <div className="mx-auto max-w-xl">
        <h1 className="text-3xl font-bold">BrockportAI</h1>
        <p className="mt-1 text-slate-600">Your Campus. Your AI. Your Way.</p>

        <section className="mt-8 rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-semibold">System status</h2>
          {health.kind === "loading" && <p className="mt-2 text-slate-500">Checking backend…</p>}
          {health.kind === "error" && (
            <p className="mt-2 text-red-600">Backend unreachable: {health.message}</p>
          )}
          {health.kind === "loaded" && (
            <dl className="mt-3 grid grid-cols-2 gap-y-2 text-sm">
              <dt className="text-slate-500">API</dt>
              <dd className={health.data.status === "ok" ? "text-green-700" : "text-amber-700"}>
                {health.data.status}
              </dd>
              <dt className="text-slate-500">Database</dt>
              <dd className={health.data.database === "ok" ? "text-green-700" : "text-red-600"}>
                {health.data.database}
              </dd>
              <dt className="text-slate-500">PostGIS</dt>
              <dd>{health.data.postgis_version ?? "—"}</dd>
              <dt className="text-slate-500">Environment</dt>
              <dd>{health.data.environment}</dd>
            </dl>
          )}
        </section>
      </div>
    </main>
  );
}
