import {
  DIET_OPTIONS,
  type Diet,
} from "../../types/auth";

import type {
  PreferencesDraft,
} from "../../lib/preferences";



interface Props {
  value: PreferencesDraft;
  onChange: (value: PreferencesDraft) => void;
}

export default function PreferenceFields({
  value,
  onChange,
}: Props) {
  function update<K extends keyof PreferencesDraft>(
    key: K,
    nextValue: PreferencesDraft[K],
  ) {
    onChange({
      ...value,
      [key]: nextValue,
    });
  }

  return (
    <div className="space-y-4">
      <div>
        <label className="field-label" htmlFor="city">
          City
        </label>

        <input
          id="city"
          className="field"
          placeholder="Bengaluru"
          value={value.city}
          onChange={(e) => update("city", e.target.value)}
          required
        />
      </div>

      <div>
        <label className="field-label" htmlFor="address">
          Delivery address
        </label>

        <textarea
          id="address"
          className="field resize-y"
          placeholder="Street, locality, apartment..."
          rows={2}
          value={value.address}
          onChange={(e) => update("address", e.target.value)}
          required
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="field-label" htmlFor="diet">
            Dietary preference
          </label>

          <select
            id="diet"
            className="field"
            value={value.diet}
            onChange={(e) =>
              update("diet", e.target.value as Diet)
            }
          >
            {DIET_OPTIONS.map((option) => (
              <option
                key={option.value}
                value={option.value}
              >
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="field-label" htmlFor="budget">
            Default budget (₹)
          </label>

          <input
            id="budget"
            className="field"
            type="number"
            min={1}
            step={1}
            value={Number.isNaN(value.budget) ? "" : value.budget}
            onChange={(e) =>
              update("budget", e.target.valueAsNumber)
            }
            required
          />
        </div>
      </div>

      <div>
        <label className="field-label" htmlFor="allergens">
          Allergens
        </label>

        <input
          id="allergens"
          className="field"
          placeholder="peanut, dairy, gluten"
          value={value.allergenText}
          onChange={(e) =>
            update("allergenText", e.target.value)
          }
        />

        <p className="mt-2 text-xs text-muted">
          Separate allergens with commas. Leave empty if
          none apply.
        </p>
      </div>
    </div>
  );
}