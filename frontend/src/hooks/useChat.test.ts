import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../services/api";
import { errorText, useChat } from "./useChat";

// Synthetic API payloads — not real destinations.
const rec = {
  location_id: "r1",
  name: "Synthetic Diner",
  category: "food",
  latitude: 0,
  longitude: 0,
  distance_meters: 120,
  walking_minutes_estimate: 1.4,
  score: 0.8,
  components: { distance: 0.9, budget: null, preference: null, quality: null },
  reasons: ["nearby", "unverified_record"],
  price_status: "not_requested",
  opening_status: "unknown",
  accessibility_status: "not_requested",
  verified: false,
  source_url: null,
};

function reply(sessionId: string, recommendations: unknown[] = [rec]) {
  return {
    session_id: sessionId,
    message: "Here are some places.",
    intent: null,
    needs_clarification: false,
    recommendations,
    recommendation_debug: null,
    route: null,
    warnings: ["Some results have not been verified by a person."],
  };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

const HERE = { latitude: 0, longitude: 0 };

describe("useChat", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn(() => Promise.resolve(json(reply("sess-1"))));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => vi.unstubAllGlobals());

  const body = (call: number) => JSON.parse(fetchMock.mock.calls[call][1].body as string);

  it("sends the message and location, then reuses the session id", async () => {
    const { result } = renderHook(() => useChat());

    act(() => result.current.send("  hungry  ", HERE));
    expect(result.current.pending).toBe(true);
    await waitFor(() => expect(result.current.pending).toBe(false));

    expect(body(0)).toEqual({ message: "hungry", session_id: null, location: HERE });
    expect(result.current.messages.map((m) => m.role)).toEqual(["user", "assistant"]);
    expect(result.current.latestRecommendations).toHaveLength(1);
    expect(result.current.messages[1]).toMatchObject({
      role: "assistant",
      recommendationDebug: null,
      searchLocation: HERE,
    });

    act(() => result.current.send("only pizza", null));
    await waitFor(() => expect(result.current.pending).toBe(false));
    expect(body(1)).toMatchObject({ session_id: "sess-1", location: null });
  });

  it("ignores empty messages and sends while one is pending", async () => {
    const { result } = renderHook(() => useChat());
    act(() => result.current.send("   ", HERE));
    expect(fetchMock).not.toHaveBeenCalled();

    act(() => {
      result.current.send("one", HERE);
      result.current.send("two", HERE);
    });
    await waitFor(() => expect(result.current.pending).toBe(false));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shows a readable error and keeps the conversation going", async () => {
    fetchMock.mockResolvedValueOnce(json({ detail: "not configured" }, 503));
    const { result } = renderHook(() => useChat());
    act(() => result.current.send("hungry", HERE));
    await waitFor(() => expect(result.current.pending).toBe(false));
    expect(result.current.messages[1]).toMatchObject({
      role: "error",
      text: expect.stringContaining("LLM provider and model"),
    });
  });

  it("reset clears messages and starts a new session", async () => {
    const { result } = renderHook(() => useChat());
    act(() => result.current.send("hungry", HERE));
    await waitFor(() => expect(result.current.pending).toBe(false));

    act(() => result.current.reset());
    expect(result.current.messages).toEqual([]);
    expect(result.current.latestRecommendations).toEqual([]);

    act(() => result.current.send("study", HERE));
    await waitFor(() => expect(result.current.pending).toBe(false));
    expect(body(1).session_id).toBeNull();
  });

  it("maps errors to plain-language text", () => {
    expect(errorText(new ApiError(502, null, "/chat"))).toMatch(/try again/i);
    expect(errorText(new ApiError(422, null, "/chat"))).toMatch(/shorter/);
    expect(errorText(new TypeError("Failed to fetch"))).toMatch(/Can't reach the server/);
  });
});
