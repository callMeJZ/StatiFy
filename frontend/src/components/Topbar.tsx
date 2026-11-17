import { useState } from "react";
import type { AuthenticatedUser } from "../types/api";
import { Icon } from "./Icons";
import { signOut } from "../services/auth";
import { navigate } from "../routes";

function displayName(user?: AuthenticatedUser) {
  if (!user?.email) return "Researcher";
  return user.email.split("@")[0].replace(/[._-]+/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function Topbar({ user, authStatus, search, onSearch, onMenuClick }: { user?: AuthenticatedUser; authStatus: "loading" | "success" | "error"; search: string; onSearch: (value: string) => void; onMenuClick: () => void }) {
  const [profileOpen, setProfileOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState("");
  async function leave() {
    setSigningOut(true); setSignOutError("");
    try { await signOut(); navigate("/login"); }
    catch (error) { setSignOutError(error instanceof Error ? error.message : "Sign-out failed. Please try again."); }
    finally { setSigningOut(false); }
  }
  const name = displayName(user);
  const initials = name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase();
  return <header className="topbar"><button className="mobile-menu icon-button" onClick={onMenuClick} aria-label="Open navigation"><Icon name="menu" size={23} /></button><div className="search-wrap"><Icon name="search" size={21} /><input type="search" value={search} onChange={(event) => onSearch(event.target.value)} placeholder="Search your datasets..." aria-label="Search datasets" /><span className="search-hint" aria-hidden="true">⌘ K</span></div><div className="topbar-spacer" /><div className="profile-wrap"><button className="profile-button" onClick={() => setProfileOpen((value) => !value)} aria-expanded={profileOpen} aria-haspopup="menu"><span className="avatar">{authStatus === "loading" ? "··" : initials}</span><span className="profile-label"><strong>{authStatus === "loading" ? "Loading..." : name}</strong><small>{user?.email ?? (authStatus === "error" ? "Not signed in" : "Your workspace")}</small></span><Icon name="chevron" size={15} className="profile-chevron" /></button>{profileOpen && <div className="profile-menu" role="menu"><p className="profile-menu-label">ACCOUNT</p><strong>{name}</strong><span>{user?.email ?? "No active session"}</span><p>{user ? "Your account is verified by the StatiFy API." : "Sign in through your existing StatiFy authentication flow to load your data."}</p><button onClick={() => void leave()} disabled={signingOut}>{signingOut ? "Signing out?" : "Sign out"}</button>{signOutError && <p role="alert">{signOutError}</p>}<button onClick={() => setProfileOpen(false)}>Close</button></div>}</div></header>;
}
