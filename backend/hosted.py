"""Serve the authenticated BatchPilot MVP and its PWA from one origin."""

from ipaddress import ip_address
import os
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import accounts
from backend.main import app as api
from backend.store import StateContention, update, workspace_id
from backend.workspaces import PRESETS, TEMPLATE_NAMES, WorkspaceSetup

LEGACY_COOKIE = "__Host-batchpilot"
ROOT = Path(__file__).resolve().parents[1]
default_static = ROOT / ("web" if (ROOT / "web").is_dir() else "out")
STATIC = Path(os.environ.get("BATCHPILOT_STATIC_DIR", str(default_static)))

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    errors = [{key: issue[key] for key in ("loc", "msg", "type")} for issue in error.errors()]
    return JSONResponse({"detail": errors}, 422)


@app.exception_handler(StateContention)
async def handle_contention(request: Request, error: StateContention):
    return JSONResponse({"detail": "BatchPilot is busy. Try again shortly."}, 503)


def source_ip(request):
    supplied = request.headers.get("x-vercel-forwarded-for", "") if os.environ.get("VERCEL") == "1" else ""
    for candidate in (supplied, request.client.host if request.client else ""):
        try:
            return str(ip_address(candidate.strip()))
        except ValueError:
            continue
    return "unknown"


def loopback_http(request):
    return (os.environ.get("BATCHPILOT_LOOPBACK_HTTP") == "true"
            and request.url.hostname in {"localhost", "127.0.0.1"}
            and request.client is not None and request.client.host in {"127.0.0.1", "::1", "testclient"})


def account_cookie(request):
    return "batchpilot-dev-account" if loopback_http(request) else "__Host-batchpilot-account"


@app.middleware("http")
async def protect_api(request, call_next):
    path = request.url.path
    if not path.startswith("/api/"):
        return await call_next(request)
    if request.method not in ("GET", "HEAD"):
        try:
            origin = urlsplit(request.headers.get("origin", ""))
        except ValueError:
            return JSONResponse({"detail": "Invalid request origin."}, 403)
        schemes = {"https", "http"} if loopback_http(request) else {"https"}
        if origin.scheme not in schemes or origin.netloc != request.headers.get("host"):
            return JSONResponse({"detail": "The request must come from BatchPilot."}, 403)
    if path.rstrip("/") == "/api/auth/login":
        return JSONResponse({"detail": "This sign-in endpoint has been retired."}, 404,
                            headers={"Cache-Control": "no-store"})
    public = {"/api/auth/session", "/api/auth/logout", "/api/auth/register", "/api/auth/account"}
    scope = await run_in_threadpool(accounts.session_workspace, request.cookies.get(account_cookie(request), ""))
    request.state.authenticated = bool(scope)
    if path not in public and not scope:
        return JSONResponse({"detail": "Sign in to BatchPilot."}, 401, headers={"Cache-Control": "no-store"})
    context = workspace_id.set(scope)
    try:
        response = await call_next(request)
    finally:
        workspace_id.reset(context)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/auth/session")
def current_session(request: Request):
    return {"authenticated": request.state.authenticated,
            "registrationEnabled": True,
            "setupRequired": bool(workspace_id.get() and not update().get("workspace"))}


def save_account_login(request, response, scope):
    response.delete_cookie(LEGACY_COOKIE, secure=True, httponly=True, samesite="strict", path="/")
    response.set_cookie(account_cookie(request), accounts.create_session(scope), max_age=accounts.SESSION_TTL,
                        secure=not loopback_http(request), httponly=True, samesite="strict", path="/")


@app.post("/api/auth/register", status_code=201)
def register(body: accounts.AccountCredentials, request: Request, response: Response):
    accounts.throttle("signup-ip", source_ip(request), 12, 3600)
    save_account_login(request, response, accounts.register(body))
    return {"authenticated": True, "setupRequired": True}


@app.post("/api/auth/account")
def account_login(body: accounts.AccountCredentials, request: Request, response: Response):
    accounts.throttle("login-ip", source_ip(request), 30, 600)
    accounts.throttle("login-account", body.email.strip().casefold(), 12, 600)
    scope = accounts.authenticate(body)
    save_account_login(request, response, scope)
    token = workspace_id.set(scope)
    try:
        return {"authenticated": True, "setupRequired": not update().get("workspace")}
    finally:
        workspace_id.reset(token)


@app.get("/api/workspace/templates")
def templates():
    return {key: {"name": TEMPLATE_NAMES[key], **preset} for key, preset in PRESETS.items()}


@app.post("/api/workspace/setup", status_code=201)
def setup_workspace(body: WorkspaceSetup):
    if not workspace_id.get():
        raise HTTPException(403, "A personal account is required to set up a workspace.")

    def setup(state):
        if state.get("workspace"):
            raise HTTPException(409, "This workspace is already set up.")
        state["workspace"] = body.model_dump()
        state["revision"] += 1

    return {"workspace": update(setup)["workspace"]}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    cookie = account_cookie(request)
    accounts.revoke_session(request.cookies.get(cookie, ""))
    response.delete_cookie(cookie, secure=not loopback_http(request), httponly=True, samesite="strict", path="/")
    response.delete_cookie(LEGACY_COOKIE, secure=True, httponly=True, samesite="strict", path="/")
    return {"authenticated": False}


app.mount("/api", api)
app.mount("/", StaticFiles(directory=STATIC, html=True))
