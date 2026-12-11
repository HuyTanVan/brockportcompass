import { useState, type FormEvent } from "react";

import type { MenuAllergen, MenuIngredient, MenuItemEditorInput } from "../../types/menu";

interface MenuItemEditorFormProps {
  initialItem: MenuItemEditorInput;
  saving: boolean;
  onSave: (item: MenuItemEditorInput) => void;
  onCancel: () => void;
}

function nullableNumber(value: string): string | null {
  return value === "" ? null : value;
}

export default function MenuItemEditorForm({
  initialItem,
  saving,
  onSave,
  onCancel,
}: MenuItemEditorFormProps) {
  const [item, setItem] = useState(initialItem);
  const setField = <K extends keyof MenuItemEditorInput>(key: K, value: MenuItemEditorInput[K]) => {
    setItem((current) => ({ ...current, [key]: value }));
  };
  const updateIngredient = (index: number, patch: Partial<MenuIngredient>) => {
    setField(
      "ingredients",
      item.ingredients.map((ingredient, ingredientIndex) =>
        ingredientIndex === index ? { ...ingredient, ...patch } : ingredient,
      ),
    );
  };
  const updateAllergen = (index: number, patch: Partial<MenuAllergen>) => {
    setField(
      "allergens",
      item.allergens.map((allergen, allergenIndex) =>
        allergenIndex === index ? { ...allergen, ...patch } : allergen,
      ),
    );
  };
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSave({ ...item, name: item.name.trim() });
  };

  return (
    <form className="space-y-4 rounded-xl border border-brand-200 bg-brand-50/50 p-4" onSubmit={onSubmit}>
      <h4 className="font-semibold text-brand-900">Food item details</h4>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
          Name
          <input
            required
            maxLength={150}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2"
            value={item.name}
            onChange={(event) => setField("name", event.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
          Category
          <input
            maxLength={100}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2"
            value={item.category ?? ""}
            onChange={(event) => setField("category", event.target.value || null)}
          />
        </label>
      </div>
      <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
        Description
        <textarea
          rows={2}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2"
          value={item.description ?? ""}
          onChange={(event) => setField("description", event.target.value || null)}
        />
      </label>

      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-slate-700">Nutrition</legend>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <label className="flex flex-col gap-1 text-xs text-slate-600">
            Calories
            <input
              type="number"
              min="0"
              step="1"
              className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={item.calories ?? ""}
              onChange={(event) => setField("calories", event.target.value === "" ? null : Number(event.target.value))}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-600">
            Serving size
            <input
              type="number"
              min="0.01"
              step="0.01"
              className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={item.serving_size ?? ""}
              onChange={(event) => setField("serving_size", nullableNumber(event.target.value))}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-600">
            Serving unit
            <input
              maxLength={30}
              className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={item.serving_unit ?? ""}
              onChange={(event) => setField("serving_unit", event.target.value || null)}
            />
          </label>
          {([
            ["protein", "Protein (g)"],
            ["carbohydrates", "Carbs (g)"],
            ["fat", "Fat (g)"],
            ["fiber", "Fiber (g)"],
            ["sugar", "Sugar (g)"],
            ["sodium", "Sodium (mg)"],
          ] as const).map(([field, label]) => (
            <label key={field} className="flex flex-col gap-1 text-xs text-slate-600">
              {label}
              <input
                type="number"
                min="0"
                step="0.01"
                className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
                value={item[field] ?? ""}
                onChange={(event) => setField(field, nullableNumber(event.target.value))}
              />
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-slate-700">Dietary details</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          {([
            ["is_vegetarian", "Vegetarian"],
            ["is_vegan", "Vegan"],
            ["is_gluten_free", "Gluten-free"],
          ] as const).map(([field, label]) => (
            <label key={field} className="flex flex-col gap-1 text-sm text-slate-700">
              {label}
              <select
                className="rounded-lg border border-slate-300 bg-white px-2 py-2"
                value={item[field] === null ? "" : String(item[field])}
                onChange={(event) =>
                  setField(field, event.target.value === "" ? null : event.target.value === "true")
                }
              >
                <option value="">Unknown</option>
                <option value="true">Yes</option>
                <option value="false">No</option>
              </select>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="text-sm font-semibold text-slate-700">Ingredients</legend>
        <div className="flex justify-end">
          <button
            type="button"
            className="text-xs font-semibold text-brand-700 underline"
            onClick={() => setField("ingredients", [...item.ingredients, { name: "", quantity: null, unit: null }])}
          >
            Add ingredient
          </button>
        </div>
        {item.ingredients.map((ingredient, index) => (
          <div key={index} className="grid grid-cols-[minmax(0,1fr)_6rem_6rem_auto] gap-2">
            <input
              aria-label={`Ingredient ${index + 1}`}
              required
              maxLength={150}
              placeholder="Ingredient"
              className="min-w-0 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={ingredient.name}
              onChange={(event) => updateIngredient(index, { name: event.target.value })}
            />
            <input
              aria-label={`Ingredient ${index + 1} quantity`}
              type="number"
              min="0"
              step="0.01"
              placeholder="Quantity"
              className="w-24 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={ingredient.quantity ?? ""}
              onChange={(event) => updateIngredient(index, { quantity: nullableNumber(event.target.value) })}
            />
            <input
              aria-label={`Ingredient ${index + 1} unit`}
              maxLength={30}
              placeholder="Unit"
              className="w-24 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={ingredient.unit ?? ""}
              onChange={(event) => updateIngredient(index, { unit: event.target.value || null })}
            />
            <button
              type="button"
              aria-label={`Remove ingredient ${index + 1}`}
              className="px-2 text-slate-600 hover:text-red-700"
              onClick={() => setField("ingredients", item.ingredients.filter((_, i) => i !== index))}
            >
              Remove
            </button>
          </div>
        ))}
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="text-sm font-semibold text-slate-700">Allergens</legend>
        <div className="flex justify-end">
          <button
            type="button"
            className="text-xs font-semibold text-brand-700 underline"
            onClick={() =>
              setField("allergens", [...item.allergens, { name: "", status: "Contains" }])
            }
          >
            Add allergen
          </button>
        </div>
        {item.allergens.map((allergen, index) => (
          <div key={index} className="grid grid-cols-[minmax(0,1fr)_minmax(0,12rem)_auto] gap-2">
            <input
              aria-label={`Allergen ${index + 1}`}
              required
              maxLength={100}
              placeholder="Allergen"
              className="min-w-0 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={allergen.name}
              onChange={(event) => updateAllergen(index, { name: event.target.value })}
            />
            <select
              aria-label={`Allergen ${index + 1} status`}
              className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
              value={allergen.status}
              onChange={(event) =>
                updateAllergen(index, {
                  status: event.target.value as MenuAllergen["status"],
                })
              }
            >
              <option>Contains</option>
              <option>May Contain</option>
              <option>Cross Contact Risk</option>
            </select>
            <button
              type="button"
              aria-label={`Remove allergen ${index + 1}`}
              className="px-2 text-slate-600 hover:text-red-700"
              onClick={() => setField("allergens", item.allergens.filter((_, i) => i !== index))}
            >
              Remove
            </button>
          </div>
        ))}
      </fieldset>

      <div className="flex justify-end gap-2">
        <button type="button" className="rounded-lg px-3 py-2 text-sm text-slate-700 hover:bg-slate-100" onClick={onCancel}>
          Cancel
        </button>
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-brand-700 px-3 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-50"
        >
          {saving ? "Saving item…" : "Save food item"}
        </button>
      </div>
    </form>
  );
}
