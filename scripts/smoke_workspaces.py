"""Exercise the hosted account API with temporary SQLite data and no external credentials."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient


def main():
    with TemporaryDirectory(prefix="batchpilot-workspaces-") as folder:
        os.environ.update(
            BATCHPILOT_DB=str(Path(folder) / "accounts.sqlite3"),
            BATCHPILOT_SEED_DEMO="true",
        )
        for key in ("ANTHROPIC_API_KEY", "BATCHPILOT_TABLE", "BATCHPILOT_STATE_BACKEND",
                    "BATCHPILOT_LOCAL_MODEL_ID", "BATCHPILOT_BEDROCK_MODEL_ID"):
            os.environ.pop(key, None)
        from backend.hosted import app

        origin = "https://batchpilot.test"

        def browser():
            return TestClient(app, base_url=origin, headers={"Origin": origin})

        def send(client, path, payload, status):
            response = client.post("/api" + path, json=payload)
            assert response.status_code == status, (path, response.status_code, response.text)
            return response.json()

        first, second, legacy = browser(), browser(), browser()
        credentials = {"email": "grocer@example.invalid", "password": "test-password-123"}
        assert first.get("/api/today").status_code == 401
        send(first, "/auth/register", credentials, 201)
        send(second, "/auth/register", {**credentials, "email": "clinic@example.invalid"}, 201)
        send(browser(), "/auth/register", credentials, 409)
        assert first.get("/api/today").status_code == 409
        assert set(first.get("/api/workspace/templates").json()) == {"bakery", "kirana", "clinic", "custom"}

        grocery = {"name": "Corner store", "industry": "kirana", "opens": 540, "closes": 1020,
                   "resources": ["Station A", "Station B"], "jobs": [{"name": "Pack order", "minutes": 30}]}
        clinic = {**grocery, "name": "Clinic operations", "industry": "clinic",
                  "resources": ["Room A", "Room B"], "jobs": [{"name": "Room preparation", "minutes": 20}]}
        send(first, "/workspace/setup", grocery, 201)
        send(second, "/workspace/setup", clinic, 201)
        send(first, "/workspace/setup", clinic, 409)
        assert first.get("/api/today").json()["workspace"]["name"] == grocery["name"]
        assert second.get("/api/today").json()["workspace"]["name"] == clinic["name"]

        job = {"customer": "Ref K1", "product": "Pack order", "quantity": 1, "pickup": 720}
        send(second, "/orders/preview", job, 422)
        preview = send(first, "/orders/preview", job, 200)
        state = send(first, "/orders", {**job, "request_id": str(uuid4()), "revision": preview["revision"]}, 200)
        original = state["plan"][0]
        assert original["start"] == 540
        outage = {"oven": original["oven"], "until": 600, "request_id": str(uuid4())}
        send(second, "/events", outage, 422)
        send(first, "/events", outage, 202)
        proposal = first.get("/api/today").json()["job"]
        assert proposal["status"] == "ready", proposal
        path = "/proposals/" + proposal["id"] + "/apply"
        send(second, path, {}, 409)
        applied = send(first, path, {}, 200)["plan"][0]
        assert applied != original and (applied["oven"] != outage["oven"] or applied["start"] >= outage["until"])
        assert second.get("/api/today").json()["orders"] == []
        send(first, "/demo/reset", {}, 403)

        old_session = first.cookies.get("__Host-batchpilot-account")
        send(first, "/auth/logout", {}, 200)
        assert first.get("/api/today").status_code == 401
        first.cookies.set("__Host-batchpilot-account", old_session)
        assert first.get("/api/today").status_code == 401
        send(first, "/auth/account", {**credentials, "password": "wrong"}, 401)
        send(first, "/auth/account", credentials, 200)
        assert len(first.get("/api/today").json()["orders"]) == 1
        send(legacy, "/auth/login", {"username": "owner", "password": "synthetic-demo-password"}, 404)
        legacy.cookies.set("__Host-batchpilot", "legacy-cookie")
        assert legacy.get("/api/today").status_code == 401
        for _ in range(11):
            send(legacy, "/auth/account", {"email":"limit@example.invalid","password":"wrong"}, 401)
        send(legacy, "/auth/account", {"email":"limit@example.invalid","password":"wrong"}, 401)
        send(legacy, "/auth/account", {"email":"limit@example.invalid","password":"wrong"}, 429)
        assert browser().post("/api/auth/register", json=credentials, headers={"Origin": "https://outside.invalid"}).status_code == 403

    print("PASS: workspace setup, configured hours and resources, recovery isolation, session revocation, throttling, and retirement of shared login.")


if __name__ == "__main__":
    main()

