/** Types mirroring backend/app/schemas/chat.py and recommendation.py. */

import type { Coordinates } from "./location";
import type { RecommendationResponse } from "./recommendation";

export type Intent = "find_food" | "find_study_space" | "find_service" | "find_recreation" | "general";
export type ServiceType = "bank" | "pharmacy" | "post_office" | "clinic" | "grocery";

export interface Constraints {
  intent: Intent;
  budget: number | null;
  available_time_minutes: number | null;
  food_preference: string[];
  service_type: ServiceType | null;
  transportation: "walking" | "driving" | "cycling" | "unknown";
  open_now: boolean | null;
  accessibility_requirements: string[];
  location_reference: string | null;
  prefer_closer: boolean;
}

export interface ComponentScores {
  distance: number;
  budget: number | null;
  preference: number | null;
  quality: number | null;
}

export interface Recommendation {
  location_id: string;
  name: string;
  category: string;
  latitude: number;
  longitude: number;
  distance_meters: number;
  /** Straight-line estimate: a lower bound, real walking routes take longer. */
  walking_minutes_estimate: number;
  score: number;
  components: ComponentScores;
  reasons: string[];
  price_status: "not_requested" | "within_budget" | "over_budget" | "unknown";
  opening_status: "open" | "closed" | "unknown";
  accessibility_status: "not_requested" | "met" | "not_met" | "unverified" | "unknown";
  verified: boolean;
  source_url: string | null;
}

export interface ChatRequest {
  message: string;
  session_id: string | null;
  location: Coordinates | null;
}

export interface ChatResponse {
  session_id: string;
  message: string;
  intent: Constraints | null;
  needs_clarification: boolean;
  recommendations: Recommendation[];
  recommendation_debug: RecommendationResponse | null;
  route: null;
  warnings: string[];
}

export type ChatMessage =
  | { id: number; role: "user"; text: string }
  | {
      id: number;
      role: "assistant";
      text: string;
      constraints: Constraints | null;
      recommendations: Recommendation[];
      recommendationDebug: RecommendationResponse | null;
      searchLocation: Coordinates | null;
      warnings: string[];
    }
  | { id: number; role: "error"; text: string };
