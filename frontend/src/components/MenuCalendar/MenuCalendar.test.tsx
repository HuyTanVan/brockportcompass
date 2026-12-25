import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getMenuCalendar, listMenuLocations } from "../../services/api";
import MenuCalendar from "./MenuCalendar";

vi.mock("../../services/api", () => ({
  getMenuCalendar: vi.fn(),
  listMenuLocations: vi.fn(),
}));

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
          service_date: "2026-11-02",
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

    fireEvent.click(await screen.findByRole("button", { name: "Monday" }));
    expect(await screen.findByText("Crispy Tofu")).toBeTruthy();
    expect(screen.getByText("Daily Feature")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Sunday" }));
    expect(screen.getByText("No menu is listed for this day.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close weekly menu" }));
    expect(onClose).toHaveBeenCalledOnce();
    expect(getMenuCalendar).toHaveBeenCalledWith(
      "hall-1",
      "2026-11-02",
      "2026-11-08",
      expect.any(AbortSignal),
    );
  });
});
