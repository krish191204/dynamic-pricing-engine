"""Sign-in gate.

Supabase Auth when SUPABASE_URL and a publishable key are set.
Otherwise the course username SE123, so a machine without those
variables still opens the page (C4) and pytest never calls the network.

The publishable key is sent only as the Auth ``apikey`` header.
The service-role key is never read. Tokens stay in an httpOnly cookie.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import certifi

LOGIN_USER = "SE123"
LOGIN_PASS = "SE123"
DEVELOPER_USER = "developer"
DEVELOPER_PASS = "SE123"
COOKIE = "session"
COURSE_MAX_AGE = 14 * 24 * 3600
ACCOUNTS_FILE = Path(__file__).resolve().parents[1] / "data" / "shop_accounts.json"
_USER_CACHE: dict[str, float] = {}
_EMAIL_CACHE: dict[str, str] = {}


def load_dotenv(root: Path) -> None:
    """Read .env into the environment. Does not override variables already set."""
    if "pytest" in sys.modules:
        return
    path = root / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        if name and name not in os.environ:
            os.environ[name] = value


def configured() -> bool:
    return bool(_url() and _key())


def course_token() -> str:
    return _signed_token(b"ok")


def developer_token() -> str:
    return _signed_token(b"developer")


def _signed_token(label: bytes) -> str:
    secret = os.environ.get("SESSION_SECRET", "").encode() or _process_secret()
    return hmac.new(secret, label, hashlib.sha256).hexdigest()


def sign_in(account: str, password: str) -> tuple[str | None, int, str]:
    """Return (token, max_age_seconds, error). Error is empty on success."""
    if not configured():
        name = account.strip()
        shop = secrets.compare_digest(name, LOGIN_USER) and secrets.compare_digest(password, LOGIN_PASS)
        developer = secrets.compare_digest(name, DEVELOPER_USER) and secrets.compare_digest(password, DEVELOPER_PASS)
        if shop:
            return course_token(), COURSE_MAX_AGE, ""
        if developer:
            return developer_token(), COURSE_MAX_AGE, ""
        if _registered_password_matches(name, password):
            return course_token(), COURSE_MAX_AGE, ""
        return None, 0, "Username or password is wrong."

    status, payload = exchange(
        "POST",
        "/token?grant_type=password",
        {"email": account.strip(), "password": password},
    )
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if status == 200 and token:
        _remember_email(str(token), payload)
        return str(token), int(payload.get("expires_in") or 3600), ""
    if status == 0:
        return None, 0, "The account service did not answer. Try again."
    return None, 0, _plain(payload, "Email or password is wrong.")


def register(username: str, password: str, confirm: str) -> str:
    """Save a shop username. Empty string means it worked. Never the developer."""
    name = username.strip().lower()
    if not name:
        return "Choose a username."
    if name in {LOGIN_USER.lower(), DEVELOPER_USER.lower()}:
        return "That username is taken."
    if len(password) < 4:
        return "Use at least 4 characters."
    if not secrets.compare_digest(password, confirm):
        return "Those passwords do not match."
    accounts = _read_accounts()
    if name in accounts:
        return "That username is taken."
    accounts[name] = _hash_password(password)
    _write_accounts(accounts)
    return ""


def _registered_password_matches(username: str, password: str) -> bool:
    stored = _read_accounts().get(username.strip().lower())
    if not stored or "$" not in stored:
        return False
    salt, _digest = stored.split("$", 1)
    try:
        candidate = _hash_password(password, salt)
    except ValueError:
        return False
    return secrets.compare_digest(stored, candidate)


def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120_000).hex()
    return f"{salt}${digest}"


def _read_accounts() -> dict[str, str]:
    if not ACCOUNTS_FILE.is_file():
        return {}
    try:
        payload = json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    users = payload.get("users") if isinstance(payload, dict) else None
    if not isinstance(users, dict):
        return {}
    return {str(name): str(hashed) for name, hashed in users.items()}


def _write_accounts(accounts: dict[str, str]) -> None:
    ACCOUNTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    ACCOUNTS_FILE.write_text(json.dumps({"users": accounts}, indent=2) + "\n", encoding="utf-8")


def sign_up(email: str, password: str) -> tuple[str | None, int, str]:
    """Return (token or None, max_age, error).

    A 200 with no token means Supabase sent a confirmation email.
    That is not an error: the message tells the person to check it.
    """
    if not configured():
        return None, 0, "Accounts are not turned on. Use the course sign-in."
    status, payload = exchange(
        "POST",
        "/signup",
        {"email": email.strip(), "password": password},
    )
    if status == 0:
        return None, 0, "The account service did not answer. Try again."
    token = _access_token(payload)
    if status in (200, 201) and token:
        if isinstance(payload, dict):
            _remember_email(token, payload)
        _EMAIL_CACHE.setdefault(token, email.strip().lower())
        expires = payload.get("expires_in") if isinstance(payload, dict) else None
        return token, int(expires or 3600), ""
    if status in (200, 201):
        return None, 0, "Check your email to confirm the account, then sign in."
    return None, 0, _plain(payload, "That email could not be registered.")


def developer_email() -> str:
    """Personal account that opens the ten pages. Set in .env. Never committed."""
    return os.environ.get("DEVELOPER_EMAIL", "").strip().lower()


def is_developer(cookie: str | None) -> bool:
    """Shop logins stay on the wizard. Developer is the username, or the personal email."""
    if not cookie:
        return False
    if not configured():
        return secrets.compare_digest(cookie, developer_token())
    wanted = developer_email()
    return bool(wanted) and _email_for(cookie) == wanted


def _remember_email(token: str, payload: dict) -> None:
    email = ""
    if isinstance(payload, dict):
        user = payload.get("user")
        if isinstance(user, dict):
            email = str(user.get("email") or "")
        if not email:
            email = str(payload.get("email") or "")
    if token and email:
        _EMAIL_CACHE[token] = email.strip().lower()


def _email_for(cookie: str) -> str:
    cached = _EMAIL_CACHE.get(cookie)
    if cached:
        return cached
    status, payload = exchange("GET", "/user", token=cookie)
    if status == 200 and isinstance(payload, dict):
        email = str(payload.get("email") or "").strip().lower()
        if email:
            _EMAIL_CACHE[cookie] = email
        return email
    return ""


def signed_in(cookie: str | None) -> bool:
    if not cookie:
        return False
    if not configured():
        return secrets.compare_digest(cookie, course_token()) or secrets.compare_digest(cookie, developer_token())
    now = time.monotonic()
    until = _USER_CACHE.get(cookie)
    if until is not None and until > now:
        return True
    status, payload = exchange("GET", "/user", token=cookie)
    if status == 200 and isinstance(payload, dict) and payload.get("id"):
        _USER_CACHE[cookie] = now + 60
        return True
    _USER_CACHE.pop(cookie, None)
    return False


def exchange(method: str, path: str, body: dict | None = None, token: str | None = None) -> tuple[int, dict]:
    """Call Auth. Tests replace this. Returns (0, {}) when the network fails."""
    url = _url() + "/auth/v1" + path
    data = None if body is None else json.dumps(body).encode()
    headers = {"apikey": _key(), "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    context = ssl.create_default_context(cafile=certifi.where())
    try:
        with urllib.request.urlopen(request, timeout=4, context=context) as response:
            return response.status, _json(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, _json(exc.read())
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, {}


def _access_token(payload: dict) -> str | None:
    if not isinstance(payload, dict):
        return None
    if payload.get("access_token"):
        return str(payload["access_token"])
    session = payload.get("session")
    if isinstance(session, dict) and session.get("access_token"):
        return str(session["access_token"])
    return None


def _plain(payload: dict, fallback: str) -> str:
    text = ""
    if isinstance(payload, dict):
        text = str(payload.get("error_description") or payload.get("msg") or payload.get("message") or "")
    lowered = text.lower()
    if "invalid" in lowered and "credential" in lowered:
        return "Email or password is wrong."
    if "not confirmed" in lowered or "confirm" in lowered:
        return "Confirm that email, then sign in."
    if "already" in lowered and "registered" in lowered:
        return "That email already has an account. Sign in."
    if text and len(text) < 180 and "\n" not in text:
        return text
    return fallback


def _json(raw: bytes) -> dict:
    if not raw:
        return {}
    try:
        payload = json.loads(raw.decode())
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _url() -> str:
    return os.environ.get("SUPABASE_URL", "").strip().rstrip("/")


def _key() -> str:
    return (
        os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
        or os.environ.get("SUPABASE_ANON_KEY", "").strip()
    )


_PROCESS_SECRET = secrets.token_bytes(32)


def _process_secret() -> bytes:
    return _PROCESS_SECRET
