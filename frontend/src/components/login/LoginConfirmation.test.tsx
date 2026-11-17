import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({
  ensureSession: vi.fn(),
  getUser: vi.fn(),
  signUp: vi.fn(),
  resend: vi.fn(),
  clearRedirect: vi.fn(),
}));

vi.mock("../../services/auth", () => ({
  authClient: { auth: { getUser: auth.getUser, signUp: auth.signUp, resend: auth.resend } },
  ensureAuthSession: auth.ensureSession,
  clearAuthRedirect: auth.clearRedirect,
  authRedirectUrl: () => "http://localhost:5173/?auth=confirmation",
}));
vi.mock("../../services/api", () => ({ api: { currentUser: vi.fn() } }));

import { LoginPage } from "./LoginPage";

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  auth.ensureSession.mockReset();
  auth.getUser.mockReset();
  auth.signUp.mockReset();
  auth.resend.mockReset();
  auth.clearRedirect.mockReset();
  window.history.replaceState(null, "", "/?auth=confirmation&code=example-code");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => root.unmount());
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("email confirmation callback", () => {
  it("shows success only after Supabase returns a confirmed user", async () => {
    auth.ensureSession.mockResolvedValue({ access_token: "test-token" });
    auth.getUser.mockResolvedValue({ data: { user: { email: "researcher@example.com", email_confirmed_at: "2026-09-25T00:00:00Z" } }, error: null });
    await act(async () => root.render(<LoginPage />));
    expect(container.textContent).toContain("Email Confirmed!");
    expect(container.textContent).toContain("researcher@example.com is confirmed.");
    expect(container.textContent).toContain("Continue to Workspace");
    expect(auth.getUser).toHaveBeenCalledOnce();
    expect(auth.clearRedirect).toHaveBeenCalledOnce();
  });

  it("does not claim confirmation when the link is expired", async () => {
    window.history.replaceState(null, "", "/?auth=confirmation&error=access_denied&error_description=Email+link+expired");
    await act(async () => root.render(<LoginPage />));
    expect(container.textContent).toContain("Email link expired");
    expect(container.textContent).not.toContain("Continue to Workspace");
    expect(auth.ensureSession).not.toHaveBeenCalled();
  });

  it("does not claim confirmation for an unconfirmed user", async () => {
    auth.ensureSession.mockResolvedValue({ access_token: "test-token" });
    auth.getUser.mockResolvedValue({ data: { user: { email: "researcher@example.com", email_confirmed_at: null } }, error: null });
    await act(async () => root.render(<LoginPage />));
    expect(container.textContent).toContain("Your email is not confirmed yet");
    expect(container.textContent).not.toContain("Continue to Workspace");
  });

  it("requests the StatiFy confirmation callback when signing up", async () => {
    window.history.replaceState(null, "", "/#/login");
    auth.signUp.mockResolvedValue({ data: { session: null }, error: null });
    await act(async () => root.render(<LoginPage />));
    await act(async () => container.querySelector<HTMLButtonElement>(".login-bottom-link button")!.click());
    const setInput = (name: string, value: string) => {
      const input = container.querySelector<HTMLInputElement>(`input[name="${name}"]`)!;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    };
    await act(async () => {
      setInput("email", "researcher@example.com");
      setInput("password", "password123");
      setInput("confirmation", "password123");
    });
    await act(async () => container.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
    expect(auth.signUp).toHaveBeenCalledWith({
      email: "researcher@example.com",
      password: "password123",
      options: { emailRedirectTo: "http://localhost:5173/?auth=confirmation" },
    });
    expect(container.textContent).toContain("If this address still needs confirmation");
    expect(container.textContent).toContain("Resend confirmation link");
    auth.resend.mockResolvedValue({ error: null });
    await act(async () => container.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
    expect(auth.resend).toHaveBeenCalledWith({
      type: "signup",
      email: "researcher@example.com",
      options: { emailRedirectTo: "http://localhost:5173/?auth=confirmation" },
    });
    expect(auth.signUp).toHaveBeenCalledOnce();
  });
});
