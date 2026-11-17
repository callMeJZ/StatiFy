import { act } from "react";
import { createRoot } from "react-dom/client";
import { describe, expect, it, vi } from "vitest";
import { AnalysisPage } from "./AnalysisPages";
import { AnalysisResultPanel, savedResultToRun } from "./AnalysisResultView";
import { api } from "../services/api";
import type { AnalysisResult, DatasetDetail, MultipleLinearRegressionResult } from "../types/api";

vi.mock("../services/api", () => ({ api: { getDataset: vi.fn(), recommendAnalyses: vi.fn(), runMultipleLinearRegression: vi.fn() } }));

const dataset: DatasetDetail = { id: "multiple-qa", name: "Research", source_type: "csv", row_count: 8, column_count: 4, created_at: "2026-10-13", updated_at: "2026-10-13", columns: ["score", "hours", "absences", "group"].map((name, position) => ({ id: name, name, position, variable_type: name === "group" ? "categorical" : "numerical" })) };
const result: MultipleLinearRegressionResult = { analysis_result_id: "saved-1", predictors: ["hours", "absences"], outcome: "score", n: 8, excluded_rows: 0, degrees_of_freedom: 5, coefficients: [{ variable: "Intercept", is_intercept: true, estimate: 10, standard_error: .4, t_statistic: 25, p_value: .001, confidence_interval: [9, 11], vif: null }, { variable: "hours", is_intercept: false, estimate: 2, standard_error: .4, t_statistic: 5, p_value: .004, confidence_interval: [1, 3], vif: 1 }, { variable: "absences", is_intercept: false, estimate: -3, standard_error: .4, t_statistic: -7.5, p_value: .001, confidence_interval: [-4, -2], vif: 1 }], equation: "Predicted score = 10 + 2 * hours - 3 * absences", r_squared: .93, adjusted_r_squared: .9, standard_error_estimate: 1.2, f_statistic: 32.5, f_p_value: .0014, alpha: .05, significant: true, inference_available: true, decision: "Reject the null hypothesis.", interpretation: "Holding other predictors constant.", conditions: { sufficient_observations: true, full_rank: true, normality_note: "Review residuals.", additional_warnings: [] }, observed_x: [[-1, -1], [-1, 1], [1, -1], [1, 1]], predictor_correlations: [{ predictor: "hours", pearson_r: .535, slope: 2, intercept: 10 }, { predictor: "absences", pearson_r: -.802, slope: -3, intercept: 10 }], observed_y: [12, 9, 16, 7], fitted_y: [11, 8, 15, 6], residuals: [1, 1, 1, 1] };

describe("multiple regression workspace", () => {
  it("recommends from several variables, assigns an outcome and predictors, and renders saved coefficients", async () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.mocked(api.getDataset).mockResolvedValue(dataset);
    vi.mocked(api.recommendAnalyses).mockResolvedValue([{ analysis_type: "multiple_linear_regression", label: "Multiple Linear Regression", allowed: true, reason: null, warnings: [] }]);
    vi.mocked(api.runMultipleLinearRegression).mockResolvedValue(result);
    const container = document.createElement("div"); document.body.append(container);
    const root = createRoot(container); const refresh = vi.fn();
    try {
      await act(async () => root.render(<AnalysisPage datasets={[dataset]} initialDatasetId={dataset.id} onRefresh={refresh} />));
      const mode = container.querySelector<HTMLSelectElement>(".variable-selection select")!;
      await act(async () => { mode.value = "multiple"; mode.dispatchEvent(new Event("change", { bubbles: true })); });
      const recommend = container.querySelector<HTMLButtonElement>(".analysis-form button")!;
      expect(recommend.disabled).toBe(true);
      const candidates = [...container.querySelectorAll<HTMLInputElement>(".analysis-form input[type=checkbox]")];
      for (const candidate of candidates.slice(0, 3)) await act(async () => candidate.click());
      expect(recommend.disabled).toBe(false);
      await act(async () => container.querySelector(".analysis-form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
      expect(api.recommendAnalyses).toHaveBeenCalledWith(dataset.id, ["score", "hours", "absences"]);
      await act(async () => container.querySelector<HTMLButtonElement>(".recommendation-setup")!.click());
      const outcome = container.querySelector<HTMLSelectElement>(".method-fields select")!;
      expect([...outcome.options].map((option) => option.value)).not.toContain("group");
      await act(async () => { outcome.value = "score"; outcome.dispatchEvent(new Event("change", { bubbles: true })); });
      const predictors = [...container.querySelectorAll<HTMLInputElement>(".method-config input[type=checkbox]")];
      expect(predictors.map((input) => input.parentElement!.textContent)).toEqual(["hours", "absences"]);
      for (const predictor of predictors) await act(async () => predictor.click());
      await act(async () => container.querySelector(".method-config")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
      expect(api.runMultipleLinearRegression).toHaveBeenCalledWith(dataset.id, ["hours", "absences"], "score", .05);
      expect(container.querySelectorAll(".result-panel tbody tr")).toHaveLength(3);
      expect(container.querySelector(".analysis-pdf-action")?.textContent).toContain("Download PDF");
      expect(container.textContent).toContain("Dependent variable: score");
      expect(container.textContent).toContain("Holding other predictors constant.");
      expect(container.querySelectorAll(".regression-kind")[0].textContent).toBe("Correlation");
      expect(container.querySelectorAll(".regression-kind")[1].textContent).toBe("Residual");
      const correlation = container.querySelector(".correlation-figure")!;
      const line = () => correlation.querySelector(".regression-line")!;
      expect(Number(line().getAttribute("y2"))).toBeLessThan(Number(line().getAttribute("y1")));
      expect(correlation.querySelectorAll("circle")).toHaveLength(4);
      const predictorSelect = correlation.querySelector<HTMLSelectElement>("select")!;
      await act(async () => { predictorSelect.value = "1"; predictorSelect.dispatchEvent(new Event("change", { bubbles: true })); });
      expect(correlation.textContent).toContain("Negative correlation");
      expect(Number(line().getAttribute("y2"))).toBeGreaterThan(Number(line().getAttribute("y1")));
      expect(correlation.querySelector("svg")?.getAttribute("aria-label")).toContain("absences");
      const residualLine = container.querySelectorAll(".regression-figure .regression-line")[1];
      expect(residualLine.getAttribute("y1")).toBe(residualLine.getAttribute("y2"));
      expect(refresh).toHaveBeenCalledOnce();
      expect(savedResultToRun({ id: result.analysis_result_id, analysis_type: "multiple_linear_regression", result_payload: result } as unknown as AnalysisResult)?.method).toBe("multiple_linear_regression");
    } finally { await act(async () => root.unmount()); container.remove(); vi.unstubAllGlobals(); vi.clearAllMocks(); }
  });
});

it("keeps the residual chart and prompts a rerun for older saved results", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    const legacy = { ...result, observed_x: undefined, predictor_correlations: undefined };
    await act(async () => root.render(<AnalysisResultPanel run={{ method: "multiple_linear_regression", data: legacy }} saved />));
    expect(container.textContent).toContain("Rerun this analysis to display correlation plots");
    expect(container.querySelectorAll("svg[aria-label='Residuals versus fitted values for multiple linear regression']")).toHaveLength(1);
  } finally { await act(async () => root.unmount()); vi.unstubAllGlobals(); }
});
