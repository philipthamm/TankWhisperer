import hmac
import json
import secrets
import time
from functools import wraps
from threading import Lock

from flask import current_app, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .config import atomic_json


def provision(path):
    if path.exists():
        return None
    password = secrets.token_urlsafe(21)
    atomic_json(
        path,
        {
            "password_hash": generate_password_hash(password),
            "session_secret": secrets.token_hex(32),
            "read_token": secrets.token_urlsafe(32),
        },
    )
    return password


def credentials(path):
    result = json.loads(path.read_text())
    if not all(
        isinstance(result.get(key), str) and result[key]
        for key in ("password_hash", "session_secret", "read_token")
    ):
        raise ValueError("Invalid credentials file.")
    return result


def error(status, code, message, field=None):
    value = {"code": code, "message": message}
    if field:
        value["field"] = field
    return {"error": value}, status


def admin():
    return session.get("admin") is True


def allowed_settings():
    return admin() or current_app.config["PASSWORDLESS_SETTINGS"]


def allowed_read():
    config, _ = current_app.extensions["monitor"].settings()
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    return (
        admin()
        or config["access"]["lan_read"]
        or current_app.extensions["demo"]
        or (
            scheme.lower() == "bearer"
            and hmac.compare_digest(
                token.encode(), current_app.config["READ_TOKEN"].encode()
            )
        )
    )


def csrf():
    expected = session.get("csrf", "")
    supplied = request.headers.get("X-CSRF-Token") or request.form.get("csrf", "")
    origin = request.headers.get("Origin")
    return (
        bool(expected)
        and hmac.compare_digest(expected.encode(), supplied.encode())
        and (origin is None or origin == request.host_url.rstrip("/"))
        and request.headers.get("Sec-Fetch-Site") != "cross-site"
    )


def protected(allowed=admin):
    def decorate(handler):
        @wraps(handler)
        def wrapper(*args, **kwargs):
            if not allowed():
                return error(401, "unauthorized", "Authentication is required.")
            if request.method not in ("GET", "HEAD") and not csrf():
                return error(403, "csrf", "The form token is missing or invalid.")
            return handler(*args, **kwargs)

        return wrapper

    return decorate


class LoginLimiter:
    def __init__(self):
        self.attempts = []
        self.lock = Lock()

    def check(self, password):
        with self.lock:
            now = time.monotonic()
            self.attempts = [at for at in self.attempts if now - at < 60]
            if len(self.attempts) >= 8:
                return None
            if check_password_hash(current_app.config["PASSWORD_HASH"], password):
                self.attempts.clear()
                return True
            self.attempts.append(now)
            return False
