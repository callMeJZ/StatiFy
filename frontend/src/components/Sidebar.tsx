import { useEffect } from "react";
import logo from "../branding/Statify Logo.webp";
import sidebarResearcher from "../branding/sidebar-researcher.webp";
import { Icon, type IconName } from "./Icons";

type Status = "loading" | "success" | "error";
type NavigationItem = { label: string; href: string; icon: IconName; page: string };

const primary: NavigationItem[] = [
  { label: "Dashboard", href: "#/dashboard", icon: "grid", page: "dashboard" },
  { label: "New Analysis", href: "#/analysis/new", icon: "plus", page: "analysis" },
  { label: "Datasets", href: "#/datasets", icon: "database", page: "datasets" },
  { label: "Reports", href: "#/reports", icon: "file", page: "reports" },
  { label: "Saved Results", href: "#/results", icon: "bookmark", page: "results" },
];
const resources: NavigationItem[] = [
  { label: "Statistical Guide", href: "#/guide", icon: "book", page: "guide" },
  { label: "Help & Support", href: "#/support", icon: "help", page: "support" },
];

function NavGroup({ items, currentPage, onClose }: { items: NavigationItem[]; currentPage: string; onClose: () => void }) {
  return <nav className="sidebar-nav" aria-label={items === primary ? "Main navigation" : "Resources"}>{items.map((item) => <a key={item.page} className={`nav-link ${currentPage === item.page || (currentPage === "dataset-detail" && item.page === "datasets") ? "active" : ""}`} href={item.href} aria-current={currentPage === item.page ? "page" : undefined} onClick={onClose}><Icon name={item.icon} size={21} /><span>{item.label}</span></a>)}</nav>;
}

export function Sidebar({ open, onClose, currentPage, apiStatus, dbStatus }: { open: boolean; onClose: () => void; currentPage: string; apiStatus: Status; dbStatus: Status }) {
  useEffect(() => {
    if (!open) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open, onClose]);
  const connected = apiStatus === "success" && dbStatus === "success";
  return <>
    {open && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={onClose} />}
    <aside className={`sidebar ${open ? "is-open" : ""}`} aria-label="StatiFy navigation">
      <div className="sidebar-brand"><a href="#/dashboard" onClick={onClose} aria-label="StatiFy dashboard"><img src={logo} alt="StatiFy" /></a><button className="sidebar-close icon-button" onClick={onClose} aria-label="Close navigation"><Icon name="close" /></button></div>
      <NavGroup items={primary} currentPage={currentPage} onClose={onClose} />
      <div className="sidebar-divider" />
      <p className="sidebar-caption">RESOURCES</p>
      <NavGroup items={resources} currentPage={currentPage} onClose={onClose} />
      <div className="sidebar-bottom"><div className="connection-status" role="status"><span className={`status-dot ${connected ? "connected" : apiStatus === "error" || dbStatus === "error" ? "offline" : "checking"}`} />{connected ? "Services connected" : apiStatus === "loading" || dbStatus === "loading" ? "Checking services" : "Service unavailable"}</div><div className="sidebar-note"><p>Analyze.<br />Understand.<br /><span>Create impact.</span></p><svg viewBox="0 0 100 28" aria-hidden="true"><path d="M2 22 Q37 0 97 12" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" /></svg><img className="sidebar-mascot" src={sidebarResearcher} alt="" /></div></div>
    </aside>
  </>;
}
