import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { listEvents } from "../../services/api";
import type { CampusEvent } from "../../types/event";
import EventList, { eventTime } from "./EventList";

vi.mock("../../services/api", () => ({ ApiError: class extends Error {}, listEvents: vi.fn() }));

const event: CampusEvent = {
  id: "1",
  name: "Dance Show",
  organization: "Dance",
  starts_at: "2027-01-29T01:30:00Z",
  ends_at: "2027-01-29T03:30:00Z",
  place: "Hartwell Dance Theater",
  location_id: "hall-1",
  url: "https://example.com/event/1",
};

describe("EventList", () => {
  afterEach(cleanup);

  it("shows events and only offers the map for matched places", async () => {
    vi.mocked(listEvents).mockResolvedValue([event, { ...event, id: "2", name: "Online Talk", location_id: null }]);
    const onShowOnMap = vi.fn();
    render(<EventList onShowOnMap={onShowOnMap} />);

    expect(await screen.findByText("Dance Show")).toBeTruthy();
    expect(screen.getByText("Online Talk")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show on map" })); // fails if there are two
    expect(onShowOnMap).toHaveBeenCalledWith("hall-1");
  });

  it("shows an error when loading fails", async () => {
    vi.mocked(listEvents).mockRejectedValue(new Error("down"));
    render(<EventList onShowOnMap={vi.fn()} />);
    expect(await screen.findByRole("alert")).toBeTruthy();
  });

  it("uses campus time and a date range for long events", () => {
    expect(eventTime(event)).toMatch(/^Thu, Jan 28, 8:30\sPM – 10:30\sPM$/);
    expect(eventTime({ ...event, ends_at: "2027-02-10T03:30:00Z" })).toBe("Thu, Jan 28 – Tue, Feb 9");
  });
});
