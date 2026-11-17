export type DestinationCategory = "food" | "library" | "service" | "recreation" | "campus_building" | "residence";

export interface Destination {
  id: string;
  name: string;
  category: DestinationCategory | string;
  description: string | null;
  latitude: number;
  longitude: number;
  /** Null = unknown. */
  price_level: number | null;
  /** Source-preserved hours, e.g. { format: "osm", raw: "Mo-Fr 08:00-17:00" }. Null = unknown. */
  opening_hours: { format?: string; raw?: string } | null;
  attributes: {
    amenity?: string;
    cuisine?: string[];
    website?: string;
    wheelchair?: string;
    [key: string]: unknown;
  };
  source_name: string;
  source_url: string | null;
  verified_at: string | null;
  verified: boolean;
  /** Straight-line distance from the query point; present only on nearby results. */
  distance_meters?: number;
}
