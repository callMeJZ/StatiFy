import { useEffect, useState, type ReactNode } from "react";
import { AnalysisPage, SavedResultsPage } from "./components/AnalysisPages";
import { ActionCard, AnalysisUsageCard, RecentProjects, StatCard, WorkflowStepper } from "./components/DashboardCards";
import { DashboardHero } from "./components/DashboardHero";
import { DatasetDetailPage, DatasetListPage } from "./components/DatasetPages";
import { Icon } from "./components/Icons";
import { GuidePage, ReportsPage, SupportPage } from "./components/ReportPages";
import { Sidebar } from "./components/Sidebar";
import { ErrorState, LoadingState } from "./components/States";
import { Topbar } from "./components/Topbar";
import { useDashboardData, type DashboardData } from "./hooks/useDashboardData";
import { navigate, type Route } from "./routes";
import { api } from "./services/api";
import { ensureAuthSession, subscribeAuthChanges } from "./services/auth";
import type { AuthenticatedUser } from "./types/api";
import "./index.css";

type CheckState<T> = { status: "loading" | "success" | "error"; value?: T; message?: string };

function useDashboardConnection() {
  const [authRevision, setAuthRevision] = useState(0);
  useEffect(() => subscribeAuthChanges(() => { setUserStatus({ status: "loading" }); setAuthRevision((value) => value + 1); }), []);
  const [apiStatus, setApiStatus] = useState<CheckState<unknown>>({ status: "loading" });
  const [dbStatus, setDbStatus] = useState<CheckState<unknown>>({ status: "loading" });
  const [userStatus, setUserStatus] = useState<CheckState<AuthenticatedUser>>({ status: "loading" });
  useEffect(() => {
    let active = true;
    api.health().then((value) => active && setApiStatus({ status: "success", value })).catch((error: Error) => active && setApiStatus({ status: "error", message: error.message }));
    api.databaseHealth().then((value) => active && setDbStatus({ status: "success", value })).catch((error: Error) => active && setDbStatus({ status: "error", message: error.message }));
    ensureAuthSession().then(() => api.currentUser()).then((value) => active && setUserStatus({ status: "success", value })).catch((error: Error) => active && setUserStatus({ status: "error", message: error.message }));
    return () => { active = false; };
  }, [authRevision]);
  return { apiStatus, dbStatus, userStatus };
}

function greetingName(user?: AuthenticatedUser) {
  const first = user?.email?.split("@")[0].split(/[._-]/)[0];
  return first ? first.charAt(0).toUpperCase() + first.slice(1) : "researcher";
}

function DashboardHome({ user, data, loading }: { user?: AuthenticatedUser; data?: DashboardData; loading: boolean }) {
  const analyses = data?.counts?.analysis_count ?? null;
  const reports = data?.counts?.report_count ?? null;
  return <div className="dashboard-home">
    <DashboardHero name={greetingName(user)} />
    <section className="action-grid" aria-label="Quick actions">
      <ActionCard tone="lime" icon="upload" title="Upload Dataset" description="CSV or Excel file" href="#/datasets?mode=upload" />
      <ActionCard tone="purple" icon="edit" title="Enter Data Manually" description="Create a new dataset" href="#/datasets?mode=manual" />
      <ActionCard tone="blue" icon="chart" title="Recommended Analysis" description="Let StatiFy suggest" href="#/analysis/new" />
      <ActionCard tone="pink" icon="file" title="Generate Report" description="Export as PDF" href="#/reports" />
    </section>
    <div className="dashboard-columns">
      <section className="panel recent-panel" aria-labelledby="recent-title"><div className="panel-heading"><h2 id="recent-title" className="brush-heading">Recent Datasets</h2><a className="view-all" href="#/datasets">View All <Icon name="arrow" size={17} /></a></div><RecentProjects data={data} loading={loading} /></section>
      <section className="panel stats-panel" aria-labelledby="stats-title"><div className="panel-heading"><h2 id="stats-title" className="brush-heading">Quick Stats</h2><span className="purple-scribble" aria-hidden="true">╱╱</span></div><div className="quick-stats-grid"><StatCard icon="folder" label="Observations" value={data?.counts?.row_count ?? null} accent="purple" loading={loading} /><StatCard icon="database" label="Datasets" value={data?.counts?.dataset_count ?? null} accent="blue" loading={loading} /><StatCard icon="chart" label="Analyses Run" value={analyses} accent="lime" loading={loading} /><StatCard icon="file" label="Reports Generated" value={reports} accent="yellow" loading={loading} /></div></section>
      <section className="panel usage-panel" aria-labelledby="usage-title"><div className="panel-heading"><h2 id="usage-title" className="brush-heading">Most Used Analyses</h2><a className="view-all" href="#/results">View All <Icon name="arrow" size={17} /></a></div><AnalysisUsageCard data={data} loading={loading} /></section>
    </div>
    <div className="dashboard-bottom"><section className="panel workflow-panel" id="workflow" aria-labelledby="workflow-title"><div className="workflow-title-row"><span className="workflow-star" aria-hidden="true">✳</span><div><h2 id="workflow-title" className="brush-heading">Get Started</h2><p>Follow these simple steps to analyze your data.</p></div></div><WorkflowStepper /></section><section className="panel discover-panel" aria-labelledby="discover-title"><span className="discover-icon"><Icon name="book" size={27} /></span><div><p className="eyebrow">RESEARCH COMPANION</p><h2 id="discover-title">Explore StatiFy</h2><p>From data quality to a shareable PDF, every step has a place.</p></div><a href="#/guide" className="button button-outline">Open the guide <Icon name="arrow" size={17} /></a><span className="discover-doodle" aria-hidden="true">✦</span></section></div>
  </div>;
}

export default function WorkspaceApp({ route }: { route: Route }) {
  const { apiStatus, dbStatus, userStatus } = useDashboardConnection();
  const user = userStatus.status === "success" ? userStatus.value : undefined;
  const dashboard = useDashboardData(Boolean(user), route.page === "results" || route.page === "reports");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [search, setSearch] = useState("");
  const loading = userStatus.status === "loading" || dashboard.status === "loading";
  const datasets = dashboard.data?.datasets ?? [];

  function handleSearch(value: string) {
    setSearch(value);
    if (value && route.page !== "datasets" && route.page !== "projects") navigate("/datasets");
  }

  let page: ReactNode;
  switch (route.page) {
    case "datasets": page = <DatasetListPage datasets={datasets} loading={loading} search={search} mode={route.mode} onRefresh={dashboard.refresh} />; break;
    case "projects": page = <DatasetListPage datasets={datasets} loading={loading} search={search} onRefresh={dashboard.refresh} projects />; break;
    case "dataset-detail": page = <DatasetDetailPage datasetId={route.datasetId ?? ""} onRefresh={dashboard.refresh} />; break;
    case "analysis": page = <AnalysisPage datasets={datasets} initialDatasetId={route.datasetId} onRefresh={dashboard.refresh} />; break;
    case "reports": page = <ReportsPage data={dashboard.data} loading={loading} onRefresh={dashboard.refresh} />; break;
    case "results": page = <SavedResultsPage data={dashboard.data} loading={loading} />; break;
    case "guide": page = <GuidePage />; break;
    case "support": page = <SupportPage apiStatus={apiStatus.status} dbStatus={dbStatus.status} />; break;
    default: page = <DashboardHome user={user} data={dashboard.data} loading={loading} />;
  }

  return <div className="app-shell"><Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} currentPage={route.page} apiStatus={apiStatus.status} dbStatus={dbStatus.status} /><div className="app-main"><Topbar user={user} authStatus={userStatus.status} search={search} onSearch={handleSearch} onMenuClick={() => setSidebarOpen(true)} /><main className="main-content" id="main-content">{userStatus.status === "error" && <ErrorState title="Your account isn't connected" message="Sign in through the existing StatiFy authentication flow to load your research data." />}{dashboard.status === "error" && <ErrorState title="Research data couldn't load" message={dashboard.message ?? "Please check the API connection."} />}{userStatus.status === "success" && page}{dashboard.message && dashboard.status === "success" && <p role="alert">{dashboard.message}</p>}{userStatus.status === "success" && dashboard.hasMore && <button className="button button-outline" onClick={dashboard.loadMore} disabled={loading}>Load more datasets ({datasets.length} loaded)</button>}{userStatus.status === "success" && (route.page === "results" || route.page === "reports") && datasets.map((dataset) => { const kind = route.page === "results" ? "results" : "reports"; const count = dashboard.data?.[kind][dataset.id]?.length ?? 0; return count > 0 && count % 100 === 0 ? <button key={dataset.id} className="button button-outline" disabled={dashboard.olderBusy} onClick={() => void dashboard.loadOlder(dataset.id, kind)}>Load older {kind} for {dataset.name}</button> : null; })}{userStatus.status === "error" && <a className="button button-lime" href="#/login">Sign in</a>}{loading && <LoadingState label="Loading your research workspace" />}</main></div></div>;
}
