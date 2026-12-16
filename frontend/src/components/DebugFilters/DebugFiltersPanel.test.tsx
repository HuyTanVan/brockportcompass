import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { RecommendationResponse } from "../../types/recommendation";
import type { ChatMessage } from "../../types/chat";
import DebugFiltersPanel from "./DebugFiltersPanel";

const response: RecommendationResponse = {
  method: "weighted",
  intent: "find_service",
  category: "service",
  effective_weights: { distance: 1 },
  candidates_considered: 3,
  excluded: { service_type_mismatch: 2 },
  recommendations: [
    {
      location_id: "pharmacy-1",
      name: "Synthetic Pharmacy",
      category: "service",
      latitude: 43.2,
      longitude: -77.9,
      distance_meters: 125,
      walking_minutes_estimate: 1.5,
      score: 0.9,
      components: { distance: 0.9, budget: 0.5, preference: null, quality: null },
      reasons: ["nearby"],
      price_status: "unknown",
      opening_status: "unknown",
      accessibility_status: "unknown",
      verified: true,
      source_url: null,
    },
  ],
  warnings: ["Some service data is incomplete."],
};

const chatSearch: Extract<ChatMessage, { role: "assistant" }> = {
  id: 2,
  role: "assistant",
  text: "I found a nearby pharmacy.",
  constraints: {
    intent: "find_service",
    budget: 15,
    available_time_minutes: 20,
    food_preference: ["pizza"],
    service_type: "pharmacy",
    transportation: "unknown",
    open_now: true,
    accessibility_requirements: ["wheelchair"],
    location_reference: null,
    prefer_closer: true,
  },
  recommendations: response.recommendations,
  recommendationDebug: response,
  searchLocation: { latitude: 43.2, longitude: -77.9 },
  warnings: [],
};

describe("DebugFiltersPanel", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("sends selected filters and displays why the result was ranked", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => response,
    });
    vi.stubGlobal("fetch", fetchMock);
    const onResults = vi.fn();

    render(
      <DebugFiltersPanel
        location={{ latitude: 43.2, longitude: -77.9 }}
        chatSearch={null}
        selectedId={null}
        onSelect={vi.fn()}
        onClose={vi.fn()}
        onResults={onResults}
      />,
    );

    fireEvent.change(screen.getByLabelText("What are you looking for?"), { target: { value: "find_service" } });
    fireEvent.change(screen.getByLabelText("Service type"), { target: { value: "pharmacy" } });
    fireEvent.change(screen.getByLabelText(/Maximum budget/), { target: { value: "15" } });
    fireEvent.change(screen.getByLabelText(/Available time/), { target: { value: "20" } });
    fireEvent.change(screen.getByLabelText("Food preferences"), { target: { value: "pizza" } });
    fireEvent.change(screen.getByLabelText("Opening status"), { target: { value: "true" } });
    fireEvent.change(screen.getByLabelText("Search radius"), { target: { value: "5000" } });
    fireEvent.click(screen.getByLabelText("Require wheelchair accessibility"));
    fireEvent.click(screen.getByLabelText(/Strict:/));
    fireEvent.change(screen.getByLabelText("Ranking method"), { target: { value: "distance" } });
    fireEvent.change(screen.getByLabelText("Max results"), { target: { value: "10" } });
    fireEvent.change(screen.getByLabelText("Evaluate hours at (optional)"), { target: { value: "2026-12-02T12:30" } });
    fireEvent.click(screen.getByRole("button", { name: "Run recommendation" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());
    await waitFor(() => expect(onResults).toHaveBeenCalledWith(response));
    expect(screen.getByText(/nearby candidates; showing/)).toBeTruthy();
    const requestBody = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(requestBody).toEqual({
      latitude: 43.2,
      longitude: -77.9,
      intent: "find_service",
      budget: 15,
      available_time_minutes: 20,
      food_preference: ["pizza"],
      service_type: "pharmacy",
      open_now: true,
      accessibility_requirements: ["wheelchair"],
      strict: true,
      radius_meters: 5000,
      limit: 10,
      method: "distance",
      weights: { distance: 0.4, budget: 0.2, preference: 0.3, quality: 0.1 },
      at_time: "2026-12-02T12:30",
    });
    expect(onResults).toHaveBeenCalledWith(response);
    expect(screen.getByText("Synthetic Pharmacy")).toBeTruthy();
    expect(screen.getByText(/service type: 2/i)).toBeTruthy();
    fireEvent.click(screen.getByText("How this score was influenced"));
    expect(screen.getByText(/90% score × 100% weight/)).toBeTruthy();
  }, 15_000);

  it("uses the distance-heavy weights for the closer option and reports API errors", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({ detail: "Invalid request" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <DebugFiltersPanel
        location={{ latitude: 43.2, longitude: -77.9 }}
        chatSearch={null}
        selectedId={null}
        onSelect={vi.fn()}
        onClose={vi.fn()}
        onResults={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByLabelText("Prefer closer (distance-heavy weights)"));
    fireEvent.click(screen.getByRole("button", { name: "Run recommendation" }));
    await screen.findByRole("alert");

    const requestBody = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(requestBody.weights).toEqual({ distance: 0.7, budget: 0.1, preference: 0.15, quality: 0.05 });
    expect(screen.getByText("Invalid request")).toBeTruthy();
  });

  it("loads the latest chat filters and recommendation diagnostics", () => {
    render(
      <DebugFiltersPanel
        location={null}
        chatSearch={chatSearch}
        selectedId={null}
        onSelect={vi.fn()}
        onClose={vi.fn()}
        onResults={vi.fn()}
      />,
    );

    expect((screen.getByLabelText("Latitude") as HTMLInputElement).value).toBe("43.2");
    expect((screen.getByLabelText("Longitude") as HTMLInputElement).value).toBe("-77.9");
    expect((screen.getByLabelText("What are you looking for?") as HTMLSelectElement).value).toBe("find_service");
    expect((screen.getByLabelText("Service type") as HTMLSelectElement).value).toBe("pharmacy");
    expect((screen.getByLabelText(/Maximum budget/) as HTMLInputElement).value).toBe("15");
    expect((screen.getByLabelText(/Available time/) as HTMLInputElement).value).toBe("20");
    expect((screen.getByLabelText("Opening status") as HTMLSelectElement).value).toBe("true");
    expect((screen.getByLabelText("Require wheelchair accessibility") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Prefer closer (distance-heavy weights)") as HTMLInputElement).checked).toBe(true);
    expect(screen.getByText(/nearby candidates; showing/)).toBeTruthy();
    expect(screen.getByText("Synthetic Pharmacy")).toBeTruthy();
  });
});
