export interface CampusEvent {
  id: string;
  name: string;
  organization: string | null;
  starts_at: string;
  ends_at: string;
  /** The place as the organizer wrote it. */
  place: string | null;
  /** Matching place on our map. Null = no match. */
  location_id: string | null;
  url: string;
}
