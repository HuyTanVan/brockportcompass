import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { DestinationsState } from "../../hooks/useDestinations";
import type { Destination } from "../../types/destination";
import DestinationList, { categoryCounts } from "./DestinationList";

function place(id: string, name: string, category: string): Destination {
  return {
    id,
    name,
    category,
    description: null,
    latitude: 0,
    longitude: 0,
    price_level: null,
    opening_hours: null,
    attributes: {},
    source_name: "test",
    source_url: null,
    verified_at: null,
    verified: true,
    distance_meters: 100,
  };
}

const ITEMS = [
  place("1", "Union Cafe", "food"),
  place("2", "Drake Library", "library"),
  place("3", "Pizza Place", "food"),
];

function state(items: Destination[]): DestinationsState {
  return { status: "loaded", mode: "nearby", items } as DestinationsState;
}

describe("DestinationList category filter", () => {
  afterEach(cleanup);

  it("counts categories in first-seen order", () => {
    expect(categoryCounts(ITEMS)).toEqual([
      ["food", 2],
      ["library", 1],
    ]);
  });

  it("shows only the chosen category, and All shows everything again", () => {
    render(<DestinationList state={state(ITEMS)} selectedId={null} onSelect={() => {}} />);
    const group = screen.getByRole("group", { name: "Filter by category" });
    expect(group).toBeTruthy();

    fireEvent.click(within(group).getByRole("button", { name: /library/i }));
    expect(screen.queryByText("Union Cafe")).toBeNull();
    expect(screen.getByText("Drake Library")).toBeTruthy();
    expect(screen.getByText("1 of 3")).toBeTruthy();

    fireEvent.click(within(group).getByRole("button", { name: /all/i }));
    expect(screen.getByText("Union Cafe")).toBeTruthy();
    expect(screen.getByText("Pizza Place")).toBeTruthy();
  });

  it("hides the filter when there is only one category", () => {
    render(<DestinationList state={state([ITEMS[0], ITEMS[2]])} selectedId={null} onSelect={() => {}} />);
    expect(screen.queryByRole("group", { name: "Filter by category" })).toBeNull();
  });
});
