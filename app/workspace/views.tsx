"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import { Activity, ArrowRight, CalendarDays, CircleAlert, ClipboardList, Clock3, Copy, Mail, Plus, Search, UsersRound } from "lucide-react";
import { request } from "../api";
import { WorkspacePicker, useWorkspaceAccess } from "../auth";
import { timeInput, timeMinutes } from "../onboarding";
import { OrderIntake } from "../order-intake";
import { demoProducts, demoResources, formatTime, useSchedule, workspaceHours, type Batch } from "./workspace-layout";

function PageTitle({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="page-title"><div><h1>{title}</h1><p>{description}</p></div>{action}</div>;
}

function Panel({ title, description, action, children }: { title: string; description?: string; action?: ReactNode; children: ReactNode }) {
  return <section className="panel"><header className="panel-heading"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}</header>{children}</section>;
}

function Empty({ icon: Icon, title, text }: { icon: typeof CalendarDays; title: string; text: string }) {
  return <div className="empty-state"><span className="feature-icon"><Icon size={20} /></span><strong>{title}</strong><p>{text}</p></div>;
}

function summarize(plan: Batch[], outages: Record<string, number>) {
  const rows = new Map<string, Batch & { blocked: boolean; count: number }>();
  for (const batch of plan) {
    const id = batch.orderId ?? batch.id;
    const previous = rows.get(id);
    rows.set(id, { ...batch, id, quantity: batch.quantity + (previous?.quantity ?? 0),
      ready: Math.max(batch.ready, previous?.ready ?? 0), lateBy: Math.max(batch.lateBy, previous?.lateBy ?? 0),
      blocked: batch.start < (outages[batch.oven] ?? 0) || !!previous?.blocked, count: (previous?.count ?? 0) + 1 });
  }
  return [...rows.values()].sort((a, b) => a.pickup - b.pickup);
}

function OrdersTable({ rows }: { rows: ReturnType<typeof summarize> }) {
  return <div className="table-scroll"><table className="data-table">
    <thead><tr><th scope="col">Reference</th><th scope="col">Job type</th><th scope="col">Qty</th><th scope="col">Deadline</th><th scope="col">Ready</th><th scope="col">Status</th></tr></thead>
    <tbody>{rows.map(row => <tr key={row.id}><th scope="row">{row.customer}</th><td>{row.product}{row.count > 1 && <small>{row.count} batches</small>}</td>
      <td>{row.quantity}</td><td>{formatTime(row.pickup)}</td><td>{formatTime(row.ready)}</td>
      <td><span className={`status ${row.blocked || row.lateBy ? "warning" : ""}`}>
        {row.blocked ? "Resource offline" : row.lateBy ? `${row.lateBy} min late` : "On time"}
      </span></td></tr>)}</tbody>
  </table></div>;
}

export function Overview() {
  const { schedule } = useSchedule();
  const rows = summarize(schedule?.plan ?? [], schedule?.outages ?? {});
  const risks = rows.filter(order => order.blocked || order.lateBy).length;
  const resources = schedule?.workspace?.resources ?? demoResources;
  const offline = Object.keys(schedule?.outages ?? {}).length;
  const [opens, closes] = workspaceHours(schedule);
  const cards = [
    { icon: ClipboardList, label: "Scheduled orders", value: rows.length, href: "/workspace/orders/", detail: "Confirmed for this shift", tone: "lime" },
    { icon: CircleAlert, label: "Orders at risk", value: risks, href: "/workspace/recovery/", detail: "Blocked or past deadline", tone: "amber" },
    { icon: CalendarDays, label: "Available resources", value: resources.length - offline, href: "/workspace/schedule/", detail: `Of ${resources.length} configured`, tone: "lilac" },
    { icon: Clock3, label: "Last job ready", value: rows.length ? formatTime(Math.max(...rows.map(row => row.ready))) : "—", href: "/workspace/schedule/", detail: "Latest planned completion", tone: "blue" },
  ];
  return <>
    <PageTitle title="Overview" description={`Working hours · ${formatTime(opens)} – ${formatTime(closes)}`}
      action={<Link className="button primary" href="/workspace/orders/#new-order"><Plus size={18} /> New order</Link>} />
    <div className="metrics-grid">{cards.map(({ icon: Icon, label, value, href, detail, tone }) => <Link key={label} href={href} className="metric-card">
      <div><span className={`feature-icon ${tone}`}><Icon size={18} /></span><ArrowRight size={15} /></div>
      <span>{label}</span><strong>{schedule ? value : "—"}</strong><small>{detail}</small>
    </Link>)}</div>
    <div className="content-grid overview-grid">
      <Panel title="Resource schedule" description="Active bookings across the current shift." action={<Link className="text-link" href="/workspace/schedule/">View schedule <ArrowRight size={15} /></Link>}>
        <Timeline plan={schedule?.plan ?? []} />
      </Panel>
      <RecoveryStatus compact />
    </div>
    <Panel title="Upcoming orders" action={<Link href="/workspace/orders/" className="text-link">View orders <ArrowRight size={15} /></Link>}>
      {rows.length ? <OrdersTable rows={rows.slice(0, 5)} /> :
        <Empty icon={ClipboardList} title="No orders scheduled" text="Confirmed orders will appear here." />}
    </Panel>
  </>;
}

export function Orders() {
  const { schedule, offline, busy, pending, checkOrder, confirmOrder } = useSchedule();
  const [search, setSearch] = useState("");
  const rows = summarize(schedule?.plan ?? [], schedule?.outages ?? {});
  const query = search.trim().toLocaleLowerCase();
  const filtered = query ? rows.filter(row => [row.customer, row.product, row.id].some(value => value.toLocaleLowerCase().includes(query))) : rows;
  const settings = schedule?.workspace;
  const [opens, closes] = workspaceHours(schedule);
  return <>
    <PageTitle title="Orders" description="Check availability and confirm work against your schedule."
      action={<a className="button primary" href="#new-order"><Plus size={18} /> New order</a>} />
    <div className="content-grid">
      <Panel title="Confirmed orders" description={`${rows.length} scheduled this shift`} action={
        <label className="search-box"><Search size={16} /><input type="search" aria-label="Search orders" placeholder="Search orders" value={search} onChange={event => setSearch(event.target.value)} /></label>
      }>
        {filtered.length ? <OrdersTable rows={filtered} /> : <Empty icon={ClipboardList}
          title={query ? "No matching orders" : "No confirmed orders"} text={query ? "Try a different reference or job type." : "Use the order form to check availability and add work."} />}
      </Panel>
      <div id="new-order"><OrderIntake key={settings?.name ?? "local"} products={settings?.jobs.map(job => job.name) ?? demoProducts}
        opens={opens} closes={closes} generic={Boolean(settings)} disabled={busy || pending || offline || !schedule}
        revision={schedule?.revision ?? -1} formatTime={formatTime} previewOrder={checkOrder} confirmOrder={confirmOrder} /></div>
    </div>
  </>;
}

function Timeline({ plan }: { plan: Batch[] }) {
  const { schedule } = useSchedule();
  const [opens, closes] = workspaceHours(schedule);
  const duration = closes - opens;
  const resources = schedule?.workspace?.resources ?? demoResources;
  const ticks = Array.from({ length: 5 }, (_, index) => opens + Math.round(index * duration / 4));
  return <div className="timeline-scroll" role="region" aria-label="Resource booking timeline" tabIndex={0}><div className="timeline">
    <div className="timeline-axis">{ticks.map(tick => <span key={tick}>{formatTime(tick)}</span>)}</div>
    {resources.map(resource => <div className="timeline-row" key={resource}><strong>{resource}</strong><div className="timeline-track">
      {!!schedule?.outages[resource] && <div className="timeline-outage" style={{ width: `${(schedule.outages[resource] - opens) / duration * 100}%` }} />}
      {plan.filter(batch => batch.oven === resource).map(batch => <div key={batch.id}
        className={`timeline-booking ${batch.start < (schedule?.outages[resource] ?? 0) || batch.lateBy ? "booking-risk" : ""}`}
        title={`${batch.product} · ${batch.customer}, ${formatTime(batch.start)} to ${formatTime(batch.end)}`}
        style={{ left: `${(batch.start - opens) / duration * 100}%`, width: `${(batch.end - batch.start) / duration * 100}%` }}>
        {batch.product}
      </div>)}
    </div></div>)}
    <div className="timeline-key"><span><i /> Booked</span><span><i className="risk-key" /> Unavailable or at risk</span></div>
  </div></div>;
}

export function ScheduleView() {
  const { schedule } = useSchedule();
  const [showProposal, setShowProposal] = useState(false);
  const job = schedule?.job;
  const canPreview = job?.status === "ready" && !!job.plan;
  const plan = canPreview && showProposal ? job.plan ?? [] : schedule?.plan ?? [];
  return <>
    <PageTitle title="Schedule" description="See committed work and resource availability for the current shift."
      action={<Link href="/workspace/recovery/" className="button quiet"><Activity size={17} /> Recovery</Link>} />
    <Panel title={canPreview && showProposal ? "Proposed plan" : "Active plan"} action={canPreview &&
      <button className="quiet" onClick={() => setShowProposal(!showProposal)}>{showProposal ? "Show active plan" : "Show proposal"}</button>}>
      <Timeline plan={plan} />
    </Panel>
    <Panel title="Scheduled work">{plan.length ? <OrdersTable rows={summarize(plan, schedule?.outages ?? {})} /> :
      <Empty icon={CalendarDays} title="The schedule is clear" text="Bookings appear when orders are confirmed." />}</Panel>
  </>;
}

function RecoveryStatus({ compact = false }: { compact?: boolean }) {
  const { schedule, mutate, busy, offline } = useSchedule();
  const job = schedule?.job;
  const details = job?.mode === "claude" ? "Strands + Claude" : job?.mode === "bedrock" ? "Strands + Bedrock" :
    job?.mode === "local" ? "Strands + local model" : job?.mode === "fallback" ? "Solver fallback" : "Constraint solver";
  const status = { planning: "Recalculating", ready: "Ready for review", applied: "Applied", failed: "No valid plan" };
  return <Panel title={compact ? "Recovery" : "Recovery proposal"} action={job && <span className={`status ${job.status === "failed" ? "warning" : ""}`}>{status[job.status]}</span>}>
    <div className="panel-body recovery-content" aria-live="polite">
      {!job ? <Empty icon={Activity} title="No active recovery" text="Report an outage to calculate an updated schedule." /> : <>
        <p>{job.status === "planning" ? `Checking bookings for ${job.oven}…` : job.status === "failed" ?
          "No valid replacement schedule was found. The active plan still identifies affected orders." : job.status === "applied" ?
          `The updated plan for ${job.oven} is active.` : `Review the revised schedule for ${job.oven} before applying it.`}</p>
        {job.metrics && <dl className="data-list"><div><dt>At risk before recovery</dt><dd>{job.metrics.atRisk}</dd></div>
          <div><dt>Late in revised plan</dt><dd>{job.metrics.late}</dd></div>
          {!compact && <><div><dt>Total minutes late</dt><dd>{job.metrics.lateMinutes}</dd></div>
            <div><dt>Batches moved</dt><dd>{job.metrics.moved}</dd></div></>}</dl>}
        {!compact && job.trace?.length && <details><summary>Run details</summary><p>{details} · {job.affected?.length ?? 0} affected orders</p>
          <ul>{job.trace.map((entry, index) => <li key={index}>{entry}</li>)}</ul></details>}
      </>}
      {compact ? <Link href="/workspace/recovery/" className="text-link">Open recovery <ArrowRight size={15} /></Link> :
        job?.status === "ready" && <div className="actions"><Link href="/workspace/schedule/" className="button quiet">Compare schedules</Link>
          <button className="primary" disabled={busy || offline} onClick={() => void mutate(`/proposals/${job.id}/apply`)}>Apply plan</button></div>}
    </div>
  </Panel>;
}

export function Recovery() {
  const { schedule, busy, pending, offline, mutate } = useSchedule();
  const [choice, setChoice] = useState("");
  const [end, setEnd] = useState("");
  const resources = schedule?.workspace?.resources ?? demoResources;
  const selected = resources.includes(choice) ? choice : resources[0];
  const [opens, closes] = workspaceHours(schedule);
  const until = end || timeInput(Math.min(opens + 60, closes));
  const outages = Object.entries(schedule?.outages ?? {});
  return <>
    <PageTitle title="Recovery" description="Report unavailable resources and review updates before applying them." />
    <div className="content-grid">
      <RecoveryStatus />
      <Panel title="Report an outage" description="Choose a resource and when it can return to service.">
        <div className="panel-body">
          <form onSubmit={event => {
            event.preventDefault();
            void mutate("/events", { oven: selected, until: timeMinutes(until), request_id: crypto.randomUUID() });
          }}>
            <label>Resource<select value={selected} onChange={event => setChoice(event.target.value)}>
              {resources.map(resource => <option key={resource}>{resource}</option>)}
            </select></label>
            <label>Unavailable until<input type="time" required min={timeInput(opens + 1)} max={timeInput(closes)} value={until} onChange={event => setEnd(event.target.value)} /></label>
            <button className="primary" disabled={!schedule || busy || offline || pending}>Report outage</button>
          </form>
          {outages.length > 0 && <ul className="outage-list">{outages.map(([name, minute]) =>
            <li key={name}><CircleAlert size={16} />{name} offline until {formatTime(minute)}</li>)}</ul>}
        </div>
      </Panel>
    </div>
  </>;
}

export function Team() {
  const access = useWorkspaceAccess();
  const { offline } = useSchedule();
  const [sending, setSending] = useState(false);
  const [link, setLink] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const email = String(new FormData(form).get("email"));
    setSending(true);
    setError("");
    setMessage("");
    setLink("");
    try {
      const response = await request<{ sent: boolean; link?: string }>("/team/invitations", { email });
      form.reset();
      setLink(response.link ?? "");
      setMessage(response.sent ? `Invitation sent to ${email}.` : `Share this link with ${email}. It expires in seven days.`);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not create the invitation.");
    } finally {
      setSending(false);
    }
  }

  return <>
    <PageTitle title="Team" description="Give teammates access to a shared schedule and recovery plans." />
    <div className="content-grid">
      <Panel title="Workspace access"><div className="panel-body">
        <div className="settings-item"><span className="feature-icon"><UsersRound size={19} /></span><div>
          <strong>{access ? access.owner ? "Workspace owner" : "Workspace member" : "Local workspace"}</strong>
          <p>{access?.owner ? "Owners can create invitations tied to a teammate’s email." : "You can view the schedule and work with the team."}</p>
        </div></div>
        {access && Object.keys(access.shared).length > 0 && <div className="field-group"><span>Switch workspace</span><WorkspacePicker access={access} /></div>}
      </div></Panel>
      {access?.owner && <Panel title="Invite a teammate" description="An invitation can only be accepted by the verified account with this email.">
        <div className="panel-body"><form onSubmit={invite}>
          <label>Teammate’s email<input type="email" name="email" required maxLength={254} disabled={offline || sending} /></label>
          <button className="primary" disabled={offline || sending}><Mail size={17} />{sending ? "Creating…" : "Create invitation"}</button>
        </form>
        {message && <p className="form-message" role="status">{message}</p>}
        {link && <div className="field-group"><label>Invitation link<input readOnly value={link} onFocus={event => event.currentTarget.select()} /></label>
          <button className="quiet" onClick={() => void navigator.clipboard.writeText(link)
            .then(() => setMessage("Invitation link copied.")).catch(() => setMessage("Select the link above to copy it."))}><Copy size={16} /> Copy link</button></div>}
        {error && <p className="alert" role="alert">{error}</p>}</div>
      </Panel>}
    </div>
  </>;
}

export function SettingsView() {
  const { schedule } = useSchedule();
  const access = useWorkspaceAccess();
  const settings = schedule?.workspace;
  const [opens, closes] = workspaceHours(schedule);
  const industry = { bakery: "Bakery", kirana: "Kirana store", clinic: "Clinic operations", custom: "Custom" };
  return <>
    <PageTitle title="Settings" description="Review your workspace, working hours, and scheduling configuration." />
    <div className="content-grid">
      <Panel title="Workspace details"><div className="panel-body"><dl className="data-list">
        <div><dt>Name</dt><dd>{settings?.name ?? "Local workspace"}</dd></div>
        {settings && <div><dt>Industry</dt><dd>{industry[settings.industry as keyof typeof industry] ?? settings.industry}</dd></div>}
        <div><dt>Working hours</dt><dd>{formatTime(opens)} – {formatTime(closes)}</dd></div>
        <div><dt>Workspace access</dt><dd>{access ? access.owner ? "Owner" : "Member" : "Local"}</dd></div>
      </dl></div></Panel>
      <Panel title="Resources"><div className="panel-body"><ul className="resource-list">
        {(settings?.resources ?? demoResources).map(resource => <li key={resource}><CalendarDays size={17} />{resource}</li>)}
      </ul></div></Panel>
    </div>
    <Panel title="Job types"><div className="table-scroll"><table className="data-table">
      <thead><tr><th scope="col">Name</th><th scope="col">Duration</th><th scope="col">Units per slot</th></tr></thead>
      <tbody>{(settings?.jobs ?? demoProducts.map(name => ({ name, minutes: null, capacity: null }))).map(job => <tr key={job.name}>
        <th scope="row">{job.name}</th><td>{job.minutes ? `${job.minutes} min` : "—"}</td><td>{job.capacity ?? "—"}</td></tr>)}</tbody>
    </table></div></Panel>
  </>;
}
