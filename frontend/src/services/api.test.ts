import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");

describe("FastAPI client", () => {
  afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

  it("calls the FastAPI health endpoint", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok" }), { status: 200 })));
    await expect(api.health()).resolves.toEqual({ status: "ok" });
    expect(fetch).toHaveBeenCalledWith(`${apiBaseUrl}/health`, expect.any(Object));
  });

  it("uses the existing session token for protected dataset requests", async () => {
    sessionStorage.setItem("statify_access_token", "test-access-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify([]), { status: 200 })));
    await expect(api.listDatasets()).resolves.toEqual([]);
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe(`${apiBaseUrl}/datasets`);
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer test-access-token");
  });

  it("does not request private data without a session token", async () => {
    vi.stubGlobal("fetch", vi.fn());
    await expect(api.listDatasets()).rejects.toThrow("Authentication required");
    expect(fetch).not.toHaveBeenCalled();
  });

  it.each([
    [() => api.deleteDataset("dataset/1"), "/datasets/dataset%2F1"],
    [() => api.deleteReport("dataset/1", "report/1"), "/datasets/dataset%2F1/reports/report%2F1"],
  ])("accepts an empty deletion response and sends the authenticated DELETE", async (invoke, path) => {
    sessionStorage.setItem("statify_access_token", "test-access-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    await expect(invoke()).resolves.toBeUndefined();
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe(`${apiBaseUrl}${path}`);
    expect(init?.method).toBe("DELETE");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer test-access-token");
  });

  it("keeps deletion errors and requires a session before attempting a delete", async () => {
    vi.stubGlobal("fetch", vi.fn());
    await expect(api.deleteDataset("dataset-1")).rejects.toThrow("Authentication required");
    await expect(api.deleteReport("dataset-1", "report-1")).rejects.toThrow("Authentication required");
    expect(fetch).not.toHaveBeenCalled();
    sessionStorage.setItem("statify_access_token", "test-access-token");
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ detail: "Report not found" }), { status: 404 }));
    await expect(api.deleteReport("dataset-1", "report-1")).rejects.toThrow("Report not found");
  });

  it("downloads the selected analysis as a PDF using the authenticated route", async () => {
    sessionStorage.setItem("statify_access_token", "test-access-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("%PDF-QA", { status:200, headers:{ "Content-Type":"application/pdf" } })));
    const blob = await api.downloadAnalysisResult("dataset/1", "result/1");
    expect(await blob.text()).toBe("%PDF-QA");
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe(`${apiBaseUrl}/datasets/dataset%2F1/analysis/results/result%2F1/pdf`);
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer test-access-token");
  });

  it("shows the backend PDF error and requires authentication before requesting it", async () => {
    vi.stubGlobal("fetch", vi.fn());
    await expect(api.downloadAnalysisResult("dataset-1","result-1")).rejects.toThrow("Authentication required");
    expect(fetch).not.toHaveBeenCalled();
    sessionStorage.setItem("statify_access_token", "test-access-token");
    vi.mocked(fetch).mockResolvedValue(new Response(JSON.stringify({ detail:"Saved analysis not found" }), { status:404 }));
    await expect(api.downloadAnalysisResult("dataset-1","result-1")).rejects.toThrow("Saved analysis not found");
  });

  it("sends guest uploads without an authorization header", async () => {
    sessionStorage.setItem("statify_access_token", "workspace-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ name: "sample.csv" }), { status: 200 })));
    const file = new File(["group,score\nA,2"], "sample.csv", { type: "text/csv" });
    await api.guestPreview(file);
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe(`${apiBaseUrl}/guest/preview`);
    expect(new Headers(init?.headers).get("Authorization")).toBeNull();
    expect((init?.body as FormData).get("file")).toBe(file);
  });

  it("explains when the guest analysis service cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const file = new File(["score\n10"], "sample.csv", { type: "text/csv" });
    await expect(api.guestPreview(file)).rejects.toThrow("Cannot connect to the StatiFy analysis service. Start the backend and try again.");
  });

  it.each([
    ["cross-tabulation", () => api.runCrossTabulation("dataset-1", "group", "response"), "cross-tabulation", { row_variable: "group", column_variable: "response" }],
    ["Chi-Square", () => api.runChiSquare("dataset-1", "group", "response", 0.01), "chi-square", { row_variable: "group", column_variable: "response", alpha: 0.01 }],
    ["one-sample t-test", () => api.runOneSampleTTest("dataset-1", "score", 50, 0.05), "one-sample-ttest", { variable: "score", reference_value: 50, alpha: 0.05 }],
    ["independent t-test", () => api.runIndependentTTest("dataset-1", "score", "group", 0.05), "independent-ttest", { numerical_variable: "score", grouping_variable: "group", alpha: 0.05 }],
    ["paired t-test", () => api.runPairedTTest("dataset-1", "before", "after", 0.05), "paired-ttest", { variable1: "before", variable2: "after", alpha: 0.05 }],
    ["one-way ANOVA", () => api.runOneWayAnova("dataset-1", "score", "group", 0.05), "one-way-anova", { numerical_variable: "score", grouping_variable: "group", alpha: 0.05 }],
    ["simple linear regression", () => api.runSimpleLinearRegression("dataset-1", "hours", "score", 0.05), "simple-linear-regression", { predictor: "hours", outcome: "score", alpha: 0.05 }],
  ])("sends the %s request to the existing backend route", async (_label, invoke, route, payload) => {
    sessionStorage.setItem("statify_access_token", "test-access-token");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({}), { status: 201 })));
    await invoke();
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe(`${apiBaseUrl}/datasets/dataset-1/analysis/${route}`);
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual(payload);
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer test-access-token");
  });
});

