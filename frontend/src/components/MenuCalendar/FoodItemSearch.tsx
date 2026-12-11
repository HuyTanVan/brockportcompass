import { useEffect, useId, useMemo, useState } from "react";

import type { MenuItemEditor } from "../../types/menu";

interface FoodItemSearchProps {
  items: MenuItemEditor[];
  selectedItemId: string;
  onSelect: (itemId: string) => void;
}

export default function FoodItemSearch({ items, selectedItemId, onSelect }: FoodItemSearchProps) {
  const listboxId = useId();
  const selectedItem = items.find((item) => item.id === selectedItemId);
  const [query, setQuery] = useState(selectedItem?.name ?? "");
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  useEffect(() => {
    if (!open) setQuery(selectedItem?.name ?? "");
  }, [open, selectedItem?.name]);

  const results = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase();
    return items
      .filter((item) => !normalizedQuery || item.name.toLocaleLowerCase().includes(normalizedQuery))
      .slice(0, 10);
  }, [items, query]);

  const chooseItem = (item: MenuItemEditor) => {
    onSelect(item.id);
    setQuery(item.name);
    setOpen(false);
    setActiveIndex(0);
  };

  return (
    <div className="relative min-w-0">
      <label className="flex flex-col gap-1 text-xs font-medium text-slate-600">
        Food item
        <input
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={open && results.length > 0}
          aria-controls={listboxId}
          aria-activedescendant={open && results[activeIndex] ? `${listboxId}-${results[activeIndex].id}` : undefined}
          autoComplete="off"
          className="min-w-0 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
          placeholder="Search food items"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
            setActiveIndex(0);
            if (selectedItemId) onSelect("");
          }}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown" && results.length > 0) {
              event.preventDefault();
              setOpen(true);
              setActiveIndex((index) => (index + 1) % results.length);
            } else if (event.key === "ArrowUp" && results.length > 0) {
              event.preventDefault();
              setOpen(true);
              setActiveIndex((index) => (index - 1 + results.length) % results.length);
            } else if (event.key === "Enter" && open && results[activeIndex]) {
              event.preventDefault();
              chooseItem(results[activeIndex]);
            } else if (event.key === "Escape") {
              setOpen(false);
              setQuery(selectedItem?.name ?? "");
            }
          }}
        />
      </label>
      {open && results.length > 0 && (
        <ul
          id={listboxId}
          role="listbox"
          aria-label="Food item search results"
          className="absolute z-20 mt-1 max-h-52 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg"
        >
          {results.map((item, index) => (
            <li
              key={item.id}
              id={`${listboxId}-${item.id}`}
              role="option"
              aria-selected={item.id === selectedItemId}
              className={`cursor-pointer px-3 py-2 text-sm text-slate-800 hover:bg-brand-50 ${
                index === activeIndex ? "bg-brand-50" : ""
              }`}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => chooseItem(item)}
            >
              {item.name}
            </li>
          ))}
        </ul>
      )}
      {open && query.trim() && results.length === 0 && (
        <p role="status" className="absolute z-20 mt-1 w-full rounded-lg border border-slate-200 bg-white p-3 text-sm text-slate-600 shadow-lg">
          No matching food items.
        </p>
      )}
    </div>
  );
}
