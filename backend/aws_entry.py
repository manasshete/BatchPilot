from mangum import Mangum

from backend.aws_workspaces import app
from backend.recovery import recover
from backend.store import workspace_id

api_handler = Mangum(app, lifespan="off")


def recovery_handler(event, context):
    failures = []
    for record in event["Records"]:
        stream = record["dynamodb"]
        new_job = stream.get("NewImage", {}).get("pendingJob", {}).get("S")
        previous_job = stream.get("OldImage", {}).get("pendingJob", {}).get("S")
        if new_job and new_job != previous_job:
            key = stream.get("Keys", {}).get("pk", {}).get("S", "")
            if not (key == "kitchen" or key.startswith("workspaces/")):
                continue
            token = workspace_id.set(key.removeprefix("workspaces/") if key != "kitchen" else None)
            try:
                recover(new_job)
            except Exception:
                failures.append({"itemIdentifier": stream["SequenceNumber"]})
            finally:
                workspace_id.reset(token)
    return {"batchItemFailures": failures}
