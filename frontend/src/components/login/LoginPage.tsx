import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import logo from "../../branding/Statify Logo transparent.webp";
import researcher from "../../branding/login/girl-researcher.webp";
import { Icon } from "../Icons";
import { navigate } from "../../routes";
import { api } from "../../services/api";
import { authClient, authRedirectUrl, clearAuthRedirect, ensureAuthSession } from "../../services/auth";
import "./login.css";

type Mode = "signin" | "signup" | "forgot" | "reset";

function FieldIcon({ name }: { name: "mail" | "lock" | "eye" | "eye-off" }) {
  const paths: Record<typeof name, ReactNode> = {
    mail: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m4 7 8 6 8-6" /></>,
    lock: <><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3M12 14v3" /></>,
    eye: <><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></>,
    "eye-off": <><path d="M3 3 21 21M10.7 6.1A11 11 0 0 1 12 6c6.5 0 10 6 10 6a16 16 0 0 1-3 3.5M6 6.5C3.4 8.3 2 12 2 12s3.5 6 10 6c1.5 0 2.9-.3 4.1-.9M10 10a3 3 0 0 0 4 4" /></>,
  };
  return <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}

function LoginArtwork() {
  return <section className="login-art" aria-label="About StatiFy">
    <a className="login-brand" href="#/" aria-label="StatiFy home"><img src={logo} alt="" /></a>
    <div className="login-story">
      <div className="login-story-copy">
        <h2>Analyze<br />Understand<br /><span>Create Impact.</span></h2>
        <svg viewBox="0 0 340 42" preserveAspectRatio="none" aria-hidden="true"><path d="M4 33C77 12 183 8 334 4M75 39c82-19 158-24 244-32" /></svg>
        <p>Your all-in-one statistical analysis<br />tool for research.</p>
      </div>
      <span className="login-story-arrow" aria-hidden="true">⤳</span>
      <div className="login-benefits" aria-label="Why researchers use StatiFy">
        <div><span aria-hidden="true">ϟ</span><p><strong>Easy to Use</strong><small>From data to results,<br />faster.</small></p></div>
        <div><Icon name="chart" size={31} /><p><strong>Reliable Analysis</strong><small>Built for researchers.</small></p></div>
        <div><Icon name="user" size={31} /><p><strong>Meaningful Results</strong><small>Turn numbers into<br />real-world impact.</small></p></div>
      </div>
    </div>
    <div className="login-art-visual">
      <div className="login-art-bubble">DATA<br />FOR A BRIGHTER<br />TOMORROW.</div>
      <span className="login-art-star" aria-hidden="true">☆</span>
      <img src={researcher} alt="StatiFy researcher smiling and giving a thumbs-up while working on a laptop" />
      <div className="login-art-note">STATS<br />MADE SIMPLE<br />FOR REAL PEOPLE.</div>
    </div>
    <p className="login-art-footer">Research today.<br />A brighter tomorrow. ✦</p>
  </section>;
}

export function LoginPage() {
  const [mode, setMode] = useState<Mode>(() => new URLSearchParams(window.location.search).get("auth") === "recovery" ? "reset" : "signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [connectingWorkspace, setConnectingWorkspace] = useState(false);
  const [workspaceSession, setWorkspaceSession] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [signupSubmitted, setSignupSubmitted] = useState(false);
  const [verification, setVerification] = useState<"idle" | "checking" | "success" | "error">("idle");

  useEffect(() => {
    document.title = "Login to Your Workspace — StatiFy";
    window.scrollTo(0, 0);
    const query = new URLSearchParams(window.location.search);
    const authMode = query.get("auth");
    if (authMode === "recovery") setMode("reset");
    const fragment = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const callbackError = query.get("error_description") ?? fragment.get("error_description");
    if (authMode === "confirmation") {
      if (query.has("error") || fragment.has("error")) {
        setVerification("error");
        setError(callbackError ?? "This confirmation link is invalid or has expired. Please sign up again or contact support.");
        clearAuthRedirect();
        return;
      }
      setVerification("checking");
      let active = true;
      (async () => {
        try {
          const session = await ensureAuthSession();
          if (!session || !authClient) throw new Error("We couldn't verify the confirmation in this browser. Your email may already be confirmed; please try signing in.");
          const { data, error: authError } = await authClient.auth.getUser();
          if (authError) throw authError;
          if (!data.user?.email_confirmed_at) throw new Error("Your email is not confirmed yet. Please use the latest confirmation link.");
          if (active) { setEmail(data.user.email ?? ""); setVerification("success"); clearAuthRedirect(); }
        } catch (cause) {
          if (active) { setError(cause instanceof Error ? cause.message : "Email confirmation could not be completed."); setVerification("error"); clearAuthRedirect(); }
        }
      })();
      return () => { active = false; };
    }
    if (query.has("error")) setError(callbackError ?? "Sign-in could not be completed.");
    if (authMode !== "oauth") return;
    let active = true;
    ensureAuthSession().then(async (session) => {
      if (!active || !session) { if (active) setError("Sign-in could not be completed. Please try again."); return; }
      setWorkspaceSession(true);
      await api.currentUser();
      if (active) { clearAuthRedirect(); navigate("/dashboard"); }
    }).catch((cause: Error) => { if (active) setError(cause.message); });
    return () => { active = false; };
  }, []);

  function changeMode(next: Mode) { setMode(next); setError(""); setMessage(""); setSignupSubmitted(false); setPassword(""); setConfirmation(""); setWorkspaceSession(false); }

  async function enterWorkspace() {
    setConnectingWorkspace(true);
    const session = await ensureAuthSession();
    if (!session) { setWorkspaceSession(false); throw new Error("Your session has expired. Please sign in again."); }
    setWorkspaceSession(true);
    await api.currentUser();
    clearAuthRedirect();
    navigate("/dashboard");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(""); setMessage("");
    if (!authClient) { setError("Workspace sign-in needs the Supabase URL and publishable key in the frontend environment."); return; }
    if (((mode === "signup" && !signupSubmitted) || mode === "reset") && password !== confirmation) { setError("Passwords do not match."); return; }
    setPending(true);
    setConnectingWorkspace(false);
    try {
      if (mode === "forgot") {
        const { error: authError } = await authClient.auth.resetPasswordForEmail(email.trim(), { redirectTo: authRedirectUrl("recovery") });
        if (authError) throw authError;
        setMessage("If an account exists for that email, a password reset link is on its way.");
      } else if (mode === "reset") {
        const { error: authError } = await authClient.auth.updateUser({ password });
        if (authError) throw authError;
        setMessage("Your password was updated. You can continue to your workspace.");
        await enterWorkspace();
      } else if (mode === "signup") {
        if (signupSubmitted) {
          const { error: authError } = await authClient.auth.resend({ type: "signup", email: email.trim(), options: { emailRedirectTo: authRedirectUrl("confirmation") } });
          if (authError) throw authError;
          setMessage("If this address still needs confirmation, a new link will arrive shortly. If you already confirmed it, sign in below.");
        } else {
          const { data, error: authError } = await authClient.auth.signUp({ email: email.trim(), password, options: { emailRedirectTo: authRedirectUrl("confirmation") } });
          if (authError) throw authError;
          if (data.session) await enterWorkspace();
          else {
            setSignupSubmitted(true);
            setMessage("If this address still needs confirmation, check your email for a link. If you already confirmed it, sign in below.");
          }
        }
      } else {
        if (!workspaceSession) {
          const { error: authError } = await authClient.auth.signInWithPassword({ email: email.trim(), password });
          if (authError) throw authError;
        }
        await enterWorkspace();
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Something went wrong. Please try again."); }
    finally { setPending(false); setConnectingWorkspace(false); }
  }

  async function socialSignIn(provider: "google" | "github") {
    setError(""); setMessage("");
    if (!authClient) { setError("Workspace sign-in needs the Supabase URL and publishable key in the frontend environment."); return; }
    setPending(true);
    try {
      const { error: authError } = await authClient.auth.signInWithOAuth({ provider, options: { redirectTo: authRedirectUrl("oauth") } });
      if (authError) throw authError;
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Social sign-in is unavailable. Please try email sign-in."); setPending(false); }
  }

  const title = verification !== "idle" ? verification === "success" ? <>Email <em>Confirmed!</em></> : <>Confirm your <em>email.</em></> : mode === "signin" ? <>Welcome <em>Back!</em></> : mode === "signup" ? <>Join <em>StatiFy!</em></> : mode === "forgot" ? <>Reset your <em>password.</em></> : <>Choose a <em>new password.</em></>;
  const subtitle = verification === "checking" ? "Verifying your email address…" : verification === "success" ? "Your StatiFy account is ready." : verification === "error" ? "We couldn't confirm your email address." : mode === "signin" ? "Sign in to continue to StatiFy" : mode === "signup" ? "Create your researcher workspace" : mode === "forgot" ? "We’ll email you a secure reset link" : "Keep your research workspace secure";
  const buttonText = mode === "signin" ? workspaceSession ? "Continue to Workspace" : "Sign In" : mode === "signup" ? signupSubmitted ? "Resend confirmation link" : "Create Account" : mode === "forgot" ? "Send Reset Link" : "Update Password";

  return <div className="login-page">
    <a className="login-skip" href="#login-form">{verification === "idle" ? "Skip to sign-in form" : "Skip to confirmation status"}</a>
    <div className="login-orb" aria-hidden="true" /><div className="login-dots login-dots-left" aria-hidden="true" /><div className="login-dots login-dots-right" aria-hidden="true" />
    <div className="login-layout"><LoginArtwork /><main className="login-side">
      <a className="login-mobile-brand" href="#/" aria-label="StatiFy home"><img src={logo} alt="" /></a>
      <section className={`login-card login-card--${mode}${verification !== "idle" ? " login-card--confirmation" : ""}`} aria-labelledby="login-title"><h1 id="login-title">{title}</h1><svg className="login-title-scribble" viewBox="0 0 260 28" preserveAspectRatio="none" aria-hidden="true"><path d="M3 22C83 5 176 4 257 7" /></svg><p className="login-subtitle">{subtitle}</p>
        {verification !== "idle" ? <div id="login-form" className="login-confirmation" aria-live="polite">
          {verification === "checking" && <p role="status">Checking your confirmation link…</p>}
          {verification === "success" && <><span className="login-confirmation-mark" aria-hidden="true">✓</span><p role="status">{email ? `${email} is confirmed.` : "Your email address is confirmed."} You can now use your researcher workspace.</p><button type="button" className="login-submit" disabled={pending} onClick={async () => { setPending(true); setError(""); try { await enterWorkspace(); } catch (cause) { setError(cause instanceof Error ? cause.message : "Your workspace could not be opened."); } finally { setPending(false); } }}>Continue to Workspace <span aria-hidden="true">→</span></button></>}
          {verification === "error" && <p className="login-feedback login-error" role="alert">{error}</p>}
          {verification === "success" && error && <p className="login-feedback login-error" role="alert">{error}</p>}
          {verification !== "checking" && <button type="button" className="login-text-link login-confirmation-link" onClick={() => { setVerification("idle"); changeMode("signin"); }}>Sign in instead</button>}
        </div> : <form id="login-form" onSubmit={submit}>
          {mode !== "reset" && <label className="login-field"><span>Email Address</span><span className="login-input-wrap"><FieldIcon name="mail" /><input type="email" name="email" autoComplete="email" placeholder="Enter your email" value={email} onChange={event => { setEmail(event.target.value); setWorkspaceSession(false); if (mode === "signup") { setSignupSubmitted(false); setMessage(""); } }} required={!workspaceSession} /></span></label>}
          {mode !== "forgot" && !(mode === "signup" && signupSubmitted) && <label className="login-field"><span>{mode === "reset" ? "New Password" : "Password"}</span><span className="login-input-wrap"><FieldIcon name="lock" /><input type={showPassword ? "text" : "password"} name="password" autoComplete={mode === "signin" ? "current-password" : "new-password"} placeholder={mode === "reset" ? "Enter a new password" : "Enter your password"} value={password} onChange={event => { setPassword(event.target.value); setWorkspaceSession(false); }} minLength={mode === "signin" ? 1 : 8} required={!workspaceSession} /><button type="button" className="login-reveal" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword(!showPassword)}><FieldIcon name={showPassword ? "eye" : "eye-off"} /></button></span></label>}
          {((mode === "signup" && !signupSubmitted) || mode === "reset") && <label className="login-field"><span>Confirm Password</span><span className="login-input-wrap"><FieldIcon name="lock" /><input type={showPassword ? "text" : "password"} name="confirmation" autoComplete="new-password" placeholder="Confirm your password" value={confirmation} onChange={event => setConfirmation(event.target.value)} minLength={8} required /></span></label>}
          {mode === "signin" && <button type="button" className="login-text-link login-forgot" onClick={() => changeMode("forgot")}>Forgot password?</button>}
          {error && <p className="login-feedback login-error" role="alert">{error}</p>}{message && <p className="login-feedback login-success" role="status">{message}</p>}
          <button className="login-submit" type="submit" disabled={pending}>{pending ? connectingWorkspace ? "Connecting workspace…" : "Please wait…" : buttonText}<span aria-hidden="true">⟶</span></button>
        </form>}
        {verification === "idle" && mode === "signin" && <><div className="login-divider"><span>or continue with</span></div><div className="login-social"><button type="button" onClick={() => socialSignIn("google")} disabled={pending}><span className="login-google" aria-hidden="true">G</span><span><span className="login-social-prefix">Continue with </span>Google</span></button><button type="button" onClick={() => socialSignIn("github")} disabled={pending}><svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .9a11.1 11.1 0 0 0-3.51 21.63c.56.1.76-.24.76-.54v-2.13c-3.09.67-3.74-1.31-3.74-1.31-.5-1.28-1.23-1.62-1.23-1.62-1.01-.69.08-.67.08-.67 1.12.08 1.71 1.15 1.71 1.15.99 1.69 2.6 1.2 3.23.92.1-.72.39-1.2.71-1.48-2.47-.28-5.06-1.24-5.06-5.49 0-1.21.43-2.2 1.14-2.98-.12-.28-.49-1.41.11-2.94 0 0 .93-.3 3.05 1.14A10.6 10.6 0 0 1 12 6.22c.94 0 1.88.13 2.76.37 2.12-1.44 3.05-1.14 3.05-1.14.6 1.53.23 2.66.11 2.94.71.78 1.14 1.77 1.14 2.98 0 4.26-2.6 5.2-5.08 5.48.4.35.75 1.04.75 2.11v3.03c0 .3.2.65.77.54A11.1 11.1 0 0 0 12 .9Z" /></svg><span><span className="login-social-prefix">Continue with </span>GitHub</span></button></div></>}
        {verification === "idle" && <p className="login-bottom-link">{mode === "signin" ? <>Don’t have an account? <button type="button" onClick={() => changeMode("signup")}>Sign up</button></> : <>Already have an account? <button type="button" onClick={() => changeMode("signin")}>Sign in</button></>}</p>}
      </section><p className="login-version">StatiFy&nbsp; v1.0.0</p>
    </main></div>
  </div>;
}
