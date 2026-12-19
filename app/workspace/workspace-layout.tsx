"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, CalendarDays, ChevronRight, ClipboardList, LayoutDashboard, LogOut, Menu, Settings2, UsersRound, X } from "lucide-react";
import { AuthGate, signOut, useWorkspaceAccess, WorkspacePicker } from "../auth";
import { request, usesSignIn } from "../api";
import { Brand } from "../brand";
import type { WorkspaceSettings } from "../onboarding";
import type { Preview } from "../order-intake";

export const nav = [
  { href: "/workspace/", label: "Overview", icon: LayoutDashboard },
  { href: "/workspace/orders/", label: "Orders", icon: ClipboardList },
  { href: "/workspace/schedule/", label: "Schedule", icon: CalendarDays },
  { href: "/workspace/recovery/", label: "Recovery", icon: Activity },
  { href: "/workspace/team/", label: "Team", icon: UsersRound },
  { href: "/workspace/settings/", label: "Settings", icon: Settings2 },
];

export type Batch = { id: string; orderId?: string; customer: string; product: string; quantity: number; pickup: number;
  oven: string; start: number; end: number; ready: number; lateBy: number };
type RecoveryJob = { id: string; status: "planning" | "ready" | "failed" | "applied"; oven: string;
  metrics?: { atRisk: number; late: number; moved: number; lateMinutes: number };
  plan?: Batch[]; affected?: string[]; mode?: string; trace?: string[] };
type Schedule = { plan: Batch[]; outages: Record<string, number>; revision: number; job: RecoveryJob | null; workspace?: WorkspaceSettings | null };
type Draft = { customer: string; product: string; quantity: number; pickup: number };

type WorkspaceState = {
  schedule?: Schedule; offline: boolean; busy: boolean; pending: boolean; error: string;
  refresh: () => Promise<void>; mutate: (path: string, data?: object) => Promise<boolean>;
  checkOrder: (draft: Draft) => Promise<Preview>;
  confirmOrder: (draft: Draft & { revision: number; request_id: string }) => Promise<void>;
};
const ScheduleContext = createContext<WorkspaceState | null>(null);
export function useSchedule() {
  const context = useContext(ScheduleContext);
  if (!context) throw new Error("Schedule context is missing.");
  return context;
}

export const formatTime = (minutes: number) => new Intl.DateTimeFormat("en", {
  hour: "numeric", minute: "2-digit", timeZone: "UTC",
}).format(new Date(minutes * 60000));
export const demoResources = ["Oven 1", "Oven 2"];
export const demoProducts = ["Chocolate cupcakes", "Gingerbread boxes", "Christmas fruit cake"];

export function workspaceHours(schedule?: Schedule) {
  return [schedule?.workspace?.opens ?? 13 * 60, schedule?.workspace?.closes ?? 21 * 60] as const;
}

export function WorkspaceLayout({ children }: { children: ReactNode }) {
  return <AuthGate><WorkspaceShell>{children}</WorkspaceShell></AuthGate>;
}

function WorkspaceShell({ children }: { children: ReactNode }) {
  const access = useWorkspaceAccess();
  const pathname = usePathname();
  const activePath = pathname.endsWith("/") ? pathname : pathname + "/";
  const section = nav.find(item => item.href === activePath);
  const [menu, setMenu] = useState(false);
  const [schedule, setSchedule] = useState<Schedule>();
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const pending = schedule?.job?.status === "planning";

  useEffect(() => {
    const update = () => setOffline(!navigator.onLine);
    update();
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => { window.removeEventListener("online", update); window.removeEventListener("offline", update); };
  }, []);

  useEffect(() => {
    if (offline || busy) return;
    let active = true;
    let timer: number | undefined;
    async function fetchLatest() {
      try {
        const result = await request<Schedule>("/today");
        if (!active) return;
        setSchedule(result);
        setError("");
        if (result.job?.status === "planning") timer = window.setTimeout(fetchLatest, 1500);
      } catch (failure) {
        if (!active) return;
        setError(failure instanceof Error ? failure.message : "Could not load the workspace.");
        if (pending) timer = window.setTimeout(fetchLatest, 3000);
      }
    }
    void fetchLatest();
    return () => { active = false; window.clearTimeout(timer); };
  }, [offline, busy, pending]);

  async function refresh() {
    try {
      setSchedule(await request<Schedule>("/today"));
      setError("");
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not refresh the workspace.");
    }
  }

  async function mutate(path: string, data: object = {}) {
    setBusy(true);
    setActionError("");
    try {
      setSchedule(await request<Schedule>(path, data));
      return true;
    } catch (failure) {
      setActionError(failure instanceof Error ? failure.message : "Could not update the workspace.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function confirmOrder(draft: Draft & { revision: number; request_id: string }) {
    setBusy(true);
    try {
      setSchedule(await request<Schedule>("/orders", draft));
    } catch (failure) {
      await refresh();
      throw failure;
    } finally {
      setBusy(false);
    }
  }

  return <ScheduleContext.Provider value={{
    schedule, offline, busy, pending, error, refresh, mutate, confirmOrder,
    checkOrder: draft => request<Preview>("/orders/preview", draft),
  }}>
    <div className="app-shell">
      <aside className={`app-sidebar ${menu ? "menu-open" : ""}`}>
        <div className="sidebar-brand"><Brand href="/workspace/" /><button type="button" className="icon-button mobile-close"
          aria-label="Close navigation" onClick={() => setMenu(false)}><X size={20} /></button></div>
        <div className="current-workspace">
          <span className="workspace-avatar">{(schedule?.workspace?.name || "Workspace").slice(0, 1).toUpperCase()}</span>
          <div><strong>{schedule?.workspace?.name ?? "Workspace"}</strong><small>{access ? access.owner ? "Owner workspace" : "Shared workspace" : "Local workspace"}</small></div>
        </div>
        {access && <div className="sidebar-picker"><WorkspacePicker access={access} /></div>}
        <nav aria-label="Workspace navigation" className="app-nav">
          {nav.map(({ href, label, icon: Icon }) => <Link key={href} href={href} onClick={() => setMenu(false)}
            aria-current={href === activePath ? "page" : undefined}><Icon size={18} />{label}</Link>)}
        </nav>
        <div className="sidebar-footer">
          {usesSignIn ? <button type="button" onClick={signOut}><LogOut size={17} />Sign out</button> :
            <button type="button" disabled={busy || offline} onClick={() => void mutate("/demo/reset")}>Reset sample workspace</button>}
        </div>
      </aside>
      {menu && <button type="button" className="menu-scrim" aria-label="Close navigation" onClick={() => setMenu(false)} />}
      <div className="app-content">
        <header className="app-topbar">
          <button type="button" className="icon-button mobile-menu" aria-label="Open navigation" aria-expanded={menu} onClick={() => setMenu(!menu)}><Menu size={22} /></button>
          <div className="crumb"><Link href="/workspace/">Workspace</Link><ChevronRight size={14} /><span>{section?.label ?? "Overview"}</span></div>
          <span className={`connection ${offline ? "offline" : ""}`}><i />{offline ? "Offline" : "Connected"}</span>
        </header>
        <main className="app-main" id="main-content">
          {offline && <div role="alert" className="alert">You’re offline. Reconnect to load or update your workspace.</div>}
          {error && <div role="alert" className="alert">{error} <button className="text-link" onClick={() => void refresh()}>Retry</button></div>}
          {actionError && <div role="alert" className="alert">{actionError} <button className="text-link" onClick={() => setActionError("")}>Dismiss</button></div>}
          {!schedule && !error && !offline ? <div className="route-status" role="status">Loading your workspace…</div> : children}
        </main>
      </div>
    </div>
  </ScheduleContext.Provider>;
}
