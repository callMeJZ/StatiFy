import type { AnalysisResult, AnalysisValidation, AuthenticatedUser, ChiSquareResult, CrossTabulationResult, Dataset, DatasetDetail, DatasetPreview, DatasetSummary, DescriptiveStatistics, GuestPreview, GuestRunResponse, IndependentTTestResult, OneSampleTTestResult, OneWayAnovaResult, PairedTTestResult, Report, ServiceStatus, SimpleLinearRegressionResult, VariableType } from "../types/api";

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");
const tokenKey = "statify_access_token";

function getAccessToken() {
  return sessionStorage.getItem(tokenKey);
}

async function request<T>(path: string, init: RequestInit = {}, authenticated = false): Promise<T> {
  const token = authenticated ? getAccessToken() : null;
  if (authenticated && !token) throw new Error("Authentication required");
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, { ...init, headers });
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error("Cannot connect to the StatiFy analysis service. Start the backend and try again.", { cause: error });
    }
    throw error;
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function jsonBody(value: unknown): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(value) };
}

async function downloadPdf(path: string): Promise<Blob> {
  const token = getAccessToken();
  if (!token) throw new Error("Authentication required");
  let response: Response;
  try { response = await fetch(`${apiBaseUrl}${path}`, { headers: { Authorization: `Bearer ${token}` } }); }
  catch (cause) { throw new Error("Cannot connect to the StatiFy analysis service. Start the backend and try again.", { cause }); }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `PDF download failed (${response.status})`);
  }
  return response.blob();
}

function guestForm(file: File, options?: object) {
  const form = new FormData();
  form.append("file", file);
  if (options) form.append("options", JSON.stringify(options));
  return form;
}

export const api = {
  guestPreview: (file: File, columnTypes: Record<string, VariableType> = {}) =>
    request<GuestPreview>("/guest/preview", { method: "POST", body: guestForm(file, { column_types: columnTypes }) }),
  guestRecommendations: (file: File, columnTypes: Record<string, VariableType>, variables: string[]) =>
    request<AnalysisValidation[]>("/guest/recommendations", { method: "POST", body: guestForm(file, { column_types: columnTypes, variables }) }),
  guestAnalyze: (file: File, options: { column_types: Record<string, VariableType>; method: GuestRunResponse["method"]; selections: Record<string, string | string[]>; alpha: number; reference_value?: number }) =>
    request<GuestRunResponse>("/guest/analyze", { method: "POST", body: guestForm(file, options) }),
  health: () => request<ServiceStatus>("/health"),
  databaseHealth: () => request<ServiceStatus>("/health/db"),
  currentUser: () => request<AuthenticatedUser>("/auth/me", {}, true),
  dashboard: () => request<{ dataset_count: number; row_count: number; analysis_count: number; report_count: number; analysis_usage: Record<string, number> }>("/dashboard", {}, true),
  listDatasets: (offset = 0, limit = 50) => request<Dataset[]>(offset || limit !== 50 ? `/datasets?offset=${offset}&limit=${limit}` : "/datasets", {}, true),
  getDataset: (id: string) => request<DatasetDetail>(`/datasets/${encodeURIComponent(id)}`, {}, true),
  deleteDataset: (id: string) => request<void>(`/datasets/${encodeURIComponent(id)}`, { method: "DELETE" }, true),
  previewDataset: (id: string, limit = 20) => request<DatasetPreview>(`/datasets/${encodeURIComponent(id)}/preview?limit=${limit}`, {}, true),
  summarizeDataset: (id: string) => request<DatasetSummary>(`/datasets/${encodeURIComponent(id)}/summary`, {}, true),
  importDataset: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DatasetDetail>("/datasets/import", { method: "POST", body: form }, true);
  },
  createManualDataset: (name: string, columns: { name: string; variable_type: VariableType | null }[]) =>
    request<DatasetDetail>("/datasets/manual", jsonBody({ name, columns, rows: [] }), true),
  updateColumnType: (datasetId: string, columnId: string, variableType: VariableType) =>
    request<DatasetDetail["columns"][number]>(`/datasets/${encodeURIComponent(datasetId)}/columns/${encodeURIComponent(columnId)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ variable_type: variableType }) }, true),
  addRow: (datasetId: string, values: Record<string, unknown>) =>
    request<DatasetPreview["rows"][number]>(`/datasets/${encodeURIComponent(datasetId)}/rows`, jsonBody({ values }), true),
  recommendAnalyses: (id: string, variables: string[]) => {
    const query = new URLSearchParams();
    variables.forEach((variable) => query.append("variables", variable));
    return request<AnalysisValidation[]>(`/datasets/${encodeURIComponent(id)}/analysis/recommendations?${query}`, {}, true);
  },
  descriptiveStatistics: (id: string) => request<DescriptiveStatistics[]>(`/datasets/${encodeURIComponent(id)}/statistics/descriptive`, {}, true),
  runCrossTabulation: (id: string, rowVariable: string, columnVariable: string) =>
    request<CrossTabulationResult>(`/datasets/${encodeURIComponent(id)}/analysis/cross-tabulation`, jsonBody({ row_variable: rowVariable, column_variable: columnVariable }), true),
  runChiSquare: (id: string, rowVariable: string, columnVariable: string, alpha = 0.05) =>
    request<ChiSquareResult>(`/datasets/${encodeURIComponent(id)}/analysis/chi-square`, jsonBody({ row_variable: rowVariable, column_variable: columnVariable, alpha }), true),
  runOneSampleTTest: (id: string, variable: string, referenceValue: number, alpha: number) =>
    request<OneSampleTTestResult>(`/datasets/${encodeURIComponent(id)}/analysis/one-sample-ttest`, jsonBody({ variable, reference_value: referenceValue, alpha }), true),
  runIndependentTTest: (id: string, numericalVariable: string, groupingVariable: string, alpha: number) =>
    request<IndependentTTestResult>(`/datasets/${encodeURIComponent(id)}/analysis/independent-ttest`, jsonBody({ numerical_variable: numericalVariable, grouping_variable: groupingVariable, alpha }), true),
  runPairedTTest: (id: string, variable1: string, variable2: string, alpha: number) =>
    request<PairedTTestResult>(`/datasets/${encodeURIComponent(id)}/analysis/paired-ttest`, jsonBody({ variable1, variable2, alpha }), true),
  runOneWayAnova: (id: string, numericalVariable: string, groupingVariable: string, alpha: number) =>
    request<OneWayAnovaResult>(`/datasets/${encodeURIComponent(id)}/analysis/one-way-anova`, jsonBody({ numerical_variable: numericalVariable, grouping_variable: groupingVariable, alpha }), true),
  runSimpleLinearRegression: (id: string, predictor: string, outcome: string, alpha: number) =>
    request<SimpleLinearRegressionResult>(`/datasets/${encodeURIComponent(id)}/analysis/simple-linear-regression`, jsonBody({ predictor, outcome, alpha }), true),
  runMultipleLinearRegression: (id: string, predictors: string[], outcome: string, alpha: number) =>
    request<import("../types/api").MultipleLinearRegressionResult>(`/datasets/${encodeURIComponent(id)}/analysis/multiple-linear-regression`, jsonBody({ predictors, outcome, alpha }), true),
  listResults: (id: string, offset = 0) => request<AnalysisResult[]>(`/datasets/${encodeURIComponent(id)}/analysis/results${offset ? `?offset=${offset}` : ""}`, {}, true),
  downloadAnalysisResult: (datasetId: string, resultId: string) => downloadPdf(`/datasets/${encodeURIComponent(datasetId)}/analysis/results/${encodeURIComponent(resultId)}/pdf`),
  listReports: (id: string, offset = 0) => request<Report[]>(`/datasets/${encodeURIComponent(id)}/reports${offset ? `?offset=${offset}` : ""}`, {}, true),
  deleteReport: (datasetId: string, reportId: string) => request<void>(`/datasets/${encodeURIComponent(datasetId)}/reports/${encodeURIComponent(reportId)}`, { method: "DELETE" }, true),
  generateReport: (id: string, name: string) => request<Report>(`/datasets/${encodeURIComponent(id)}/reports`, jsonBody({ name }), true),
  downloadReport: async (datasetId: string, reportId: string) => {
    const token = getAccessToken();
    if (!token) throw new Error("Authentication required");
    const response = await fetch(`${apiBaseUrl}/datasets/${encodeURIComponent(datasetId)}/reports/${encodeURIComponent(reportId)}/download`, { headers: { Authorization: `Bearer ${token}` } });
    if (!response.ok) throw new Error(`Download failed (${response.status})`);
    return response.blob();
  },
};
