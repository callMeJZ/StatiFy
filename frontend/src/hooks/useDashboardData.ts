import { useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import type { AnalysisResult, Dataset, Report } from "../types/api";

export type DashboardCounts = { dataset_count: number; row_count: number; analysis_count: number; report_count: number; analysis_usage: Record<string, number> };
export type DashboardData = { datasets: Dataset[]; results: Record<string, AnalysisResult[]>; reports: Record<string, Report[]>; counts?: DashboardCounts };
type DashboardState = { status: "idle" | "loading" | "success" | "error"; data?: DashboardData; message?: string };
type Collection = { results: AnalysisResult[]; reports: Report[]; savedAt: number };

export async function collectDatasetLibraries(datasets: Dataset[], cache = new Map<string, Collection>()) {
  const results: DashboardData["results"] = {};
  const reports: DashboardData["reports"] = {};
  const errors: string[] = [];
  let cursor = 0;
  async function worker() {
    while (cursor < datasets.length) {
      const dataset = datasets[cursor++];
      const cached = cache.get(dataset.id);
      if (cached && Date.now() - cached.savedAt < 60_000) {
        results[dataset.id] = cached.results; reports[dataset.id] = cached.reports; continue;
      }
      const [saved, pdfs] = await Promise.allSettled([api.listResults(dataset.id), api.listReports(dataset.id)]);
      if (saved.status === "fulfilled") results[dataset.id] = saved.value;
      else errors.push(`Results for ${dataset.name} could not load.`);
      if (pdfs.status === "fulfilled") reports[dataset.id] = pdfs.value;
      else errors.push(`Reports for ${dataset.name} could not load.`);
      if (saved.status === "fulfilled" && pdfs.status === "fulfilled") cache.set(dataset.id, { results: saved.value, reports: pdfs.value, savedAt: Date.now() });
    }
  }
  await Promise.all(Array.from({ length: Math.min(4, datasets.length) }, worker));
  return { results, reports, errors };
}

export function useDashboardData(authenticated: boolean, loadCollections = true) {
  const [revision, setRevision] = useState(0);
  const [pages, setPages] = useState(1);
  const [state, setState] = useState<DashboardState>({ status: "idle" });
  const [olderBusy, setOlderBusy] = useState(false);
  const cache = useRef(new Map<string, Collection>());
  const generation = useRef(0);

  useEffect(() => {
    const requested = ++generation.current;
    if (!authenticated) {
      cache.current = new Map(); setPages(1); setState({ status: "idle" }); return;
    }
    let active = true;
    setState((previous) => ({ ...previous, status: "loading", message: undefined }));
    async function load() {
      try {
        const countsPromise = api.dashboard().catch(() => undefined);
        const datasets: Dataset[] = [];
        for (let page = 0; page < pages; page++) {
          const batch = await api.listDatasets(page * 50);
          datasets.push(...batch);
          if (batch.length < 50) break;
        }
        const counts = await countsPromise;
        const libraries = loadCollections ? await collectDatasetLibraries(datasets, cache.current) : { results: {}, reports: {}, errors: [] };
        const errors = [...libraries.errors, ...(!counts ? ["Workspace totals could not load."] : [])];
        if (active && generation.current === requested) setState({ status: "success", data: { datasets, results: libraries.results, reports: libraries.reports, counts }, message: errors.join(" ") || undefined });
      } catch (error) {
        if (active && generation.current === requested) setState({ status: "error", message: error instanceof Error ? error.message : "Unable to load dashboard data" });
      }
    }
    void load();
    return () => { active = false; };
  }, [authenticated, revision, pages, loadCollections]);

  async function loadOlder(id: string, kind: "results" | "reports") {
    if (!state.data || olderBusy) return;
    const requested = generation.current;
    const offset = state.data[kind][id]?.length ?? 0;
    setOlderBusy(true);
    try {
      const next = kind === "results" ? await api.listResults(id, offset) : await api.listReports(id, offset);
      if (generation.current !== requested) return;
      cache.current.delete(id);
      setState((previous) => previous.data ? { ...previous, message: next.length ? undefined : "All available records are loaded.", data: { ...previous.data, [kind]: { ...previous.data[kind], [id]: [...(previous.data[kind][id] ?? []), ...next] } } } : previous);
    } catch (error) {
      if (generation.current === requested) setState((previous) => ({ ...previous, message: error instanceof Error ? error.message : "Older records could not load." }));
    } finally { setOlderBusy(false); }
  }

  const loaded = state.data?.datasets.length ?? 0;
  return { ...state, olderBusy, loadOlder, hasMore: loaded > 0 && (state.data?.counts ? loaded < state.data.counts.dataset_count : loaded === pages * 50), loadMore: () => setPages((value) => value + 1), refresh: () => { cache.current = new Map(); setRevision((value) => value + 1); } };
}
