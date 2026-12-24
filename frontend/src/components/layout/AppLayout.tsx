import {
    Link,
    NavLink,
    Outlet,
    useNavigate,
} from "react-router-dom";

import {
    LogOut,
    MapPin,
    MessageCircle,
    Settings,
} from "lucide-react";

import Logo from "../ui/Logo";
import { useAuthStore } from "../../stores/authStore";

import { useQueryClient } from "@tanstack/react-query";

export default function AppLayout() {
    const navigate = useNavigate();

    const user = useAuthStore((state) => state.user);
    const logout = useAuthStore((state) => state.logout);

    const queryClient = useQueryClient();

    function handleLogout() {
        logout();
        queryClient.clear();

        navigate("/login", {
            replace: true,
        });
    }
    return (
        <div className="flex min-h-screen flex-col">
            <header className="sticky top-0 z-30 border-b border-line bg-white">
                <div className="mx-auto flex min-h-18 max-w-7xl items-center justify-between gap-4 px-4 sm:px-8">
                    <Link to="/">
                        <Logo />
                    </Link>

                    <div className="flex items-center gap-3 sm:gap-6">
                        <div className="hidden items-center gap-2 text-sm text-muted sm:flex">
                            <MapPin size={18} className="text-twiggy-600" />
                            {user?.city}
                        </div>

                        <NavLink
                            to="/"
                            end
                            aria-label="Genie"
                            className={({ isActive }) =>
                                isActive
                                    ? "text-twiggy-600"
                                    : "text-muted hover:text-ink"
                            }
                        >
                            <MessageCircle size={22} />
                        </NavLink>

                        <NavLink
                            to="/profile"
                            aria-label="Profile settings"
                            className={({ isActive }) =>
                                isActive
                                    ? "text-twiggy-600"
                                    : "text-muted hover:text-ink"
                            }
                        >
                            <Settings size={22} />
                        </NavLink>

                        <button
                            onClick={handleLogout}
                            aria-label="Log out"
                            className="rounded-lg p-2 text-muted hover:bg-twiggy-50 hover:text-twiggy-600"
                        >
                            <LogOut size={20} />
                        </button>
                    </div>
                </div>
            </header>

            <main className="flex flex-1 flex-col">
                <Outlet />
            </main>
        </div>
    );
}