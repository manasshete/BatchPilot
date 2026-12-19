import json
import os
import sqlite3
from contextlib import closing
from contextvars import ContextVar
from pathlib import Path

from backend.planner import seed_orders, solve

TABLE = os.environ.get("BATCHPILOT_TABLE")
DATABASE = os.environ.get("BATCHPILOT_DB", str(Path(__file__).with_name("local.sqlite3")))
_client = None
workspace_id: ContextVar[str | None] = ContextVar("workspace_id", default=None)


def initial_state():
    orders = seed_orders() if os.environ.get("BATCHPILOT_SEED_DEMO", "true") == "true" else []
    plan, _ = solve(orders, {})
    if plan is None:
        raise RuntimeError("Demo fixture has no initial schedule")
    return dict(orders=orders, plan=plan, outages={}, revision=0, job=None, eventIds=[])


def update(change=None):
    scope = workspace_id.get()
    if scope:
        return update_document(f"workspaces/{scope}", change, empty_workspace)
    if TABLE:
        return update_dynamo(change)
    if os.environ.get("BATCHPILOT_STATE_BACKEND") == "blob":
        return update_blob("state", change, initial_state, create_on_read=True)
    with closing(sqlite3.connect(DATABASE, timeout=10)) as connection, connection:
        connection.execute("CREATE TABLE IF NOT EXISTS kitchen (id INTEGER PRIMARY KEY, payload TEXT)")
        connection.execute("BEGIN IMMEDIATE")
        result = connection.execute("SELECT payload FROM kitchen WHERE id=1").fetchone()
        state = json.loads(result[0]) if result else initial_state()
        if change:
            change(state)
        if change or not result:
            connection.execute("INSERT OR REPLACE INTO kitchen VALUES (1, ?)", (json.dumps(state),))
        return state


def update_dynamo(change, *, key="kitchen", factory=initial_state, persist_initial=True):
    global _client
    if _client is None:
        import boto3

        _client = boto3.client("dynamodb")
    item_key = {"pk": {"S": key}}
    for _ in range(5):
        item = _client.get_item(TableName=TABLE, Key=item_key, ConsistentRead=True).get("Item")
        state = json.loads(item["payload"]["S"]) if item else factory()
        if change:
            change(state)
        payload = json.dumps(state, separators=(",", ":"))
        if (not change and (item or not persist_initial)) or (item and payload == item["payload"]["S"]):
            return state

        version = int(item["version"]["N"]) if item else 0
        replacement = {**item_key, "payload": {"S": payload}, "version": {"N": str(version + 1)}}
        if (key == "kitchen" or key.startswith("workspaces/")) and state.get("job") and state["job"]["status"] == "planning":
            replacement["pendingJob"] = {"S": state["job"]["id"]}
        condition = {"ConditionExpression": "attribute_not_exists(pk)"}
        if item:
            condition = {
                "ConditionExpression": "#v = :expected",
                "ExpressionAttributeNames": {"#v": "version"},
                "ExpressionAttributeValues": {":expected": {"N": str(version)}},
            }
        try:
            _client.put_item(TableName=TABLE, Item=replacement, **condition)
            return state
        except _client.exceptions.ConditionalCheckFailedException:
            continue
    raise StateContention("The kitchen changed repeatedly. Refresh and try again.")


class StateContention(RuntimeError):
    pass


def empty_workspace():
    return dict(orders=[], plan=[], outages={}, revision=0, job=None, eventIds=[], workspace=None)


def update_document(key, change=None, factory=dict):
    if TABLE:
        return update_dynamo(change, key=key, factory=factory, persist_initial=False)
    if os.environ.get("BATCHPILOT_STATE_BACKEND") == "blob":
        return update_blob(key, change, factory)
    with closing(sqlite3.connect(DATABASE, timeout=10)) as connection, connection:
        connection.execute("CREATE TABLE IF NOT EXISTS documents (key TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        connection.execute("BEGIN IMMEDIATE")
        record = connection.execute("SELECT payload FROM documents WHERE key=?", (key,)).fetchone()
        state = json.loads(record[0]) if record else factory()
        if change:
            change(state)
            connection.execute("INSERT OR REPLACE INTO documents VALUES (?, ?)", (key, json.dumps(state)))
        return state


def update_blob(key, change, factory, *, create_on_read=False):
    from vercel.blob import BlobError
    from vercel.blob.sync import get_blob, put_blob, query_blobs

    prefix = f"batchpilot/{key}/"
    for _ in range(5):
        latest = max(query_blobs(prefix=prefix), key=lambda item: item.pathname, default=None)
        if latest:
            current = get_blob(latest.pathname, access="private").body
            state = json.loads(current)
            version = int(latest.pathname.removeprefix(prefix).removesuffix(".json"))
        else:
            current = None
            state = factory()
            version = 0
        if change:
            change(state)
        payload = json.dumps(state, separators=(",", ":")).encode()
        if (not change and (latest or not create_on_read)) or current == payload:
            return state
        pathname = f"{prefix}{version + 1:016d}.json"
        try:
            # Immutable snapshots avoid stale CDN reads. Creating the same next version
            # without overwrite makes one concurrent writer retry on the winner's state.
            put_blob(pathname, payload, access="private", content_type="application/json")
            return state
        except BlobError:
            latest_after_write = next(query_blobs(prefix=pathname), None)
            if not latest_after_write or latest_after_write.pathname != pathname:
                raise
    raise StateContention("The kitchen changed repeatedly. Refresh and try again.")
