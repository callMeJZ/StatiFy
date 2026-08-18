import { useEffect, useState } from "react";
import { api } from "./services/api";
import type { AuthenticatedUser } from "./types/api";
import "./index.css";

type CheckState<T> = { status: "loading" | "success" | "error"; value?: T; message?: string };

function CheckCard({ label, check }: { label: string; check: CheckState<unknown> }) {
  const text = check.status === "loading" ? "Checking…" : check.status === "success" ? "Connected" : check.message ?? "Unavailable";
  return <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className={`mt-2 text-lg font-semibold ${check.status === "success" ? "text-emerald-600" : check.status === "error" ? "text-rose-600" : "text-slate-700"}`}>{text}</p></div>;
}

export default function App() {
  const [apiStatus, setApiStatus] = useState<CheckState<unknown>>({ status: "loading" });
  const [dbStatus, setDbStatus] = useState<CheckState<unknown>>({ status: "loading" });
  const [userStatus, setUserStatus] = useState<CheckState<AuthenticatedUser>>({ status: "loading" });

  useEffect(() => {
    api.health().then((value) => setApiStatus({ status: "success", value })).catch((error: Error) => setApiStatus({ status: "error", message: error.message }));
    api.databaseHealth().then((value) => setDbStatus({ status: "success", value })).catch((error: Error) => setDbStatus({ status: "error", message: error.message }));
    api.currentUser().then((value) => setUserStatus({ status: "success", value })).catch((error: Error) => setUserStatus({ status: "error", message: error.message === "Authentication required" ? "Sign-in token not provided" : error.message }));
  }, []);

  return <main className="mx-auto min-h-screen max-w-5xl px-6 py-12"><header><p className="text-sm font-semibold uppercase tracking-widest text-indigo-600">StatiFy</p><h1 className="mt-3 text-4xl font-bold tracking-tight text-slate-900">Phase 1 foundation</h1><p className="mt-3 max-w-2xl text-slate-600">FastAPI is the only application gateway. This page verifies the initial API, database, and authentication paths.</p></header><section className="mt-10 grid gap-4 md:grid-cols-3" aria-label="System status"><CheckCard label="FastAPI" check={apiStatus} /><CheckCard label="PostgreSQL" check={dbStatus} /><CheckCard label="Authenticated user" check={userStatus} /></section>{userStatus.status === "success" && userStatus.value && <p className="mt-6 rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800">Authenticated as {userStatus.value.email ?? userStatus.value.supabase_user_id}.</p>}{userStatus.status === "error" && <p className="mt-6 rounded-lg bg-amber-50 p-4 text-sm text-amber-800">Provide a valid Supabase access token in sessionStorage under <code>statify_access_token</code> to verify the protected endpoint.</p>}</main>;
}

