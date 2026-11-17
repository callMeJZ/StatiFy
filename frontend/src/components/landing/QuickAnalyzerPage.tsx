import { useEffect, useMemo, useRef, useState, type ChangeEvent } from "react";
import { AnalysisMethodForm, methodForRecommendation, type MethodId, type MethodSelections } from "../AnalysisMethodForm";
import { AnalysisResultPanel } from "../AnalysisResultView";
import { VariableSelection, variableSelectionValid, type VariableMode } from "../VariableSelection";
import { Icon } from "../Icons";
import { api } from "../../services/api";
import type { AnalysisValidation, DatasetDetail, GuestPreview, GuestRunResponse, VariableType } from "../../types/api";
import { LandingFooter, LandingNavbar } from "./LandingNavbar";
import "../analysis.css";
import "./landing.css";
import "./quick-analyzer.css";

const MAX_FILE_BYTES = 2_000_000;
const variableTypes: VariableType[] = ["categorical", "ordinal", "numerical"];

function detailFromPreview(preview: GuestPreview): DatasetDetail {
  const now = new Date().toISOString();
  return {
    id: "temporary-guest",
    name: preview.name,
    source_type: preview.source_type,
    row_count: preview.row_count,
    column_count: preview.column_count,
    created_at: now,
    updated_at: now,
    columns: preview.columns.map((column) => ({ ...column, id: column.name })),
  };
}

function downloadResult(file: File, result: GuestRunResponse) {
  const contents = JSON.stringify({ dataset: file.name, method: result.method, generated_at: new Date().toISOString(), result: result.data }, null, 2);
  const url = URL.createObjectURL(new Blob([contents], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${file.name.replace(/\.[^.]+$/, "")}-${result.method}-statify.json`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

export function QuickAnalyzerPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<GuestPreview | null>(null);
  const [columnTypes, setColumnTypes] = useState<Record<string, VariableType>>({});
  const [recommendationVariables, setRecommendationVariables] = useState<string[]>([""]);
  const [variableMode, setVariableMode] = useState<VariableMode>("one");
  const [recommendations, setRecommendations] = useState<AnalysisValidation[] | null>(null);
  const [method, setMethod] = useState<MethodId>("descriptive");
  const [result, setResult] = useState<GuestRunResponse | null>(null);
  const [busy, setBusy] = useState<"upload" | "classify" | "recommend" | "analyze" | null>(null);
  const [error, setError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const analysisSection = useRef<HTMLDivElement>(null);
  const detail = useMemo(() => preview ? detailFromPreview(preview) : undefined, [preview]);

  useEffect(() => {
    document.title = "Quick Analyzer — StatiFy";
    window.scrollTo(0, 0);
  }, []);

  async function loadFile(next: File | null) {
    if (!next) return;
    setError("");
    setPreview(null);
    setFile(null);
    setResult(null);
    setRecommendations(null);
    setColumnTypes({});
    setRecommendationVariables([""]);
    setVariableMode("one");
    if (next.size > MAX_FILE_BYTES) { setError("Choose a file smaller than 2 MB for guest analysis."); return; }
    if (!/\.(csv|xlsx)$/i.test(next.name)) { setError("Choose a CSV or Excel (.xlsx) file."); return; }
    setBusy("upload");
    try {
      const data = await api.guestPreview(next);
      setFile(next);
      setPreview(data);
      setColumnTypes(Object.fromEntries(data.columns.map((column) => [column.name, column.variable_type])));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The file could not be previewed.");
    } finally {
      setBusy(null);
    }
  }

  async function applyClassifications() {
    if (!file) return;
    setBusy("classify");
    setError("");
    try {
      setPreview(await api.guestPreview(file, columnTypes));
      setRecommendations(null);
      setResult(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Classifications could not be applied.");
    } finally {
      setBusy(null);
    }
  }

  async function getRecommendations() {
    if (!file || !variableSelectionValid(variableMode, recommendationVariables)) return;
    setBusy("recommend");
    setError("");
    try {
      const variables = recommendationVariables.filter(Boolean);
      setRecommendations(await api.guestRecommendations(file, columnTypes, variables));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Recommendations could not be loaded.");
    } finally {
      setBusy(null);
    }
  }

  async function runAnalysis(chosen: MethodId, selections: MethodSelections, alpha: number, referenceValue: number) {
    if (!file) return;
    setBusy("analyze");
    setError("");
    setResult(null);
    try {
      setResult(await api.guestAnalyze(file, {
        column_types: columnTypes,
        method: chosen,
        selections: Object.fromEntries(Object.entries(selections).filter(([, value]) => Boolean(value))) as Record<string, string | string[]>,
        alpha,
        ...(chosen === "one_sample_ttest" ? { reference_value: referenceValue } : {}),
      }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The analysis could not be completed.");
    } finally {
      setBusy(null);
    }
  }

  function changeFile(event: ChangeEvent<HTMLInputElement>) {
    void loadFile(event.target.files?.[0] ?? null);
    event.target.value = "";
  }

  function reset() {
    setFile(null);
    setPreview(null);
    setResult(null);
    setRecommendations(null);
    setColumnTypes({});
    setError("");
  }

  return <div className="landing-page guest-page">
    <a className="landing-skip" href="#quick-main">Skip to main content</a>
    <LandingNavbar activeSection="" />
    <main id="quick-main" className="landing-container guest-main">
      <header className="guest-hero">
        <div><p className="landing-eyebrow">NO ACCOUNT NEEDED · TEMPORARY WORKSPACE</p><h1>Find the story<br />in your <em>data.</em></h1><p>Upload a dataset, check your variables, and run a statistical analysis with StatiFy’s existing research engine.</p><div className="guest-hero-badges"><span><Icon name="check" size={16} /> Same statistical checks</span><span><Icon name="spark" size={16} /> Results in this visit</span></div></div>
        <div className="guest-hero-art" aria-hidden="true"><span className="guest-art-star">✳</span><div className="guest-art-chart"><i /><i /><i /><i /></div><span className="guest-art-note">Analyze.<br />Understand.<br />Create impact.</span></div>
      </header>

      <nav className="guest-steps" aria-label="Quick Analyzer steps"><span className="is-active">01 <strong>Import</strong></span><span>02 <strong>Preview & classify</strong></span><span>03 <strong>Recommend</strong></span><span>04 <strong>Analyze</strong></span></nav>

      <section className="guest-upload guest-card" aria-labelledby="guest-upload-title">
        <div><p className="landing-eyebrow">STEP 01 · IMPORT</p><h2 id="guest-upload-title">Start with your dataset <span aria-hidden="true">↗</span></h2><p>CSV or Excel (.xlsx), up to 2 MB, 2,000 rows, and 50 columns. Your work is not saved as a project.</p></div>
        <div className="guest-upload-actions"><button type="button" className="guest-file-button" onClick={() => fileInput.current?.click()} disabled={busy !== null}><Icon name="upload" size={20} /> {busy === "upload" ? "Reading file…" : preview ? "Choose another file" : "Choose a file"}</button><input ref={fileInput} id="guest-file" type="file" accept=".csv,.xlsx" onChange={changeFile} disabled={busy !== null} tabIndex={-1} aria-label="Dataset file" />{file && <button type="button" className="guest-text-button" onClick={reset} disabled={busy !== null}>Clear session</button>}</div>
      </section>

      {error && <div className="guest-error" role="alert"><Icon name="help" size={19} /><span>{error}</span><button type="button" onClick={() => setError("")} aria-label="Dismiss error">×</button></div>}
      {busy && <p className="guest-status" role="status">{busy === "upload" ? "Checking your dataset…" : busy === "classify" ? "Updating variable types…" : busy === "recommend" ? "Checking suitable methods…" : "Running the analysis…"}</p>}

      {preview && <>
        <section id="guest-classify" className="guest-card guest-preview" aria-labelledby="guest-preview-title"><div className="guest-section-heading"><div><p className="landing-eyebrow">STEP 02 · PREVIEW & CLASSIFY</p><h2 id="guest-preview-title">Meet your data</h2><p className="guest-muted">{preview.name} · {preview.row_count.toLocaleString()} rows · {preview.column_count} variables</p></div><div className="guest-quality"><span>{preview.summary.has_missing_values ? "Missing values found" : "No missing values"}</span><span>{preview.summary.has_invalid_values ? "Invalid values found" : "No invalid values"}</span></div></div>
          <div className="guest-variable-grid">{preview.columns.map((column) => {
            const summary = preview.summary.columns.find((item) => item.name === column.name);
            return <label key={column.name} className="guest-variable"><strong title={column.name}>{column.name}</strong><small>{summary?.missing_count ?? 0} missing · {summary?.invalid_count ?? 0} invalid</small><select value={columnTypes[column.name] ?? column.variable_type} onChange={(event) => { setColumnTypes((current) => ({ ...current, [column.name]: event.target.value as VariableType })); setRecommendations(null); setResult(null); }} disabled={busy !== null} aria-label={`${column.name} variable type`}>{variableTypes.map((type) => <option key={type} value={type}>{type[0].toUpperCase() + type.slice(1)}</option>)}</select></label>;
          })}</div>
          <button type="button" className="guest-small-action" onClick={() => void applyClassifications()} disabled={busy !== null}>Apply classifications <Icon name="arrow" size={17} /></button>
          <details className="guest-table-details"><summary>Preview first {preview.rows.length} rows</summary><div className="table-scroll"><table><thead><tr><th scope="col">#</th>{preview.columns.map((column) => <th key={column.name} scope="col">{column.name}</th>)}</tr></thead><tbody>{preview.rows.map((row) => <tr key={row.row_number}><th scope="row">{row.row_number}</th>{preview.columns.map((column) => <td key={column.name}>{String(row.values[column.name] ?? "—")}</td>)}</tr>)}</tbody></table></div></details>
        </section>

        <section className="guest-card guest-recommend" aria-labelledby="guest-recommend-title"><div className="guest-section-heading"><div><p className="landing-eyebrow">STEP 03 · RECOMMEND</p><h2 id="guest-recommend-title">Find the right analysis</h2><p className="guest-muted">Choose one, two, or multiple variables. StatiFy explains which methods fit their types.</p></div><span aria-hidden="true" className="guest-heading-star">✧</span></div><div className="guest-recommend-controls"><VariableSelection columns={preview.columns} values={recommendationVariables} mode={variableMode} onModeChange={setVariableMode} onChange={(next) => { setRecommendationVariables(next); setRecommendations(null); }} disabled={busy !== null} /><button type="button" className="guest-small-action" onClick={() => void getRecommendations()} disabled={!variableSelectionValid(variableMode, recommendationVariables) || busy !== null}>Show recommendations <Icon name="arrow" size={17} /></button></div>
          {recommendations && <div className="guest-recommend-list">{recommendations.map((item) => { const recommendedMethod = methodForRecommendation(item.analysis_type); return <article key={item.analysis_type} className={item.allowed ? "is-allowed" : "is-rejected"}><div><strong>{item.label}</strong><span>{item.allowed ? "Suitable" : "Not suitable"}</span></div><p>{item.reason ?? (item.allowed ? "The selected variable types support this method." : "The selected variables do not meet this method’s requirements.")}</p>{item.warnings.length > 0 && <p>{item.warnings.join(" ")}</p>}{item.allowed && recommendedMethod && <button type="button" onClick={() => { setMethod(recommendedMethod); analysisSection.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>Use this method →</button>}</article>; })}</div>}
        </section>

        <div ref={analysisSection} className="guest-analysis" id="guest-analysis"><AnalysisMethodForm detail={detail} method={method} busy={busy !== null} temporary onMethodChange={(next) => { setMethod(next); setResult(null); }} onRun={runAnalysis} /></div>
        {result && <div className="guest-results"><div className="guest-result-toolbar"><p>This result is temporary. Download it before leaving the page.</p><button type="button" className="guest-small-action" onClick={() => file && downloadResult(file, result)}><Icon name="upload" size={17} /> Download JSON result</button></div><AnalysisResultPanel run={result} temporary /></div>}
      </>}
      {!preview && !busy && !error && <aside className="guest-empty"><Icon name="chart" size={28} /><h2>Ready when your data is.</h2><p>Choose a CSV or Excel file above. You can explore results without signing in.</p></aside>}
      <aside className="guest-persistence-note"><Icon name="help" size={18} /><p>Guest datasets and results are processed temporarily and are not added to your StatiFy workspace. For saved projects and PDF report history, <a href="#/login">sign in to your workspace</a>.</p></aside>
    </main><LandingFooter />
  </div>;
}
