import { useEffect, useState, type FormEvent } from "react";
import type { DashboardData } from "../hooks/useDashboardData";
import { api } from "../services/api";
import { Icon } from "./Icons";
import { EmptyState, ErrorState } from "./States";
import { PageHeading } from "./DatasetPages";
import { ConfirmDeleteDialog } from "./ConfirmDeleteDialog";

export function ReportsPage({ data, loading, onRefresh }: { data?: DashboardData; loading: boolean; onRefresh: () => void }) {
  const datasets = data?.datasets ?? [];
  const [pendingDelete, setPendingDelete] = useState<{ datasetId: string; id: string; name: string } | null>(null);
  const [removedIds, setRemovedIds] = useState(new Set<string>());
  const [datasetId, setDatasetId] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { if (!datasets.some((item) => item.id === datasetId)) setDatasetId(datasets[0]?.id ?? ""); }, [datasetId, datasets]);
  const reports = datasets.flatMap((dataset) => (data?.reports[dataset.id] ?? []).map((report) => ({ dataset, report }))).filter(({ report }) => !removedIds.has(report.id)).sort((a, b) => new Date(b.report.created_at).getTime() - new Date(a.report.created_at).getTime());

  async function generate(event: FormEvent) {
    event.preventDefault();
    if (!datasetId) return;
    setBusy(true); setError("");
    try { await api.generateReport(datasetId, name.trim() || `${datasets.find((item) => item.id === datasetId)?.name ?? "Dataset"} report`); setName(""); onRefresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not generate report"); }
    finally { setBusy(false); }
  }

  async function removeReport() {
    if (!pendingDelete) return;
    await api.deleteReport(pendingDelete.datasetId, pendingDelete.id);
    setRemovedIds((previous) => new Set(previous).add(pendingDelete.id));
    onRefresh();
  }

  async function download(id: string, reportId: string, filename: string) {
    setError("");
    try { const blob = await api.downloadReport(id, reportId); const url = URL.createObjectURL(blob); const link = document.createElement("a"); link.href = url; link.download = filename.toLowerCase().endsWith(".pdf") ? filename : `${filename}.pdf`; link.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not download report"); }
  }

  return <div className="workspace-page"><PageHeading eyebrow="RESEARCH OUTPUT" title="Reports" description="Create and download PDFs using StatiFy’s existing reporting service." />{error && <ErrorState title="Report action failed" message={error} />}<div className="report-grid"><section className="panel" aria-labelledby="generate-report-title"><div className="panel-heading"><div><p className="eyebrow">NEW PDF</p><h2 id="generate-report-title">Generate a report</h2></div></div>{datasets.length ? <form onSubmit={generate} className="editor-form"><label className="field-label">Dataset<select value={datasetId} onChange={(event) => setDatasetId(event.target.value)}>{datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}</select></label><label className="field-label">Report name (optional)<input value={name} onChange={(event) => setName(event.target.value)} maxLength={255} placeholder="e.g. Student performance report" /></label><p className="form-help">Includes current data quality, descriptive statistics, and up to 100 recent saved analyses from this data version. Older results must be rerun.</p><button className="button button-lime" disabled={busy}>{busy ? "Generating…" : "Generate PDF"}<Icon name="arrow" size={17} /></button></form> : <EmptyState title="A dataset comes first" message="Upload or enter data before generating a report." />}</section><section className="panel" aria-labelledby="report-history-title"><div className="panel-heading"><div><p className="eyebrow">YOUR LIBRARY</p><h2 id="report-history-title">Generated reports</h2></div><span className="muted-count">{loading ? "Loading" : `${reports.length} ${reports.length === 1 ? "report" : "reports"}`}</span></div>{loading ? <div className="skeleton skeleton-detail" /> : reports.length ? <div className="report-list">{reports.map(({ dataset, report }) => <div className="report-list-item" key={report.id}><span className="recent-icon recent-icon-3"><Icon name="file" /></span><div><strong>{report.name}</strong><small>{dataset.name} · {new Date(report.created_at).toLocaleDateString()}</small></div><button className="icon-button" onClick={() => void download(dataset.id, report.id, report.name)} aria-label={`Download ${report.name}`} title="Download PDF"><Icon name="upload" className="download-icon" /></button><button type="button" className="icon-button delete-action" aria-label={`Delete report ${report.name}`} title="Delete report" onClick={() => setPendingDelete({ datasetId: dataset.id, id: report.id, name: report.name })}><Icon name="trash" size={18} /></button></div>)}</div> : <EmptyState title="No reports yet" message="Generate a PDF to collect your research findings here." />}</section></div>{pendingDelete && <ConfirmDeleteDialog key={pendingDelete.id} kind="report" name={pendingDelete.name} onConfirm={removeReport} onCancel={() => setPendingDelete(null)} />}</div>;
}

const guideMethods = [
  { title: "Descriptive Statistics", body: "Summarize frequencies, averages, spread, and missing values for your classified variables.", available: true },
  { title: "Cross-Tabulation", body: "Compare counts and row percentages across two categorical or ordinal variables.", available: true },
  { title: "Chi-Square", body: "Explore association between two categorical or ordinal variables when expected frequencies are suitable.", available: true },
  { title: "One-Sample t-Test", body: "Compare a numerical mean with a reference value.", available: true },
  { title: "Independent t-Test", body: "Compare the means of exactly two independent groups using Student's or Welch's test as appropriate.", available: true },
  { title: "Paired t-Test", body: "Compare two related numerical measurements from the same subjects or matched pairs.", available: true },
  { title: "One-Way ANOVA", body: "Compare a numerical mean across three or more groups, with post-hoc comparisons when appropriate.", available: true },
  { title: "Simple Linear Regression", body: "Model the relationship between a numerical predictor and outcome.", available: true },
  { title: "Multiple Linear Regression", body: "Model one numerical dependent variable using 2–10 numerical independent variables, with adjusted coefficients and predictor overlap checks.", available: true },
];

export function GuidePage() {
  return <div className="workspace-page"><PageHeading eyebrow="LEARN WITH STATIFY" title="Statistical Guide" description="A quick orientation to the methods in your research workspace." /><div className="guide-grid">{guideMethods.map((method) => <article className="panel guide-card" key={method.title}><span className={`guide-badge ${method.available ? "available" : ""}`}>{method.available ? "Available now" : "Planned"}</span><h2>{method.title}</h2><p>{method.body}</p></article>)}</div></div>;
}

export function SupportPage({ apiStatus, dbStatus }: { apiStatus: string; dbStatus: string }) {
  return <div className="workspace-page"><PageHeading eyebrow="WE'RE HERE TO HELP" title="Help & Support" description="Check your connection and follow the StatiFy research workflow." /><div className="support-grid"><section className="panel"><p className="eyebrow">SERVICE STATUS</p><h2>Connection check</h2><div className="support-status"><span>FastAPI</span><strong>{apiStatus === "success" ? "Connected" : apiStatus === "loading" ? "Checking" : "Unavailable"}</strong></div><div className="support-status"><span>PostgreSQL</span><strong>{dbStatus === "success" ? "Connected" : dbStatus === "loading" ? "Checking" : "Unavailable"}</strong></div></section><section className="panel"><p className="eyebrow">GETTING STARTED</p><h2>Research, step by step</h2><p className="muted-copy">Upload or manually create a dataset, inspect data quality, classify variables, request recommendations, run a supported analysis, and generate a report.</p><a className="button button-outline" href="#/datasets">Open datasets <Icon name="arrow" size={16} /></a></section></div></div>;
}
