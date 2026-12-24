import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, LoaderCircle } from "lucide-react";

import AuthLayout from "../components/auth/AuthLayout";

import PreferenceFields from "../components/auth/PreferenceFields";

import {
  normalizePreferences,
  type PreferencesDraft,
} from "../lib/preferences";

import { useAuthStore } from "../stores/authStore";

export default function SignupPage() {
  const navigate = useNavigate();
  const signup = useAuthStore((state) => state.signup);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [preferences, setPreferences] =
    useState<PreferencesDraft>({
      city: "",
      address: "",
      diet: "veg",
      allergenText: "",
      budget: 500,
    });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();

    if (loading) return;

    setLoading(true);
    setError("");

    try {
      await signup({
        name: name.trim(),
        email: email.trim(),
        password,
        ...normalizePreferences(preferences),
      });

      navigate("/", { replace: true });
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Unable to create your account.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout>
      <h1 className="text-3xl font-bold tracking-tight">
        Create your account
      </h1>

      <p className="mt-2 text-muted">
        Tell us a little about yourself and your food
        preferences.
      </p>

      <form
        onSubmit={handleSubmit}
        className="mt-8 space-y-4"
      >
        <div>
          <label className="field-label" htmlFor="name">
            Full name
          </label>

          <input
            id="name"
            className="field"
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoComplete="name"
            required
          />
        </div>

        <div>
          <label className="field-label" htmlFor="email">
            Email address
          </label>

          <input
            id="email"
            className="field"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>

        <div>
          <label className="field-label" htmlFor="password">
            Password
          </label>

          <input
            id="password"
            className="field"
            type="password"
            autoComplete="new-password"
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />

          <p className="mt-1 text-xs text-muted">
            Use at least 8 characters.
          </p>
        </div>

        <div className="border-t border-line pt-5">
          <h2 className="mb-4 font-semibold">
            Delivery and food preferences
          </h2>

          <PreferenceFields
            value={preferences}
            onChange={setPreferences}
          />
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-xl bg-red-50 p-3 text-sm text-red-700"
          >
            {error}
          </p>
        )}

        <button
          type="submit"
          className="btn-primary w-full"
          disabled={loading}
        >
          {loading ? (
            <LoaderCircle size={18} className="animate-spin" />
          ) : (
            <ArrowRight size={18} />
          )}

          {loading ? "Creating account..." : "Create account"}
        </button>
      </form>

      <p className="mt-5 text-center text-sm text-muted">
        Already have an account?{" "}
        <Link
          to="/login"
          className="font-semibold text-twiggy-600 hover:underline"
        >
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}