import { createClient, type Session } from "@supabase/supabase-js";

const accessTokenKey = "statify_access_token";
const authStorageKey = "statify_supabase_session";
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? import.meta.env.VITE_SUPABASE_ANON_KEY;

// PKCE email links may open in a new tab. Keep Supabase's verifier and session
// in shared browser storage; preserve an existing session from the old setting.
if (typeof window !== "undefined") {
  const previousSession = window.sessionStorage.getItem(authStorageKey);
  if (previousSession && !window.localStorage.getItem(authStorageKey)) window.localStorage.setItem(authStorageKey, previousSession);
  window.sessionStorage.removeItem(authStorageKey);
}

// The API already verifies Supabase JWTs. Keep its existing bearer-token contract.
export const authClient = supabaseUrl && publishableKey && typeof window !== "undefined"
  ? createClient(supabaseUrl, publishableKey, {
      auth: {
        storage: window.localStorage,
        storageKey: authStorageKey,
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
        flowType: "pkce",
      },
    })
  : null;

function syncAccessToken(session: Session | null) {
  if (session?.access_token) window.sessionStorage.setItem(accessTokenKey, session.access_token);
  else window.sessionStorage.removeItem(accessTokenKey);
}

let activeUserId: string | null = null;
authClient?.auth.onAuthStateChange((event, session) => {
  syncAccessToken(session);
  const previousUserId = activeUserId;
  activeUserId = session?.user.id ?? null;
  // Supabase may emit SIGNED_IN again when an existing tab regains focus.
  // Keep its fresh token without resetting the workspace for the same user.
  if (event === "INITIAL_SESSION" || event === "TOKEN_REFRESHED" || (event === "SIGNED_IN" && activeUserId === previousUserId)) return;
  if (event !== "SIGNED_IN" && event !== "SIGNED_OUT" && event !== "USER_UPDATED") return;
  // Avoid async Supabase calls inside its auth callback lock.
  queueMicrotask(() => window.dispatchEvent(new Event("statify-auth-change")));
});

export function subscribeAuthChanges(listener: () => void) {
  window.addEventListener("statify-auth-change", listener);
  return () => window.removeEventListener("statify-auth-change", listener);
}

export async function signOut() {
  const { error } = authClient ? await authClient.auth.signOut() : { error: null };
  if (error) throw error;
  syncAccessToken(null);
  window.dispatchEvent(new Event("statify-auth-change"));
}

export async function ensureAuthSession() {
  if (!authClient) return null;
  const { data, error } = await authClient.auth.getSession();
  if (error) throw error;
  syncAccessToken(data.session);
  return data.session;
}

export function authRedirectUrl(mode: "oauth" | "recovery" | "confirmation") {
  const url = new URL(window.location.href);
  url.search = "";
  url.searchParams.set("auth", mode);
  // Email links return to the login callback even when Supabase replaces the hash.
  url.hash = mode === "confirmation" ? "" : "/login";
  return url.toString();
}

export function clearAuthRedirect() {
  const url = new URL(window.location.href);
  url.searchParams.delete("auth");
  url.searchParams.delete("code");
  url.searchParams.delete("error");
  url.searchParams.delete("error_description");
  url.searchParams.delete("error_code");
  url.hash = "/login";
  window.history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
}
