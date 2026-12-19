"use client";

import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { ApiError, client, domain, identityToken, request, tokenKey, usesHostedLogin, usesSignIn, workspaceKey } from "./api";
import { Onboarding } from "./onboarding";
import { AuthFrame } from "./brand";
import Link from "next/link";
import { ArrowRight, KeyRound, LogIn, UserRoundPlus } from "lucide-react";

const pendingKey = "batchpilot.oauth";
const inviteKey = "batchpilot.invite";
type WorkspaceAccess = { selected: string; personal: string; shared: Record<string, string>; owner: boolean; setupRequired: boolean };
export type AccountPage = "login" | "signup" | "forgot-password";
type GateProps = { children: ReactNode; mode?: AccountPage; landing?: ReactNode };
const WorkspaceAccessContext = createContext<WorkspaceAccess | null>(null);
export const useWorkspaceAccess = () => useContext(WorkspaceAccessContext);

function base64url(bytes: Uint8Array) {
  return btoa(String.fromCharCode(...bytes)).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

function redirectUri() {
  return window.location.origin + "/";
}

export function signOut() {
  if (usesHostedLogin) {
    void fetch("/api/auth/logout", { method: "POST" }).then((response) => {
      if (response.ok) window.location.reload();
    });
    return;
  }
  sessionStorage.removeItem(tokenKey);
  sessionStorage.removeItem(workspaceKey);
  const query = new URLSearchParams({ client_id: client!, logout_uri: redirectUri() });
  window.location.assign(domain + "/logout?" + query);
}

async function openCognito(page: "/oauth2/authorize" | "/signup" | "/forgotPassword") {
  const state = crypto.randomUUID();
  const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)));
  const challenge = base64url(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  sessionStorage.setItem(pendingKey, JSON.stringify({ state, verifier }));
  const query = new URLSearchParams({
    response_type: "code", client_id: client!, redirect_uri: redirectUri(),
    scope: "openid email", state, code_challenge_method: "S256", code_challenge: challenge,
  });
  window.location.assign(domain + page + "?" + query);
}

let exchange: Promise<void> | undefined;

function completeSignIn() {
  exchange ??= (async () => {
    const url = new URL(window.location.href);
    const code = url.searchParams.get("code");
    if (!code) return;
    window.history.replaceState({}, "", url.pathname);
    const serialized = sessionStorage.getItem(pendingKey);
    sessionStorage.removeItem(pendingKey);
    const pending = serialized ? JSON.parse(serialized) : null;
    if (!pending || pending.state !== url.searchParams.get("state")) throw new Error("Sign-in expired. Start again.");

    const response = await fetch(domain + "/oauth2/token", {
      method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code", client_id: client!, code,
        redirect_uri: redirectUri(), code_verifier: pending.verifier,
      }),
    });
    if (!response.ok) throw new Error("Could not complete sign-in. Try again.");
    const token = await response.json();
    if (typeof token.id_token !== "string" || typeof token.expires_in !== "number") {
      throw new Error("The sign-in response was incomplete.");
    }
    sessionStorage.setItem(tokenKey, JSON.stringify({
      token: token.id_token, expires: Date.now() + token.expires_in * 1000,
    }));
  })();
  return exchange;
}

export function AuthGate({ children, mode = "login", landing }: GateProps) {
  if (usesHostedLogin) return <AccountLogin mode={mode} landing={landing}>{children}</AccountLogin>;
  if (!usesSignIn) return landing ?? children;
  return <CognitoGate mode={mode} landing={landing}>{children}</CognitoGate>;
}

function AccountLogin({ children, mode, landing }: GateProps) {
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(true);
  const [setupRequired, setSetupRequired] = useState(false);
  const registering = mode === "signup";
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    fetch("/api/auth/session", { cache: "no-store" }).then(async response => {
      if (response.status === 401) return;
      if (!response.ok) throw new Error();
      const session = await response.json();
      if (!active) return;
      setReady(Boolean(session.authenticated));
      setSetupRequired(Boolean(session.setupRequired));
    }).catch(() => {
      if (active) setError("Could not reach BatchPilot.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/auth/" + (registering ? "register" : "account"), {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: fields.get("email"), password: fields.get("password") }),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof result.detail === "string" ? result.detail : "Check your account details and try again.");
      }
      setSetupRequired(Boolean(result.setupRequired));
      setReady(true);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not sign in.");
    } finally {
      setLoading(false);
    }
  }

  if (ready && setupRequired) return <Onboarding onComplete={() => setSetupRequired(false)} onSignOut={signOut} />;
  if (ready) return children;
  if (landing) return landing;
  return <AuthFrame heading={registering ? "Create your account" : "Welcome back"}
    description={registering ? "Set up your own workspace on BatchPilot." : "Sign in to access your workspace."}>
    <form onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="username" required maxLength={254} /></label>
      <label>Password<input name="password" type="password" autoComplete={registering ? "new-password" : "current-password"}
        required minLength={registering ? 12 : undefined} maxLength={128} /></label>
      {registering && <small>Use at least 12 characters.</small>}
      <button className="primary" disabled={loading}>{loading ? "Please wait…" : registering ? "Create account" : "Sign in"}</button>
    </form>
    <Link className="text-link auth-secondary" href={registering ? "/login/" : "/signup/"}>{registering ? "Sign in" : "Create account"}</Link>
    {error && <p role="alert" className="alert">{error}</p>}
  </AuthFrame>;
}

const accountPages = {
  login: { heading: "Welcome back", description: "Sign in with your email to access your BatchPilot workspace.", cta: "Continue to sign in", endpoint: "/oauth2/authorize", icon: LogIn },
  signup: { heading: "Create your account", description: "Create your workspace or join your team with an invitation.", cta: "Continue to create account", endpoint: "/signup", icon: UserRoundPlus },
  "forgot-password": { heading: "Reset your password", description: "Request a reset code using the email address on your account.", cta: "Continue to password reset", endpoint: "/forgotPassword", icon: KeyRound },
} as const;

function CognitoGate({ children, mode = "login", landing }: GateProps) {
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [invite, setInvite] = useState("");
  const [access, setAccess] = useState<WorkspaceAccess>();
  const [joining, setJoining] = useState(false);
  useEffect(() => {
    if (!usesSignIn) return;
    let active = true;
    const fragment = new URLSearchParams(window.location.hash.slice(1));
    const token = fragment.get("invite");
    if (token && /^[A-Za-z0-9_-]{43}$/.test(token)) {
      sessionStorage.setItem(inviteKey, token);
      window.history.replaceState({}, "", window.location.pathname + window.location.search);
    }
    setInvite(sessionStorage.getItem(inviteKey) ?? "");
    completeSignIn().then(async () => {
      if (!identityToken()) return;
      let context;
      try {
        context = await request<WorkspaceAccess>("/workspace/access");
      } catch (failure) {
        if (!(failure instanceof ApiError) || failure.status !== 403 || !sessionStorage.getItem(workspaceKey)) throw failure;
        sessionStorage.removeItem(workspaceKey);
        context = await request<WorkspaceAccess>("/workspace/access");
      }
      if (active) {
        setAccess(context);
        setReady(true);
      }
    })
      .catch((failure: Error) => { if (active) setError(failure.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function accept() {
    setJoining(true);
    setError("");
    try {
      const result = await request<{ workspace: string }>("/team/accept", { token: invite });
      sessionStorage.removeItem(inviteKey);
      chooseWorkspace(result.workspace);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not accept the invitation.");
    } finally {
      setJoining(false);
    }
  }

  if (ready && invite) return <AuthFrame heading="Join your team" description="Accept your invitation using the account that received it.">
    <button className="primary full-button" disabled={joining} onClick={() => void accept()}>{joining ? "Joining…" : "Accept invitation"}</button>
    <div className="login-options">
      <button className="quiet" onClick={signOut} disabled={joining}>Switch account</button>
      <button className="quiet" disabled={joining} onClick={() => {
        sessionStorage.removeItem(inviteKey);
        setInvite("");
        setError("");
      }}>Skip for now</button>
    </div>
    {error && <p role="alert" className="alert">{error}</p>}
  </AuthFrame>;
  if (ready && access?.setupRequired) return <Onboarding
    onComplete={() => setAccess({ ...access, setupRequired: false })}
    onSignOut={signOut} picker={<WorkspacePicker access={access} />} />;
  if (ready) return <WorkspaceAccessContext.Provider value={access ?? null}>{children}</WorkspaceAccessContext.Provider>;
  if (landing && !invite && !error) return landing;

  function start(page: Parameters<typeof openCognito>[0]) {
    setLoading(true);
    void openCognito(page).catch(() => { setError("Could not open secure sign-in."); setLoading(false); });
  }
  const page = accountPages[mode];
  const Icon = page.icon;
  return <AuthFrame heading={page.heading} description={invite ? "Use the email address that received your invitation." : page.description}>
    <button className="primary full-button" onClick={() => start(page.endpoint)} disabled={loading}>
      <Icon size={18} />{loading ? "Please wait…" : page.cta}<ArrowRight size={17} />
    </button>
    {error && <p role="alert" className="alert">{error}</p>}
    <div className="auth-links">
      {mode === "login" ? <><Link href="/signup/" className="text-link">Create an account</Link>
        <Link href="/forgot-password/" className="text-link">Forgot password?</Link></> :
        <Link href="/login/" className="text-link">Back to sign in</Link>}
    </div>
  </AuthFrame>;
}

function chooseWorkspace(workspace: string) {
  sessionStorage.setItem(workspaceKey, workspace);
  window.location.reload();
}

export function WorkspacePicker({ access }: { access: WorkspaceAccess }) {
  if (!Object.keys(access.shared).length) return null;
  return <select aria-label="Switch workspace" value={access.selected} onChange={event => chooseWorkspace(event.target.value)}>
    <option value={access.personal}>My workspace</option>
    {Object.entries(access.shared).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
  </select>;
}
