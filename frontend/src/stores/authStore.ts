import { create } from "zustand";
import { ApiError, authApi } from "../lib/api";

import type {
  UserProfile,
  LoginInput,
  SignupInput,
  AuthResponse,
  PreferencesInput,
} from "../types/auth";

const TOKEN_KEY = "twiggy_access_token";

const initialToken =
  sessionStorage.getItem(TOKEN_KEY);

type AuthStatus =
  | "loading"
  | "authenticated"
  | "anonymous"
  | "error";

interface AuthState {
  token: string | null;
  user: UserProfile | null;
  status: AuthStatus;

  initialize: () => Promise<void>;
  login: (input: LoginInput) => Promise<void>;
  signup: (input: SignupInput) => Promise<void>;
  updateProfile: (input: PreferencesInput) => Promise<void>;
  logout: () => void;
}

function extractToken(response: AuthResponse): string {
  const token = response.token || response.access_token;

  if (!token) {
    throw new Error(
      "The server did not return an authentication token.",
    );
  }

  return token;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  token: initialToken,
  user: null,
  status: initialToken ? "loading" : "anonymous",

  initialize: async () => {
    const token = get().token;

    if (!token) {
      set({ status: "anonymous", user: null });
      return;
    }

    set({ status: "loading" });

    try {
      const user = await authApi.getProfile(token);

      if (get().token === token) {
        set({
          user,
          status: "authenticated",
        });
      }
    } catch (error) {
      if (get().token !== token) return;

      if (
        error instanceof ApiError &&
        error.status === 401
      ) {
        get().logout();
      } else {
        set({ status: "error" });
      }
    }
  },

  login: async (input) => {
    const response = await authApi.login(input);
    const token = extractToken(response);
    const user = await authApi.getProfile(token);

    sessionStorage.setItem(TOKEN_KEY, token);

    set({
      token,
      user,
      status: "authenticated",
    });
  },

  signup: async (input) => {
    const response = await authApi.signup(input);

    // Supports signup APIs that return a token,
    // as well as APIs requiring a separate login.
    const token =
      response?.token || response?.access_token;

    if (!token) {
      await get().login({
        email: input.email,
        password: input.password,
      });

      return;
    }

    const user = await authApi.getProfile(token);

    sessionStorage.setItem(TOKEN_KEY, token);

    set({
      token,
      user,
      status: "authenticated",
    });
  },

  updateProfile: async (input) => {
    const token = get().token;

    if (!token) {
      throw new Error("Please log in again.");
    }

    try {
      await authApi.updateProfile(token, input);
      const user = await authApi.getProfile(token);

      if (get().token === token) {
        set({ user });
      }
    } catch (error) {
      if (
        error instanceof ApiError &&
        error.status === 401 &&
        get().token === token
      ) {
        get().logout();
      }

      throw error;
    }
  },

  logout: () => {
    sessionStorage.removeItem(TOKEN_KEY);

    set({
      token: null,
      user: null,
      status: "anonymous",
    });
  },
}));