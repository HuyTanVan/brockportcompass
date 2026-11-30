export interface MenuLocation {
  id: string;
  name: string;
}

export interface MenuOffering {
  item_id: string;
  name: string;
  station: string;
  display_order: number | null;
}

export interface MenuMeal {
  name: string;
  offerings: MenuOffering[];
}

export interface MenuDay {
  service_date: string;
  meals: MenuMeal[];
}

export interface MenuCalendarData {
  location_id: string;
  location_name: string;
  start_date: string;
  end_date: string;
  days: MenuDay[];
}
