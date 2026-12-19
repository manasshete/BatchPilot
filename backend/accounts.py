"""Self-serve accounts and revocable workspace sessions."""

import hashlib
import hmac
import re
import secrets
import time
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field

from backend.store import update_document

SESSION_TTL = 2 * 60 * 60
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


class AccountCredentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def hash_password(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256 * 1024**2)


def account_path(email):
    return "accounts/" + digest(email.strip().casefold())


def throttle(action, identifier, limit, interval):
    now = int(time.time())
    window = now // interval
    key = f"throttle/{action}/{digest(identifier)}/{window}"

    def count(record):
        used = record.get("attempts", 0)
        if used >= limit:
            raise HTTPException(
                429, "Too many attempts. Try again in a few minutes.",
                headers={"Retry-After": str(interval - now % interval)},
            )
        record["attempts"] = used + 1

    update_document(key, count)


def register(body):
    email = body.email.strip().casefold()
    if not EMAIL.fullmatch(email) or len(body.password) < 12:
        raise HTTPException(422, "Enter an email address and a password with at least 12 characters.")
    salt = secrets.token_bytes(16)
    password_hash = hash_password(body.password, salt).hex()

    def create(record):
        if record:
            raise HTTPException(409, "This account already exists. Sign in to continue.")
        record.update(workspace=uuid4().hex, salt=salt.hex(), password=password_hash)

    return update_document(account_path(email), create)["workspace"]


def authenticate(body):
    record = update_document(account_path(body.email))
    salt = bytes.fromhex(record["salt"]) if record else b"\0" * 16
    actual = hash_password(body.password, salt)
    expected = bytes.fromhex(record["password"]) if record else b"\0" * 64
    if not hmac.compare_digest(actual, expected) or not record:
        raise HTTPException(401, "Incorrect email or password.")
    return record["workspace"]


def create_session(workspace):
    token = secrets.token_urlsafe(32)
    update_document("sessions/" + digest(token),
                    lambda record: record.update(workspace=workspace, expires=int(time.time()) + SESSION_TTL))
    return token


def session_workspace(token):
    if not TOKEN.fullmatch(token):
        return None
    record = update_document("sessions/" + digest(token))
    if record.get("expires", 0) > time.time():
        return record["workspace"]
    return None


def revoke_session(token):
    if TOKEN.fullmatch(token) and session_workspace(token):
        update_document("sessions/" + digest(token), lambda record: record.update(expires=0))

