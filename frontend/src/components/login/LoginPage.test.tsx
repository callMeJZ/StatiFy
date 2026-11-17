import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../../App";

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.stubGlobal("fetch", vi.fn());
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  window.history.replaceState(null, "", "/#/login");
  window.localStorage.removeItem("statify_login_theme");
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

describe("workspace login", () => {
  it("renders the login route with the girl artwork and no private-data request", async () => {
    await act(async () => { root.render(<App />); await Promise.all([import("./LoginPage")]); });
    await vi.waitFor(async () => { await act(async () => { await Promise.resolve(); }); expect(container.querySelector("h1")).not.toBeNull(); }, { timeout: 10000 });
    expect(container.querySelector("h1")?.textContent).toBe("Welcome Back!");
    expect(container.querySelector<HTMLImageElement>('.login-art-visual img')?.alt).toContain("researcher smiling");
    expect(container.querySelector('input[autocomplete="email"]')).not.toBeNull();
    expect(container.querySelector('input[autocomplete="current-password"]')).not.toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("keeps the dark design and lets the researcher reveal the password and open recovery", async () => {
    window.localStorage.setItem("statify_login_theme", "light");
    await act(async () => { root.render(<App />); await Promise.all([import("./LoginPage")]); });
    await vi.waitFor(async () => { await act(async () => { await Promise.resolve(); }); expect(container.querySelector("h1")).not.toBeNull(); }, { timeout: 10000 });
    expect(container.querySelector(".login-page")).not.toBeNull();
    expect(container.querySelector(".login-theme-light")).toBeNull();
    expect(container.querySelector(".login-theme-switch")).toBeNull();
    await act(async () => container.querySelector<HTMLButtonElement>('.login-reveal')!.click());
    expect(container.querySelector<HTMLInputElement>('input[name="password"]')?.type).toBe("text");
    await act(async () => container.querySelector<HTMLButtonElement>('.login-forgot')!.click());
    expect(container.textContent).toContain("Send Reset Link");
    expect(container.querySelector('input[name="password"]')).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });
});
