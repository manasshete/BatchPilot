"use client";

import { timeInput } from "./onboarding";
import { useState, type FormEvent } from "react";

export type Preview = { revision: number; feasible: boolean; batchCount: number; earliestPickup: number | null };
type OrderInput = { customer: string; product: string; quantity: number; pickup: number };
type Props = {
  disabled: boolean;
  revision: number;
  products: string[];
  opens: number;
  closes: number;
  generic: boolean;
  formatTime: (minute: number) => string;
  previewOrder: (draft: OrderInput) => Promise<Preview>;
  confirmOrder: (draft: OrderInput & { revision: number; request_id: string }) => Promise<void>;
};

export function OrderIntake({ disabled, revision, products, opens, closes, generic, formatTime, previewOrder, confirmOrder }: Props) {
  const [customer, setCustomer] = useState("");
  const [product, setProduct] = useState(products[0] ?? "");
  const [quantity, setQuantity] = useState(generic ? "1" : "12");
  const [pickup, setPickup] = useState(timeInput(generic ? closes : 18 * 60));
  const [preview, setPreview] = useState<(Preview & { requestId: string })>();
  const [message, setMessage] = useState("");
  const [working, setWorking] = useState(false);

  function clearPreview() {
    setPreview(undefined);
    setMessage("");
  }

  function currentDraft() {
    const [hour, minute] = pickup.split(":").map(Number);
    return { customer: customer.trim(), product, quantity: Number(quantity), pickup: hour * 60 + minute };
  }

  async function check(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    clearPreview();
    setWorking(true);
    try {
      const result = await previewOrder(currentDraft());
      setPreview({ ...result, requestId: crypto.randomUUID() });
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not check availability.");
    } finally {
      setWorking(false);
    }
  }

  async function confirm() {
    if (!preview?.feasible || preview.revision !== revision) return;
    setWorking(true);
    try {
      await confirmOrder({ ...currentDraft(), revision: preview.revision, request_id: preview.requestId });
      setCustomer("");
      setPreview(undefined);
      setMessage(generic ? "Job added to the schedule." : "Order confirmed and added to the schedule.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not confirm the order.");
    } finally {
      setWorking(false);
    }
  }

  return <section className="panel control order-intake">
    <h2>{generic ? "New job" : "New order"}</h2>
    <p>{generic ? "Check a deadline against resource availability before confirming." : "Check a pickup time against current oven bookings before confirming."}</p>
    <form onSubmit={check} onChange={clearPreview}>
      <fieldset disabled={disabled || working}>
        <label>{generic ? "Job reference" : "Customer name"}<input required maxLength={80} value={customer} onChange={(event) => setCustomer(event.target.value)} /></label>
        <label>{generic ? "Job type" : "Product"}<select value={product} onChange={(event) => setProduct(event.target.value)}>
          {products.map(name => <option key={name}>{name}</option>)}
        </select></label>
        <div className="order-fields">
          <label>Quantity<input type="number" min={1} max={108} required value={quantity} onChange={(event) => setQuantity(event.target.value)} /></label>
          <label>{generic ? "Deadline" : "Pickup time"}<input type="time" min={timeInput(opens + 1)} max={timeInput(closes)} required value={pickup} onChange={(event) => setPickup(event.target.value)} /></label>
        </div>
        <button className="quiet">Check availability</button>
      </fieldset>
    </form>
    {preview && <div className="preview-result" aria-live="polite">
      <p>{preview.revision !== revision ? "The schedule changed. Check availability again." :
        preview.earliestPickup === null ? "There is no room during the current shift." :
        preview.feasible ? `Fits in ${preview.batchCount} batch(es). Ready by ${formatTime(preview.earliestPickup)}.` :
        `The deadline is too early. Earliest completion is ${formatTime(preview.earliestPickup)}.`}</p>
      {preview.feasible && <button className="primary" disabled={disabled || working || preview.revision !== revision} onClick={confirm}>{generic ? "Confirm job" : "Confirm order"}</button>}
      {!preview.feasible && preview.earliestPickup !== null && preview.revision === revision &&
        <button className="quiet" disabled={disabled || working} onClick={() => {
          const minute = preview.earliestPickup!;
          setPickup(String(Math.floor(minute / 60)).padStart(2, "0") + ":" + String(minute % 60).padStart(2, "0"));
          clearPreview();
        }}>Use earliest available time</button>}
    </div>}
    {message && <p role="status">{message}</p>}
  </section>;
}
