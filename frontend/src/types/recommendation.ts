import type { Intent, Recommendation } from "./chat";

export type RecommendationMethod = "weighted" | "distance";

export interface RecommendationWeights {
  distance: number;
  budget: number;
  preference: number;
  quality: number;
}

export interface RecommendationRequest {
  latitude: number;
  longitude: number;
  intent: Intent;
  budget: number | null;
  available_time_minutes: number | null;
  food_preference: string[];
  service_type: "bank" | "pharmacy" | "post_office" | "clinic" | "grocery" | null;
  open_now: boolean | null;
  accessibility_requirements: ("wheelchair")[];
  strict: boolean;
  radius_meters: number;
  limit: number;
  method: RecommendationMethod;
  weights: RecommendationWeights;
  at_time: string | null;
}

export interface RecommendationResponse {
  method: RecommendationMethod;
  intent: Intent;
  category: string | null;
  effective_weights: Partial<RecommendationWeights>;
  candidates_considered: number;
  excluded: Record<string, number>;
  recommendations: Recommendation[];
  warnings: string[];
}
