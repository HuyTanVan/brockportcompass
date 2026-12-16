import type { Recommendation } from "../../types/chat";

/** Plain-language labels for backend reason codes (see docs/recommendation.md). */
export const REASON_LABELS: Record<string, string> = {
  nearby: "Nearby",
  reachable_in_time: "Estimated outing fits",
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
  const score = Math.round(r.score * 100);
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={selected}
        className={`block w-full rounded-xl border p-3 text-left text-sm shadow-sm transition ${selected ? "border-brand-600 bg-brand-50 ring-2 ring-brand-200" : "border-slate-200 bg-white hover:border-brand-300 hover:shadow"}`}
      >
        <div className="flex items-start gap-2.5">
          <span
            aria-hidden="true"
            className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${rank === 1 ? "bg-gold-400 text-brand-900" : "bg-brand-100 text-brand-800"}`}
          >
            {rank}
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex items-start justify-between gap-2">
              <h4 className="font-semibold text-slate-900">
                <span className="sr-only">{rank}. </span>
                {r.name}
              </h4>
              <span className="shrink-0 text-xs font-medium text-brand-700" title="Ranking score (0–1)">
                {score}%
              </span>
            </div>
            <div className="mt-1 h-1 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
              <div className="h-full rounded-full bg-brand-500" style={{ width: `${score}%` }} />
            </div>
            <p className="mt-1.5 text-xs text-slate-500">
              {formatDistance(r.distance_meters)} · ≥ {Math.max(1, Math.round(r.walking_minutes_estimate))} min walk
            </p>
            {reasons.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-1" aria-label="Why this was suggested">
                {reasons.map((code) => (
                  <li
                    key={code}
                    className={`rounded-md px-1.5 py-0.5 text-xs ${CAUTION.has(code) ? "bg-slate-100 text-slate-600" : "bg-brand-50 text-brand-800 ring-1 ring-brand-100"}`}
                  >
                    {REASON_LABELS[code]}
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-2">
              {r.verified ? (
                <span className="rounded-md bg-green-100 px-1.5 py-0.5 text-xs font-medium text-green-800">Verified</span>
              ) : (
                <span className="rounded-md bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-800">Unverified data</span>
              )}
            </p>
          </div>
        </div>
      </button>
    </li>
  );
}
