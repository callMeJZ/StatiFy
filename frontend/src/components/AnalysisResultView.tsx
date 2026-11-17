import { useState, type ReactNode } from "react";
import { api } from "../services/api";
import { Icon } from "./Icons";
import type { AnalysisResult, ChiSquareResult, CrossTabulationResult, DescriptiveStatistics, GuestRunResponse, IndependentTTestResult, MultipleLinearRegressionResult, OneSampleTTestResult, OneWayAnovaResult, PairedTTestResult, SimpleLinearRegressionResult } from "../types/api";
import { METHODS } from "./AnalysisMethodForm";

export type RunOutput = GuestRunResponse;

export function savedResultToRun(result: AnalysisResult): RunOutput | null {
  const payload = result.result_payload;
  if (!payload || typeof payload !== "object") return null;
  switch (result.analysis_type) {
    case "chi_square_test_of_independence": {
      if (!payload.chi_square || !payload.contingency_table) return null;
      return { method: "chi_square_test_of_independence", data: { ...(payload.chi_square as object), contingency_table: payload.contingency_table, analysis_result_id: result.id } as ChiSquareResult };
    }
    case "one_sample_ttest":
      return { method: "one_sample_ttest", data: { ...payload, analysis_result_id: result.id } as OneSampleTTestResult };
    case "independent_ttest":
      return { method: "independent_ttest", data: { ...payload, analysis_result_id: result.id } as IndependentTTestResult };
    case "paired_ttest":
      return { method: "paired_ttest", data: { ...payload, analysis_result_id: result.id } as PairedTTestResult };
    case "one_way_anova":
      return { method: "one_way_anova", data: { ...payload, analysis_result_id: result.id } as OneWayAnovaResult };
    case "simple_linear_regression":
      return { method: "simple_linear_regression", data: { ...payload, analysis_result_id: result.id } as SimpleLinearRegressionResult };
    case "multiple_linear_regression":
      return { method: "multiple_linear_regression", data: { ...payload, analysis_result_id: result.id } as import("../types/api").MultipleLinearRegressionResult };
    default:
      return null;
  }
}

function number(value: number | null | undefined, digits = 4): string {
  if (value == null || Number.isNaN(value)) return "—";
  if (!Number.isFinite(value)) return value < 0 ? "−∞" : "∞";
  if (value !== 0 && Math.abs(value) < 0.0001) return value.toExponential(2);
  return new Intl.NumberFormat(undefined, { maximumFractionDigits: digits }).format(value);
}

function probability(value: number | null): string {
  if (value === null) return "Unavailable";
  return value > 0 && value < 0.0001 ? "< 0.0001" : number(value);
}

function interval(values: number[]): string {
  return values.length === 2 ? `[${number(values[0])}, ${number(values[1])}]` : "—";
}

function Metrics({ items }: { items: { label: string; value: string | number }[] }) {
  return <div className="result-metrics">{items.map((item) => <div key={item.label}><span>{item.label}</span><strong>{item.value}</strong></div>)}</div>;
}

function Conclusion({ decision, interpretation, significant, alpha, inference_available = true }: { decision: string; interpretation: string; significant: boolean; alpha: number; inference_available?: boolean }) {
  return <div className="analysis-conclusion"><span className={`analysis-decision ${significant ? "significant" : ""}`}>{!inference_available ? "Inference unavailable" : significant ? "Statistically significant" : "Not statistically significant"} at α = {number(alpha, 3)}</span><strong>{decision}</strong><p className="result-interpretation">{interpretation}</p></div>;
}

function Notes({ notes }: { notes: (string | null | undefined)[] }) {
  const visible = notes.filter((note): note is string => Boolean(note));
  if (!visible.length) return null;
  return <div className="analysis-notes"><h3>Conditions & notes</h3><ul>{visible.map((note, index) => <li key={`${index}-${note}`}>{note}</li>)}</ul></div>;
}

function FrequencyChart({ item }: { item: DescriptiveStatistics }) {
  const entries = Object.entries(item.frequency).sort((a, b) => b[1] - a[1]).slice(0, 6);
  if (!entries.length) return null;
  return <div className="frequency-chart" aria-label={`Value distribution for ${item.column}`}><h3>{item.column} distribution</h3>{entries.map(([label, count]) => <div className="frequency-row" key={label}><span title={label}>{label}</span><div className="frequency-track"><div style={{ width: `${Math.min(100, Math.max(0, item.percentage[label] ?? 0))}%` }} /></div><strong>{count}</strong></div>)}</div>;
}

function DescriptiveView({ data }: { data: DescriptiveStatistics[] }) {
  const chartColumn = data.find((item) => Object.keys(item.frequency).length > 0);
  return <><div className="table-scroll"><table><thead><tr><th scope="col">Variable</th><th scope="col">Valid</th><th scope="col">Missing</th><th scope="col">Invalid</th><th scope="col">Mode</th><th scope="col">Mean</th><th scope="col">Median</th><th scope="col">Range</th><th scope="col">Variance</th><th scope="col">Std. dev.</th></tr></thead><tbody>{data.map((item) => <tr key={item.column}><th scope="row">{item.column}</th><td>{item.n}</td><td>{item.missing_count}</td><td>{item.invalid_count}</td><td>{item.mode.map(String).join(", ") || "—"}</td><td>{number(item.mean)}</td><td>{number(item.median)}</td><td>{number(item.range)}</td><td>{number(item.variance)}</td><td>{number(item.standard_deviation)}</td></tr>)}</tbody></table></div>{chartColumn && <FrequencyChart item={chartColumn} />}<Notes notes={data.flatMap((item) => item.notes.map((note) => `${item.column}: ${note}`))} /></>;
}

function CrossTabView({ data }: { data: CrossTabulationResult }) {
  return <><p className="muted-copy">Counts for {data.row_variable} by {data.column_variable}. Percentages are within each row.</p><div className="table-scroll"><table><thead><tr><th scope="col">{data.row_variable}</th>{data.column_labels.map((label) => <th scope="col" key={label}>{label}</th>)}<th scope="col">Total</th></tr></thead><tbody>{data.row_labels.map((label, rowIndex) => <tr key={label}><th scope="row">{label}</th>{data.column_labels.map((column, columnIndex) => <td key={column}><strong>{data.observed[rowIndex]?.[columnIndex] ?? 0}</strong><small className="table-cell-sub">{number(data.row_percentages[rowIndex]?.[columnIndex] ?? 0, 1)}%</small></td>)}<td>{data.row_totals[rowIndex]}</td></tr>)}<tr className="table-total-row"><th scope="row">Total</th>{data.column_totals.map((count, index) => <td key={data.column_labels[index]}>{count}</td>)}<td>{data.grand_total}</td></tr></tbody></table></div></>;
}

function RegressionPlot({ data }: { data: SimpleLinearRegressionResult }) {
  const pairs = data.observed_x.map((x, index) => ({ x, y: data.observed_y[index] })).filter((point) => Number.isFinite(point.x) && Number.isFinite(point.y));
  if (!pairs.length) return null;
  const sampleStep = Math.max(1, Math.ceil(pairs.length / 120));
  const shown = pairs.filter((_, index) => index % sampleStep === 0);
  let xMin = data.fitted_line.x_min;
  let xMax = data.fitted_line.x_max;
  let yMin = Math.min(data.fitted_line.y_min, data.fitted_line.y_max);
  let yMax = Math.max(data.fitted_line.y_min, data.fitted_line.y_max);
  for (const point of pairs) {
    xMin = Math.min(xMin, point.x);
    xMax = Math.max(xMax, point.x);
    yMin = Math.min(yMin, point.y);
    yMax = Math.max(yMax, point.y);
  }
  const xScale = (x: number) => 36 + ((x - xMin) / (xMax - xMin || 1)) * 520;
  const yScale = (y: number) => 244 - ((y - yMin) / (yMax - yMin || 1)) * 205;
  return <figure className="regression-figure"><svg viewBox="0 0 590 280" role="img" aria-label={`Scatter plot of ${data.outcome} against ${data.predictor} with fitted regression line`}><path d="M36 28V244H564" className="regression-axis" /><line x1={xScale(data.fitted_line.x_min)} y1={yScale(data.fitted_line.y_min)} x2={xScale(data.fitted_line.x_max)} y2={yScale(data.fitted_line.y_max)} className="regression-line" />{shown.map((point, index) => <circle key={index} cx={xScale(point.x)} cy={yScale(point.y)} r="3.5" className="regression-point" />)}<text x="36" y="266">{number(xMin, 2)}</text><text x="516" y="266">{number(xMax, 2)}</text><text x="40" y="22">{number(yMax, 2)}</text></svg><figcaption>{data.outcome} versus {data.predictor}{sampleStep > 1 ? ` · showing ${shown.length} of ${pairs.length} points` : ""}. The model uses all valid pairs.</figcaption></figure>;
}

function MultipleRegressionCorrelationPlot({ data }: { data: MultipleLinearRegressionResult }) {
  const [selected, setSelected] = useState(0);
  const predictorIndex = selected < data.predictors.length ? selected : 0;
  const predictor = data.predictors[predictorIndex];
  const trend = data.predictor_correlations?.find((item) => item.predictor === predictor);
  const pairs = (data.observed_x ?? []).map((row, index) => ({ x: row[predictorIndex], y: data.observed_y[index] }))
    .filter((point) => Number.isFinite(point.x) && Number.isFinite(point.y));
  if (!trend || !pairs.length) return <div className="regression-figure"><span className="regression-kind">Correlation</span><p className="muted-copy">Rerun this analysis to display correlation plots. This saved result does not include predictor plotting data.</p></div>;
  const minX = Math.min(...pairs.map((point) => point.x)), maxX = Math.max(...pairs.map((point) => point.x));
  const lineStart = trend.intercept + trend.slope * minX, lineEnd = trend.intercept + trend.slope * maxX;
  const minY = Math.min(lineStart, lineEnd, ...pairs.map((point) => point.y));
  const maxY = Math.max(lineStart, lineEnd, ...pairs.map((point) => point.y));
  const padX = (maxX - minX || 1) * .06, padY = (maxY - minY || 1) * .06;
  const x = (value: number) => 65 + (value - minX + padX) / (maxX - minX + padX * 2) * 495;
  const y = (value: number) => 240 - (value - minY + padY) / (maxY - minY + padY * 2) * 195;
  const ticks = [0, .25, .5, .75, 1];
  return <figure className="regression-figure correlation-figure">
    <div className="regression-chart-heading"><span className="regression-kind">Correlation</span><label>Independent variable<select value={predictorIndex} onChange={(event) => setSelected(Number(event.target.value))}>{data.predictors.map((name, index) => <option key={name} value={index}>{name}</option>)}</select></label></div>
    <p className="correlation-summary">Pearson r = <strong>{number(trend.pearson_r)}</strong> · {trend.pearson_r > 0 ? "Positive" : trend.pearson_r < 0 ? "Negative" : "No linear"} correlation</p>
    <svg viewBox="0 0 590 300" role="img" aria-label={`Correlation scatter plot of ${data.outcome} against ${predictor}`}>
      {ticks.map((tick) => { const valueX = minX + (maxX - minX) * tick, valueY = minY + (maxY - minY) * tick; return <g key={tick}><line x1="65" x2="560" y1={y(valueY)} y2={y(valueY)} className="regression-gridline" /><text x="56" y={y(valueY) + 4} textAnchor="end">{number(valueY, 2)}</text><text x={x(valueX)} y="258" textAnchor="middle">{number(valueX, 2)}</text></g>; })}
      <path d="M65 40V240H565" className="regression-axis" />
      <line x1={x(minX)} y1={y(lineStart)} x2={x(maxX)} y2={y(lineEnd)} className="regression-line"><title>Pairwise trend line using all complete observations</title></line>
      {pairs.map((point, index) => <circle key={index} cx={x(point.x)} cy={y(point.y)} r="3.5" className="regression-point"><title>{predictor}: {number(point.x)}; {data.outcome}: {number(point.y)}</title></circle>)}
      <text x="315" y="283" textAnchor="middle">{predictor} (independent variable)</text><text x="65" y="22">{data.outcome} (dependent variable)</text>
    </svg>
    <figcaption>{pairs.length < data.n ? `Showing ${pairs.length} of ${data.n} observations` : `${data.n} observations`}. Purple dots: observed values; lime line: pairwise trend. Identical pairs may overlap. Correlation and trend use all complete rows and are not adjusted for the other predictors.</figcaption>
  </figure>;
}

function MultipleRegressionPlot({ fitted, values, total }: { fitted: number[]; values: number[]; total: number }) {
  if (!fitted.length || fitted.length !== values.length) return null;
  const minX = Math.min(...fitted), maxX = Math.max(...fitted);
  const minY = Math.min(0, ...values), maxY = Math.max(0, ...values);
  const padX = (maxX - minX || 1) * .06, padY = (maxY - minY || 1) * .06;
  const x = (value: number) => 65 + (value - minX + padX) / (maxX - minX + padX * 2) * 495;
  const y = (value: number) => 240 - (value - minY + padY) / (maxY - minY + padY * 2) * 195;
  const ticks = [0, .25, .5, .75, 1];
  return <figure className="regression-figure"><div className="regression-chart-heading"><span className="regression-kind">Residual</span></div><p className="correlation-summary">Prediction errors versus fitted values</p><svg viewBox="0 0 590 300" role="img" aria-label="Residuals versus fitted values for multiple linear regression">{ticks.map((tick) => { const valueX = minX + (maxX - minX) * tick, valueY = minY + (maxY - minY) * tick; return <g key={tick}><line x1="65" x2="560" y1={y(valueY)} y2={y(valueY)} className="regression-gridline" /><text x="56" y={y(valueY) + 4} textAnchor="end">{number(valueY, 2)}</text><text x={x(valueX)} y="258" textAnchor="middle">{number(valueX, 2)}</text></g>; })}<path d="M65 40V240H565" className="regression-axis" /><line x1="65" x2="560" y1={y(0)} y2={y(0)} className="regression-line"><title>Zero error reference line</title></line>{fitted.map((value, index) => <circle key={index} cx={x(value)} cy={y(values[index])} r="3" className="regression-point"><title>Fitted: {number(value)}; residual: {number(values[index])}</title></circle>)}<text x="315" y="283" textAnchor="middle">Fitted outcome</text><text x="65" y="22">Residual (actual − predicted)</text></svg><figcaption>Residuals versus fitted values · {fitted.length < total ? `showing ${fitted.length} of ${total} observations` : `${total} observations`}. The horizontal lime line marks zero error. Look for patterns or changing spread; identical pairs may overlap.</figcaption></figure>;
}

function DownloadAnalysisPdf({ dataset, resultId, label }: { dataset: { id: string; name: string }; resultId: string; label: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function download() {
    if (busy) return;
    setBusy(true); setError("");
    try {
      const blob = await api.downloadAnalysisResult(dataset.id, resultId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${dataset.name.replace(/\.(csv|xlsx?)$/i, "")} - ${label} - ${resultId.slice(0, 8)}`.replace(/[<>:"/\\|?*\u0000-\u001f]/g, "_").slice(0, 180) + ".pdf";
      document.body.append(link); link.click(); link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "This analysis PDF could not be downloaded."); }
    finally { setBusy(false); }
  }
  return <div className="analysis-pdf-action"><button type="button" className="button button-outline" disabled={busy} onClick={() => void download()}>{busy ? "Preparing PDF…" : "Download PDF"}<Icon name="upload" className="download-icon" size={16} /></button>{error && <p className="form-error" role="alert">{error}</p>}</div>;
}

export function AnalysisResultPanel({ run, saved = false, temporary = false, dataset }: { run: RunOutput; saved?: boolean; temporary?: boolean; dataset?: { id: string; name: string } }) {
  const label = METHODS.find((method) => method.id === run.method)?.label ?? "Analysis";
  const resultId = !Array.isArray(run.data) && "analysis_result_id" in run.data ? run.data.analysis_result_id : undefined;
  let content: ReactNode;

  switch (run.method) {
    case "descriptive":
      content = <DescriptiveView data={run.data} />;
      break;
    case "cross_tabulation":
      content = <CrossTabView data={run.data} />;
      break;
    case "chi_square_test_of_independence": {
      const result = run.data;
      content = <><Metrics items={[{ label: "Ï‡² statistic", value: number(result.statistic) }, { label: "Degrees of freedom", value: result.degrees_of_freedom }, { label: "p-value", value: probability(result.p_value) }, { label: "Minimum expected count", value: number(result.conditions.minimum_expected_count) }]} /><Conclusion {...result} /><Notes notes={result.conditions.warnings} /><details className="analysis-details"><summary>View contingency table</summary><CrossTabView data={result.contingency_table} /></details></>;
      break;
    }
    case "one_sample_ttest": {
      const result = run.data;
      content = <><Metrics items={[{ label: "Sample size", value: result.n }, { label: "Sample mean", value: number(result.mean) }, { label: "Reference value", value: number(result.reference_value) }, { label: "t statistic", value: number(result.t_statistic) }, { label: "Degrees of freedom", value: result.degrees_of_freedom }, { label: "p-value", value: probability(result.p_value) }, { label: "Mean difference", value: number(result.mean_difference) }, { label: "Confidence interval", value: interval(result.confidence_interval) }]} /><Conclusion {...result} /><Notes notes={[result.conditions.normality_note, ...result.conditions.additional_warnings]} /></>;
      break;
    }
    case "independent_ttest": {
      const result = run.data;
      content = <><p className="analysis-variant">{result.variant}</p><Metrics items={[{ label: "t statistic", value: number(result.t_statistic) }, { label: "Degrees of freedom", value: number(result.degrees_of_freedom) }, { label: "p-value", value: probability(result.p_value) }, { label: "Mean difference", value: number(result.mean_difference) }, { label: "Confidence interval", value: interval(result.confidence_interval) }]} /><div className="table-scroll"><table><thead><tr><th scope="col">Group</th><th scope="col">N</th><th scope="col">Mean</th><th scope="col">Std. dev.</th></tr></thead><tbody>{result.group_labels.map((group, index) => <tr key={group}><th scope="row">{group}</th><td>{result.group_ns[index]}</td><td>{number(result.group_means[index])}</td><td>{number(result.group_std_devs[index])}</td></tr>)}</tbody></table></div><Conclusion {...result} /><Notes notes={[result.conditions.variance_note, ...Object.values(result.conditions.normality_notes), ...result.conditions.additional_warnings]} /></>;
      break;
    }
    case "paired_ttest": {
      const result = run.data;
      content = <><Metrics items={[{ label: "Complete pairs", value: result.n_pairs }, { label: `${result.variable1} mean`, value: number(result.mean1) }, { label: `${result.variable2} mean`, value: number(result.mean2) }, { label: "Mean difference", value: number(result.mean_difference) }, { label: "t statistic", value: number(result.t_statistic) }, { label: "Degrees of freedom", value: result.degrees_of_freedom }, { label: "p-value", value: probability(result.p_value) }, { label: "Confidence interval", value: interval(result.confidence_interval) }]} /><Conclusion {...result} /><Notes notes={[result.conditions.normality_note, ...result.conditions.additional_warnings]} /></>;
      break;
    }
    case "one_way_anova": {
      const result = run.data;
      content = <><Metrics items={[{ label: "F statistic", value: number(result.f_statistic) }, { label: "Degrees of freedom", value: `${result.df_between}, ${result.df_within}` }, { label: "p-value", value: probability(result.p_value) }, { label: "Groups", value: result.k_groups }, { label: "Observations", value: result.n_total }]} /><div className="table-scroll"><table><thead><tr><th scope="col">Group</th><th scope="col">N</th><th scope="col">Mean</th><th scope="col">Std. dev.</th><th scope="col">Min</th><th scope="col">Max</th></tr></thead><tbody>{result.group_summaries.map((group) => <tr key={group.label}><th scope="row">{group.label}</th><td>{group.n}</td><td>{number(group.mean)}</td><td>{number(group.std_dev)}</td><td>{number(group.minimum)}</td><td>{number(group.maximum)}</td></tr>)}</tbody></table></div><Conclusion {...result} />{Boolean(result.post_hoc?.length) && <div className="analysis-subtable"><h3>Post-hoc comparisons · Bonferroni corrected</h3><div className="table-scroll"><table><thead><tr><th scope="col">Groups</th><th scope="col">Mean difference</th><th scope="col">p-value</th><th scope="col">Threshold</th><th scope="col">Result</th></tr></thead><tbody>{result.post_hoc?.map((comparison) => <tr key={`${comparison.group1}-${comparison.group2}`}><th scope="row">{comparison.group1} / {comparison.group2}</th><td>{number(comparison.mean_difference)}</td><td>{probability(comparison.p_value)}</td><td>{number(comparison.bonferroni_alpha)}</td><td>{comparison.significant ? "Significant" : "Not significant"}</td></tr>)}</tbody></table></div></div>}<Notes notes={[result.conditions.variance_note, ...Object.values(result.conditions.normality_notes), ...result.conditions.additional_warnings]} /></>;
      break;
    }
    case "multiple_linear_regression": {
      const result = run.data;
      content = <><p className="muted-copy">Dependent variable: {result.outcome}. Independent variables: {result.predictors.join(", ")}.</p><p className="analysis-equation">{result.equation}</p><Metrics items={[{ label: "Complete observations", value: result.n }, { label: "Excluded rows", value: result.excluded_rows }, { label: "R²", value: number(result.r_squared) }, { label: "Adjusted R²", value: number(result.adjusted_r_squared) }, { label: "F statistic", value: number(result.f_statistic) }, { label: "F p-value", value: probability(result.f_p_value) }, { label: "Residual degrees of freedom", value: result.degrees_of_freedom }, { label: "Standard error of estimate", value: number(result.standard_error_estimate) }]} /><div className="analysis-subtable"><h3>Coefficients · each predictor adjusted for the others</h3><div className="table-scroll"><table><thead><tr><th scope="col">Variable</th><th scope="col">Coefficient</th><th scope="col">Std. error</th><th scope="col">t statistic</th><th scope="col">p-value</th><th scope="col">Confidence interval</th><th scope="col">VIF</th></tr></thead><tbody>{result.coefficients.map((coefficient, index) => <tr key={index}><th scope="row">{coefficient.variable}{coefficient.is_intercept ? " (intercept)" : ""}</th><td>{number(coefficient.estimate, 6)}</td><td>{number(coefficient.standard_error)}</td><td>{number(coefficient.t_statistic)}</td><td>{probability(coefficient.p_value)}</td><td>{interval(coefficient.confidence_interval)}</td><td>{number(coefficient.vif)}</td></tr>)}</tbody></table></div></div><div className="regression-charts"><MultipleRegressionCorrelationPlot data={result} /><MultipleRegressionPlot fitted={result.fitted_y} values={result.residuals} total={result.n} /></div><Conclusion {...result} /><Notes notes={[result.conditions.normality_note, "VIF measures predictor overlap. Values of 5 or more are flagged for review.", ...result.conditions.additional_warnings]} /></>;
      break;
    }
    case "simple_linear_regression": {
      const result = run.data;
      content = <><p className="analysis-equation">{result.equation}</p><Metrics items={[{ label: "Observations", value: result.n }, { label: "Slope", value: number(result.slope) }, { label: "Intercept", value: number(result.intercept) }, { label: "R²", value: number(result.r_squared) }, { label: "Adjusted R²", value: number(result.adjusted_r_squared) }, { label: "F p-value", value: probability(result.f_p_value) }, { label: "Slope p-value", value: probability(result.t_p_value) }, { label: "Slope confidence interval", value: interval(result.slope_confidence_interval) }]} /><RegressionPlot data={result} /><Conclusion {...result} /><Notes notes={[result.conditions.r_squared_note, result.conditions.normality_note, ...result.conditions.additional_warnings]} /></>;
      break;
    }
  }

  return <section className="panel result-panel" aria-labelledby="analysis-result-title" aria-live="polite"><div className="panel-heading"><div><p className="eyebrow">{temporary ? "TEMPORARY GUEST RESULT" : saved ? "SAVED ANALYSIS RESULT" : run.method === "descriptive" || run.method === "cross_tabulation" ? "CALCULATED BY STATIFY" : "SAVED ANALYSIS RESULT"}</p><h2 id="analysis-result-title">{label} results</h2></div>{!temporary && dataset && resultId && <DownloadAnalysisPdf key={resultId} dataset={dataset} resultId={resultId} label={label} />}</div>{content}</section>;
}
