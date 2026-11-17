import { useState, type FormEvent } from "react";
import type { DatasetDetail, VariableType } from "../types/api";
import { Icon, type IconName } from "./Icons";

export type MethodId =
  | "descriptive"
  | "cross_tabulation"
  | "chi_square_test_of_independence"
  | "one_sample_ttest"
  | "independent_ttest"
  | "paired_ttest"
  | "one_way_anova"
  | "simple_linear_regression"
  | "multiple_linear_regression";

export type MethodFieldKey =
  | "row_variable"
  | "column_variable"
  | "variable"
  | "numerical_variable"
  | "grouping_variable"
  | "variable1"
  | "variable2"
  | "predictor"
  | "outcome";

export type MethodSelections = Partial<Record<MethodFieldKey, string>> & { predictors?: string[] };

type FieldDefinition = { key: MethodFieldKey; label: string; types: VariableType[] };
type MethodDefinition = {
  id: MethodId;
  label: string;
  description: string;
  icon: IconName;
  fields: FieldDefinition[];
  saved: boolean;
};

const numerical: VariableType[] = ["numerical"];
const categorical: VariableType[] = ["categorical", "ordinal"];

export const METHODS: MethodDefinition[] = [
  { id: "descriptive", label: "Descriptive Statistics", description: "Summarize every column, including missing values and distributions.", icon: "chart", fields: [], saved: false },
  { id: "cross_tabulation", label: "Cross-Tabulation", description: "Compare counts across two categorical or ordinal variables.", icon: "grid", fields: [
    { key: "row_variable", label: "Row variable", types: categorical },
    { key: "column_variable", label: "Column variable", types: categorical },
  ], saved: false },
  { id: "chi_square_test_of_independence", label: "Chi-Square", description: "Test whether two categorical or ordinal variables are associated.", icon: "grid", fields: [
    { key: "row_variable", label: "Row variable", types: categorical },
    { key: "column_variable", label: "Column variable", types: categorical },
  ], saved: true },
  { id: "one_sample_ttest", label: "One-Sample t-Test", description: "Compare one numerical mean with a reference value.", icon: "spark", fields: [
    { key: "variable", label: "Numerical variable", types: numerical },
  ], saved: true },
  { id: "independent_ttest", label: "Independent t-Test", description: "Compare a numerical mean across exactly two independent groups.", icon: "chart", fields: [
    { key: "numerical_variable", label: "Numerical measurement", types: numerical },
    { key: "grouping_variable", label: "Grouping variable", types: categorical },
  ], saved: true },
  { id: "paired_ttest", label: "Paired t-Test", description: "Compare two related numerical measurements from the same rows.", icon: "spark", fields: [
    { key: "variable1", label: "First measurement", types: numerical },
    { key: "variable2", label: "Second measurement", types: numerical },
  ], saved: true },
  { id: "one_way_anova", label: "One-Way ANOVA", description: "Compare a numerical mean across three or more groups.", icon: "chart", fields: [
    { key: "numerical_variable", label: "Numerical measurement", types: numerical },
    { key: "grouping_variable", label: "Grouping variable", types: categorical },
  ], saved: true },
  { id: "simple_linear_regression", label: "Simple Linear Regression", description: "Model a numerical outcome using one numerical predictor.", icon: "arrow", fields: [
    { key: "predictor", label: "Predictor (X) — independent variable", types: numerical },
    { key: "outcome", label: "Outcome (Y) — dependent variable", types: numerical },
  ], saved: true },
  { id: "multiple_linear_regression", label: "Multiple Linear Regression", description: "Predict one numerical outcome using 2–10 numerical predictors.", icon: "chart", fields: [
    { key: "outcome", label: "What are you predicting? Outcome (Y) — dependent variable", types: numerical },
  ], saved: true },
];

export function methodForRecommendation(analysisType: string): MethodId | null {
  if (METHODS.some((method) => method.id === analysisType)) return analysisType as MethodId;
  if (["frequency", "percentage", "mode", "mean", "median", "minimum", "maximum", "range", "variance", "standard_deviation"].includes(analysisType)) return "descriptive";
  return null;
}

export function AnalysisMethodForm({ detail, method, busy, onMethodChange, onRun, temporary = false }: {
  detail?: DatasetDetail;
  method: MethodId;
  busy: boolean;
  onMethodChange: (method: MethodId) => void;
  onRun: (method: MethodId, selections: MethodSelections, alpha: number, referenceValue: number) => Promise<void>;
  temporary?: boolean;
}) {
  const [selections, setSelections] = useState<MethodSelections>({});
  const [referenceValue, setReferenceValue] = useState("");
  const [alpha, setAlpha] = useState("0.05");
  const selected = METHODS.find((item) => item.id === method) ?? METHODS[0];
  const multiple = method === "multiple_linear_regression";
  const predictors = selections.predictors ?? [];
  const chosen = [...selected.fields.map((field) => selections[field.key] ?? ""), ...(multiple ? predictors : [])];
  const distinct = new Set(chosen).size === chosen.length;
  const alphaValue = Number(alpha);
  const validAlpha = !selected.saved || (alpha.trim() !== "" && Number.isFinite(alphaValue) && alphaValue > 0 && alphaValue < 1);
  const validReference = method !== "one_sample_ttest" || (referenceValue.trim() !== "" && Number.isFinite(Number(referenceValue)));
  const validPredictors = !multiple || (predictors.length >= 2 && predictors.length <= 10 && predictors.every((name) => detail?.columns.some((column) => column.name === name && column.variable_type === "numerical")));
  const canRun = Boolean(detail) && chosen.every(Boolean) && distinct && validPredictors && validAlpha && validReference && !busy;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (canRun) void onRun(method, selections, alphaValue, Number(referenceValue));
  }

  return <section className="panel method-panel" aria-labelledby="run-title">
    <div className="panel-heading"><div><p className="eyebrow">STEP 03</p><h2 id="run-title">Run an analysis</h2></div></div>
    <p className="muted-copy method-intro">Choose a method and the variables it needs. StatiFy checks the data conditions before {temporary ? "calculating your temporary result" : "saving a statistical result"}.</p>
    <div className="method-grid" role="group" aria-label="Statistical methods">
      {METHODS.map((item) => <button key={item.id} type="button" className={`method-choice ${method === item.id ? "is-selected" : ""}`} aria-pressed={method === item.id} onClick={() => onMethodChange(item.id)} disabled={busy}>
        <span className="run-option-icon"><Icon name={item.icon} size={20} /></span><span><strong>{item.label}</strong><small>{item.description}</small></span>
      </button>)}
    </div>
    <form className="method-config" onSubmit={submit}>
      <div className="method-config-heading"><div><h3>{selected.label}</h3><p>{selected.description}</p></div><span className="method-save-note">{temporary ? "Temporary result" : selected.saved ? "Saved to results" : "Preview only"}</span></div>
      {selected.fields.length > 0 && <div className="method-fields">{selected.fields.map((field) => {
        const options = detail?.columns.filter((column) => column.variable_type && field.types.includes(column.variable_type)) ?? [];
        return <label className="field-label" key={field.key}>{field.label}<select value={selections[field.key] ?? ""} onChange={(event) => setSelections((current) => ({ ...current, [field.key]: event.target.value, ...(multiple && field.key === "outcome" ? { predictors: current.predictors?.filter((name) => name !== event.target.value) } : {}) }))} required disabled={!detail || busy}>
          <option value="">Choose a variable</option>{options.map((column) => <option key={column.id} value={column.name}>{column.name} · {column.variable_type}</option>)}
        </select></label>;
      })}</div>}
      {multiple && <fieldset className="variable-fieldset" disabled={!detail || busy}><legend>Which variables might predict it? Independent variables ({predictors.length}/10 selected)</legend><p className="form-help">Choose 2–10 numerical predictors. The outcome cannot also be a predictor.</p><div className="variable-checklist">{detail?.columns.filter((column) => column.variable_type === "numerical" && column.name !== selections.outcome).map((column) => <label className="variable-checkbox" key={column.name}><input type="checkbox" checked={predictors.includes(column.name)} disabled={!predictors.includes(column.name) && predictors.length >= 10} onChange={(event) => setSelections((current) => ({ ...current, predictors: event.target.checked ? [...(current.predictors ?? []), column.name] : current.predictors?.filter((name) => name !== column.name) }))} /><span>{column.name}</span></label>)}</div>{detail && detail.columns.filter((column) => column.variable_type === "numerical").length < 3 && <p className="form-error">Multiple regression needs at least three numerical columns: one outcome and two predictors.</p>}</fieldset>}
      {method === "one_sample_ttest" && <label className="field-label method-number-field">Reference value<input type="number" step="any" value={referenceValue} onChange={(event) => setReferenceValue(event.target.value)} placeholder="e.g. 50" required disabled={busy} /></label>}
      {selected.saved && <label className="field-label method-number-field">Significance level (α)<input type="number" step="any" value={alpha} onChange={(event) => setAlpha(event.target.value)} aria-invalid={!validAlpha} aria-describedby="analysis-alpha-help" required disabled={busy} /><span id="analysis-alpha-help" className={validAlpha ? "form-help" : "form-error"} role={validAlpha ? undefined : "alert"}>{validAlpha ? "Use a decimal between 0 and 1, such as 0.05 for 5%." : "Run is unavailable: enter a decimal greater than 0 and less than 1, such as 0.05 for 5%."}</span></label>}
      {selected.fields.some((field) => !detail?.columns.some((column) => column.variable_type && field.types.includes(column.variable_type))) && detail && <p className="method-hint">This dataset needs correctly classified variables for {selected.label}. {temporary ? <a href="#guest-classify">Review classifications</a> : <a href={`#/datasets/${detail.id}`}>Review classifications</a>}.</p>}
      {!distinct && chosen.every(Boolean) && <p className="form-error" role="alert">Choose different variables for each role.</p>}
      <button type="submit" className="button button-lime" disabled={!canRun}>{busy ? "Running analysis…" : `Run ${selected.label}`}<Icon name="arrow" size={17} /></button>
    </form>
  </section>;
}
