import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../services/api";
import type { AnalysisValidation, Dataset, DatasetDetail } from "../types/api";
import type { DashboardData } from "../hooks/useDashboardData";
import { Icon } from "./Icons";
import { EmptyState, ErrorState } from "./States";
import { PageHeading } from "./DatasetPages";
import { AnalysisMethodForm, METHODS, methodForRecommendation, type MethodId, type MethodSelections, type MethodFieldKey } from "./AnalysisMethodForm";
import { VariableSelection, variableSelectionValid, type VariableMode } from "./VariableSelection";
import { AnalysisResultPanel, savedResultToRun, type RunOutput } from "./AnalysisResultView";
import "./analysis.css";

export function AnalysisPage({ datasets, initialDatasetId, onRefresh }: { datasets: Dataset[]; initialDatasetId?: string; onRefresh: () => void }) {
  const [datasetId, setDatasetId] = useState(initialDatasetId ?? "");
  const currentDatasetId = useRef(datasetId);
  currentDatasetId.current = datasetId;
  const [detail, setDetail] = useState<DatasetDetail>();
  const [detailLoading, setDetailLoading] = useState(false);
  const [variables, setVariables] = useState<string[]>([""]);
  const [variableMode, setVariableMode] = useState<VariableMode>("one");
  const [recommendations, setRecommendations] = useState<AnalysisValidation[]>();
  const [method, setMethod] = useState<MethodId>("descriptive");
  const [runOutput, setRunOutput] = useState<RunOutput>();
  const [busy, setBusy] = useState<"recommend" | "run" | null>(null);
  const [error, setError] = useState("");

  useEffect(() => { if (initialDatasetId) setDatasetId(initialDatasetId); }, [initialDatasetId]);
  useEffect(() => {
    setDetail(undefined);
    setDetailLoading(Boolean(datasetId));
    setVariables([""]);
    setVariableMode("one");
    setRecommendations(undefined);
    setMethod("descriptive");
    setRunOutput(undefined);
    setError("");
    setBusy(null);
    if (!datasetId) return;
    let active = true;
    api.getDataset(datasetId)
      .then((value) => { if (active) setDetail(value); })
      .catch((cause: Error) => { if (active) setError(cause.message); })
      .finally(() => { if (active) setDetailLoading(false); });
    return () => { active = false; };
  }, [datasetId]);

  async function recommend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!datasetId || !variableSelectionValid(variableMode, variables)) return;
    const requestedDataset = datasetId;
    setBusy("recommend");
    setError("");
    setRecommendations(undefined);
    try {
      const response = await api.recommendAnalyses(requestedDataset, variables.filter(Boolean));
      if (currentDatasetId.current === requestedDataset) setRecommendations(response);
    } catch (cause) {
      if (currentDatasetId.current === requestedDataset) setError(cause instanceof Error ? cause.message : "Could not load recommendations");
    } finally {
      if (currentDatasetId.current === requestedDataset) setBusy(null);
    }
  }

  async function runMethod(selectedMethod: MethodId, values: MethodSelections, alpha: number, referenceValue: number) {
    if (!datasetId) return;
    const requestedDataset = datasetId;
    const value = (key: MethodFieldKey) => values[key] ?? "";
    setBusy("run");
    setError("");
    setRunOutput(undefined);
    try {
      let run: RunOutput;
      switch (selectedMethod) {
        case "descriptive":
          run = { method: selectedMethod, data: await api.descriptiveStatistics(requestedDataset) };
          break;
        case "cross_tabulation":
          run = { method: selectedMethod, data: await api.runCrossTabulation(requestedDataset, value("row_variable"), value("column_variable")) };
          break;
        case "chi_square_test_of_independence":
          run = { method: selectedMethod, data: await api.runChiSquare(requestedDataset, value("row_variable"), value("column_variable"), alpha) };
          break;
        case "one_sample_ttest":
          run = { method: selectedMethod, data: await api.runOneSampleTTest(requestedDataset, value("variable"), referenceValue, alpha) };
          break;
        case "independent_ttest":
          run = { method: selectedMethod, data: await api.runIndependentTTest(requestedDataset, value("numerical_variable"), value("grouping_variable"), alpha) };
          break;
        case "paired_ttest":
          run = { method: selectedMethod, data: await api.runPairedTTest(requestedDataset, value("variable1"), value("variable2"), alpha) };
          break;
        case "one_way_anova":
          run = { method: selectedMethod, data: await api.runOneWayAnova(requestedDataset, value("numerical_variable"), value("grouping_variable"), alpha) };
          break;
        case "simple_linear_regression":
          run = { method: selectedMethod, data: await api.runSimpleLinearRegression(requestedDataset, value("predictor"), value("outcome"), alpha) };
          break;
        case "multiple_linear_regression":
          run = { method: selectedMethod, data: await api.runMultipleLinearRegression(requestedDataset, values.predictors ?? [], value("outcome"), alpha) };
          break;
      }
      if (currentDatasetId.current === requestedDataset) {
        setRunOutput(run);
        if (METHODS.find((item) => item.id === selectedMethod)?.saved) onRefresh();
      }
    } catch (cause) {
      if (currentDatasetId.current === requestedDataset) setError(cause instanceof Error ? cause.message : "Could not run this analysis");
    } finally {
      if (currentDatasetId.current === requestedDataset) setBusy(null);
    }
  }

  function chooseMethod(nextMethod: MethodId) {
    setMethod(nextMethod);
    setRunOutput(undefined);
    setError("");
  }

  return <div className="workspace-page">
    <PageHeading eyebrow="STATISTICAL WORKSPACE" title="New Analysis" description="Choose your data, check suitable methods, and let StatiFy validate and calculate your results." />
    {error && <ErrorState title="Analysis unavailable" message={error} />}
    <div className="analysis-workspace-grid">
      <section className="panel" aria-labelledby="select-data-title">
        <div className="panel-heading"><div><p className="eyebrow">STEP 01</p><h2 id="select-data-title">Select your data</h2></div></div>
        {datasets.length ? <>
          <label className="field-label">Dataset<select value={datasetId} onChange={(event) => setDatasetId(event.target.value)}><option value="">Choose a dataset</option>{datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}</select></label>
          {detailLoading && <div className="skeleton skeleton-line" aria-label="Loading dataset" />}
          {detail && <form className="analysis-form" onSubmit={(event) => void recommend(event)}>
            <VariableSelection columns={detail.columns} values={variables} mode={variableMode} onModeChange={setVariableMode} onChange={(next) => { setVariables(next); setRecommendations(undefined); }} disabled={Boolean(busy)} />
            <button className="button button-lime" disabled={Boolean(busy) || !variableSelectionValid(variableMode, variables)}>{busy === "recommend" ? "Checking…" : "Get recommendations"}<Icon name="arrow" size={17} /></button>
          </form>}
        </> : <EmptyState title="Add a dataset first" message="Recommendations need a dataset with classified variables." />}
      </section>
      <section className="panel" aria-labelledby="recommendations-title">
        <div className="panel-heading"><div><p className="eyebrow">STEP 02</p><h2 id="recommendations-title">Recommended methods</h2></div></div>
        {recommendations ? <><p className="form-help recommendation-help">These suggestions check variable types. StatiFy checks sample size and other data conditions when you run a method.</p><div className="recommendation-list">{recommendations.map((item) => {
          const target = methodForRecommendation(item.analysis_type);
          return <div className={`recommendation ${item.allowed ? "allowed" : "denied"}`} key={item.analysis_type}><span className="recommendation-mark"><Icon name={item.allowed ? "check" : "close"} size={16} /></span><div><strong>{item.label}</strong><p>{item.allowed ? "Suitable variable types; data conditions are checked when run." : item.reason}</p></div>{item.allowed && target && <button type="button" className="recommendation-setup" onClick={() => chooseMethod(target)}>Set up</button>}</div>;
        })}</div></> : <EmptyState title="Let’s find a good fit" message="Select one, two, or multiple variables to see which analyses are compatible and why others are not." />}
      </section>
    </div>
    <AnalysisMethodForm key={datasetId} detail={detail} method={method} busy={Boolean(busy)} onMethodChange={chooseMethod} onRun={runMethod} />
    {runOutput && <AnalysisResultPanel run={runOutput} dataset={{ id: datasetId, name: detail?.name ?? "Dataset" }} />}
  </div>;
}

export function SavedResultsPage({ data, loading }: { data?: DashboardData; loading: boolean }) {
  const [selectedId, setSelectedId] = useState<string>();
  const entries = (data?.datasets ?? []).flatMap((dataset) => (data?.results[dataset.id] ?? []).map((result) => ({ dataset, result }))).sort((a, b) => new Date(b.result.created_at).getTime() - new Date(a.result.created_at).getTime());
  const selected = entries.find(({ result }) => result.id === selectedId);
  const savedRun = selected ? savedResultToRun(selected.result) : null;

  return <div className="workspace-page"><PageHeading eyebrow="YOUR FINDINGS" title="Saved Results" description="Review statistical analyses persisted by the StatiFy backend." />
    <section className="panel list-panel"><div className="panel-heading"><h2>Analysis history</h2><span className="muted-count">{loading ? "Loading" : `${entries.length} saved`}</span></div>
      {loading ? <div className="skeleton skeleton-detail" /> : entries.length ? <div className="result-list">{entries.map(({ dataset, result }) => {
        const label = METHODS.find((item) => item.id === result.analysis_type)?.label ?? result.analysis_type.replaceAll("_", " ");
        return <div className="result-list-item" key={result.id}><span className="recent-icon recent-icon-2"><Icon name="chart" /></span><div><strong>{label}</strong><small>{dataset.name} · {new Date(result.created_at).toLocaleString()}{result.is_stale !== false && " · Older or unverified data version — rerun before reporting"}</small></div><button type="button" className="result-view-button" aria-label={`${selectedId === result.id ? "Hide" : "View"} ${label} result for ${dataset.name}`} aria-pressed={selectedId === result.id} onClick={() => setSelectedId(selectedId === result.id ? undefined : result.id)}>{selectedId === result.id ? "Hide result" : "View result"}</button><a href={`#/datasets/${dataset.id}`}>Dataset <Icon name="arrow" size={15} /></a></div>;
      })}</div> : <EmptyState title="No saved analyses yet" message="Run a statistical test to save your first result." />}
    </section>
    {selected && selected.result.is_stale !== false && <p role="status" className="form-help">This saved result comes from an older or unverified data version. Its PDF preserves the historical calculation. Run the analysis again before using it for the current dataset.</p>}
    {savedRun && selected && <AnalysisResultPanel run={savedRun} saved dataset={selected.dataset} />}
    {selected && !savedRun && <ErrorState title="Result preview unavailable" message="This saved result uses a format this workspace cannot display yet." />}
  </div>;
}
