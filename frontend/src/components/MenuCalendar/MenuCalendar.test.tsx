import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getMenuCalendar, listMenuLocations } from "../../services/api";
import MenuCalendar from "./MenuCalendar";

vi.mock("../../services/api", () => ({
  getMenuCalendar: vi.fn(),
  listMenuLocations: vi.fn(),
}));

function localDateKey(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

describe("MenuCalendar", () => {
  afterEach(cleanup);

  beforeEach(() => {
    vi.mocked(listMenuLocations).mockResolvedValue([{ id: "hall-1", name: "Test Dining Hall" }]);
    vi.mocked(getMenuCalendar).mockImplementation(async (locationId, startDate, endDate) => ({
      location_id: locationId,
      location_name: "Test Dining Hall",
      start_date: startDate,
      end_date: endDate,
      days: [
        {
          service_date: localDateKey(new Date()),
          meals: [
            {
              name: "Lunch",
              offerings: [
                { item_id: "item-1", name: "Crispy Tofu", station: "Daily Feature", display_order: 0 },
              ],
            },
          ],
        },
      ],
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
});
