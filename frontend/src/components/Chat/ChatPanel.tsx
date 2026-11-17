import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { MAX_MESSAGE_LENGTH, type ChatState } from "../../hooks/useChat";
import type { ChatMessage, Constraints } from "../../types/chat";
import type { Coordinates } from "../../types/location";
import RecommendationCard from "../RecommendationCard/RecommendationCard";

const EXAMPLES = [
  "I'm hungry and have $12",
  "Somewhere for pizza that's open now",
  "Where can I study?",
];

/** Short chips describing what the assistant understood. */
export function constraintChips(c: Constraints): string[] {
  const chips: string[] = [];
  const intent = { find_food: "Food", find_study_space: "Study space", find_service: "Campus service", general: "Anything" };
  chips.push(intent[c.intent]);
  if (c.food_preference.length) chips.push(c.food_preference.join(", "));
  if (c.budget != null) chips.push(`≤ $${c.budget}`);
  if (c.available_time_minutes != null) chips.push(`${c.available_time_minutes} min`);
  if (c.open_now) chips.push("Open now");
  if (c.accessibility_requirements.includes("wheelchair")) chips.push("Wheelchair");
  if (c.prefer_closer) chips.push("Closer");
  return chips;
}

interface ChatPanelProps {
  chat: ChatState;
  location: Coordinates | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

function Message({ message, selectedId, onSelect }: { message: ChatMessage; selectedId: string | null; onSelect: (id: string) => void }) {
  if (message.role === "user") {
    return (
      <li className="ml-8 rounded-lg bg-blue-600 px-3 py-2 text-sm text-white">
        <span className="sr-only">You: </span>
        {message.text}
      </li>
    );
  }
  if (message.role === "error") {
    return (
      <li className="mr-8 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
        {message.text}
      </li>
    );
  }
  return (
    <li className="mr-4 space-y-2">
      <div className="rounded-lg bg-slate-100 px-3 py-2 text-sm">
        <span className="sr-only">Assistant: </span>
        {message.text}
      </div>
      {message.constraints && (
        <ul className="flex flex-wrap gap-1" aria-label="What I understood">
          {constraintChips(message.constraints).map((chip) => (
            <li key={chip} className="rounded-full border border-slate-300 px-2 py-0.5 text-xs text-slate-600">
              {chip}
            </li>
          ))}
        </ul>
      )}
      {message.recommendations.length > 0 && (
        <ol className="space-y-2">
          {message.recommendations.map((r, i) => (
            <RecommendationCard
              key={r.location_id}
              rank={i + 1}
              recommendation={r}
              selected={r.location_id === selectedId}
              onSelect={() => onSelect(r.location_id)}
            />
          ))}
        </ol>
      )}
      {message.warnings.length > 0 && (
        <details className="text-xs text-slate-500">
          <summary className="cursor-pointer">Notes about this data ({message.warnings.length})</summary>
          <ul className="mt-1 list-disc space-y-0.5 pl-4">
            {message.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </details>
      )}
    </li>
  );
}

export default function ChatPanel({ chat, location, selectedId, onSelect }: ChatPanelProps) {
  const [draft, setDraft] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  const { messages, pending, send, reset } = chat;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages.length, pending]);

  const submit = (text: string) => {
    if (!text.trim() || pending) return;
    send(text, location);
    setDraft("");
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(draft);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit(draft);
    }
  };

  return (
    <section aria-labelledby="chat-heading" className="flex min-h-0 flex-col gap-3">
      <div className="flex items-baseline justify-between">
        <h2 id="chat-heading" className="text-base font-semibold">
          Ask BrockportAI
        </h2>
        {messages.length > 0 && (
          <button type="button" onClick={reset} className="text-xs text-blue-700 underline">
            New conversation
          </button>
        )}
      </div>

      {messages.length === 0 ? (
        <div className="space-y-2">
          <p className="text-sm text-slate-600">Say what you need. I'll search the campus places I know about.</p>
          {!location && (
            <p className="rounded-md bg-amber-50 p-2 text-xs text-amber-800">
              Share your location or pick a spot on the map so I can find places near you.
            </p>
          )}
          <ul className="flex flex-wrap gap-2">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => submit(example)}
                  className="rounded-full border border-slate-300 px-3 py-1 text-xs hover:bg-slate-100"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <ol className="space-y-3" aria-live="polite" aria-label="Conversation">
          {messages.map((m) => (
            <Message key={m.id} message={m} selectedId={selectedId} onSelect={onSelect} />
          ))}
          {pending && (
            <li className="mr-8 rounded-lg bg-slate-100 px-3 py-2 text-sm text-slate-500">Thinking…</li>
          )}
        </ol>
      )}
      <div ref={endRef} />

      <form onSubmit={onSubmit} className="sticky bottom-0 flex gap-2 bg-white pt-1">
        <label htmlFor="chat-input" className="sr-only">
          Message
        </label>
        <textarea
          id="chat-input"
          rows={2}
          value={draft}
          maxLength={MAX_MESSAGE_LENGTH}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="e.g. Cheap Asian food, I have 20 minutes"
          className="min-w-0 flex-1 resize-none rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={pending || !draft.trim()}
          className="self-end rounded-md bg-blue-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </section>
  );
}
