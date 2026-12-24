import { useEffect } from "react";

import {
  Routes,
  Route,
  Navigate,
  Outlet,
} from "react-router-dom";

import { LoaderCircle } from "lucide-react";

import LoginPage from "./pages/LoginPage";
import SignupPage from "./pages/SignupPage";
import GeniePage from "./pages/GeniePage";
import ProfilePage from "./pages/ProfilePage";

import AppLayout from "./components/layout/AppLayout";
import { useAuthStore } from "./stores/authStore";

function ProtectedRoute() {
  const status = useAuthStore((state) => state.status);

  if (status !== "authenticated") {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

function PublicRoute() {
  const status = useAuthStore((state) => state.status);

  if (status === "authenticated") {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}

export default function App() {
  const status = useAuthStore((state) => state.status);
  const token = useAuthStore((state) => state.token);
  const initialize = useAuthStore((state) => state.initialize);
  const logout = useAuthStore((state) => state.logout);

  useEffect(() => {
    if (useAuthStore.getState().status === "loading") {
      void initialize();
    }
  }, [initialize, token]);

  if (status === "loading") {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4">
        <LoaderCircle
          size={32}
          className="animate-spin text-twiggy-600"
        />

        <p role="status" className="text-sm text-muted">
          Loading your preferences...
        </p>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-6 text-center">
        <h1 className="text-xl font-semibold">
          Unable to connect to Twiggy
        </h1>

        <p className="text-muted">
          Please check your connection and try again.
        </p>

        <button
          onClick={() => void initialize()}
          className="btn-primary"
        >
          Try again
        </button>

        <button
          onClick={logout}
          className="btn-secondary"
        >
          Sign out
        </button>
      </div>
    );
  }

  return (
    <Routes>
      <Route element={<PublicRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/signup" element={<SignupPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route index element={<GeniePage />} />
          <Route path="/profile" element={<ProfilePage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}