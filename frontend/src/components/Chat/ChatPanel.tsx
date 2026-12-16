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
  const intent = {
    find_food: "Food",
    find_study_space: "Study space",
    find_service: "Campus service",
    find_recreation: "Recreation",
    general: "Anything",
  };
  const service = { bank: "Bank / ATM", pharmacy: "Pharmacy", post_office: "Post office", clinic: "Clinic", grocery: "Groceries" };
  chips.push(c.intent === "find_service" && c.service_type ? service[c.service_type] : intent[c.intent]);
  if (c.food_preference.length) chips.push(c.food_preference.map((p) => p.replace(/_/g, " ")).join(", "));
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

/** The assistant's round avatar. */
function Avatar() {
  return (
    <span
      aria-hidden="true"
      className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-700 text-[11px] font-bold text-gold-300 ring-2 ring-brand-100"
    >
      AI
    </span>
  );
}

function SendIcon() {
  return (
    <svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true" className="h-4 w-4">
      <path d="M3.1 2.3a.75.75 0 0 0-1 .9l1.9 6.05h6.25a.75.75 0 0 1 0 1.5H4l-1.9 6.05a.75.75 0 0 0 1 .9l15-7a.75.75 0 0 0 0-1.36l-15-7.04Z" />
    </svg>
  );
}

function Message({ message, selectedId, onSelect }: { message: ChatMessage; selectedId: string | null; onSelect: (id: string) => void }) {
  if (message.role === "user") {
    return (
      <li className="ml-10 flex justify-end">
        <p className="rounded-2xl rounded-br-md bg-brand-700 px-3.5 py-2 text-sm leading-relaxed text-white shadow-sm">
          <span className="sr-only">You: </span>
          {message.text}
        </p>
      </li>
    );
  }
  if (message.role === "error") {
    return (
      <li
        className="mr-6 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
        role="alert"
      >
        <span aria-hidden="true" className="font-bold">!</span>
        <span>{message.text}</span>
      </li>
    );
  }
  return (
    <li className="flex gap-2">
      <Avatar />
      <div className="min-w-0 flex-1 space-y-2">
        <p className="rounded-2xl rounded-tl-md border border-slate-200 bg-white px-3.5 py-2 text-sm leading-relaxed text-slate-800 shadow-sm">
          <span className="sr-only">Assistant: </span>
          {message.text}
        </p>
        {message.constraints && (
          <ul className="flex flex-wrap gap-1" aria-label="What I understood">
            {constraintChips(message.constraints).map((chip) => (
              <li
                key={chip}
                className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-800 ring-1 ring-brand-100"
              >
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
          <details className="group rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-500">
            <summary className="cursor-pointer select-none hover:text-slate-700">
              Notes about this data ({message.warnings.length})
            </summary>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {message.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </details>
        )}
      </div>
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
    <section aria-labelledby="chat-heading" className="flex min-h-0 flex-col gap-4">
      <div className="flex items-center justify-between">
        <h2 id="chat-heading" className="text-base font-semibold text-brand-900">
          Ask Brockport Compass
        </h2>
        {messages.length > 0 && (
          <button
            type="button"
            onClick={reset}
            className="rounded-full px-2.5 py-1 text-xs font-medium text-brand-700 ring-1 ring-brand-200 transition hover:bg-brand-50"
          >
            New conversation
          </button>
        )}
      </div>

      {messages.length === 0 ? (
        <div className="space-y-3">
          <div className="flex gap-2">
            <Avatar />
            <p className="rounded-2xl rounded-tl-md border border-slate-200 bg-white px-3.5 py-2 text-sm leading-relaxed text-slate-700 shadow-sm">
              Hi! Say what you need. I'll search the campus places I know about.
            </p>
          </div>
          {!location && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              Share your location or pick a spot on the map so I can find places near you.
            </p>
          )}
          <div>
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Try asking</p>
            <ul className="flex flex-wrap gap-2">
              {EXAMPLES.map((example) => (
                <li key={example}>
                  <button
                    type="button"
                    onClick={() => submit(example)}
                    className="rounded-full border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-800 transition hover:border-brand-400 hover:bg-brand-100"
                  >
                    {example}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : (
        <ol className="space-y-4" aria-live="polite" aria-label="Conversation">
          {messages.map((m) => (
            <Message key={m.id} message={m} selectedId={selectedId} onSelect={onSelect} />
          ))}
          {pending && (
            <li className="flex gap-2">
              <Avatar />
              <span className="inline-flex items-center gap-1 rounded-2xl rounded-tl-md border border-slate-200 bg-white px-3.5 py-3 shadow-sm">
                <span className="sr-only">Thinking…</span>
                {[0, 150, 300].map((delay) => (
                  <span
                    key={delay}
                    aria-hidden="true"
                    className="typing-dot h-1.5 w-1.5 rounded-full bg-brand-600"
                    style={{ animationDelay: `${delay}ms` }}
                  />
                ))}
              </span>
            </li>
          )}
        </ol>
      )}
      <div ref={endRef} />

      <form onSubmit={onSubmit} className="sticky bottom-0 -mx-1 bg-white px-1 pb-1 pt-2">
        <label htmlFor="chat-input" className="sr-only">
          Message
        </label>
        <div className="flex items-end gap-2 rounded-2xl border border-slate-300 bg-white p-1.5 shadow-sm transition focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-100">
          <textarea
            id="chat-input"
            rows={2}
            value={draft}
            maxLength={MAX_MESSAGE_LENGTH}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="e.g. Cheap Asian food, I have 20 minutes"
            className="min-w-0 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm placeholder:text-slate-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={pending || !draft.trim()}
            aria-label="Send"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white transition hover:bg-brand-800 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            <SendIcon />
          </button>
        </div>
        <p className="mt-1 px-1 text-[10px] text-slate-400">Enter to send · Shift+Enter for a new line</p>
      </form>
    </section>
  );
}
