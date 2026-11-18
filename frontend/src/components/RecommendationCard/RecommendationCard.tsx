import type { Recommendation } from "../../types/chat";

/** Plain-language labels for backend reason codes (see docs/recommendation.md). */
export const REASON_LABELS: Record<string, string> = {
  nearby: "Nearby",
  reachable_in_time: "Fits your time",
  preference_match: "Matches what you asked for",
  preference_mismatch: "Different from what you asked for",
  preference_unknown: "Menu type unknown",
  within_budget: "Within budget",
  price_unknown: "Price unknown",
  open_now: "Open now",
  hours_unknown: "Hours unknown",
  accessibility_met: "Wheelchair accessible (verified)",
  accessibility_unverified: "Wheelchair access not verified",
  accessibility_unknown: "Wheelchair access unknown",
};

// Reasons that are cautions rather than positives.
const CAUTION = new Set([
  "preference_mismatch",
  "preference_unknown",
  "price_unknown",
  "hours_unknown",
  "accessibility_unverified",
  "accessibility_unknown",
]);

function formatDistance(meters: number): string {
  return meters < 1000 ? `${Math.round(meters / 10) * 10} m` : `${(meters / 1000).toFixed(1)} km`;
}

interface RecommendationCardProps {
  rank: number;
  recommendation: Recommendation;
  selected: boolean;
  onSelect: () => void;
}

export default function RecommendationCard({ rank, recommendation: r, selected, onSelect }: RecommendationCardProps) {
  const reasons = r.reasons.filter((code) => code in REASON_LABELS);
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={selected}
        className={`block w-full rounded-md border p-3 text-left text-sm transition ${selected ? "border-blue-500 bg-blue-50" : "border-slate-200 bg-white hover:border-slate-300"}`}
      >
        <div className="flex items-start justify-between gap-2">
          <h4 className="font-medium">
            <span className="text-slate-400">{rank}.</span> {r.name}
          </h4>
          <span className="shrink-0 text-xs text-slate-500" title="Ranking score (0–1)">
            {Math.round(r.score * 100)}%
          </span>
        </div>
        <p className="mt-0.5 text-xs text-slate-500">
          {formatDistance(r.distance_meters)} · ≥ {Math.max(1, Math.round(r.walking_minutes_estimate))} min walk
        </p>
        {reasons.length > 0 && (
          <ul className="mt-2 flex flex-wrap gap-1" aria-label="Why this was suggested">
            {reasons.map((code) => (
              <li
                key={code}
                className={`rounded px-1.5 py-0.5 text-xs ${CAUTION.has(code) ? "bg-slate-100 text-slate-600" : "bg-emerald-50 text-emerald-800"}`}
              >
                {REASON_LABELS[code]}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2">
          {r.verified ? (
            <span className="rounded bg-green-100 px-1.5 py-0.5 text-xs text-green-800">Verified</span>
          ) : (
            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-800">Unverified data</span>
          )}
        </p>
      </button>
    </li>
  );
}
