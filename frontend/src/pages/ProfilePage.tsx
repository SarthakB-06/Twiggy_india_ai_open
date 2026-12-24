import { useState, type FormEvent } from "react";
import { ShieldCheck, LoaderCircle } from "lucide-react";

import { useAuthStore } from "../stores/authStore";
import { profileBudget } from "../types/auth";

import PreferenceFields from "../components/auth/PreferenceFields";

import {
  normalizePreferences,
  type PreferencesDraft,
} from "../lib/preferences";

export default function ProfilePage() {
  const user = useAuthStore((state) => state.user);

  const updateProfile = useAuthStore(
    (state) => state.updateProfile,
  );

  const [draft, setDraft] = useState<PreferencesDraft>({
    city: user?.city ?? "",
    address: user?.address ?? "",
    diet: user?.diet ?? "veg",
    allergenText: user?.allergens.join(", ") ?? "",
    budget: user ? profileBudget(user) : 500,
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();

    if (loading) return;

    setLoading(true);
    setError("");
    setSuccess(false);

    try {
      await updateProfile(normalizePreferences(draft));
      setSuccess(true);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Unable to update your profile.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-10 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">
        Your profile
      </h1>

      <p className="mt-2 text-muted">
        Manage how Genie finds food for you.
      </p>

      <section className="panel mt-8 flex items-center gap-4 p-6">
        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-twiggy-100 text-xl font-bold text-twiggy-700">
          {(user?.name || user?.email || "U")
            .charAt(0)
            .toUpperCase()}
        </div>

        <div className="min-w-0">
          <p className="truncate font-semibold">
            {user?.name || "Twiggy member"}
          </p>

          <p className="truncate text-sm text-muted">
            {user?.email}
          </p>
        </div>
      </section>

      <section className="panel mt-6 p-5 sm:p-8">
        <h2 className="text-lg font-semibold">
          Food and delivery preferences
        </h2>

        <div className="my-5 flex items-start gap-3 rounded-xl bg-green-50 p-4 text-sm text-safety">
          <ShieldCheck className="shrink-0" size={22} />

          <p>
            Genie checks your saved dietary and allergen
            preferences when searching menus and managing
            your cart.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-6"
        >
          <PreferenceFields
            value={draft}
            onChange={(value) => {
              setDraft(value);
              setSuccess(false);
            }}
          />

          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}

          {success && (
            <p role="status" className="text-sm text-safety">
              Your preferences have been updated.
            </p>
          )}

          <button
            className="btn-primary"
            disabled={loading}
            type="submit"
          >
            {loading && (
              <LoaderCircle
                size={18}
                className="animate-spin"
              />
            )}

            {loading ? "Saving..." : "Save preferences"}
          </button>
        </form>
      </section>
    </div>
  );
}