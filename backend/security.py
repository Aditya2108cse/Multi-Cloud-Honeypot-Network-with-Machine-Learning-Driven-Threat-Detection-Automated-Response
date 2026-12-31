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


def normalize_identifier(username):
    username = username.strip()
    if "@" in username:
        username = username.lower()
        if not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+", username) or len(username) > 254:
            raise ValueError("Invalid email address")
    elif not re.fullmatch(r"[a-zA-Z0-9_.-]{3,64}", username):
        raise ValueError("Invalid username")
    return username


def create_user(username, password, role):
    username = normalize_identifier(username)
    if role not in ROLES:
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
    """Use shared database counters on hosted functions; keep local development throttling."""
    if os.environ.get("VERCEL") and os.environ.get("SENTINEL_DATABASE_URL"):
        window = int(time.time()) // 60 * 60
        # Vercel supplies the client IP header; fall back to the ASGI peer.
        peer = request.headers.get("x-vercel-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "unknown")
        keys = (digest("peer:"+peer), digest("user:"+username.lower()))
        with db() as c:
            c.execute("DELETE FROM login_limits WHERE window_start < ?", (window-120,))
            counts = []
            for key in sorted(keys):
                row = c.execute("""INSERT INTO login_limits(scope,window_start,attempts) VALUES(?,?,1)
                   ON CONFLICT(scope,window_start) DO UPDATE SET attempts=login_limits.attempts+1
                   RETURNING attempts""", (key,window)).fetchone()
                counts.append(row["attempts"])
        if max(counts)>=11:
            raise HTTPException(429,"Too many login attempts; retry shortly")
        return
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
    try:
        username = normalize_identifier(username)
    except ValueError:
        verify_password(password, _dummy)
        raise HTTPException(401, "Invalid username or password")
    with db() as c:
        row = c.execute("SELECT username,password_hash,role FROM users WHERE username=?", (username,)).fetchone()
        valid = verify_password(password, row["password_hash"] if row else _dummy)
        if not valid or row is None:
            raise HTTPException(401, "Invalid username or password")
        token = secrets.token_urlsafe(32)
        expires = int(time.time()) + SESSION_SECONDS
        c.execute("DELETE FROM sessions WHERE expires<=?", (int(time.time()),))
        result = c.execute("INSERT INTO sessions(token_hash,username,expires) SELECT ?,username,? FROM users WHERE username=? AND password_hash=?",
                  (digest(token), expires, username, row["password_hash"]))
        if result.rowcount != 1:
            raise HTTPException(401, "Credentials changed; sign in again")
    return {"access_token":token, "expires_at":expires, "user":{"username":username,"role":row["role"]}}


def logout(token):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token),))


CODE_SECONDS = 15 * 60

def issue_account_code(username, purpose, role="viewer"):
    """Trusted local CLI only. Codes are never sent or issued by a public API."""
    username = normalize_identifier(username)
    if purpose not in ("register", "reset") or role not in ROLES:
        raise ValueError("Invalid purpose or role")
    token = secrets.token_urlsafe(32)
    with db() as c:
        user = c.execute("SELECT username FROM users WHERE username=?", (username,)).fetchone()
        if purpose == "register" and user:
            raise ValueError("Account already exists. Use the reset recovery option.")
        if purpose == "reset" and not user:
            raise ValueError("Account not found. Use an existing username/email or enroll a new account.")
        now = int(time.time())
        c.execute("DELETE FROM account_codes WHERE expires<=?", (now,))
        c.execute("DELETE FROM account_codes WHERE username=? AND purpose=?", (username,purpose))
        c.execute("INSERT INTO account_codes(token_hash,username,purpose,role,expires) VALUES(?,?,?,?,?)",
                  (digest(token),username,purpose,role if purpose=="register" else None,now+CODE_SECONDS))
    return token


def reset_password(username, password):
    """Trusted local CLI escape hatch: preserve role, revoke existing sessions and codes."""
    username = normalize_identifier(username)
    hashed = password_hash(password)
    with db() as c:
        result = c.execute("UPDATE users SET password_hash=? WHERE username=?", (hashed,username))
        if result.rowcount != 1:
            raise ValueError("Account not found")
        c.execute("DELETE FROM sessions WHERE username=?", (username,))
        c.execute("DELETE FROM account_codes WHERE username=?", (username,))


def redeem_account_code(username, purpose, token, password):
    invalid = HTTPException(400, "Invalid or expired authorization code. Request a new code from the authorized local administrator.")
    try:
        username = normalize_identifier(username)
        hashed = password_hash(password)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    now = int(time.time())
    with db() as c:
        row = c.execute("SELECT role FROM account_codes WHERE token_hash=? AND username=? AND purpose=? AND expires>?",
                        (digest(token),username,purpose,now)).fetchone()
        if not row:
            raise invalid
        consumed = c.execute("DELETE FROM account_codes WHERE token_hash=? AND username=? AND purpose=? AND expires>?",
                             (digest(token),username,purpose,now))
        if consumed.rowcount != 1:
            raise invalid
        if purpose == "register":
            result = c.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?) ON CONFLICT(username) DO NOTHING",
                               (username,hashed,row["role"]))
            if result.rowcount != 1:
                raise HTTPException(409,"Account already exists. Use Forgot password instead.")
        elif purpose == "reset":
            result = c.execute("UPDATE users SET password_hash=? WHERE username=?", (hashed,username))
            if result.rowcount != 1:
                raise invalid
            c.execute("DELETE FROM sessions WHERE username=?", (username,))
        else:
            raise invalid
        c.execute("DELETE FROM account_codes WHERE username=?", (username,))
    return {"success":True}
