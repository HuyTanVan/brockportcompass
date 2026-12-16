import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, sendChat } from "../services/api";
import type { ChatMessage, Recommendation } from "../types/chat";
import type { Coordinates } from "../types/location";

export const MAX_MESSAGE_LENGTH = 1000;

export interface ChatState {
  messages: ChatMessage[];
  pending: boolean;
  /** Recommendations from the most recent assistant reply (what the map shows). */
  latestRecommendations: Recommendation[];
  send: (text: string, location: Coordinates | null) => void;
  reset: () => void;
}

/** Turns a failed request into a message a student can act on. */
export function errorText(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 503) return "Chat isn't set up on the server yet (configure an LLM provider and model).";
    if (err.status === 502) return "The AI service isn't responding right now. Please try again.";
    if (err.status === 422) return "That message couldn't be sent. Try something shorter.";
    return `Something went wrong (error ${err.status}). Please try again.`;
  }
  return "Can't reach the server. Check your connection and try again.";
}

/**
 * Conversation with POST /chat. The backend issues the session ID on the first reply and keeps the
 * constraints; this hook only remembers the ID and the visible messages. Nothing is persisted.
 */
export function useChat(): ChatState {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pending, setPending] = useState(false);
  const sessionRef = useRef<string | null>(null);
  const nextId = useRef(1);
  const controllerRef = useRef<AbortController | null>(null);

  useEffect(() => () => controllerRef.current?.abort(), []);

  const send = useCallback((raw: string, location: Coordinates | null) => {
    const text = raw.trim();
    if (!text || text.length > MAX_MESSAGE_LENGTH || controllerRef.current) return;

    const controller = new AbortController();
    controllerRef.current = controller;
    setPending(true);
    setMessages((m) => [...m, { id: nextId.current++, role: "user", text }]);

    sendChat({ message: text, session_id: sessionRef.current, location }, controller.signal)
      .then((res) => {
        sessionRef.current = res.session_id;
        setMessages((m) => [
          ...m,
          {
            id: nextId.current++,
            role: "assistant",
            text: res.message,
            constraints: res.intent,
            recommendations: res.recommendations,
            recommendationDebug: res.recommendation_debug,
            searchLocation: location,
            warnings: res.warnings,
          },
        ]);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setMessages((m) => [...m, { id: nextId.current++, role: "error", text: errorText(err) }]);
      })
      .finally(() => {
        if (controllerRef.current === controller) {
          controllerRef.current = null;
          setPending(false);
        }
      });
  }, []);

  const reset = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    sessionRef.current = null; // a new session ID means the backend starts with no context
    setPending(false);
    setMessages([]);
  }, []);

  let latestRecommendations: Recommendation[] = [];
  for (let i = messages.length - 1; i >= 0; i--) {
    const msg = messages[i];
    if (msg.role === "assistant") {
      latestRecommendations = msg.recommendations;
      break;
    }
  }

  return { messages, pending, latestRecommendations, send, reset };
}
