import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import HTTPException, Request, Response

SESSION_COOKIE = "gophers_session"
SESSION_MAX_AGE = 60 * 60 * 24 * 14


def _secret_key() -> bytes:
    key = os.getenv("GOPHERS_SECRET_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="Authentication is not configured. Set GOPHERS_SECRET_KEY in backend/.env.",
        )
    return key.encode("utf-8")


def ensure_auth_configured() -> None:
    _secret_key()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, salt_hex, digest_hex = password_hash.split("$", 2)
        if algorithm != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return hmac.compare_digest(actual, expected)


def create_session_token(driver_id: int) -> str:
    payload = json.dumps(
        {"sub": driver_id, "exp": int(time.time()) + SESSION_MAX_AGE},
        separators=(",", ":"),
    ).encode("utf-8")
    encoded_payload = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature = hmac.new(_secret_key(), encoded_payload, hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=")
    return f"{encoded_payload.decode('ascii')}.{encoded_signature.decode('ascii')}"


def get_session_driver_id(request: Request) -> int:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        signature = base64.urlsafe_b64decode(encoded_signature + "=" * (-len(encoded_signature) % 4))
        expected = hmac.new(_secret_key(), encoded_payload.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid token signature.")
        payload_bytes = base64.urlsafe_b64decode(encoded_payload + "=" * (-len(encoded_payload) % 4))
        payload = json.loads(payload_bytes)
        driver_id = payload["sub"]
        expires_at = payload["exp"]
        if not isinstance(driver_id, int) or not isinstance(expires_at, int) or expires_at <= time.time():
            raise ValueError("Expired or invalid token.")
        return driver_id
    except (ValueError, TypeError, KeyError, binascii.Error, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")


def set_session_cookie(response: Response, request: Request, driver_id: int) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=create_session_token(driver_id),
        max_age=SESSION_MAX_AGE,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/api",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/api", httponly=True, samesite="lax")
