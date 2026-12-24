export type Diet =
  | "veg"
  | "nonveg"
  | "jain"
  | "eggetarian";

export interface UserProfile {
  id: string;
  name?: string;
  email?: string | null;
  city: string;
  address: string;
  diet: Diet;
  allergens: string[];
  budget?: number;
  budget_paise?: number;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface PreferencesInput {
  city: string;
  address: string;
  diet: Diet;
  allergens: string[];
  budget: number;
}

export interface SignupInput extends PreferencesInput {
  name: string;
  email: string;
  password: string;
}

export interface AuthResponse {
  token?: string;
  access_token?: string;
  token_type?: string;
}

export const DIET_OPTIONS: {
  value: Diet;
  label: string;
}[] = [
  { value: "veg", label: "Vegetarian" },
  { value: "nonveg", label: "Non-vegetarian" },
  { value: "jain", label: "Jain" },
  { value: "eggetarian", label: "Eggetarian" },
];

export function profileBudget(profile: UserProfile): number {
  if (typeof profile.budget === "number") {
    return profile.budget;
  }

  if (typeof profile.budget_paise === "number") {
    return profile.budget_paise / 100;
  }

  return 500;
}