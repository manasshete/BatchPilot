import os
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from backend.planner import batches, configuration, conflicts, fit_order
from backend.recovery import recover
from backend.store import TABLE, StateContention, initial_state, update, workspace_id


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not TABLE:
        state = update()
        if state["job"] and state["job"]["status"] == "planning":
            recover(state["job"]["id"])
    yield


app = FastAPI(title="BatchPilot", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("BATCHPILOT_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
    allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization"],
)


class Outage(BaseModel):
    oven: str = Field(min_length=1, max_length=48)
    until: int = Field(strict=True, ge=1, le=1439)
    request_id: str = Field(min_length=1, max_length=80)


class OrderDraft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    customer: str = Field(min_length=1, max_length=80)
    product: str = Field(min_length=1, max_length=48)
    quantity: int = Field(strict=True, ge=1, le=108)
    pickup: int = Field(strict=True, ge=1, le=1439)


class ConfirmOrder(OrderDraft):
    revision: int = Field(ge=0)
    request_id: UUID


@app.exception_handler(StateContention)
async def handle_contention(request: Request, error: StateContention):
    return JSONResponse(status_code=409, content={"detail": str(error)})


def visible(state):
    orders = [{key: value for key, value in order.items() if key != "requestId"}
              for order in state["orders"]]
    return {**{key: state[key] for key in ("plan", "outages", "revision", "job")}, "orders": orders, "workspace": state.get("workspace")}


def require_setup(state):
    if workspace_id.get() and not state.get("workspace"):
        raise HTTPException(409, "Finish workspace setup first.")
    return configuration(state)


def validate_order(state, draft):
    config = require_setup(state)
    if draft.get("product") not in config.recipes:
        raise HTTPException(422, "Choose a job type from this workspace.")
    if not config.opens < draft["pickup"] <= config.closes:
        raise HTTPException(422, "The deadline must be during working hours.")
    if conflicts(state["plan"], state["outages"], config):
        raise HTTPException(409, "Resolve the outage in the active schedule before confirming more orders.")
    return config


@app.get("/today")
def today():
    state = update()
    require_setup(state)
    return visible(state)


@app.post("/orders/preview")
def preview_order(draft: OrderDraft):
    state = update()
    config = validate_order(state, draft.model_dump())
    order = {"id": "preview", **draft.model_dump()}
    required = len(batches(order, config))
    if len(state["plan"]) + required > 24:
        raise HTTPException(409, "This kitchen workspace supports up to 24 batches per shift.")
    slots = fit_order(order, state["plan"], state["outages"], config)
    ready = max((row["ready"] for row in slots), default=None)
    return {
        "revision": state["revision"], "batchCount": required, "earliestPickup": ready,
        "feasible": ready is not None and ready <= draft.pickup,
    }


@app.post("/orders")
def confirm_order(order: ConfirmOrder):
    def confirm(state):
        request_id = str(order.request_id)
        draft = order.model_dump(exclude={"revision", "request_id"})
        accepted = next((item for item in state["orders"] if item.get("requestId") == request_id), None)
        if accepted:
            if any(accepted[key] != value for key, value in draft.items()):
                raise HTTPException(409, "This request ID was already used for a different order.")
            return
        if state["revision"] != order.revision:
            raise HTTPException(409, "The kitchen schedule changed. Check availability again.")
        config = validate_order(state, draft)
        entry = {"id": f"BP-{101 + len(state['orders'])}", **draft}
        if len(state["plan"]) + len(batches(entry, config)) > 24:
            raise HTTPException(409, "This kitchen workspace supports up to 24 batches per shift.")
        slots = fit_order(entry, state["plan"], state["outages"], config)
        if not slots or any(row["lateBy"] for row in slots):
            raise HTTPException(409, "This pickup cannot be promised. Check availability for another time.")
        state["orders"].append({**entry, "requestId": request_id})
        state["plan"] = sorted([*state["plan"], *slots], key=lambda row: row["start"])
        state["revision"] += 1
        state["job"] = None

    return visible(update(confirm))


@app.post("/events", status_code=202)
def report_outage(event: Outage, background: BackgroundTasks):
    created = False

    def record(state):
        nonlocal created
        created = False
        config = require_setup(state)
        if event.oven not in config.resources or not config.opens < event.until <= config.closes:
            raise HTTPException(422, "Choose a workspace resource and an outage end within working hours.")
        event_ids = state.setdefault("eventIds", [])
        current = state["job"]
        if event.request_id in event_ids or (current and current["id"] == event.request_id):
            return
        created = True
        state["eventIds"] = [*event_ids[-127:], event.request_id]
        state["revision"] += 1
        state["outages"][event.oven] = event.until
        state["job"] = dict(
            id=event.request_id, revision=state["revision"], status="planning", oven=event.oven,
        )

    state = update(record)
    if not TABLE and created:
        if os.environ.get("BATCHPILOT_STATE_BACKEND") == "blob":
            recover(event.request_id)
            return visible(update())
        background.add_task(recover, event.request_id)
    return visible(state)


@app.post("/proposals/{job_id}/apply")
def apply_proposal(job_id: str):
    def apply(state):
        require_setup(state)
        job = state["job"]
        if job and job["id"] == job_id and job["status"] == "applied":
            return
        if not job or job["id"] != job_id or job["status"] != "ready" or job["revision"] != state["revision"]:
            raise HTTPException(409, "This proposal is no longer current.")
        state["plan"] = job["plan"]
        state["revision"] += 1
        job["status"] = "applied"

    return visible(update(apply))


@app.post("/demo/reset")
def reset_demo():
    if workspace_id.get():
        raise HTTPException(403, "Reset is available only in the demo workspace.")
    if (TABLE or os.environ.get("BATCHPILOT_STATE_BACKEND") == "blob") and os.environ.get("BATCHPILOT_ALLOW_RESET") != "true":
        raise HTTPException(403, "Demo reset is disabled in this deployment.")

    def reset(state):
        revision = state["revision"] + 1
        state.update(initial_state(), revision=revision)

    return visible(update(reset))
