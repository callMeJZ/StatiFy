import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DatasetDetail, IndependentTTestResult } from "../types/api";
import { api } from "../services/api";
import { AnalysisPage } from "./AnalysisPages";

vi.mock("../services/api", () => ({
  api: {
    getDataset: vi.fn(),
    recommendAnalyses: vi.fn(),
    runIndependentTTest: vi.fn(),
  },
}));

const dataset: DatasetDetail = {
  id: "dataset-1", name: "Study data", source_type: "csv", row_count: 8, column_count: 3,
  created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
  columns: [
    { id: "score", name: "score", position: 0, variable_type: "numerical" },
    { id: "group", name: "group", position: 1, variable_type: "categorical" },
    { id: "other", name: "other", position: 2, variable_type: "numerical" },
  ],
};

const independentResult: IndependentTTestResult = {
  analysis_result_id: "result-1", numerical_variable: "score", grouping_variable: "group",
  group_labels: ["A", "B"], group_ns: [4, 4], group_means: [12, 18], group_std_devs: [2, 3],
  mean_difference: -6, t_statistic: -3.2, degrees_of_freedom: 6, p_value: 0.018,
  alpha: 0.05, significant: true, confidence_interval: [-10, -2], variant: "Student's t-test",
  decision: "Reject the null hypothesis.", interpretation: "The groups differ.",
  conditions: { sample_sizes_adequate: false, normality_notes: { A: "Check normality.", B: "Check normality." }, levene_test: { f_statistic: 0.2, p_value: 0.8, equal_variances: true }, variance_note: "Equal variances assumed.", additional_warnings: [] },
};

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(api.getDataset).mockResolvedValue(dataset);
  vi.mocked(api.runIndependentTTest).mockResolvedValue(independentResult);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => root.unmount());
  container.remove();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

describe("analysis workspace", () => {
  it("lets a researcher run an independent t-test with the correct variable roles and view the result", async () => {
    const refresh = vi.fn();
    await act(async () => root.render(<AnalysisPage datasets={[dataset]} initialDatasetId={dataset.id} onRefresh={refresh} />));
    const choice = [...container.querySelectorAll<HTMLButtonElement>(".method-choice")].find((button) => button.textContent?.includes("Independent t-Test"))!;
    await act(async () => choice.click());

    const [measurement, grouping] = [...container.querySelectorAll<HTMLSelectElement>(".method-fields select")];
    expect([...measurement.options].map((option) => option.value)).toEqual(["", "score", "other"]);
    expect([...grouping.options].map((option) => option.value)).toEqual(["", "group"]);

    await act(async () => { measurement.value = "score"; measurement.dispatchEvent(new Event("change", { bubbles: true })); });
    await act(async () => { grouping.value = "group"; grouping.dispatchEvent(new Event("change", { bubbles: true })); });
    await act(async () => container.querySelector<HTMLFormElement>(".method-config")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));

    expect(api.runIndependentTTest).toHaveBeenCalledWith(dataset.id, "score", "group", 0.05);
    expect(container.textContent).toContain("Student's t-test");
    expect(container.textContent).toContain("The groups differ.");
    expect(refresh).toHaveBeenCalledOnce();
  });
});
