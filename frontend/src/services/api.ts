import type { AuthenticatedUser, ServiceStatus } from "../types/api";

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail ?? "Request failed");
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<ServiceStatus>("/health"),
  databaseHealth: () => request<ServiceStatus>("/health/db"),
  currentUser: () => {
    const token = sessionStorage.getItem("statify_access_token");
    return request<AuthenticatedUser>("/auth/me", token ? { headers: { Authorization: `Bearer ${token}` } } : undefined);
  },
};

