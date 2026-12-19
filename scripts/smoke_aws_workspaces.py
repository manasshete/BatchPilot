"""Exercise workspace isolation and invitations with API Gateway claims and a DynamoDB test double."""

from copy import deepcopy
import os
import time
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend import store
from backend.accounts import digest
from backend.aws_entry import recovery_handler
from backend.aws_workspaces import app


class DynamoMemory:
    class ConditionalCheckFailedException(Exception):
        pass

    exceptions = SimpleNamespace(ConditionalCheckFailedException=ConditionalCheckFailedException)

    def __init__(self):
        self.items = {}

    def get_item(self, *, Key, **kwargs):
        return {"Item": deepcopy(self.items.get(Key["pk"]["S"]))}

    def put_item(self, *, Item, ConditionExpression, **kwargs):
        key = Item["pk"]["S"]
        previous = self.items.get(key)
        if ConditionExpression == "attribute_not_exists(pk)":
            if previous:
                raise self.ConditionalCheckFailedException()
        elif not previous or previous["version"] != kwargs["ExpressionAttributeValues"][":expected"]:
            raise self.ConditionalCheckFailedException()
        self.items[key] = deepcopy(Item)


def client_for(claims):
    async def api_gateway(scope, receive, send):
        if scope["type"] == "http":
            scope["aws.event"] = {"requestContext": {"authorizer": {"jwt": {"claims": claims}}}}
        await app(scope, receive, send)

    return TestClient(api_gateway)


def claims(subject, email, verified=True, token_use="id"):
    return {"sub": subject, "email": email, "email_verified": str(verified).lower(), "token_use": token_use}


def main():
    owner = str(uuid4())
    teammate = str(uuid4())
    outsider = str(uuid4())
    email = "teammate@example.invalid"
    owner_client = client_for(claims(owner, "owner@example.invalid"))
    team_client = client_for(claims(teammate, email))
    outsider_client = client_for(claims(outsider, "outsider@example.invalid"))
    unverified_client = client_for(claims(teammate, email, verified=False))
    wrong_token_client = client_for(claims(teammate, email, token_use="access"))
    shared = {"X-BatchPilot-Workspace": owner}
    db = DynamoMemory()

    with patch.dict(os.environ, {"BATCHPILOT_FRONTEND_ORIGIN": "https://batchpilot.example.invalid",
                                 "BATCHPILOT_SES_SENDER": ""}), \
            patch.object(store, "TABLE", "test"), patch.object(store, "_client", db), \
            patch("backend.main.TABLE", "test"), patch("backend.aws_workspaces.send_invite") as delivery:
        assert TestClient(app).get("/workspace/access").status_code == 401
        assert TestClient(app).options("/workspace/access").status_code == 204
        assert unverified_client.get("/workspace/access").status_code == 401
        assert wrong_token_client.get("/workspace/access").status_code == 401
        assert owner_client.get("/workspace/access").json()["setupRequired"]
        assert set(owner_client.get("/workspace/templates").json()) == {"bakery", "kirana", "clinic", "custom"}

        setup = {
            "name": "Test Kirana", "industry": "kirana", "opens": 540, "closes": 1020,
            "resources": ["Station A", "Station B"], "jobs": [{"name": "Pack", "minutes": 30}],
        }
        assert owner_client.post("/workspace/setup", json=setup).status_code == 201
        assert team_client.get("/today", headers=shared).status_code == 403
        issued = owner_client.post("/team/invitations", json={"email": email})
        assert issued.status_code == 202 and issued.json()["sent"] is False
        token = issued.json()["link"].split("#invite=")[1]
        delivery.assert_not_called()
        with patch.dict(os.environ, {"BATCHPILOT_SES_SENDER": "sender@example.invalid"}):
            automatic = owner_client.post("/team/invitations", json={"email": email})
        assert automatic.status_code == 202 and automatic.json() == {"sent": True}
        recipient, name, email_link = delivery.call_args.args
        assert (recipient, name) == (email, setup["name"])
        assert email_link.startswith("https://batchpilot.example.invalid/#invite=")
        assert not any(token in key for key in db.items)
        assert outsider_client.post("/team/accept", json={"token": token}).status_code == 403
        assert team_client.post("/team/accept", json={"token": token}).json()["workspace"] == owner
        assert team_client.post("/team/accept", json={"token": token}).status_code == 200
        assert client_for(claims(str(uuid4()), email)).post("/team/accept", json={"token": token}).status_code == 403
        assert team_client.get("/workspace/access").json()["shared"] == {owner: setup["name"]}
        assert team_client.get("/today", headers=shared).json()["workspace"]["name"] == setup["name"]
        assert team_client.post("/workspace/setup", headers=shared, json=setup).status_code == 403
        assert team_client.post("/team/invitations", headers=shared, json={"email": "another@example.invalid"}).status_code == 403
        assert outsider_client.get("/today", headers=shared).status_code == 403
        store.update_document("invites/" + digest(token), lambda data: data.update(expires=int(time.time()) - 1))
        assert team_client.post("/team/accept", json={"token": token}).status_code == 404

        draft = {"customer": "Synthetic booking", "product": "Pack", "quantity": 1, "pickup": 575}
        preview = team_client.post("/orders/preview", headers=shared, json=draft).json()
        confirm = team_client.post("/orders", headers=shared, json={
            **draft, "revision": preview["revision"], "request_id": str(uuid4()),
        })
        assert confirm.status_code == 200, confirm.text
        resource = confirm.json()["plan"][0]["oven"]
        assert owner_client.get("/today").json()["orders"][0]["customer"] == draft["customer"]
        outage = owner_client.post("/events", json={"oven": resource, "until": 600, "request_id": str(uuid4())})
        assert outage.status_code == 202 and outage.json()["job"]["status"] == "planning"
        item = db.items[f"workspaces/{owner}"]
        assert recovery_handler({"Records": [{"dynamodb": {
            "Keys": {"pk": item["pk"]}, "NewImage": item, "SequenceNumber": "1",
        }}]}, None) == {"batchItemFailures": []}
        job = owner_client.get("/today").json()["job"]
        assert job["status"] == "ready" and job["plan"][0]["oven"] != resource
        assert "kitchen" not in db.items
    print("PASS: verified Cognito claims, private workspaces, email-bound invitations, team access, and scoped DynamoDB recovery.")


if __name__ == "__main__":
    main()
