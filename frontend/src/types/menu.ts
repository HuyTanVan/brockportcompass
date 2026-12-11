export interface MenuLocation {
  id: string;
  name: string;
}

export interface MenuOffering {
  offering_id: string;
  item_id: string;
  name: string;
  station: string;
  display_order: number | null;
  price: string | null;
}

export interface MenuMeal {
  name: string;
  start_time: string | null;
  end_time: string | null;
  offerings: MenuOffering[];
}

export interface MenuIngredient {
  name: string;
  quantity: string | null;
  unit: string | null;
}

export interface MenuAllergen {
  name: string;
  status: "Contains" | "May Contain" | "Cross Contact Risk";
}

export interface MenuItemEditor {
  id: string;
  name: string;
  category: string | null;
  description: string | null;
  calories: number | null;
  serving_size: string | null;
  serving_unit: string | null;
  protein: string | null;
  carbohydrates: string | null;
  fat: string | null;
  fiber: string | null;
  sugar: string | null;
  sodium: string | null;
  is_vegetarian: boolean | null;
  is_vegan: boolean | null;
  is_gluten_free: boolean | null;
  ingredients: MenuIngredient[];
  allergens: MenuAllergen[];
}

export type MenuItemEditorInput = Omit<MenuItemEditor, "id">;

export interface MenuOfferingEdit {
  item_id: string;
  station: string;
  display_order: number | null;
  price: number | null;
}

export interface MenuMealEdit {
  name: string;
  start_time: string | null;
  end_time: string | null;
  offerings: MenuOfferingEdit[];
}

export interface MenuDayEdit {
  meals: MenuMealEdit[];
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
