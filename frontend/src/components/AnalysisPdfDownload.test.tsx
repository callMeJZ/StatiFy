import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { SavedResultsPage } from "./AnalysisPages";
import { api } from "../services/api";
import type { AnalysisResult, Dataset } from "../types/api";

vi.mock("../services/api", () => ({ api: { downloadAnalysisResult: vi.fn() } }));

describe("saved analysis PDF download", () => {
  it("downloads the opened result and lets the user retry a failed download", async () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    const payload = { variable: "score", n: 8, mean: 10, reference_value: 0, mean_difference: 10, t_statistic: 7, degrees_of_freedom: 7, p_value: .001, alpha: .05, significant: true, confidence_interval: [7,13], decision: "Reject the null hypothesis.", interpretation: "Score differs from the reference.", conditions: { normality_note: "Check residuals.", additional_warnings: [] } };
    const dataset = { id: "dataset-1", name: "Study.csv" } as Dataset;
    const saved = ["result-new", "result-old"].map((id, index) => ({ id, analysis_type: "one_sample_ttest", result_payload: payload, created_at: `2026-10-${13-index}T10:00:00Z`, is_stale: false } as AnalysisResult));
    const originalCreate = Object.getOwnPropertyDescriptor(URL, "createObjectURL"), originalRevoke = Object.getOwnPropertyDescriptor(URL, "revokeObjectURL");
    const create = vi.fn(() => "blob:analysis-qa");
    Object.defineProperty(URL, "createObjectURL", { configurable: true, value: create });
    Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: vi.fn() });
    const filenames: string[] = [];
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { filenames.push(this.download); });
    const container = document.createElement("div"); document.body.append(container); const root = createRoot(container);
    try {
      await act(async () => root.render(<SavedResultsPage data={{ datasets:[dataset], results:{ [dataset.id]:saved }, reports:{} }} loading={false} />));
      expect(container.querySelector(".analysis-pdf-action")).toBeNull();
      await act(async () => container.querySelectorAll<HTMLButtonElement>(".result-view-button")[1].click());
      const download = container.querySelector<HTMLButtonElement>(".analysis-pdf-action button")!;
      expect(download.textContent).toContain("Download PDF");
      vi.mocked(api.downloadAnalysisResult).mockRejectedValueOnce(new Error("PDF service unavailable"));
      await act(async () => download.click());
      expect(container.querySelector('[role="alert"]')?.textContent).toContain("PDF service unavailable");
      expect(create).not.toHaveBeenCalled();
      vi.mocked(api.downloadAnalysisResult).mockResolvedValueOnce(new Blob(["%PDF-qa"], { type:"application/pdf" }));
      await act(async () => download.click());
      expect(api.downloadAnalysisResult).toHaveBeenLastCalledWith(dataset.id, "result-old");
      expect(container.querySelector('[role="alert"]')).toBeNull();
      expect(filenames).toEqual(["Study - One-Sample t-Test - result-o.pdf"]);
      await act(async () => container.querySelectorAll<HTMLButtonElement>(".result-view-button")[0].click());
      vi.mocked(api.downloadAnalysisResult).mockResolvedValueOnce(new Blob(["%PDF-qa"]));
      await act(async () => container.querySelector<HTMLButtonElement>(".analysis-pdf-action button")!.click());
      expect(api.downloadAnalysisResult).toHaveBeenLastCalledWith(dataset.id, "result-new");
    } finally {
      await act(async () => root.unmount()); container.remove(); click.mockRestore();
      await new Promise((resolve) => setTimeout(resolve, 1100));
      if (originalCreate) Object.defineProperty(URL,"createObjectURL",originalCreate); else delete (URL as unknown as Record<string,unknown>).createObjectURL;
      if (originalRevoke) Object.defineProperty(URL,"revokeObjectURL",originalRevoke); else delete (URL as unknown as Record<string,unknown>).revokeObjectURL;
      vi.unstubAllGlobals(); vi.clearAllMocks();
    }
  });
});
