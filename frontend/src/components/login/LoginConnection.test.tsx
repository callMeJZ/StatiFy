import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ signIn: vi.fn(), session: vi.fn(), currentUser: vi.fn(), navigate: vi.fn() }));
vi.mock("../../services/auth", () => ({
  authClient: { auth: { signInWithPassword: mocks.signIn } },
  ensureAuthSession: mocks.session,
  clearAuthRedirect: vi.fn(),
  authRedirectUrl: vi.fn(),
}));
vi.mock("../../services/api", () => ({ api: { currentUser: mocks.currentUser } }));
vi.mock("../../routes", () => ({ navigate: mocks.navigate }));
import { LoginPage } from "./LoginPage";

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.resetAllMocks();
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  window.history.replaceState(null, "", "/#/login");
  mocks.signIn.mockResolvedValue({ error: null });
  mocks.session.mockResolvedValue({ access_token: "test-session" });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => root.render(<LoginPage />));
});
afterEach(async () => {
  await act(async () => root.unmount());
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
async function submit() {
  await act(async () => container.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
}

describe("sign-in followed by workspace connection", () => {
  it("retries the backend with the successful session instead of signing in again", async () => {
    mocks.currentUser.mockRejectedValueOnce(new Error("Cannot connect to the StatiFy analysis service."));
    await submit();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("Cannot connect");
    expect(container.querySelector(".login-submit")?.textContent).toContain("Continue to Workspace");
    expect(mocks.navigate).not.toHaveBeenCalled();
    mocks.currentUser.mockResolvedValueOnce({ id: "user" });
    await submit();
    expect(mocks.signIn).toHaveBeenCalledOnce();
    expect(mocks.currentUser).toHaveBeenCalledTimes(2);
    expect(mocks.navigate).toHaveBeenCalledWith("/dashboard");
  });

  it("shows the Supabase error and never enters the workspace when sign-in fails", async () => {
    mocks.signIn.mockResolvedValue({ error: new Error("Email not confirmed") });
    await submit();
    expect(container.querySelector('[role="alert"]')?.textContent).toBe("Email not confirmed");
    expect(mocks.currentUser).not.toHaveBeenCalled();
    expect(mocks.navigate).not.toHaveBeenCalled();
    expect(container.querySelector(".login-submit")?.textContent).toContain("Sign In");
  });

  it("returns to sign-in if the session expires while retrying the backend", async () => {
    mocks.currentUser.mockRejectedValueOnce(new Error("Backend unavailable"));
    await submit();
    mocks.session.mockResolvedValueOnce(null);
    await submit();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("session has expired");
    expect(container.querySelector(".login-submit")?.textContent).toContain("Sign In");
    expect(mocks.currentUser).toHaveBeenCalledOnce();
    expect(mocks.navigate).not.toHaveBeenCalled();
  });

  it("keeps password creation rules separate from existing account sign-in", async () => {
    expect(container.querySelector<HTMLInputElement>('input[name="password"]')?.minLength).toBe(1);
    await act(async () => container.querySelector<HTMLButtonElement>(".login-bottom-link button")!.click());
    expect(container.querySelector<HTMLInputElement>('input[name="password"]')?.minLength).toBe(8);
  });
});
