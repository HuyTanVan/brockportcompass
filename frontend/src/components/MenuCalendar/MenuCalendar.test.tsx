import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  getMenuCalendar,
  listMenuEditorLocations,
  listMenuItems,
  listMenuLocations,
  saveMenuDay,
  saveMenuItem,
} from "../../services/api";
import type { MenuItemEditor } from "../../types/menu";
import MenuCalendar from "./MenuCalendar";

vi.mock("../../services/api", () => ({
  getMenuCalendar: vi.fn(),
  listMenuEditorLocations: vi.fn(),
  listMenuItems: vi.fn(),
  listMenuLocations: vi.fn(),
  saveMenuDay: vi.fn(),
  saveMenuItem: vi.fn(),
}));

const catalogItem: MenuItemEditor = {
  id: "item-1",
  name: "Crispy Tofu",
  category: "Entree",
  description: null,
  calories: null,
  serving_size: null,
  serving_unit: null,
  protein: null,
  carbohydrates: null,
  fat: null,
  fiber: null,
  sugar: null,
  sodium: null,
  is_vegetarian: true,
  is_vegan: true,
  is_gluten_free: null,
  ingredients: [],
  allergens: [],
};

const secondCatalogItem: MenuItemEditor = {
  ...catalogItem,
  id: "item-2",
  name: "Brown Rice",
};

function localDateKey(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

describe("MenuCalendar", () => {
  afterEach(cleanup);

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(listMenuLocations).mockResolvedValue([{ id: "hall-1", name: "Test Dining Hall" }]);
    vi.mocked(listMenuEditorLocations).mockResolvedValue([
      { id: "hall-1", name: "Test Dining Hall" },
      { id: "hall-2", name: "New Dining Hall" },
    ]);
    vi.mocked(listMenuItems).mockResolvedValue([catalogItem, secondCatalogItem]);
    vi.mocked(getMenuCalendar).mockImplementation(async (locationId, startDate, endDate) => ({
      location_id: locationId,
      location_name: locationId === "hall-1" ? "Test Dining Hall" : "New Dining Hall",
      start_date: startDate,
      end_date: endDate,
      days: locationId === "hall-1"
        ? [
            {
              service_date: localDateKey(new Date()),
              meals: [
                  {
                    name: "Lunch",
                    start_time: null,
                    end_time: null,
                    offerings: [
                      {
                        offering_id: "offering-1",
                        item_id: "item-1",
                        name: "Crispy Tofu",
                        station: "Daily Feature",
                        display_order: 0,
                        price: null,
                      },
                    ],
                  },
              ],
            },
          ]
        : [],
    }));
    vi.mocked(saveMenuItem).mockImplementation(async (item) => ({ ...item, id: "item-new" }));
    vi.mocked(saveMenuDay).mockImplementation(async (locationId, serviceDate, day) => ({
      location_id: locationId,
      location_name: "Test Dining Hall",
      start_date: serviceDate,
      end_date: serviceDate,
      days: day.meals.length > 0
        ? [{ service_date: serviceDate, meals: day.meals.map((meal) => ({
            ...meal,
            start_time: meal.start_time,
            end_time: meal.end_time,
            offerings: meal.offerings.map((offering, index) => ({
              offering_id: `saved-${index}`,
              item_id: offering.item_id,
              name: offering.item_id === "item-new" ? "New Food" : offering.item_id === "item-2" ? "Brown Rice" : "Crispy Tofu",
              station: offering.station,
              display_order: offering.display_order,
              price: offering.price === null ? null : String(offering.price),
            })),
          })) }]
        : [],
    }));
  });

  it("loads a hall's menu and closes from the dialog button", async () => {
    const onClose = vi.fn();
    render(<MenuCalendar onClose={onClose} />);

    expect(await screen.findByText("Crispy Tofu")).toBeTruthy();
    expect(screen.getByText("Daily Feature")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close menu calendar" }));
    expect(onClose).toHaveBeenCalledOnce();
    expect(getMenuCalendar).toHaveBeenCalledWith(
      "hall-1",
      expect.any(String),
      expect.any(String),
      expect.any(AbortSignal),
    );
  });

  it("hides and restores the date calendar without hiding the selected menu", async () => {
    render(<MenuCalendar onClose={vi.fn()} />);
    expect(await screen.findByText("Crispy Tofu")).toBeTruthy();
    expect(screen.getByRole("group", { name: "Calendar dates" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Hide calendar" }));

    expect(screen.queryByRole("group", { name: "Calendar dates" })).toBeNull();
    expect(screen.getByRole("button", { name: "Show calendar" }).getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByRole("region", { name: "Selected date menu" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Show calendar" }));
    expect(screen.getByRole("group", { name: "Calendar dates" })).toBeTruthy();
  });

  it("opens directly to the requested location", async () => {
    vi.mocked(listMenuLocations).mockResolvedValue([
      { id: "hall-1", name: "Test Dining Hall" },
      { id: "hall-2", name: "Other Dining Hall" },
    ]);
    vi.mocked(getMenuCalendar).mockImplementation(async (locationId, startDate, endDate) => ({
      location_id: locationId,
      location_name: "Other Dining Hall",
      start_date: startDate,
      end_date: endDate,
      days: [
        {
          service_date: localDateKey(new Date()),
          meals: [
            {
              name: "Lunch",
              start_time: null,
              end_time: null,
              offerings: [
                {
                  offering_id: "offering-2",
                  item_id: "item-2",
                  name: "Crispy Tofu",
                  station: "Daily Feature",
                  display_order: 0,
                  price: null,
                },
              ],
            },
          ],
        },
      ],
    }));

    render(<MenuCalendar initialLocationId="hall-2" onClose={vi.fn()} />);

    expect(await screen.findByText("Crispy Tofu")).toBeTruthy();
    expect(getMenuCalendar).toHaveBeenCalledWith(
      "hall-2",
      expect.any(String),
      expect.any(String),
      expect.any(AbortSignal),
    );
  });

  it("does not silently switch to another hall when the requested location has no menu", async () => {
    render(<MenuCalendar initialLocationId="unlisted-location" onClose={vi.fn()} />);

    expect(await screen.findByText(/Menus are not available for this location/)).toBeTruthy();
    expect(getMenuCalendar).not.toHaveBeenCalled();
  });

  it("edits and saves a meal assignment for a selected date", async () => {
    render(<MenuCalendar onClose={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit menus" }));
    const editButton = await screen.findByRole("button", { name: "Edit this day's menu" });
    await waitFor(() => expect((editButton as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(editButton);

    fireEvent.change(screen.getByLabelText("Mealtime"), { target: { value: "Dinner" } });
    const itemSearch = screen.getByRole("combobox", { name: "Food item" });
    fireEvent.change(itemSearch, { target: { value: "rice" } });
    const results = screen.getByRole("listbox", { name: "Food item search results" });
    expect(within(results).getByRole("option", { name: "Brown Rice" })).toBeTruthy();
    expect(within(results).queryByRole("option", { name: "Crispy Tofu" })).toBeNull();
    fireEvent.click(within(results).getByRole("option", { name: "Brown Rice" }));
    fireEvent.change(screen.getByLabelText("Station"), { target: { value: "Grill" } });
    fireEvent.click(screen.getByRole("button", { name: "Save menu" }));

    expect(await screen.findByText("Menu saved.")).toBeTruthy();
    expect(saveMenuDay).toHaveBeenCalledWith("hall-1", localDateKey(new Date()), {
      meals: [
        {
          name: "Dinner",
          start_time: null,
          end_time: null,
          offerings: [
            {
              item_id: "item-2",
              station: "Grill",
              display_order: 0,
              price: null,
            },
          ],
        },
      ],
    });
  });

  it("creates a catalog item with nutrition and allergen details from the day editor", async () => {
    render(<MenuCalendar onClose={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit menus" }));
    const editButton = await screen.findByRole("button", { name: "Edit this day's menu" });
    await waitFor(() => expect((editButton as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(editButton);
    fireEvent.click(screen.getByRole("button", { name: "Create food item for this meal" }));

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "New Food" } });
    fireEvent.change(screen.getByLabelText("Calories"), { target: { value: "210" } });
    fireEvent.click(screen.getByRole("button", { name: "Add allergen" }));
    fireEvent.change(screen.getByLabelText("Allergen 1"), { target: { value: "Soy" } });
    fireEvent.click(screen.getByRole("button", { name: "Save food item" }));

    expect(await screen.findByText("Food item saved.")).toBeTruthy();
    expect(saveMenuItem).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "New Food",
        calories: 210,
        allergens: [{ name: "Soy", status: "Contains" }],
      }),
      undefined,
    );
  });

  it("adds a menu date for a location that had no menu data", async () => {
    render(<MenuCalendar onClose={vi.fn()} />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit menus" }));
    fireEvent.change(await screen.findByLabelText("Location"), { target: { value: "hall-2" } });

    const addMenuButton = await screen.findByRole("button", { name: "Add a menu for this date" });
    await waitFor(() => expect((addMenuButton as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(addMenuButton);
    fireEvent.click(screen.getByRole("button", { name: "Add mealtime" }));
    fireEvent.change(screen.getByLabelText("Mealtime"), { target: { value: "Breakfast" } });
    fireEvent.click(screen.getByRole("button", { name: "Save menu" }));

    expect(await screen.findByText("Menu saved.")).toBeTruthy();
    expect(saveMenuDay).toHaveBeenCalledWith("hall-2", localDateKey(new Date()), {
      meals: [{ name: "Breakfast", start_time: null, end_time: null, offerings: [] }],
    });
  });
});
