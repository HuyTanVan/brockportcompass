/**
 * Builds the DOM shown in a map popup when a destination is clicked.
 *
 * Every field is optional: sections only render when the record has data, so
 * new fields (description, links, ...) show up as soon as they are added to the
 * dataset. All source text goes in via textContent, never as HTML.
 */

import type { Destination } from "../../types/destination";

/** What the popup can show. Chat recommendations only carry the basic fields until details load. */
export type PopupPlace = Pick<Destination, "id" | "name" | "category"> &
  Partial<Omit<Destination, "id" | "name" | "category">>;

export interface PopupLink {
  label: string;
  url: string;
}

const CATEGORY_LABELS: Record<string, string> = {
  food: "Food",
  library: "Library",
  service: "Campus service",
  recreation: "Recreation",
  campus_building: "Campus building",
  residence: "Residence hall",
};

export function categoryLabel(category: string): string {
  return CATEGORY_LABELS[category] ?? category.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

/** Only http(s) links are shown; anything else (javascript:, data:, junk) is dropped. */
export function safeUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value.trim());
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function text(value: unknown): string | null {
  if (typeof value === "string") return value.trim() || null;
  if (Array.isArray(value)) {
    const parts = value.filter((v): v is string => typeof v === "string" && v.trim() !== "");
    return parts.length > 0 ? parts.join(", ") : null;
  }
  return null;
}

function formatAddress(address: unknown): string | null {
  if (typeof address === "string") return text(address);
  if (!address || typeof address !== "object") return null;
  const a = address as Record<string, unknown>;
  const street = [a.housenumber, a.street].filter((p) => typeof p === "string" && p).join(" ");
  const cityLine = [a.city, [a.state, a.postcode].filter((p) => typeof p === "string" && p).join(" ")]
    .filter((p) => typeof p === "string" && p)
    .join(", ");
  return [street, cityLine].filter(Boolean).join(", ") || null;
}

/**
 * Links in display order: website, then any `attributes.links` entries
 * ([{label, url}] or plain URL strings), then the data source. Duplicates are dropped.
 */
export function placeLinks(place: PopupPlace): PopupLink[] {
  const attrs = place.attributes ?? {};
  const candidates: { label: string; url: unknown }[] = [{ label: "Website", url: attrs.website }];

  if (Array.isArray(attrs.links)) {
    for (const entry of attrs.links) {
      if (typeof entry === "string") candidates.push({ label: "Link", url: entry });
      else if (entry && typeof entry === "object") {
        const e = entry as Record<string, unknown>;
        candidates.push({ label: text(e.label) ?? "Link", url: e.url });
      }
    }
  }
  if (place.source_url) {
    candidates.push({ label: place.source_name ? `View on ${place.source_name}` : "Source", url: place.source_url });
  }

  const seen = new Set<string>();
  const links: PopupLink[] = [];
  for (const c of candidates) {
    const url = safeUrl(c.url);
    if (url && !seen.has(url)) {
      seen.add(url);
      links.push({ label: c.label, url });
    }
  }
  return links;
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, content?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (content !== undefined) node.textContent = content;
  return node;
}

function row(label: string, value: string | null): HTMLElement | null {
  if (!value) return null;
  const wrap = el("div", "mt-1.5");
  wrap.append(el("div", "text-[11px] font-semibold uppercase tracking-wide text-slate-500", label));
  wrap.append(el("div", "text-slate-700", value));
  return wrap;
}

export function buildPlacePopup(place: PopupPlace, status: "ready" | "loading" | "error" = "ready"): HTMLElement {
  const root = el("div", "max-h-72 w-64 overflow-y-auto pr-1 text-sm text-slate-800");
  root.setAttribute("data-testid", "place-popup");

  root.append(el("h3", "pr-4 text-base font-semibold leading-snug text-brand-800", place.name));

  const meta = el("div", "mt-1 flex flex-wrap items-center gap-1.5 text-xs");
  meta.append(el("span", "rounded-full bg-brand-50 px-2 py-0.5 font-medium text-brand-800", categoryLabel(place.category)));
  if (place.verified !== undefined) {
    meta.append(
      place.verified
        ? el("span", "rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-700", "Verified")
        : el("span", "rounded-full bg-amber-50 px-2 py-0.5 text-amber-700", "Unverified"),
    );
  }
  root.append(meta);

  if (status === "loading") {
    root.append(el("p", "mt-2 text-xs text-slate-500", "Loading details…"));
    return root;
  }
  if (status === "error") {
    root.append(el("p", "mt-2 text-xs text-red-600", "Could not load details for this place."));
    return root;
  }

  const attrs = place.attributes ?? {};
  const description = text(place.description);
  if (description) root.append(el("p", "mt-2 text-slate-700", description));

  const rows = [
    row("Address", formatAddress(attrs.address)),
    row("Hours", text(place.opening_hours?.raw)),
    row("Phone", text(attrs.phone)),
    row("Cuisine", text(attrs.cuisine)?.replace(/_/g, " ") ?? null),
    row("Services", text(attrs.services_offered)),
    row("Study space", text(attrs.study_notes)),
    row("Accessibility", text(attrs.accessibility_notes)),
    row("Notes", text(attrs.notes)),
  ].filter((r): r is HTMLElement => r !== null);
  root.append(...rows);

  if (!description && rows.length === 0) {
    root.append(el("p", "mt-2 text-xs italic text-slate-500", "No details yet."));
  }

  const links = placeLinks(place);
  if (links.length > 0) {
    const list = el("ul", "mt-2.5 flex flex-col gap-1 border-t border-slate-100 pt-2");
    for (const link of links) {
      const a = el("a", "font-medium text-brand-700 underline-offset-2 hover:underline", `${link.label} ↗`);
      a.href = link.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      const li = el("li", "");
      li.append(a);
      list.append(li);
    }
    root.append(list);
  }

  return root;
}
