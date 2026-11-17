import { Icon, type IconName } from "./Icons";
import { EmptyState } from "./States";
import type { DashboardData } from "../hooks/useDashboardData";
import type { Dataset } from "../types/api";

export function ActionCard({ tone, icon, title, description, href }: { tone: "lime" | "purple" | "blue" | "pink"; icon: IconName; title: string; description: string; href: string }) {
  return <a className={`action-card action-${tone}`} href={href}><span className="action-icon"><Icon name={icon} size={27} /></span><span className="action-copy"><strong>{title}</strong><small>{description}</small></span><span className="action-arrow"><Icon name="arrow" size={18} /></span></a>;
}

export function StatCard({ icon, label, value, accent, loading, note }: { icon: IconName; label: string; value: number | null; accent: "purple" | "lime" | "blue" | "yellow"; loading?: boolean; note?: string }) {
  return <div className={`stat-card stat-${accent}`} title={note}><span className="stat-icon"><Icon name={icon} size={25} /></span><div className="stat-copy">{loading ? <span className="skeleton skeleton-number" /> : <strong>{value === null ? "—" : value.toLocaleString()}</strong>}<span>{label}</span></div></div>;
}

function relativeTime(date: string) {
  const elapsed = Date.now() - new Date(date).getTime();
  if (!Number.isFinite(elapsed)) return "Recently updated";
  const minutes = Math.max(0, Math.floor(elapsed / 60000));
  if (minutes < 60) return minutes < 1 ? "Updated just now" : `Updated ${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `Updated ${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `Updated ${days}d ago`;
  return `Updated ${new Date(date).toLocaleDateString()}`;
}

export function RecentProjectCard({ dataset, resultCount, index }: { dataset: Dataset; resultCount: number; index: number }) {
  const icons: IconName[] = ["chart", "database", "spark", "file"];
  return <a className="recent-project" href={`#/datasets/${dataset.id}`}><span className={`recent-icon recent-icon-${index % 4}`}><Icon name={icons[index % 4]} size={21} /></span><span className="recent-copy"><strong>{dataset.name}</strong><small>{relativeTime(dataset.updated_at)} · {dataset.row_count.toLocaleString()} rows</small></span><span className="recent-meta">{resultCount > 0 ? `${resultCount} result${resultCount === 1 ? "" : "s"}` : "Dataset"}</span><Icon name="chevron" size={17} className="recent-chevron" /></a>;
}

export function RecentProjects({ data, loading }: { data?: DashboardData; loading: boolean }) {
  if (loading) return <div className="recent-list">{[0, 1, 2, 3].map((item) => <div className="recent-project" key={item}><span className="skeleton skeleton-icon" /><span className="recent-copy"><span className="skeleton skeleton-line" /><span className="skeleton skeleton-line short" /></span></div>)}</div>;
  const datasets = [...(data?.datasets ?? [])].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()).slice(0, 4);
  if (!datasets.length) return <EmptyState title="Your research starts here" message="Upload a dataset to see your recent work in this space." />;
  return <div className="recent-list">{datasets.map((dataset, index) => <RecentProjectCard key={dataset.id} dataset={dataset} resultCount={data?.results[dataset.id]?.length ?? 0} index={index} />)}</div>;
}

const methods = [
  { label: "Descriptive Statistics", type: "descriptive", accent: "purple", icon: "chart" as IconName },
  { label: "Chi-Square", type: "chi_square_test_of_independence", accent: "pink", icon: "grid" as IconName },
  { label: "Independent t-Test", type: "independent_ttest", accent: "blue", icon: "spark" as IconName },
  { label: "One-Way ANOVA", type: "one_way_anova", accent: "green", icon: "chart" as IconName },
  { label: "Simple Linear Regression", type: "simple_linear_regression", accent: "yellow", icon: "arrow" as IconName },
  { label: "Multiple Linear Regression", type: "multiple_linear_regression", accent: "yellow", icon: "chart" as IconName },
  { label: "One-Sample t-Test", type: "one_sample_ttest", accent: "purple", icon: "spark" as IconName },
  { label: "Paired t-Test", type: "paired_ttest", accent: "pink", icon: "spark" as IconName },
];

export function AnalysisUsageCard({ data, loading }: { data?: DashboardData; loading: boolean }) {
  const results = Object.values(data?.results ?? {}).flat();
  const counts = new Map<string, number>(Object.entries(data?.counts?.analysis_usage ?? {}));
  if (!data?.counts) results.forEach((result) => counts.set(result.analysis_type, (counts.get(result.analysis_type) ?? 0) + 1));
  const maximum = Math.max(1, ...methods.map((method) => counts.get(method.type) ?? 0));
  const visible = [methods[0], ...methods.slice(1).sort((a, b) => (counts.get(b.type) ?? 0) - (counts.get(a.type) ?? 0)).slice(0, 4)];
  return <div className="analysis-list">{visible.map((method) => {
    const count = counts.get(method.type) ?? 0;
    const tracked = method.type !== "descriptive";
    return <div className="analysis-row" key={method.type}><span className={`analysis-icon usage-${method.accent}`}><Icon name={method.icon} size={18} /></span><span className="analysis-name">{method.label}</span><span className="analysis-track"><span className={`analysis-fill usage-${method.accent}`} style={{ width: tracked && !loading ? `${count / maximum * 100}%` : "0%" }} /></span><span className="analysis-count">{loading ? "…" : tracked ? count : "—"}</span></div>;
  })}<p className="analysis-footnote">Counts reflect saved test runs. Descriptive calculations are not saved as analysis runs.</p></div>;
}

const steps = [
  { title: "Upload or Enter Data", description: "CSV, Excel, or manual input" },
  { title: "Preview & Classify", description: "Check data and set variable types" },
  { title: "Run Analysis", description: "Get recommended tests and results" },
  { title: "Generate Report", description: "Export and share your findings" },
];

export function WorkflowStepper() {
  return <div className="workflow-steps">{steps.map((step, index) => <div className="workflow-step" key={step.title}><span className={`step-number ${index === 0 ? "current" : ""}`}>{index + 1}</span><strong>{step.title}</strong><p>{step.description}</p></div>)}</div>;
}
