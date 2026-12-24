import type { ReactNode } from "react";

import {
  ShieldCheck,
  Sparkles,
  MessageSquare,
  Utensils,
} from "lucide-react";

import Logo from "../ui/Logo";

interface Props {
  children: ReactNode;
}

const features = [
  {
    icon: MessageSquare,
    title: "Order naturally",
    description: "Tell Genie what you are craving.",
  },
  {
    icon: ShieldCheck,
    title: "Your preferences come first",
    description: "Diet, allergens and budget checks.",
  },
  {
    icon: Utensils,
    title: "Explore your city",
    description: "Discover dishes that match your needs.",
  },
];

export default function AuthLayout({ children }: Props) {
  return (
    <main className="min-h-screen lg:grid lg:grid-cols-2">
      <section className="hidden flex-col justify-between bg-twiggy-50 p-12 lg:flex xl:p-16">
        <Logo />

        <div className="my-16 max-w-lg">
          <div className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-twiggy-700">
            <Sparkles size={18} />
            Meet Genie
          </div>

          <h1 className="text-5xl font-bold leading-tight tracking-tight xl:text-6xl">
            Good food.
            <br />
            On your terms.
          </h1>

          <p className="mt-6 text-lg leading-relaxed text-muted">
            Discover, customize and order food through
            a conversation.
          </p>

          <div className="mt-10 space-y-6">
            {features.map((feature) => (
              <div
                className="flex items-start gap-4"
                key={feature.title}
              >
                <div className="rounded-xl bg-white p-3 text-twiggy-600">
                  <feature.icon size={22} />
                </div>

                <div>
                  <p className="font-semibold">{feature.title}</p>
                  <p className="mt-1 text-sm text-muted">
                    {feature.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="text-sm text-muted">
          Twiggy Genie · AI-powered food ordering
        </p>
      </section>

      <section className="flex min-h-screen items-center justify-center bg-canvas px-6 py-12 sm:px-12">
        <div className="w-full max-w-md">
          <div className="mb-10 lg:hidden">
            <Logo />
          </div>

          {children}
        </div>
      </section>
    </main>
  );
}