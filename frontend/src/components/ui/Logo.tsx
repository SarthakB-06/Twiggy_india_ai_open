import { Utensils } from "lucide-react";

export default function Logo() {
  return (
    <div className="flex items-center gap-3">
      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-twiggy-600 text-white">
        <Utensils size={20} />
      </div>

      <span className="text-2xl font-bold tracking-tight">
        twiggy<span className="text-twiggy-600">.</span>
      </span>
    </div>
  );
}