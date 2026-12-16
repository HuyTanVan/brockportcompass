import { Fragment, useState, type FormEvent } from "react";

import { ApiError, getRecommendations } from "../../services/api";
import type { ChatMessage, Intent, Recommendation } from "../../types/chat";
import type { Coordinates } from "../../types/location";
import type {
  RecommendationMethod,
  RecommendationRequest,
  RecommendationResponse,
  RecommendationWeights,
} from "../../types/recommendation";
import RecommendationCard from "../RecommendationCard/RecommendationCard";

const FOOD_OPTIONS = [
  "american",
  "asian",
  "bakery",
  "burger",
  "cafe",
  "campus_dining",
  "chicken",
  "coffee",
  "dessert",
  "donut",
  "fast_food",
  "ice_cream",
  "mexican",
  "pizza",
  "restaurant",
  "sandwich",
  "sports_bar",
  "subs",
  "wings",
];

const DEFAULT_WEIGHTS: RecommendationWeights = {
  distance: 0.4,
  budget: 0.2,
  preference: 0.3,
  quality: 0.1,
};

const CLOSER_WEIGHTS: RecommendationWeights = {
  distance: 0.7,
  budget: 0.1,
  preference: 0.15,
  quality: 0.05,
};

const WEIGHT_LABELS: Record<keyof RecommendationWeights, string> = {
  distance: "Distance",
  budget: "Budget",
  preference: "Food preference",
  quality: "Quality",
};

const EXCLUSION_LABELS: Record<string, string> = {
  category_mismatch: "Wrong category",
  service_type_mismatch: "Wrong service type",
  beyond_available_time: "Beyond available time",
  closed: "Closed",
  hours_unknown: "Hours unknown (strict)",
  over_budget: "Over budget",
  price_unknown: "Price unknown (strict)",
  accessibility_not_met: "Not wheelchair accessible",
  accessibility_unverified: "Accessibility unverified (strict)",
};

const selectClass =
  "mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-800 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100";
const inputClass = selectClass;

interface DebugFiltersPanelProps {
  location: Coordinates | null;
  chatSearch: Extract<ChatMessage, { role: "assistant" }> | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onClose: () => void;
  onResults: (response: RecommendationResponse | null) => void;
}

function nullableNumber(value: string): number | null {
  return value.trim() === "" ? null : Number(value);
}

function formatFactor(value: number | null, weight: number): string {
  if (value === null) return "No score — data unavailable or not requested";
  return `${Math.round(value * 100)}% score × ${Math.round(weight * 100)}% weight = ${Math.round(value * weight * 100)} points`;
}

function RequestError({ error }: { error: unknown }) {
  const message =
    error instanceof ApiError
      ? error.detail ?? `Recommendation request failed (${error.status}).`
      : error instanceof Error
        ? error.message
        : "Recommendation request failed.";
  return <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{message}</p>;
}

function Factors({ recommendation, weights }: { recommendation: Recommendation; weights: Partial<RecommendationWeights> }) {
  const components = recommendation.components;
  const values: Record<keyof RecommendationWeights, number | null> = {
    distance: components.distance,
    budget: components.budget,
    preference: components.preference,
    quality: components.quality,
  };

  return (
    <details className="mt-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
      <summary className="cursor-pointer font-medium text-slate-700">How this score was influenced</summary>
      <ul className="mt-2 space-y-1.5 text-slate-600">
        {(Object.keys(WEIGHT_LABELS) as (keyof RecommendationWeights)[]).map((key) => (
          <li key={key} className="flex flex-wrap justify-between gap-x-3">
            <span>{WEIGHT_LABELS[key]}:</span>
            <span className="text-right">{formatFactor(values[key], weights[key] ?? 0)}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}

export default function DebugFiltersPanel({
  location,
  chatSearch,
  selectedId,
  onSelect,
  onClose,
  onResults,
}: DebugFiltersPanelProps) {
  const chatConstraints = chatSearch?.constraints ?? null;
  const searchLocation = chatSearch?.searchLocation ?? location;
  const [latitude, setLatitude] = useState(searchLocation ? String(searchLocation.latitude) : "");
  const [longitude, setLongitude] = useState(searchLocation ? String(searchLocation.longitude) : "");
  const [intent, setIntent] = useState<Intent>(chatConstraints?.intent ?? "find_food");
  const [budget, setBudget] = useState(chatConstraints?.budget == null ? "" : String(chatConstraints.budget));
  const [availableTime, setAvailableTime] = useState(
    chatConstraints?.available_time_minutes == null ? "" : String(chatConstraints.available_time_minutes),
  );
  const [foodPreferences, setFoodPreferences] = useState<string[]>(chatConstraints?.food_preference ?? []);
  const [foodOption, setFoodOption] = useState("");
  const [customFood, setCustomFood] = useState("");
  const [serviceType, setServiceType] = useState<RecommendationRequest["service_type"]>(
    chatConstraints ? chatConstraints.service_type : "bank",
  );
  const [openNow, setOpenNow] = useState<"any" | "true">(chatConstraints?.open_now ? "true" : "any");
  const [wheelchair, setWheelchair] = useState(
    chatConstraints?.accessibility_requirements.includes("wheelchair") ?? false,
  );
  const [strict, setStrict] = useState(false);
  const [radius, setRadius] = useState(2000);
  const [limit, setLimit] = useState(5);
  const [method, setMethod] = useState<RecommendationMethod>("weighted");
  const [preferCloser, setPreferCloser] = useState(chatConstraints?.prefer_closer ?? false);
  const [weights, setWeights] = useState<RecommendationWeights>(
    chatConstraints?.prefer_closer ? CLOSER_WEIGHTS : DEFAULT_WEIGHTS,
  );
  const [atTime, setAtTime] = useState("");
  const [response, setResponse] = useState<RecommendationResponse | null>(
    chatSearch?.recommendationDebug ?? null,
  );
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);
  const weightTotal = Object.values(weights).reduce((total, value) => total + value, 0);

  const addFoodPreference = (value: string) => {
    const normalized = value.trim().toLowerCase().replace(/\s+/g, "_");
    if (normalized && !foodPreferences.includes(normalized)) {
      setFoodPreferences((current) => [...current, normalized]);
    }
  };

  const updateWeight = (key: keyof RecommendationWeights, value: number) => {
    setPreferCloser(false);
    setWeights((current) => ({ ...current, [key]: value / 100 }));
  };

  const handlePreferCloser = (checked: boolean) => {
    setPreferCloser(checked);
    setWeights(checked ? CLOSER_WEIGHTS : DEFAULT_WEIGHTS);
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!latitude.trim() || !longitude.trim() || weightTotal <= 0) return;

    const request: RecommendationRequest = {
      latitude: Number(latitude),
      longitude: Number(longitude),
      intent,
      budget: nullableNumber(budget),
      available_time_minutes: nullableNumber(availableTime),
      food_preference: foodPreferences,
      service_type: intent === "find_service" ? serviceType : null,
      open_now: openNow === "any" ? null : true,
      accessibility_requirements: wheelchair ? ["wheelchair"] : [],
      strict,
      radius_meters: radius,
      limit,
      method,
      weights: {
        distance: Number((weights.distance / weightTotal).toFixed(8)),
        budget: Number((weights.budget / weightTotal).toFixed(8)),
        preference: Number((weights.preference / weightTotal).toFixed(8)),
        quality: Number((weights.quality / weightTotal).toFixed(8)),
      },
      at_time: atTime || null,
    };

    setPending(true);
    setError(null);
    try {
      const result = await getRecommendations(request);
      setResponse(result);
      onResults(result);
    } catch (requestError) {
      setError(requestError);
    } finally {
      setPending(false);
    }
  };

  const reset = () => {
    setIntent("find_food");
    setBudget("");
    setAvailableTime("");
    setFoodPreferences([]);
    setFoodOption("");
    setCustomFood("");
    setServiceType("bank");
    setOpenNow("any");
    setWheelchair(false);
    setStrict(false);
    setRadius(2000);
    setLimit(5);
    setMethod("weighted");
    setPreferCloser(false);
    setWeights(DEFAULT_WEIGHTS);
    setAtTime("");
    setResponse(null);
    setError(null);
    onResults(null);
  };

  return (
    <div
      className="fixed inset-0 z-30 flex items-center justify-center bg-slate-950/50 p-3 sm:p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onResults(null);
          onClose();
        }
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="debug-filters-title"
        className="flex max-h-[94dvh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
      >
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 px-5 py-4">
          <div>
            <h2 id="debug-filters-title" className="text-lg font-bold text-brand-900">Recommendation filter debugger</h2>
            <p className="mt-1 text-sm text-slate-600">
              {chatSearch?.recommendationDebug
                ? "The latest chat search is loaded below with its filters and recommendation results. Edit the filters and run again to compare."
                : "Set structured filters directly, then inspect candidate exclusions, scores, and ranking weights."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              onResults(null);
              onClose();
            }}
            aria-label="Close recommendation filter debugger"
            className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 ring-1 ring-slate-300 hover:bg-slate-50"
          >
            Close
          </button>
        </header>

        <div className="grid min-h-0 flex-1 overflow-y-auto lg:grid-cols-2 lg:overflow-hidden">
          <form onSubmit={submit} className="space-y-4 overflow-y-auto border-b border-slate-200 p-5 lg:border-b-0 lg:border-r">
            <fieldset className="grid grid-cols-2 gap-3">
              <legend className="mb-1 text-sm font-semibold text-slate-800">Search origin</legend>
              <label className="text-xs font-medium text-slate-600">
                Latitude
                <input className={inputClass} aria-label="Latitude" type="number" step="any" value={latitude} onChange={(e) => setLatitude(e.target.value)} required />
              </label>
              <label className="text-xs font-medium text-slate-600">
                Longitude
                <input className={inputClass} aria-label="Longitude" type="number" step="any" value={longitude} onChange={(e) => setLongitude(e.target.value)} required />
              </label>
            </fieldset>

            <div>
              <label htmlFor="debug-intent" className="text-xs font-medium text-slate-600">What are you looking for?</label>
              <select id="debug-intent" className={selectClass} value={intent} onChange={(e) => setIntent(e.target.value as Intent)}>
                <option value="find_food">Food</option>
                <option value="find_study_space">Study space</option>
                <option value="find_service">Campus service</option>
                <option value="find_recreation">Recreation</option>
                <option value="general">Any destination</option>
              </select>
              <p className="mt-1 text-xs text-slate-500">Hard filter: keeps places in the selected category.</p>
            </div>

            {intent === "find_service" && (
              <div>
                <label htmlFor="debug-service" className="text-xs font-medium text-slate-600">Service type</label>
                <select
                  id="debug-service"
                  className={selectClass}
                  value={serviceType ?? ""}
                  onChange={(e) => setServiceType((e.target.value || null) as RecommendationRequest["service_type"])}
                >
                  <option value="">Any service</option>
                  <option value="bank">Bank / ATM</option>
                  <option value="pharmacy">Pharmacy</option>
                  <option value="post_office">Post office</option>
                  <option value="clinic">Clinic</option>
                  <option value="grocery">Grocery store</option>
                </select>
                <p className="mt-1 text-xs text-slate-500">Hard filter: removes other kinds of services.</p>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <label className="text-xs font-medium text-slate-600">
                Maximum budget (USD)
                <input className={inputClass} type="number" min="0" max="1000" step="0.5" placeholder="No limit" value={budget} onChange={(e) => setBudget(e.target.value)} />
                <span className="mt-1 block font-normal text-slate-500">Over-budget places are excluded; unknown prices stay unless strict is on.</span>
              </label>
              <label className="text-xs font-medium text-slate-600">
                Available time (minutes)
                <input className={inputClass} type="number" min="1" max="600" step="1" placeholder="No limit" value={availableTime} onChange={(e) => setAvailableTime(e.target.value)} />
                <span className="mt-1 block font-normal text-slate-500">Excludes places whose straight-line walking lower bound exceeds this.</span>
              </label>
            </div>

            <div>
              <label htmlFor="debug-food-option" className="text-xs font-medium text-slate-600">Food preferences</label>
              <div className="flex gap-2">
                <select
                  id="debug-food-option"
                  aria-label="Food preferences"
                  className={selectClass}
                  value={foodOption}
                  onChange={(e) => {
                    if (e.target.value) addFoodPreference(e.target.value);
                    setFoodOption("");
                  }}
                >
                  <option value="">Add a dataset food type…</option>
                  {FOOD_OPTIONS.map((option) => <option key={option} value={option}>{option.replace(/_/g, " ")}</option>)}
                </select>
              </div>
              <div className="mt-2 flex gap-2">
                <input
                  className={inputClass}
                  aria-label="Custom food preference"
                  placeholder="Or enter another type"
                  value={customFood}
                  onChange={(e) => setCustomFood(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      addFoodPreference(customFood);
                      setCustomFood("");
                    }
                  }}
                />
                <button type="button" className="shrink-0 rounded-lg bg-brand-50 px-3 text-sm font-medium text-brand-800 ring-1 ring-brand-200 hover:bg-brand-100" onClick={() => { addFoodPreference(customFood); setCustomFood(""); }}>Add</button>
              </div>
              {foodPreferences.length > 0 && (
                <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Selected food preferences">
                  {foodPreferences.map((preference) => (
                    <li key={preference}>
                      <button
                        type="button"
                        aria-label={`Remove ${preference.replace(/_/g, " ")}`}
                        onClick={() => setFoodPreferences((current) => current.filter((value) => value !== preference))}
                        className="rounded-full bg-brand-50 px-2.5 py-1 text-xs text-brand-800 ring-1 ring-brand-200"
                      >
                        {preference.replace(/_/g, " ")} ×
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-1 text-xs text-slate-500">Soft ranking signal: matching food is boosted; unknown cuisine scores neutral; known mismatches score lower.</p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <label className="text-xs font-medium text-slate-600">
                Opening status
                <select className={selectClass} value={openNow} onChange={(e) => setOpenNow(e.target.value as "any" | "true")}>
                  <option value="any">Any / not specified</option>
                  <option value="true">Must be open now</option>
                </select>
              </label>
              <label className="text-xs font-medium text-slate-600">
                Search radius
                <select className={selectClass} value={radius} onChange={(e) => setRadius(Number(e.target.value))}>
                  {[500, 1000, 2000, 5000, 10000].map((meters) => <option key={meters} value={meters}>{meters >= 1000 ? `${meters / 1000} km` : `${meters} m`}</option>)}
                </select>
              </label>
            </div>
            <p className="-mt-2 text-xs text-slate-500">Open now is a hard filter for known-closed places; unknown hours are retained unless strict is on. Radius limits which nearby candidates are searched.</p>

            <fieldset className="space-y-2 rounded-xl border border-slate-200 p-3">
              <legend className="px-1 text-xs font-semibold text-slate-700">Accessibility and data confidence</legend>
              <label className="flex items-start gap-2 text-sm text-slate-700">
                <input type="checkbox" checked={wheelchair} onChange={(e) => setWheelchair(e.target.checked)} className="mt-0.5 accent-brand-700" />
                Require wheelchair accessibility
              </label>
              <label className="flex items-start gap-2 text-sm text-slate-700">
                <input type="checkbox" checked={strict} onChange={(e) => setStrict(e.target.checked)} className="mt-0.5 accent-brand-700" />
                Strict: exclude results when requested data is unknown or unverified
              </label>
              <p className="text-xs text-slate-500">Without strict mode, unknown access/hours/prices are kept and labelled. Known inaccessible or over-budget places are always removed.</p>
            </fieldset>

            <div>
              <label htmlFor="debug-method" className="text-xs font-medium text-slate-600">Ranking method</label>
              <select id="debug-method" className={selectClass} value={method} onChange={(e) => setMethod(e.target.value as RecommendationMethod)}>
                <option value="weighted">Weighted criteria</option>
                <option value="distance">Distance only</option>
              </select>
              <p className="mt-1 text-xs text-slate-500">Distance only ignores all weights. Weighted criteria combines the active distance, budget, food, and quality scores.</p>
            </div>

            <div className="space-y-2 rounded-xl border border-slate-200 p-3">
              <label className="flex items-start gap-2 text-sm font-medium text-slate-700">
                <input type="checkbox" checked={preferCloser} onChange={(e) => handlePreferCloser(e.target.checked)} className="mt-0.5 accent-brand-700" />
                Prefer closer (distance-heavy weights)
              </label>
              {(Object.keys(WEIGHT_LABELS) as (keyof RecommendationWeights)[]).map((key) => (
                <label key={key} className="grid grid-cols-[7rem_1fr_3rem] items-center gap-2 text-xs text-slate-600">
                  <span>{WEIGHT_LABELS[key]}</span>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={Math.round(weights[key] * 100)}
                    aria-label={`${WEIGHT_LABELS[key]} weight`}
                    onChange={(e) => updateWeight(key, Number(e.target.value))}
                    className="accent-brand-700"
                  />
                  <span className="text-right">{Math.round(weights[key] * 100)}%</span>
                </label>
              ))}
              <p className="text-xs text-slate-500">Weights are normalized before sending. The API renormalizes the active components; quality currently has no dataset signal, so it has no effect.</p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <label className="text-xs font-medium text-slate-600">
                Max results
                <select className={selectClass} value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
                  {[1, 3, 5, 10, 20].map((count) => <option key={count} value={count}>{count}</option>)}
                </select>
              </label>
              <label className="text-xs font-medium text-slate-600">
                Evaluate hours at (optional)
                <input className={inputClass} type="datetime-local" value={atTime} onChange={(e) => setAtTime(e.target.value)} />
              </label>
            </div>
            <p className="-mt-2 text-xs text-slate-500">The time override is for testing opening-hours logic; leave blank to use now.</p>

            <div className="flex flex-wrap gap-2 border-t border-slate-200 pt-4">
              <button type="submit" disabled={pending || !latitude || !longitude || weightTotal <= 0} className="rounded-lg bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:bg-slate-400">
                {pending ? "Recommending…" : "Run recommendation"}
              </button>
              <button type="button" onClick={reset} className="rounded-lg px-4 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
                Reset filters
              </button>
              {weightTotal <= 0 && (
                <span role="alert" className="self-center text-xs text-red-700">Set at least one ranking weight.</span>
              )}
            </div>
          </form>

          <section aria-label="Recommendation results" className="min-h-64 space-y-3 overflow-y-auto bg-slate-50 p-5">
            <h3 className="text-sm font-semibold text-slate-800">What the filters did</h3>
            {chatSearch && !chatSearch.recommendationDebug && !error && (
              <p className="rounded-lg border border-dashed border-slate-300 bg-white p-4 text-sm text-slate-600">
                The latest chat turn did not run a recommendation search, so there are no chat results to display.
              </p>
            )}
            {error !== null && <RequestError error={error} />}
            {!response && !error && (
              <p className="rounded-lg border border-dashed border-slate-300 bg-white p-4 text-sm text-slate-600">
                Run a recommendation to see which candidates were considered, which filters excluded places, and how each ranking component contributed.
              </p>
            )}
            {response && (
              <>
                <p className="text-sm text-slate-700">
                  Considered <strong>{response.candidates_considered}</strong> nearby candidates; showing <strong>{response.recommendations.length}</strong> ranked results.
                </p>
                <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs">
                  <p className="font-semibold text-slate-700">Effective ranking weights</p>
                  <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-slate-600">
                    {(Object.keys(WEIGHT_LABELS) as (keyof RecommendationWeights)[]).map((key) => (
                      <li key={key}>{WEIGHT_LABELS[key]}: {Math.round((response.effective_weights[key] ?? 0) * 100)}%</li>
                    ))}
                  </ul>
                </div>
                {Object.keys(response.excluded).length > 0 && (
                  <details className="rounded-lg border border-slate-200 bg-white p-3 text-xs">
                    <summary className="cursor-pointer font-semibold text-slate-700">Excluded candidates ({Object.values(response.excluded).reduce((sum, count) => sum + count, 0)})</summary>
                    <ul className="mt-2 space-y-1 text-slate-600">
                      {Object.entries(response.excluded).map(([reason, count]) => (
                        <li key={reason}>{EXCLUSION_LABELS[reason] ?? reason.replace(/_/g, " ")}: {count}</li>
                      ))}
                    </ul>
                  </details>
                )}
                {response.recommendations.length === 0 && <p className="rounded-lg bg-white p-3 text-sm text-slate-600">No places matched these filters. Try relaxing one or more constraints.</p>}
                <ol className="space-y-2">
                  {response.recommendations.map((recommendation, index) => (
                    <Fragment key={recommendation.location_id}>
                      <RecommendationCard
                        rank={index + 1}
                        recommendation={recommendation}
                        selected={recommendation.location_id === selectedId}
                        onSelect={() => onSelect(recommendation.location_id)}
                      />
                      <li><Factors recommendation={recommendation} weights={response.effective_weights} /></li>
                    </Fragment>
                  ))}
                </ol>
                {response.warnings.length > 0 && (
                  <ul className="list-disc space-y-1 pl-5 text-xs text-amber-800">
                    {response.warnings.map((warning) => <li key={warning}>{warning}</li>)}
                  </ul>
                )}
              </>
            )}
            <p className="border-t border-slate-200 pt-3 text-xs text-slate-500">
              Transport mode and named-place origins are not recommendation filters yet. Results assume walking from the coordinates above.
            </p>
          </section>
        </div>
      </section>
    </div>
  );
}
