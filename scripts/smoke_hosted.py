"""Smoke-test deployed public onboarding with two synthetic accounts."""

import argparse
import secrets
from uuid import uuid4

import httpx


def check(origin, provider):
    origin = origin.rstrip("/")
    options = {"base_url": origin, "timeout": 110, "headers": {"Origin": origin},
               "limits": httpx.Limits(max_keepalive_connections=0)}

    def send(client, path, data, expected=200):
        response = client.post("/api" + path, json=data)
        assert response.status_code == expected, (path, response.status_code, response.text[:500])
        return response.json()

    def get(client, path):
        for attempt in range(3):
            try:
                return client.get(path)
            except httpx.ReadError:
                if attempt == 2:
                    raise

    with httpx.Client(**options) as first, httpx.Client(**options) as second:
        landing = get(first, "/")
        landing.raise_for_status()
        assert "BatchPilot" in landing.text and "Demo owner sign-in" not in landing.text
        assert get(first, "/api/auth/session").json() == {
            "authenticated": False, "registrationEnabled": True, "setupRequired": False,
        }
        send(first, "/auth/login", {"username": "owner", "password": "retired"}, 404)
        suffix = uuid4().hex[:10]
        credentials = {"email": f"smoke-kirana-{suffix}@example.invalid", "password": secrets.token_urlsafe(24)}
        second_credentials = {"email": f"smoke-clinic-{suffix}@example.invalid", "password": secrets.token_urlsafe(24)}
        for client, data in ((first, credentials), (second, second_credentials)):
            signup = send(client, "/auth/register", data, 201)
            assert signup["setupRequired"] and "__Host-batchpilot-account" in client.cookies
            assert get(client, "/api/today").status_code == 409
        assert set(get(first, "/api/workspace/templates").json()) == {"bakery", "kirana", "clinic", "custom"}
        common = {"opens": 540, "closes": 1020}
        send(first, "/workspace/setup", {**common, "name": "Kirana verification", "industry": "kirana",
                                         "resources": ["Station A", "Station B"],
                                         "jobs": [{"name": "Pack order", "minutes": 30}]}, 201)
        send(second, "/workspace/setup", {**common, "name": "Clinic operations verification", "industry": "clinic",
                                          "resources": ["Room A", "Room B"],
                                          "jobs": [{"name": "Room preparation", "minutes": 20}]}, 201)
        print("PASS: Public signup, all four templates, setup for two accounts, and shared login removed.", flush=True)

        draft = {"customer": "Synthetic verification", "product": "Pack order", "quantity": 1, "pickup": 555 + 20}
        availability = send(first, "/orders/preview", draft)
        assert availability["feasible"]
        active = send(first, "/orders", {**draft, "revision": availability["revision"], "request_id": str(uuid4())})
        assert get(second, "/api/today").json()["orders"] == []
        resource = active["plan"][0]["oven"]
        event = {"oven": resource, "until": 600, "request_id": str(uuid4())}
        proposal = send(first, "/events", event, 202)["job"]
        assert proposal["status"] == "ready", proposal.get("trace")
        if provider:
            assert proposal["mode"] == provider, proposal.get("trace")
        path = "/proposals/" + proposal["id"] + "/apply"
        send(second, path, {}, 409)
        accepted = send(first, path, {})
        assert accepted["plan"][0]["oven"] != resource
        assert get(first, "/api/today").json()["plan"] == accepted["plan"]
        assert get(second, "/api/today").json()["job"] is None
        send(first, "/auth/logout", {})
        assert get(first, "/api/today").status_code == 401
        send(first, "/auth/account", credentials)
        assert get(first, "/api/today").json()["workspace"]["industry"] == "kirana"
        print(f"PASS: Private order data, recovery approval, sign-out and return login. Provider: {proposal['mode']}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site")
    parser.add_argument("--provider", choices=["claude", "solver"])
    options = parser.parse_args()
    check(options.site, options.provider)


if __name__ == "__main__":
    main()
