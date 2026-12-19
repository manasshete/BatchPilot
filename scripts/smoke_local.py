"""Exercise an outage through the BatchPilot API using an isolated demo database."""

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import httpx


def available_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_for(check, seconds=50):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        answer = check()
        if answer:
            return answer
        time.sleep(0.35)
    raise AssertionError("Timed out waiting for BatchPilot.")


def test_recovery(client, provider):
    def call(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()

    def ready():
        try:
            return call("GET", "/today")
        except httpx.TransportError:
            return None

    initial = wait_for(ready, seconds=30)
    assert len(initial["orders"]) == 12, "The demo fixture did not load."
    outage = {"oven": "Oven 2", "until": 14 * 60, "request_id": str(uuid4())}
    queued = call("POST", "/events", json=outage)
    assert queued["job"]["status"] == "planning"
    assert queued["plan"] == initial["plan"], "Reporting an outage changed the active plan."

    def proposal():
        state = call("GET", "/today")
        return state if state["job"]["status"] != "planning" else None

    proposed = wait_for(proposal, seconds=90)
    job = proposed["job"]
    print(json.dumps({key: job.get(key) for key in ("status", "mode", "solverStatus", "metrics", "trace")}, indent=2))
    assert job["status"] == "ready" and job["mode"] == provider, f"The {provider} model did not produce the proposal."
    assert any("Inspected" in entry for entry in job["trace"]), "The model skipped outage inspection."
    assert any("constraint solver" in entry for entry in job["trace"]), "The model did not call the solver."
    assert job["metrics"]["late"] < job["metrics"]["atRisk"], "The demo recovery did not reduce the number of late orders."
    assert proposed["plan"] == initial["plan"], "The proposal changed the active plan before approval."
    assert job["plan"] != initial["plan"], "Recovery did not change any oven bookings."

    applied = call("POST", f"/proposals/{job['id']}/apply")
    assert applied["plan"] == job["plan"] == call("GET", "/today")["plan"]
    assert applied["job"]["status"] == "applied"
    assert all(row["start"] >= outage["until"] for row in applied["plan"] if row["oven"] == outage["oven"])
    ovens = {row["oven"] for row in applied["plan"]}
    for oven in ovens:
        slots = sorted((row["start"], row["end"]) for row in applied["plan"] if row["oven"] == oven)
        assert all(left[1] <= right[0] for left, right in zip(slots, slots[1:])), "Overlapping oven slots."
    print(f"PASS: Strands + {provider} tool calls, approval, persisted plan, and outage constraints.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["local", "claude"], default="local")
    parser.add_argument("--model")
    parser.add_argument("--url", default="http://127.0.0.1:8081/v1")
    args = parser.parse_args()
    if args.provider == "claude" and not os.environ.get("ANTHROPIC_API_KEY"):
        parser.error("Set ANTHROPIC_API_KEY before verifying Claude.")
    port = available_port()
    with TemporaryDirectory(prefix="batchpilot-smoke-") as directory:
        env = dict(os.environ, BATCHPILOT_DB=str(Path(directory) / "demo.sqlite3"),
                   BATCHPILOT_SEED_DEMO="true", BATCHPILOT_LOCAL_MODEL_ID=args.model or "qwen3-1.7b",
                   BATCHPILOT_LOCAL_MODEL_URL=args.url)
        env.pop("BATCHPILOT_TABLE", None)
        env.pop("BATCHPILOT_BEDROCK_MODEL_ID", None)
        if args.provider == "claude":
            env.pop("BATCHPILOT_LOCAL_MODEL_ID", None)
            if args.model:
                env["BATCHPILOT_CLAUDE_MODEL_ID"] = args.model
        else:
            env.pop("ANTHROPIC_API_KEY", None)
        with open(Path(directory) / "api.log", "w+", encoding="utf-8") as log:
            server = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)],
                env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10, trust_env=False) as client:
                    test_recovery(client, args.provider)
            except Exception:
                log.seek(0)
                print(log.read(), file=sys.stderr)
                raise
            finally:
                server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    main()
