"""Cognito-authenticated workspace and team endpoints for API Gateway."""

import logging
import os
import secrets
import time
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.accounts import EMAIL, TOKEN, digest, throttle
from backend.main import app as scheduling, handle_contention
from backend.store import StateContention, update, update_document, workspace_id
from backend.workspaces import PRESETS, TEMPLATE_NAMES, WorkspaceSetup

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_exception_handler(StateContention, handle_contention)
logger = logging.getLogger(__name__)


class InviteRequest(BaseModel):
    email: str = Field(max_length=254)


class InviteAcceptance(BaseModel):
    token: str = Field(min_length=43, max_length=43)


def memberships(subject):
    return update_document(f"memberships/{subject}").get("workspaces", {})


@app.middleware("http")
async def scope_workspace(request: Request, call_next):
    if request.method == "OPTIONS":
        return Response(status_code=204)
    event = request.scope.get("aws.event", {})
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    email = str(claims.get("email", "")).strip().casefold()
    if (claims.get("token_use") != "id" or str(claims.get("email_verified")).lower() != "true"
            or not EMAIL.fullmatch(email)):
        return JSONResponse({"detail": "Sign in with a verified email address."}, 401)
    try:
        subject = str(UUID(claims.get("sub", "")))
    except ValueError:
        return JSONResponse({"detail": "The sign-in session is invalid."}, 401)
    selected = request.headers.get("x-batchpilot-workspace") or subject
    shared = await run_in_threadpool(memberships, subject)
    if selected != subject and selected not in shared:
        return JSONResponse({"detail": "You do not have access to that workspace."}, 403)
    request.state.subject = subject
    request.state.email = email
    request.state.shared = shared
    context = workspace_id.set(selected)
    try:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response
    finally:
        workspace_id.reset(context)


@app.get("/workspace/access")
def workspace_access(request: Request):
    selected = workspace_id.get()
    return {
        "selected": selected, "personal": request.state.subject,
        "shared": request.state.shared, "owner": selected == request.state.subject,
        "setupRequired": not update().get("workspace"),
    }


@app.get("/workspace/templates")
def templates():
    return {key: {"name": TEMPLATE_NAMES[key], **preset} for key, preset in PRESETS.items()}


@app.post("/workspace/setup", status_code=201)
def setup_workspace(body: WorkspaceSetup, request: Request):
    if workspace_id.get() != request.state.subject:
        raise HTTPException(403, "Only the owner can configure this workspace.")

    def setup(state):
        if state.get("workspace"):
            raise HTTPException(409, "This workspace is already set up.")
        state["workspace"] = body.model_dump()
        state["revision"] += 1

    return {"workspace": update(setup)["workspace"]}


def send_invite(email, name, link):
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        boto3.client("sesv2").send_email(
            FromEmailAddress=os.environ["BATCHPILOT_SES_SENDER"],
            Destination={"ToAddresses": [email]},
            Content={"Simple": {
                "Subject": {"Data": "Your BatchPilot workspace invitation", "Charset": "UTF-8"},
                "Body": {"Text": {"Data": (
                    f"You were invited to join {name} on BatchPilot.\n\n"
                    f"Open {link}\n\n"
                    "Sign in or sign up using this email address. The invitation expires in 7 days."
                ), "Charset": "UTF-8"}},
            }},
        )
    except (BotoCoreError, ClientError) as exc:
        logger.warning("SES invitation failed (%s)", type(exc).__name__)
        raise HTTPException(503, "BatchPilot could not send the invitation. Try again shortly.") from None


@app.post("/team/invitations", status_code=202)
def create_invite(body: InviteRequest, request: Request):
    scope = workspace_id.get()
    if scope != request.state.subject:
        raise HTTPException(403, "Only the workspace owner can send invitations.")
    workspace = update().get("workspace")
    if not workspace:
        raise HTTPException(409, "Set up your workspace first.")
    email = body.email.strip().casefold()
    if not EMAIL.fullmatch(email) or email == request.state.email:
        raise HTTPException(422, "Enter a teammate's email address.")
    throttle("team-invites", scope, 20, 3600)
    throttle("team-recipient", email, 5, 3600)
    token = secrets.token_urlsafe(32)
    update_document("invites/" + digest(token), lambda record: record.update(
        workspace=scope, name=workspace["name"], email=email, expires=int(time.time()) + 7 * 86400,
    ))
    link = f"{os.environ['BATCHPILOT_FRONTEND_ORIGIN']}/#invite={token}"
    if not os.environ.get("BATCHPILOT_SES_SENDER"):
        return {"sent": False, "link": link}
    send_invite(email, workspace["name"], link)
    return {"sent": True}


@app.post("/team/accept")
def accept_invite(body: InviteAcceptance, request: Request):
    if not TOKEN.fullmatch(body.token):
        raise HTTPException(404, "This invitation is invalid or expired.")
    subject = request.state.subject

    def claim(record):
        if record.get("expires", 0) <= time.time():
            raise HTTPException(404, "This invitation is invalid or expired.")
        if record["email"] != request.state.email or record.get("claimedBy", subject) != subject:
            raise HTTPException(403, "Sign in with the email address that received the invitation.")
        record["claimedBy"] = subject

    invite = update_document("invites/" + digest(body.token), claim)

    def add(record):
        shared = record.setdefault("workspaces", {})
        shared[invite["workspace"]] = invite["name"]

    update_document(f"memberships/{subject}", add)
    return {"workspace": invite["workspace"]}


app.mount("/", scheduling)
