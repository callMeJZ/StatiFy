import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../services/api";
import { navigate } from "../routes";
import type { Dataset, DatasetDetail, DatasetPreview, DatasetSummary, VariableType } from "../types/api";
import { Icon } from "./Icons";
import { EmptyState, ErrorState } from "./States";
import { ConfirmDeleteDialog } from "./ConfirmDeleteDialog";

export function PageHeading({ eyebrow, title, description, children }: { eyebrow: string; title: string; description: string; children?: ReactNode }) {
  return <div className="page-heading"><div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p>{description}</p></div>{children}</div>;
}

export function DatasetListPage({ datasets, loading, search, mode, onRefresh, projects = false }: { datasets: Dataset[]; loading: boolean; search: string; mode?: string; onRefresh: () => void; projects?: boolean }) {
  const [pendingDelete, setPendingDelete] = useState<Dataset | null>(null);
  const [removedIds, setRemovedIds] = useState(new Set<string>());
  const [editor, setEditor] = useState<"upload" | "manual" | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [columns, setColumns] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { setEditor(mode === "upload" || mode === "manual" ? mode : null); }, [mode]);
  const visible = datasets.filter((item) => !removedIds.has(item.id) && item.name.toLowerCase().includes(search.toLowerCase())).sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime());

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError("");
    try { const dataset = await api.importDataset(file); onRefresh(); navigate(`/datasets/${dataset.id}`); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Upload failed"); }
    finally { setBusy(false); }
  }

  async function create(event: FormEvent) {
    event.preventDefault();
    const names = columns.split(/[\n,]/).map((item) => item.trim()).filter(Boolean);
    if (!names.length || new Set(names).size !== names.length) { setError("Enter at least one unique column name."); return; }
    setBusy(true); setError("");
    try { const dataset = await api.createManualDataset(name.trim(), names.map((column) => ({ name: column, variable_type: null }))); onRefresh(); navigate(`/datasets/${dataset.id}`); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not create dataset"); }
    finally { setBusy(false); }
  }

  async function removeDataset() {
    if (!pendingDelete) return;
    await api.deleteDataset(pendingDelete.id);
    setRemovedIds((previous) => new Set(previous).add(pendingDelete.id));
    onRefresh();
  }

  return <div className="workspace-page"><PageHeading eyebrow={projects ? "YOUR RESEARCH" : "DATA LIBRARY"} title="Datasets" description={projects ? "Your datasets are the research workspaces currently available in StatiFy." : "Import, inspect, and classify the data behind your next discovery."}><div className="page-actions"><button className="button button-outline" onClick={() => setEditor("manual")}><Icon name="edit" size={17} /> Enter manually</button><button className="button button-lime" onClick={() => setEditor("upload")}><Icon name="upload" size={17} /> Upload dataset</button></div></PageHeading>
    {editor && <section className="panel editor-panel" aria-labelledby="editor-title"><div className="panel-heading"><div><p className="eyebrow">NEW DATASET</p><h2 id="editor-title">{editor === "upload" ? "Upload a CSV or Excel file" : "Create a dataset manually"}</h2></div><button className="icon-button" onClick={() => setEditor(null)} aria-label="Close form"><Icon name="close" /></button></div>{editor === "upload" ? <form onSubmit={upload} className="editor-form"><label className="field-label">Choose a .csv or .xlsx file<input type="file" accept=".csv,.xlsx" onChange={(event) => setFile(event.target.files?.[0] ?? null)} required /></label><button className="button button-lime" disabled={busy || !file}>{busy ? "Uploading…" : "Upload dataset"}</button></form> : <form onSubmit={create} className="editor-form"><label className="field-label">Dataset name<input value={name} onChange={(event) => setName(event.target.value)} maxLength={255} placeholder="e.g. Student performance" required /></label><label className="field-label">Column names, separated by commas or new lines<textarea value={columns} onChange={(event) => setColumns(event.target.value)} placeholder="Student ID, Score, Group" rows={3} required /></label><p className="form-help">Create the dataset here, then add observations and classify variables on its detail page.</p><button className="button button-lime" disabled={busy}>{busy ? "Creating…" : "Create dataset"}</button></form>}{error && <p className="form-error" role="alert">{error}</p>}</section>}
    <section className="panel list-panel" aria-labelledby="dataset-list-title"><div className="panel-heading"><div><p className="eyebrow">YOUR WORKSPACES</p><h2 id="dataset-list-title">{search ? `Results for “${search}”` : "All datasets"}</h2></div><span className="muted-count">{loading ? "Loading" : `${visible.length} shown`}</span></div>{loading ? <div className="dataset-list-skeleton">{[0, 1, 2].map((item) => <div className="skeleton skeleton-list-row" key={item} />)}</div> : visible.length ? <div className="dataset-list">{visible.map((dataset, index) => <div className="dataset-list-row" key={dataset.id}><a href={`#/datasets/${dataset.id}`} className="dataset-list-item"><span className={`recent-icon recent-icon-${index % 4}`}><Icon name="database" /></span><span><strong>{dataset.name}</strong><small>{dataset.row_count.toLocaleString()} rows · {dataset.column_count} columns · {dataset.source_type.toUpperCase()}</small></span><time>{new Date(dataset.updated_at).toLocaleDateString()}</time><Icon name="chevron" size={18} /></a><button type="button" className="icon-button delete-action" aria-label={`Delete dataset ${dataset.name}`} title="Delete dataset" onClick={() => setPendingDelete(dataset)}><Icon name="trash" size={18} /></button></div>)}</div> : <EmptyState title={search ? "No matching datasets" : "No datasets yet"} message={search ? "Try another search term." : "Upload a file or create a dataset to get started."} />}</section>
    {pendingDelete && <ConfirmDeleteDialog key={pendingDelete.id} kind="dataset" name={pendingDelete.name} onConfirm={removeDataset} onCancel={() => setPendingDelete(null)} />}
  </div>;
}

function cellText(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

export function DatasetDetailPage({ datasetId, onRefresh }: { datasetId: string; onRefresh: () => void }) {
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [detail, setDetail] = useState<DatasetDetail>();
  const [preview, setPreview] = useState<DatasetPreview>();
  const [summary, setSummary] = useState<DatasetSummary>();
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    setLoading(true); setError("");
    Promise.all([api.getDataset(datasetId), api.previewDataset(datasetId), api.summarizeDataset(datasetId)]).then(([nextDetail, nextPreview, nextSummary]) => { if (active) { setDetail(nextDetail); setPreview(nextPreview); setSummary(nextSummary); setLoading(false); } }).catch((cause: Error) => { if (active) { setError(cause.message); setLoading(false); } });
    return () => { active = false; };
  }, [datasetId, revision]);

  async function classify(columnId: string, variableType: VariableType) {
    setError("");
    try { await api.updateColumnType(datasetId, columnId, variableType); setRevision((value) => value + 1); onRefresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not update variable type"); }
  }

  async function addRow(event: FormEvent) {
    event.preventDefault();
    if (!detail) return;
    setBusy(true); setError("");
    const row: Record<string, unknown> = {};
    detail.columns.forEach((column) => { const raw = values[column.name]?.trim() ?? ""; row[column.name] = raw === "" ? null : column.variable_type === "numerical" && Number.isFinite(Number(raw)) ? Number(raw) : raw; });
    try { await api.addRow(datasetId, row); setValues({}); setRevision((value) => value + 1); onRefresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not add row"); }
    finally { setBusy(false); }
  }

  if (loading) return <div className="workspace-page"><div className="skeleton skeleton-page-title" /><div className="skeleton skeleton-detail" /></div>;
  if (!detail || !preview || !summary) return <div className="workspace-page"><ErrorState title="Dataset unavailable" message={error || "This dataset could not be loaded."} /></div>;
  return <div className="workspace-page"><PageHeading eyebrow="DATASET WORKSPACE" title={detail.name} description={`${detail.row_count.toLocaleString()} rows · ${detail.column_count} columns · ${detail.source_type.toUpperCase()}`}><div className="page-actions"><a className="button button-outline" href="#/datasets">All datasets</a><button type="button" className="button button-danger" disabled={busy} onClick={() => setDeleteOpen(true)}>Delete dataset <Icon name="trash" size={17} /></button><a className="button button-lime" href={`#/analysis/new?dataset=${datasetId}`}>Analyze dataset <Icon name="arrow" size={17} /></a></div></PageHeading>{error && <ErrorState title="Action couldn't be completed" message={error} />}
    <div className="dataset-detail-grid"><section className="panel" aria-labelledby="quality-title"><div className="panel-heading"><div><p className="eyebrow">DATA QUALITY</p><h2 id="quality-title">Preview & classify</h2></div></div><div className="quality-grid"><div><strong>{summary.row_count}</strong><span>Rows</span></div><div><strong>{summary.has_missing_values ? "Yes" : "No"}</strong><span>Missing values</span></div><div><strong>{summary.has_invalid_values ? "Yes" : "No"}</strong><span>Invalid values</span></div></div><div className="classification-list">{detail.columns.map((column) => { const quality = summary.columns.find((item) => item.name === column.name); return <div className="classification-row" key={column.id}><div><strong>{column.name}</strong><small>{quality?.missing_count ?? 0} missing · {quality?.invalid_count ?? 0} invalid</small></div><select aria-label={`Variable type for ${column.name}`} value={column.variable_type ?? ""} onChange={(event) => void classify(column.id, event.target.value as VariableType)}><option value="" disabled>Unclassified</option><option value="categorical">Categorical</option><option value="ordinal">Ordinal</option><option value="numerical">Numerical</option></select></div>; })}</div></section>
    <section className="panel" aria-labelledby="add-row-title"><div className="panel-heading"><div><p className="eyebrow">MANUAL ENTRY</p><h2 id="add-row-title">Add an observation</h2></div></div>{detail.columns.length ? <form onSubmit={addRow} className="row-form">{detail.columns.map((column) => <label className="field-label" key={column.id}>{column.name}<input value={values[column.name] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [column.name]: event.target.value }))} placeholder={column.variable_type === "numerical" ? "Enter a number" : "Enter a value"} /></label>)}<button className="button button-lime" disabled={busy}>{busy ? "Saving…" : "Add row"}</button></form> : <p className="muted-copy">Add columns before entering rows.</p>}</section></div>
    <section className="panel preview-panel" aria-labelledby="preview-title"><div className="panel-heading"><div><p className="eyebrow">FIRST {preview.limit} ROWS</p><h2 id="preview-title">Dataset preview</h2></div><span className="muted-count">{preview.total_rows} total rows</span></div>{preview.rows.length ? <div className="table-scroll"><table><thead><tr><th scope="col">#</th>{preview.columns.map((column) => <th scope="col" key={column.id}>{column.name}</th>)}</tr></thead><tbody>{preview.rows.map((row) => <tr key={row.id}><th scope="row">{row.row_number}</th>{preview.columns.map((column) => <td key={column.id}>{cellText(row.values[column.name])}</td>)}</tr>)}</tbody></table></div> : <EmptyState title="No observations yet" message="Add a row above to begin building this dataset." />}</section>
    {deleteOpen && <ConfirmDeleteDialog key={datasetId} kind="dataset" name={detail.name} onConfirm={async () => { await api.deleteDataset(datasetId); onRefresh(); navigate("/datasets"); }} onCancel={() => setDeleteOpen(false)} />}
  </div>;
}
