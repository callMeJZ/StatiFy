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
  window.history.replaceState(null, "", "/");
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

describe("public landing experience", () => {
  it("renders both access paths and five member cards without requesting private data", async () => {
    await act(async () => { root.render(<App />); await Promise.all([import("./LandingPage"), import("./QuickAnalyzerPage")]); });
    await vi.waitFor(async () => { await act(async () => { await Promise.resolve(); }); expect(container.querySelector("h1")).not.toBeNull(); }, { timeout: 10000 });
    expect(container.querySelector("h1")?.textContent).toContain("Turn your data");
    expect(container.querySelectorAll(".landing-team-card")).toHaveLength(5);
    expect(container.querySelector('a[href="#/login"]')).not.toBeNull();
    expect(container.querySelector('a[href="#/quick-analyzer"]')).not.toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("opens the guest analyzer with upload controls and no private requests", async () => {
    window.history.replaceState(null, "", "/#/quick-analyzer");
    await act(async () => { root.render(<App />); await Promise.all([import("./LandingPage"), import("./QuickAnalyzerPage")]); });
    await vi.waitFor(async () => { await act(async () => { await Promise.resolve(); }); expect(container.querySelector("h1")).not.toBeNull(); }, { timeout: 10000 });
    expect(container.textContent).toContain("Find the story");
    expect(container.textContent).toContain("Your work is not saved as a project");
    expect(container.querySelector('input[type="file"]')).not.toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("previews and analyzes a guest file without a workspace session", async () => {
    window.history.replaceState(null, "", "/#/quick-analyzer");
    const preview = {
      name: "study.csv", source_type: "csv", row_count: 2, column_count: 2,
      columns: [{ name: "group", position: 0, variable_type: "categorical" }, { name: "score", position: 1, variable_type: "numerical" }],
      rows: [{ row_number: 1, values: { group: "A", score: 10 } }, { row_number: 2, values: { group: "B", score: 20 } }],
      summary: { row_count: 2, column_count: 2, has_missing_values: false, has_invalid_values: false, columns: [] },
    };
    vi.stubGlobal("fetch", vi.fn().mockImplementation((url: string) => Promise.resolve(new Response(JSON.stringify(url.endsWith("/preview") ? preview : { method: "descriptive", data: [] }), { status: 200 }))));
    await act(async () => { root.render(<App />); await Promise.all([import("./LandingPage"), import("./QuickAnalyzerPage")]); });
    await vi.waitFor(async () => { await act(async () => { await Promise.resolve(); }); expect(container.querySelector("h1")).not.toBeNull(); }, { timeout: 10000 });
    const input = container.querySelector<HTMLInputElement>('#guest-file')!;
    Object.defineProperty(input, "files", { configurable: true, value: [new File(["group,score\nA,10\nB,20"], "study.csv", { type: "text/csv" })] });
    await act(async () => { input.dispatchEvent(new Event("change", { bubbles: true })); });
    expect(container.textContent).toContain("Meet your data");
    expect(container.textContent).toContain("study.csv");
    await act(async () => { container.querySelector<HTMLFormElement>(".method-config")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })); });
    expect(container.textContent).toContain("TEMPORARY GUEST RESULT");
    expect(container.textContent).toContain("Download JSON result");
    for (const [, init] of vi.mocked(fetch).mock.calls) expect(new Headers(init?.headers).get("Authorization")).toBeNull();
  });

  it("provides keyboard menu dismissal and a working skip link", async () => {
    await act(async () => { root.render(<App />); await Promise.all([import("./LandingPage"), import("./QuickAnalyzerPage")]); });
    await vi.waitFor(async () => { await act(async () => { await Promise.resolve(); }); expect(container.querySelector("h1")).not.toBeNull(); }, { timeout: 10000 });
    const menu = container.querySelector<HTMLButtonElement>(".landing-menu-button")!;
    await act(async () => menu.click());
    expect(menu.getAttribute("aria-expanded")).toBe("true");
    await act(async () => window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })));
    expect(menu.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(menu);
    await act(async () => container.querySelector<HTMLAnchorElement>(".landing-skip")!.click());
    expect(document.activeElement?.id).toBe("landing-main");
  });
});
