import json
import logging
import os
from urllib.parse import urlsplit

from backend.planner import compare, configuration, conflicts, solve
from backend.store import update

logger = logging.getLogger(__name__)


def run_planner(state):
    config = configuration(state)
    affected = conflicts(state["plan"], state["outages"], config)
    result = {}
    trace = []

    def inspect():
        trace.append("Inspected outage windows and affected bookings.")
        return {
            "outageEndTimes": sorted(state["outages"].values()),
            "resourceCount": len(config.resources),
            "affectedOrders": len(affected),
        }

    def compute():
        if not result:
            plan, status = solve(state["orders"], state["outages"], state["plan"], config)
            result.update(
                plan=plan, solverStatus=status,
                metrics=compare(state["plan"], plan, state["outages"], config) if plan is not None else None,
            )
            trace.append(f"Ran the constraint solver. Result: {status.lower()}.")
        return {key: result[key] for key in ("solverStatus", "metrics")}

    claude_key = os.environ.get("ANTHROPIC_API_KEY")
    claude_model = os.environ.get("BATCHPILOT_CLAUDE_MODEL_ID") or "claude-haiku-5-5"
    local_model = os.environ.get("BATCHPILOT_LOCAL_MODEL_ID")
    bedrock_model = os.environ.get("BATCHPILOT_BEDROCK_MODEL_ID")
    mode = "solver"
    if claude_key or local_model or bedrock_model:
        provider = "Claude" if claude_key else "Local model" if local_model else "Bedrock"
        try:
            if claude_key:
                invoke_claude_agent(claude_model, claude_key, inspect, compute)
                mode = "claude"
            elif local_model:
                invoke_local_agent(local_model, inspect, compute)
                mode = "local"
            else:
                invoke_agent(bedrock_model, inspect, compute)
                mode = "bedrock"
            if not result:
                raise RuntimeError("The model did not call the scheduling tool.")
        except Exception as error:
            logger.warning("%s recovery fell back to the solver (%s)", provider, type(error).__name__)
            trace.append(f"{provider} did not complete the workflow. Used the deterministic scheduler.")
            mode = "fallback"
    if not result:
        inspect()
        compute()
    return dict(**result, affected=affected, mode=mode, trace=trace[:12])


def invoke_claude_agent(model_id, api_key, inspect, compute):
    from strands.models.anthropic import AnthropicModel

    client_args = {
        "api_key": api_key,
        "base_url": "https://api.anthropic.com",
        "timeout": 25,
        "max_retries": 0,
    }
    workspace = os.environ.get("ANTHROPIC_WORKSPACE_ID")
    if workspace:
        client_args["default_headers"] = {"anthropic-workspace-id": workspace}
    params = None
    if model_id == "claude-haiku-5-5":
        # Recovery uses two small tool calls and a short status line.
        params = {"thinking": {"type": "disabled"}, "output_config": {"effort": "low"}}
    model = AnthropicModel(client_args=client_args, model_id=model_id, max_tokens=768, params=params)
    invoke_recovery_tools(model, inspect, compute)


def invoke_agent(model_id, inspect, compute):
    from botocore.config import Config
    from strands.models import BedrockModel

    model = BedrockModel(
        model_id=model_id,
        region_name=os.environ.get("BATCHPILOT_BEDROCK_REGION") or os.environ.get("AWS_REGION"),
        streaming=False,
        max_tokens=450,
        boto_client_config=Config(connect_timeout=3, read_timeout=10, retries={"total_max_attempts": 1}),
    )
    invoke_recovery_tools(model, inspect, compute)


def invoke_local_agent(model_id, inspect, compute):
    from strands.models.openai import OpenAIModel

    base_url = os.environ.get("BATCHPILOT_LOCAL_MODEL_URL", "http://127.0.0.1:8081/v1")
    endpoint = urlsplit(base_url)
    if (endpoint.scheme != "http" or endpoint.hostname not in {"127.0.0.1", "::1", "localhost"}
            or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment):
        raise ValueError("The local model URL must use a loopback HTTP address.")
    model = OpenAIModel(
        client_args={"base_url": base_url, "api_key": "local", "timeout": 35, "max_retries": 0},
        model_id=model_id,
        stream=False,
        params={"temperature": 0.2, "max_tokens": 200},
    )
    invoke_recovery_tools(model, inspect, compute)


def invoke_recovery_tools(model, inspect, compute):
    from strands import Agent, tool

    @tool
    def inspect_outage() -> str:
        """Inspect equipment outage windows and count the affected orders."""
        return json.dumps(inspect())

    @tool
    def solve_schedule() -> str:
        """Calculate a replacement schedule and return validated impact metrics."""
        return json.dumps(compute())

    agent = Agent(
        model=model, tools=[inspect_outage, solve_schedule], callback_handler=None,
        system_prompt=(
            "You coordinate workspace resource outage recovery. Inspect the outage and then call solve_schedule "
            "to produce a recovery proposal. Call each tool once, in separate turns if needed. "
            "After solving, finish with one short sentence. The owner controls applying the plan."
        ),
    )
    agent("Prepare a recovery proposal for the reported equipment outage.", limits={"turns": 4})


def recover(job_id):
    state = update()
    job = state["job"]
    if not job or job["id"] != job_id or job["status"] != "planning":
        return
    try:
        result = run_planner(state)
    except Exception:
        logger.exception("Recovery failed for job %s", job_id)
        result = {"plan": None, "solverStatus": "ERROR", "metrics": None,
                  "affected": conflicts(state["plan"], state["outages"], configuration(state)),
                  "trace": ["The scheduling workflow failed."], "mode": "error"}

    def finish(latest):
        current = latest["job"]
        if (current and current["id"] == job_id and current["status"] == "planning"
                and latest["revision"] == job["revision"]):
            current.update(**result, status="ready" if result["plan"] is not None else "failed")

    update(finish)
