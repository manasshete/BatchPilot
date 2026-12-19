"""Run one recovery proposal against live Bedrock using synthetic orders."""

import argparse
import json
import os

from backend.planner import conflicts
from backend.recovery import run_planner
from backend.store import initial_state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="batchpilot")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--model", default="amazon.nova-lite-v1:0")
    args = parser.parse_args()
    os.environ.update(
        AWS_PROFILE=args.profile,
        BATCHPILOT_BEDROCK_REGION=args.region,
        BATCHPILOT_BEDROCK_MODEL_ID=args.model,
        BATCHPILOT_SEED_DEMO="true",
    )

    state = initial_state()
    state["outages"] = {"Oven 2": 16 * 60}
    result = run_planner(state)
    print(json.dumps({
        "mode": result["mode"], "solverStatus": result["solverStatus"],
        "metrics": result["metrics"], "trace": result["trace"],
    }, indent=2))
    if result["mode"] != "bedrock":
        parser.exit(1, "Live Bedrock was not verified. Check the profile, model access, and region.\n")
    if result["plan"] is None or conflicts(result["plan"], state["outages"]):
        parser.exit(1, "The recovery plan did not pass the outage constraints.\n")


if __name__ == "__main__":
    main()
