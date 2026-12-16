import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ChatState } from "../../hooks/useChat";
import type { Constraints } from "../../types/chat";
import ChatPanel, { constraintChips } from "./ChatPanel";

function fakeChat(overrides: Partial<ChatState> = {}): ChatState {
  return { messages: [], pending: false, latestRecommendations: [], send: vi.fn(), reset: vi.fn(), ...overrides };
}

const HERE = { latitude: 0, longitude: 0 };

describe("ChatPanel", () => {
  afterEach(cleanup);

  it("sends on Enter and clears the box", () => {
    const chat = fakeChat();
    render(<ChatPanel chat={chat} location={HERE} selectedId={null} onSelect={() => {}} />);
    const box = screen.getByLabelText("Message");
    fireEvent.change(box, { target: { value: "pizza please" } });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(chat.send).toHaveBeenCalledWith("pizza please", HERE);
    expect((box as HTMLTextAreaElement).value).toBe("");
  });

  it("example prompts send directly and a location hint shows when there's no location", () => {
    const chat = fakeChat();
    render(<ChatPanel chat={chat} location={null} selectedId={null} onSelect={() => {}} />);
    expect(screen.getByText(/Share your location/)).toBeTruthy();
    fireEvent.click(screen.getByText("Where can I study?"));
    expect(chat.send).toHaveBeenCalledWith("Where can I study?", null);
  });

  it("renders replies with recommendations, reasons and errors", () => {
    const onSelect = vi.fn();
    const chat = fakeChat({
      messages: [
        { id: 1, role: "user", text: "hungry" },
        {
          id: 2,
          role: "assistant",
          text: "Here are 1 places to eat.",
          constraints: null,
          recommendationDebug: null,
          searchLocation: HERE,
          warnings: ["Price information is not available for some results; budget fit is not confirmed."],
          recommendations: [
            {
              location_id: "r1",
              name: "Synthetic Diner",
              category: "food",
              latitude: 0,
              longitude: 0,
              distance_meters: 123,
              walking_minutes_estimate: 1.5,
              score: 0.81,
              components: { distance: 0.9, budget: 0.5, preference: null, quality: null },
              reasons: ["nearby", "price_unknown", "unverified_record"],
              price_status: "unknown",
              opening_status: "unknown",
              accessibility_status: "not_requested",
              verified: false,
              source_url: null,
            },
          ],
        },
        { id: 3, role: "error", text: "Can't reach the server." },
      ],
    });
    render(<ChatPanel chat={chat} location={HERE} selectedId={null} onSelect={onSelect} />);
    expect(screen.getByText("Nearby")).toBeTruthy();
    expect(screen.getByText("Price unknown")).toBeTruthy();
    expect(screen.getByText("Unverified data")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("Can't reach the server.");
    fireEvent.click(screen.getByText("Synthetic Diner"));
    expect(onSelect).toHaveBeenCalledWith("r1");
    fireEvent.click(screen.getByText("New conversation"));
    expect(chat.reset).toHaveBeenCalled();
  });

  it("describes understood constraints", () => {
    const c: Constraints = {
      intent: "find_food",
      budget: 12,
      available_time_minutes: 20,
      food_preference: ["asian"],
      service_type: null,
      transportation: "unknown",
      open_now: true,
      accessibility_requirements: [],
      location_reference: null,
      prefer_closer: true,
    };
    expect(constraintChips(c)).toEqual(["Food", "asian", "≤ $12", "20 min", "Open now", "Closer"]);
  });

  it("names the service type and tidies food words", () => {
    const base: Constraints = {
      intent: "find_service",
      budget: null,
      available_time_minutes: null,
      food_preference: [],
      service_type: "pharmacy",
      transportation: "unknown",
      open_now: null,
      accessibility_requirements: [],
      location_reference: null,
      prefer_closer: false,
    };
    expect(constraintChips(base)).toEqual(["Pharmacy"]);
    expect(constraintChips({ ...base, service_type: null })).toEqual(["Campus service"]);
    expect(constraintChips({ ...base, intent: "find_food", service_type: null, food_preference: ["campus_dining"] })).toEqual([
      "Food",
      "campus dining",
    ]);
    expect(constraintChips({ ...base, intent: "find_recreation", service_type: null })).toEqual(["Recreation"]);
  });
});
