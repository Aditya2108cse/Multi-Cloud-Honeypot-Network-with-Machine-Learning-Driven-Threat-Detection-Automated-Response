"""Password hashing and revocable opaque sessions. No default credentials."""
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections import OrderedDict
from fastapi import Depends, Header, HTTPException, Request
from .storage import db

ROLES = {"admin", "analyst", "viewer"}
ITERATIONS = 600_000
SESSION_SECONDS = 8 * 3600
_dummy = "pbkdf2_sha256$600000$" + "00" * 16 + "$" + "00" * 32
_attempts = OrderedDict()
_rate_lock = threading.Lock()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password):
    if not 12 <= len(password) <= 256:
        raise ValueError("Password must be 12–256 characters")
    salt = secrets.token_bytes(16)
    result = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${result.hex()}"


def verify_password(password, stored):
    try:
        method, iterations, salt, expected = stored.split("$")
        if method != "pbkdf2_sha256" or int(iterations) != ITERATIONS or len(password) > 256:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations)).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def create_user(username, password, role):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,64}", username) or role not in ROLES:
        raise ValueError("Invalid username or role")
    with db() as c:
        result = c.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?) ON CONFLICT(username) DO NOTHING",
                           (username, password_hash(password), role))
        if result.rowcount != 1:
            raise ValueError("Username already exists")


def bearer(authorization):
    if not authorization or not authorization.startswith("Bearer ") or len(authorization) > 200:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    return authorization[7:]


def session_user(token):
    with db() as c:
        row = c.execute("""SELECT u.username,u.role FROM sessions s JOIN users u ON u.username=s.username
                          WHERE s.token_hash=? AND s.expires>?""", (digest(token), int(time.time()))).fetchone()
    if not row:
        raise HTTPException(401, "Session expired or invalid", headers={"WWW-Authenticate": "Bearer"})
    return dict(row)


def current_user(authorization: str | None = Header(default=None)):
    return session_user(bearer(authorization))


def require_roles(*roles):
    def allowed(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "Insufficient permissions")
        return user
    return allowed


admin = require_roles("admin")
operator = require_roles("admin", "analyst")


def rate_limit(request: Request, username: str):
    """Bounded, process-local login throttling for single-worker development."""
    now = time.monotonic()
    peer = request.client.host if request.client else "unknown"
    with _rate_lock:
        for key in (("peer",peer), ("user",username.lower())):
            times = [t for t in _attempts.get(key, []) if now-t < 60]
            if len(times) >= 10:
                raise HTTPException(429, "Too many login attempts; retry shortly")
            _attempts[key] = times + [now]
            _attempts.move_to_end(key)
        while len(_attempts) > 4096:
            _attempts.popitem(last=False)


def login(username, password):
    with db() as c:
        row = c.execute("SELECT username,password_hash,role FROM users WHERE username=?", (username,)).fetchone()
        valid = verify_password(password, row["password_hash"] if row else _dummy)
        if not valid or row is None:
            raise HTTPException(401, "Invalid username or password")
        token = secrets.token_urlsafe(32)
        expires = int(time.time()) + SESSION_SECONDS
        c.execute("DELETE FROM sessions WHERE expires<=?", (int(time.time()),))
        c.execute("INSERT INTO sessions(token_hash,username,expires) VALUES(?,?,?)",
                  (digest(token), username, expires))
    return {"access_token":token, "expires_at":expires, "user":{"username":username,"role":row["role"]}}


def logout(token):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token),))
