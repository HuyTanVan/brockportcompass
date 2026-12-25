import { describe, expect, it, vi } from "vitest";

import {
  buildPlacePopup,
  categoryLabel,
  placeLinks,
  safeUrl,
  type PopupPlace,
  updatePlacePopup,
  updatePlacePopupMenu,
} from "./placePopup";

const base: PopupPlace = { id: "1", name: "Seymour Union", category: "campus_building" };

describe("safeUrl", () => {
  it("keeps http and https links", () => {
    expect(safeUrl("https://www.brockport.edu/")).toBe("https://www.brockport.edu/");
    expect(safeUrl("http://example.com")).toBe("http://example.com/");
  });

  it("drops other schemes and junk", () => {
    expect(safeUrl("javascript:alert(1)")).toBeNull();
    expect(safeUrl("data:text/html,hi")).toBeNull();
    expect(safeUrl("not a url")).toBeNull();
    expect(safeUrl(42)).toBeNull();
  });
});

describe("categoryLabel", () => {
  it("uses friendly labels and falls back for unknown categories", () => {
    expect(categoryLabel("campus_building")).toBe("Campus building");
    expect(categoryLabel("study_room")).toBe("Study room");
  });
});

describe("placeLinks", () => {
  it("orders website, extra links, then source, and drops duplicates and unsafe urls", () => {
    const links = placeLinks({
      ...base,
      source_name: "OpenStreetMap",
      source_url: "https://www.openstreetmap.org/way/1",
      attributes: {
        website: "https://www.brockport.edu/",
        links: [
          { label: "Menu", url: "https://basc1.org/dining/" },
          "https://www.brockport.edu/",
          { label: "Bad", url: "javascript:alert(1)" },
        ],
      },
    });
    expect(links).toEqual([
      { label: "Website", url: "https://www.brockport.edu/" },
      { label: "Menu", url: "https://basc1.org/dining/" },
      { label: "View on OpenStreetMap", url: "https://www.openstreetmap.org/way/1" },
    ]);
  });
});

describe("buildPlacePopup", () => {
  it("shows the fields a record has and skips missing ones", () => {
    const node = buildPlacePopup({
      ...base,
      description: "Student union with dining and offices.",
      verified: true,
      opening_hours: { format: "osm", raw: "Mo-Fr 08:00-17:00" },
      attributes: {
        address: { housenumber: "350", street: "New Campus Drive", city: "Brockport", state: "NY", postcode: "14420" },
        services_offered: ["Career Services", "Bookstore"],
      },
    });
    const content = node.textContent ?? "";
    expect(content).toContain("Seymour Union");
    expect(content).toContain("Campus building");
    expect(content).toContain("Verified");
    expect(content).toContain("Student union with dining and offices.");
    expect(content).toContain("350 New Campus Drive, Brockport, NY 14420");
    expect(content).toContain("Mo-Fr 08:00-17:00");
    expect(content).toContain("Career Services, Bookstore");
    expect(content).not.toContain("Phone");
    expect(content).not.toContain("No details yet.");
  });

  it("says when there are no details", () => {
    expect(buildPlacePopup({ ...base, attributes: {} }).textContent).toContain("No details yet.");
  });

  it("never renders source text as HTML", () => {
    const node = buildPlacePopup({ ...base, name: "<img src=x onerror=alert(1)>", attributes: {} });
    expect(node.querySelector("img")).toBeNull();
    expect(node.textContent).toContain("<img src=x onerror=alert(1)>");
  });

  it("opens links in a new tab safely", () => {
    const node = buildPlacePopup({ ...base, attributes: { website: "https://www.brockport.edu/" } });
    const a = node.querySelector("a");
    expect(a?.getAttribute("href")).toBe("https://www.brockport.edu/");
    expect(a?.target).toBe("_blank");
    expect(a?.rel).toBe("noopener noreferrer");
  });

  it("shows loading and error states", () => {
    expect(buildPlacePopup(base, "loading").textContent).toContain("Loading details…");
    expect(buildPlacePopup(base, "error").textContent).toContain("Could not load details");
  });

  it("opens the menu for the selected location and retains popup controls when details update", () => {
    const onOpenMenu = vi.fn();
    const node = buildPlacePopup(base, "loading", onOpenMenu);
    const routeContainer = node.querySelector("[data-route-panel-root]");

    node.querySelector<HTMLButtonElement>("button")?.click();
    updatePlacePopup(node, { ...base, attributes: {} });

    expect(onOpenMenu).toHaveBeenCalledWith(base.id);
    expect(node.textContent).toContain("No details yet.");
    expect(node.querySelector("[data-route-panel-root]")).toBe(routeContainer);
  });

  it("only includes the menu button when the location has a menu", () => {
    const onOpenMenu = vi.fn();
    const node = buildPlacePopup(base, "ready", onOpenMenu, false);

    expect(node.querySelector("[data-menu-button]")).toBeNull();
    updatePlacePopupMenu(node, base, onOpenMenu, true);
    expect(node.querySelector("[data-menu-button]")?.textContent).toBe("Menu");
    updatePlacePopupMenu(node, base, onOpenMenu, false);
    expect(node.querySelector("[data-menu-button]")).toBeNull();
  });
});
