import type {
  AuthResponse,
  LoginInput,
  SignupInput,
  PreferencesInput,
  UserProfile,
} from "../types/auth";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || ""
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface RequestOptions extends RequestInit {
  token?: string | null;
}

function getErrorMessage(data: unknown): string {
  if (!data || typeof data !== "object") {
    return "Something went wrong. Please try again.";
  }

  const body = data as Record<string, unknown>;

  if (typeof body.detail === "string") {
    return body.detail;
  }

  if (typeof body.message === "string") {
    return body.message;
  }

  if (Array.isArray(body.detail)) {
    return body.detail
      .map((item) => {
        const field = Array.isArray(item.loc)
          ? item.loc[item.loc.length - 1]
          : "Input";

        return `${field}: ${item.msg}`;
      })
      .join(". ");
  }

  return "The request could not be completed.";
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { token, ...requestOptions } = options;
  const headers = new Headers(requestOptions.headers);

  headers.set("Accept", "application/json");

  if (requestOptions.body) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...requestOptions,
      headers,
    });
  } catch {
    throw new ApiError(
      0,
      "Unable to connect to Twiggy. Please try again.",
    );
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new ApiError(
      response.status,
      getErrorMessage(data),
    );
  }

  return data as T;
}

export const authApi = {
  login: (input: LoginInput) =>
    apiRequest<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(input),
    }),

  signup: (input: SignupInput) =>
    apiRequest<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(input),
    }),

  getProfile: (token: string) =>
    apiRequest<UserProfile>("/api/profile/me", {
      token,
    }),

  updateProfile: (
    token: string,
    input: PreferencesInput,
  ) =>
    apiRequest<UserProfile>("/api/profile/me", {
      method: "PUT",
      token,
      body: JSON.stringify(input),
    }),
};