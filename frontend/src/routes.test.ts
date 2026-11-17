import { afterEach, describe, expect, it } from "vitest";
import { readRoute } from "./routes";

afterEach(() => window.history.replaceState(null, "", "/"));

describe("public and workspace routes", () => {
  it("opens the landing page at the site root", () => {
    window.history.replaceState(null, "", "/");
    expect(readRoute().page).toBe("landing");
  });

  it.each(["login", "quick-analyzer", "dashboard"])("resolves the %s entry route", (page) => {
    window.history.replaceState(null, "", `/#/${page}`);
    expect(readRoute().page).toBe(page);
  });

  it("preserves existing dataset and analysis deep links", () => {
    window.history.replaceState(null, "", "/#/datasets/research%201");
    expect(readRoute()).toEqual({ page: "dataset-detail", datasetId: "research 1" });
    window.history.replaceState(null, "", "/#/analysis/new?dataset=dataset-1");
    expect(readRoute()).toMatchObject({ page: "analysis", datasetId: "dataset-1" });
  });

  it("keeps landing section links within the public page", () => {
    window.history.replaceState(null, "", "/#/?section=features");
    expect(readRoute()).toMatchObject({ page: "landing", section: "features" });
  });

  it("opens the login callback for email confirmations even without a hash route", () => {
    window.history.replaceState(null, "", "/?auth=confirmation&code=example-code");
    expect(readRoute().page).toBe("login");
    window.history.replaceState(null, "", "/?auth=confirmation#error=access_denied&error_description=Expired");
    expect(readRoute().page).toBe("login");
  });
});
