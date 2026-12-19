"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { request, usesCognito } from "./api";
import { Brand } from "./brand";

type Preset = { name: string; resources: string[]; jobs: string[]; minutes: number[] };
type JobDraft = { name: string; minutes: number; capacity: number };
type Draft = { resources: string[]; jobs: JobDraft[] };
export type WorkspaceSettings = {
  name: string; industry: string; opens: number; closes: number;
  resources: string[]; jobs: JobDraft[];
};

export const timeMinutes = (value: string) => {
  const [hour, minute] = value.split(":").map(Number);
  return hour * 60 + minute;
};

export const timeInput = (minute: number) =>
  String(Math.floor(minute / 60)).padStart(2, "0") + ":" + String(minute % 60).padStart(2, "0");

export function Onboarding({ onComplete, onSignOut, picker }: {
  onComplete: () => void; onSignOut: () => void; picker?: ReactNode;
}) {
  const [templates, setTemplates] = useState<Record<string, Preset>>({});
  const [industry, setIndustry] = useState("");
  const [draft, setDraft] = useState<Draft>({ resources: [], jobs: [] });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    const load = usesCognito ? request<Record<string, Preset>>("/workspace/templates") :
      fetch("/api/workspace/templates", { cache: "no-store" }).then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      });
    load
      .then(data => { if (active) setTemplates(data); })
      .catch(() => { if (active) setError("Could not load templates. Refresh the page to try again."); });
    return () => { active = false; };
  }, []);

  function choose(key: string) {
    const preset = templates[key];
    setIndustry(key);
    setDraft({
      resources: [...preset.resources],
      jobs: preset.jobs.map((name, index) => ({ name, minutes: preset.minutes[index], capacity: 1 })),
    });
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setError("");
    setSaving(true);
    try {
      const payload = {
        name: fields.get("workspace"), industry, resources: draft.resources, jobs: draft.jobs,
        opens: timeMinutes(String(fields.get("opens"))), closes: timeMinutes(String(fields.get("closes"))),
      };
      if (usesCognito) {
        await request("/workspace/setup", payload);
        onComplete();
        return;
      }
      const response = await fetch("/api/workspace/setup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        const failure = await response.json().catch(() => ({}));
        throw new Error(typeof failure.detail === "string" ? failure.detail :
          failure.detail?.[0]?.msg?.replace(/^Value error, /, "") ?? "Could not save the workspace.");
      }
      onComplete();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save the workspace.");
    } finally {
      setSaving(false);
    }
  }

  return <>
    <header className="topbar"><Brand />{picker}<button className="quiet" onClick={onSignOut}>Sign out</button></header>
    <main><section className="panel control onboarding">
      <h1>Set up your workspace</h1>
      <p>Choose a starting point, then edit your resources, job types, and hours.</p>
      <form onSubmit={save}>
        <fieldset disabled={saving}>
          <label>Workspace name<input name="workspace" required minLength={2} maxLength={64} /></label>
          <label>Starting point<select required value={industry} onChange={event => choose(event.target.value)}>
            <option value="" disabled>Choose a template</option>
            {Object.entries(templates).map(([key, preset]) => <option key={key} value={key}>{preset.name}</option>)}
          </select></label>
          {industry && <>
            {industry === "clinic" && <p>Use this workspace for rooms, supplies, and other administrative tasks. Leave patient details out.</p>}
            <div className="order-fields">
              <label>Opens at<input type="time" name="opens" defaultValue="09:00" required /></label>
              <label>Closes at<input type="time" name="closes" defaultValue="17:00" required /></label>
            </div>
            <h2>Resources</h2>
            {draft.resources.map((resource, index) =>
              <div className="setup-row" key={index}>
                <label>Resource {index + 1}<input value={resource} required maxLength={48} onChange={event => {
                  const value = event.target.value;
                  setDraft(previous => ({ ...previous, resources: previous.resources.map((name, i) => i === index ? value : name) }));
                }} /></label>
                {draft.resources.length > 1 && <button type="button" className="quiet" onClick={() =>
                  setDraft(previous => ({ ...previous, resources: previous.resources.filter((_, i) => i !== index) }))
                }>Remove</button>}
              </div>
            )}
            {draft.resources.length < 6 && <button type="button" className="quiet" onClick={() =>
              setDraft(previous => ({ ...previous, resources: [...previous.resources, ""] }))}>Add resource</button>}
            <h2>Job types</h2>
            {draft.jobs.map((job, index) => <div key={index}>
              <div className="setup-job">
                <label>Job type {index + 1}<input value={job.name} required maxLength={48} onChange={event => {
                  const name = event.target.value;
                  setDraft(previous => ({ ...previous, jobs: previous.jobs.map((entry, i) => i === index ? { ...entry, name } : entry) }));
                }} /></label>
                <label>Minutes<input type="number" required min={5} max={240} value={job.minutes || ""} onChange={event => {
                  const minutes = Number(event.target.value);
                  setDraft(previous => ({ ...previous, jobs: previous.jobs.map((entry, i) => i === index ? { ...entry, minutes } : entry) }));
                }} /></label>
                <label>Units per slot<input type="number" required min={1} max={108} value={job.capacity || ""} onChange={event => {
                  const capacity = Number(event.target.value);
                  setDraft(previous => ({ ...previous, jobs: previous.jobs.map((entry, i) => i === index ? { ...entry, capacity } : entry) }));
                }} /></label>
              </div>
              {draft.jobs.length > 1 && <button type="button" className="quiet" onClick={() =>
                setDraft(previous => ({ ...previous, jobs: previous.jobs.filter((_, i) => i !== index) }))
              }>Remove job type {index + 1}</button>}
            </div>)}
            {draft.jobs.length < 8 && <button type="button" className="quiet" onClick={() =>
              setDraft(previous => ({ ...previous, jobs: [...previous.jobs, { name: "", minutes: 30, capacity: 1 }] }))}>Add job type</button>}
          </>}
          <button className="primary" disabled={!industry}>{saving ? "Saving…" : "Create workspace"}</button>
        </fieldset>
      </form>
      {error && <p role="alert">{error}</p>}
    </section></main>
  </>;
}
