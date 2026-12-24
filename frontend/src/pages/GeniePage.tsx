import {
  Sparkles,
  ShieldCheck,
  MapPin,
  IndianRupee,
  Leaf,
} from "lucide-react";

import { Link } from "react-router-dom";
import { useAuthStore } from "../stores/authStore";

import {
  DIET_OPTIONS,
  profileBudget,
} from "../types/auth";

export default function GeniePage() {
  const user = useAuthStore((state) => state.user);

  if (!user) return null;

  const diet = DIET_OPTIONS.find(
    (option) => option.value === user.diet,
  )?.label;

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center px-5 py-16">
      <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-3xl bg-twiggy-100 text-twiggy-600">
        <Sparkles size={36} />
      </div>

      <h1 className="mt-6 text-center text-4xl font-bold tracking-tight">
        Hello, {user.name?.split(" ")[0] || "there"}!
      </h1>

      <p className="mt-3 text-center text-muted">
        Your personal food ordering assistant.
      </p>

      <section className="panel mt-10 p-6">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Your preferences</h2>

          <Link
            to="/profile"
            className="text-sm font-medium text-twiggy-600 hover:underline"
          >
            Edit preferences
          </Link>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-6">
          <div className="flex items-center gap-3">
            <MapPin className="text-twiggy-600" size={22} />

            <div>
              <p className="text-xs text-muted">City</p>
              <p className="font-medium">{user.city}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Leaf className="text-safety" size={22} />

            <div>
              <p className="text-xs text-muted">Diet</p>
              <p className="font-medium">{diet || user.diet}</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <IndianRupee
              className="text-twiggy-600"
              size={22}
            />

            <div>
              <p className="text-xs text-muted">Default budget</p>
              <p className="font-medium">
                ₹{profileBudget(user)}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <ShieldCheck className="text-safety" size={22} />

            <div>
              <p className="text-xs text-muted">Allergens</p>

              <p className="wrap-break-word text-sm font-medium">
                {user.allergens.length
                  ? user.allergens.join(", ")
                  : "None specified"}
              </p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}