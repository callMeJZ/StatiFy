import { afterEach, describe, expect, it, vi } from "vitest";
const mocked=vi.hoisted(()=>({callback: null as null | ((event:string,session:unknown)=>void), session: null as unknown, getSession:vi.fn(), signOut:vi.fn()}));
vi.mock("@supabase/supabase-js",()=>({createClient:()=>({auth:{onAuthStateChange:(callback:typeof mocked.callback)=>{mocked.callback=callback;return {data:{subscription:{unsubscribe:vi.fn()}}};},getSession:mocked.getSession,signOut:mocked.signOut}})}));
afterEach(()=>{vi.unstubAllEnvs();vi.resetModules();sessionStorage.clear();localStorage.clear();vi.clearAllMocks();});
async function load() {
  vi.stubEnv("VITE_SUPABASE_URL","https://example.supabase.co");
  vi.stubEnv("VITE_SUPABASE_PUBLISHABLE_KEY","test-publishable");
  return await import("./auth");
}
describe("workspace session lifecycle",()=>{
  it("clears a stale bearer token when the authoritative session is absent",async()=>{
    const auth=await load();sessionStorage.setItem("statify_access_token","expired");
    mocked.getSession.mockResolvedValue({data:{session:null},error:null});
    await auth.ensureAuthSession();
    expect(sessionStorage.getItem("statify_access_token")).toBeNull();
  });
  it("notifies the workspace and clears the bearer token on cross-tab sign-out",async()=>{
    const auth=await load(); const changed=vi.fn();const unsubscribe=auth.subscribeAuthChanges(changed);
    sessionStorage.setItem("statify_access_token","previous");
    mocked.callback?.("SIGNED_OUT",null);await Promise.resolve();
    expect(sessionStorage.getItem("statify_access_token")).toBeNull();expect(changed).toHaveBeenCalledOnce();unsubscribe();
  });
  it("keeps the workspace steady on tab refocus while accepting a refreshed token",async()=>{
    const auth=await load(); const changed=vi.fn();const unsubscribe=auth.subscribeAuthChanges(changed);
    const firstSession={user:{id:"researcher-1"},access_token:"first-token"};
    mocked.callback?.("INITIAL_SESSION",firstSession);
    mocked.callback?.("TOKEN_REFRESHED",{...firstSession,access_token:"fresh-token"});
    mocked.callback?.("SIGNED_IN",{...firstSession,access_token:"fresh-token"});
    await Promise.resolve();
    expect(sessionStorage.getItem("statify_access_token")).toBe("fresh-token");
    expect(changed).not.toHaveBeenCalled();
    mocked.callback?.("SIGNED_IN",{user:{id:"researcher-2"},access_token:"other-token"});
    await Promise.resolve();
    expect(changed).toHaveBeenCalledOnce();
    unsubscribe();
  });
  it("signs out through Supabase and retains the session on a sign-out failure",async()=>{
    const auth=await load();sessionStorage.setItem("statify_access_token","active");
    mocked.signOut.mockResolvedValueOnce({error:new Error("offline")});
    await expect(auth.signOut()).rejects.toThrow("offline");expect(sessionStorage.getItem("statify_access_token")).toBe("active");
    mocked.signOut.mockResolvedValueOnce({error:null});await auth.signOut();expect(sessionStorage.getItem("statify_access_token")).toBeNull();
  });
});
