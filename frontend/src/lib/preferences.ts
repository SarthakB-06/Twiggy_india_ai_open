import type {
  Diet,
  PreferencesInput,
} from "../types/auth";

export interface PreferencesDraft {
  city: string;
  address: string;
  diet: Diet;
  allergenText: string;
  budget: number;
}

export function normalizePreferences(
  draft: PreferencesDraft,
): PreferencesInput {
  return {
    city: draft.city.trim(),
    address: draft.address.trim(),
    diet: draft.diet,
    budget: draft.budget,

    allergens: [
      ...new Set(
        draft.allergenText
          .split(",")
          .map((item) => item.trim().toLowerCase())
          .filter(Boolean),
      ),
    ],
  };
}