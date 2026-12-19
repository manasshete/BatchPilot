"use client";

import { useState } from "react";
import { Activity, ArrowRight, Check, CircleAlert, RotateCcw, ScanLine, Workflow } from "lucide-react";
import { demoWindow, scenarios, simulateRecovery, type Booking, type ScenarioKey } from "./demo-scenarios";

const steps = [
  { label: "Report outage", action: "Simulate outage", icon: CircleAlert },
  { label: "Inspect impact", action: "Find replacement slots", icon: ScanLine },
  { label: "Check slots", action: "Review proposal", icon: Workflow },
  { label: "Review proposal", action: "Approve and apply", icon: Activity },
  { label: "Plan applied", action: "Run again", icon: Check },
] as const;

const scenarioKeys = Object.keys(scenarios) as ScenarioKey[];
const ticks = [540, 600, 660, 720];
const formatTime = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
const position = (minutes: number) => ((minutes - demoWindow.opens) / (demoWindow.closes - demoWindow.opens)) * 100;

function bookingTime(booking: Booking) {
  return `${formatTime(booking.start)}–${formatTime(booking.end)}`;
}

export function LandingDemo() {
  const [selected, setSelected] = useState<ScenarioKey>("clinic");
  const [step, setStep] = useState(0);
  const [showOriginal, setShowOriginal] = useState(false);
  const scenario = scenarios[selected];
  const result = simulateRecovery(scenario);
  const current = steps[step];
  const applied = step === steps.length - 1;
  const showProposal = applied || (step === 3 && !showOriginal);
  const chartPlan = showProposal ? result.bookings : scenario.bookings;
  const affectedIds = new Set(result.affected.map(booking => booking.id));
  const outage = step > 0;
  const impact = result.late === 0 ? "All jobs stay on time" :
    `${result.late} late · ${result.minutesLate} min total`;

  function goTo(next: number) {
    setShowOriginal(false);
    setStep(next);
  }

  return <section id="demo" className="demo-card" aria-labelledby="demo-title">
    <header className="demo-top">
      <div className="demo-title"><span className="demo-icon"><Activity size={19} aria-hidden /></span><div>
        <h2 id="demo-title">Recovery agent demo</h2><p>Simulated workflow · No account needed</p>
      </div></div>
      {step !== 0 && <button type="button" className="demo-reset" onClick={() => goTo(0)} aria-label="Reset scenario" title="Reset scenario"><RotateCcw size={16} aria-hidden /></button>}
    </header>

    <div className="demo-scenario-bar" role="group" aria-label="Choose a scenario">
      {scenarioKeys.map(key => <button type="button" key={key} aria-pressed={selected === key} onClick={() => {
        if (key !== selected) {
          setSelected(key);
          goTo(0);
        }
      }}>{scenarios[key].label}</button>)}
    </div>

    <ol className="demo-steps" aria-label="Recovery progress">
      {steps.map(({ label, icon: Icon }, index) => <li key={label} aria-current={index === step ? "step" : undefined}
        className={index < step ? "complete" : undefined}>
        <span>{index < step ? <Check size={14} aria-hidden /> : <Icon size={14} aria-hidden />}</span>{label}
      </li>)}
    </ol>

    <div className="demo-stage" aria-live="polite" aria-atomic="true">
      <div className="demo-stage-heading">
        <h3>{current.label}</h3>
        {step === 1 && <code>inspect_outage</code>}
        {step === 2 && <code>solve_schedule</code>}
      </div>
      {step === 0 && <p>{scenario.description}</p>}
      {selected === "clinic" && step > 0 && <p><strong>Winter health camp · Opens 10:00.</strong> Room 1 is closed for a heater repair. Finish equipment setup before the camp opens.</p>}
      {step === 1 && <p><strong>{scenario.resources[0]}</strong> is unavailable until {formatTime(scenario.outageUntil)}.
        The agent checks overlapping bookings and flags {result.affected.length} at risk: {result.affected.map(job => job.name).join(", ")}.</p>}
      {step === 2 && <>
        <p>The agent calls the scheduler to compare waiting for the original resource with switching to the next free slot. Existing bookings keep their slots.</p>
        <ul className="demo-options">
          {result.moves.map(({ booking, wait, proposed }) => <li key={booking.id}>
            <strong>{booking.name}</strong>
            <span>{scenario.resources[proposed.lane]} at {formatTime(proposed.start)} · {proposed.end > booking.due ?
              `${proposed.end - booking.due} min late` : "on time"}</span>
            <small>{wait.end > demoWindow.closes ? "Waiting goes past the shift" : `Waiting finishes at ${formatTime(wait.end)}`} · Due {formatTime(booking.due)}</small>
          </li>)}
        </ul>
      </>}
      {step === 3 && <>
        <p>Compare the proposed schedule with the current bookings. The active plan changes only after you approve.</p>
        <div className="demo-impact"><span>{result.moves.length} {result.moves.length === 1 ? "job" : "jobs"} rescheduled</span><span>{impact}</span></div>
      </>}
      {applied && <p>The proposed bookings are now active in this simulation. <strong>{impact}.</strong></p>}
    </div>

    <figure className="demo-chart">
      <figcaption>
        <span>{applied ? "Updated schedule" : showProposal ? "Proposed schedule" : "Current schedule"}</span>
        {step === 3 && <button type="button" className="demo-text-button" onClick={() => setShowOriginal(!showOriginal)}>
          {showOriginal ? "Show proposal" : "Show original"}
        </button>}
      </figcaption>
      <div className="demo-axis" aria-hidden>{ticks.map(tick => <span key={tick}>{formatTime(tick)}</span>)}</div>
      {scenario.chartLabels.map((resource, lane) => <div className="demo-track" key={resource}>
        <strong title={scenario.resources[lane]}>{resource}</strong>
        <div className="demo-track-line">
          {lane === 0 && outage && <div className="demo-offline" style={{ width: `${position(scenario.outageUntil)}%` }}
            aria-label={`Unavailable until ${formatTime(scenario.outageUntil)}`} />}
          {chartPlan.filter(booking => booking.lane === lane).map(booking => {
            const affected = affectedIds.has(booking.id);
            const alert = outage && affected && (!showProposal || booking.end > booking.due);
            const style = { left: `${position(booking.start)}%`, width: `${position(booking.end) - position(booking.start)}%` };
            return <span key={booking.id} style={style}
              className={`demo-bar ${lane === 1 ? "secondary-booking" : ""} ${alert ? "needs-attention" : ""} ${showProposal && affected ? "rescheduled-booking" : ""}`}
              title={`${booking.name} · ${bookingTime(booking)} · Due ${formatTime(booking.due)}`}>
              {booking.name}<span className="demo-sr-only">{` ${bookingTime(booking)}, due ${formatTime(booking.due)}`}</span>
            </span>;
          })}
        </div>
      </div>)}
    </figure>

    <div className="demo-action">
      <button type="button" className="button demo-button" onClick={() => goTo(applied ? 0 : step + 1)}>
        {current.action} {applied ? <RotateCcw size={15} aria-hidden /> : <ArrowRight size={16} aria-hidden />}
      </button>
      {step > 0 && !applied && <button type="button" className="demo-text-button" onClick={() => goTo(step - 1)}>Previous step</button>}
    </div>
  </section>;
}
