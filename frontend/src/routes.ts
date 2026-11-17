import { useEffect, useState } from "react";

export type Route = { page: string; datasetId?: string; mode?: string; section?: string };

export function readRoute(): Route {
  const authCallback = new URLSearchParams(window.location.search).get("auth");
  if (authCallback === "confirmation" || authCallback === "oauth" || authCallback === "recovery") return { page: "login" };
  const raw = window.location.hash.replace(/^#/, "") || window.location.pathname || "/";
  const [path, search = ""] = raw.split("?");
  const datasetMatch = path.match(/^\/datasets\/([^/]+)$/);
  if (datasetMatch) return { page: "dataset-detail", datasetId: decodeURIComponent(datasetMatch[1]) };
  const pages: Record<string, string> = {
    "/": "landing", "/login": "login", "/quick-analyzer": "quick-analyzer",
    "/dashboard": "dashboard", "/analysis/new": "analysis", "/projects": "datasets",
    "/datasets": "datasets", "/reports": "reports", "/results": "results", "/guide": "guide", "/support": "support",
  };
  const query = new URLSearchParams(search);
  return { page: pages[path] ?? "landing", mode: query.get("mode") ?? undefined, datasetId: query.get("dataset") ?? undefined, section: query.get("section") ?? undefined };
}

export function useRoute() {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const update = () => setRoute(readRoute());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}

export function navigate(path: string) {
  window.location.hash = path;
}
