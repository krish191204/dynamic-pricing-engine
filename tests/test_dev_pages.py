"""Developer sign-in opens the ten pages. The shop login does not. No network."""

from html import escape

import app.auth_gate as gate
from app.dev_pages import PAGES
from app.main import developer_home, developer_page, login_submit
from starlette.requests import Request


def _request(token: str) -> Request:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/dev",
        "raw_path": b"/dev",
        "query_string": b"",
        "headers": [(b"cookie", f"{gate.COOKIE}={token}".encode())],
        "client": ("127.0.0.1", 123),
        "server": ("127.0.0.1", 8000),
    }
    return Request(scope)


def _supabase(monkeypatch, users: dict[str, str]):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setenv("DEVELOPER_EMAIL", "person@example.com")
    gate._EMAIL_CACHE.clear()
    gate._USER_CACHE.clear()

    def fake(method, path, body=None, token=None):
        if path.startswith("/token"):
            email = (body or {}).get("email")
            if email not in users or users[email] != (body or {}).get("password"):
                return 400, {"error_description": "Invalid login credentials"}
            return 200, {
                "access_token": f"token-{email}",
                "expires_in": 3600,
                "user": {"email": email},
            }
        if path == "/user":
            email = token.removeprefix("token-") if token else ""
            if email in users:
                return 200, {"id": email, "email": email}
            return 401, {}
        return 0, {}

    monkeypatch.setattr(gate, "exchange", fake)


def test_personal_email_opens_the_ten_pages(monkeypatch):
    _supabase(monkeypatch, {"person@example.com": "secret-pass"})
    response = login_submit(email="person@example.com", password="secret-pass")
    assert response.status_code == 303
    assert response.headers["location"] == "/dev"
    home = developer_home(_request("token-person@example.com"))
    assert home.status_code == 200
    text = home.body.decode()
    for page in PAGES:
        assert page["name"] in text
        one = developer_page(_request("token-person@example.com"), page["slug"])
        body = one.body.decode()
        assert escape(page["report"]) in body
        assert escape(page["say"]) in body


def test_shop_email_stays_on_the_wizard(monkeypatch):
    _supabase(monkeypatch, {"shop@example.com": "secret-pass"})
    response = login_submit(email="shop@example.com", password="secret-pass")
    assert response.headers["location"] == "/"
    blocked = developer_home(_request("token-shop@example.com"))
    assert blocked.status_code == 303
    assert blocked.headers["location"] == "/"


def test_developer_username_opens_the_ten_pages(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    gate._EMAIL_CACHE.clear()
    response = login_submit(username="developer", email="", password="SE123")
    assert response.status_code == 303
    assert response.headers["location"] == "/dev"
    home = developer_home(_request(gate.developer_token()))
    assert home.status_code == 200
    assert "Krish" in home.body.decode()


def test_course_login_does_not_open_the_developer_pages(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setenv("DEVELOPER_EMAIL", "person@example.com")
    gate._EMAIL_CACHE.clear()
    response = login_submit(username="SE123", email="", password="SE123")
    assert response.headers["location"] == "/"
    blocked = developer_home(_request(gate.course_token()))
    assert blocked.status_code == 303
    assert blocked.headers["location"] == "/"
