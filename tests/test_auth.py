"""Sign-in gate. No network: Supabase calls are replaced."""

import app.auth_gate as gate
from app.main import _login_html, login_submit, signup_submit


def test_course_sign_in_accepts_the_demo_account(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)

    def explode(*_args, **_kwargs):
        raise AssertionError("course sign-in must not call Supabase")

    monkeypatch.setattr(gate, "exchange", explode)
    token, max_age, error = gate.sign_in("SE123", "SE123")
    assert error == ""
    assert token == gate.course_token()
    assert max_age == gate.COURSE_MAX_AGE
    assert gate.signed_in(token)
    assert not gate.signed_in("made-up")


def test_course_sign_in_rejects_a_wrong_password(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    token, _max_age, error = gate.sign_in("SE123", "nope")
    assert token is None
    assert error == "Username or password is wrong."


def test_supabase_sign_in_uses_the_password_grant(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    seen = {}

    def fake(method, path, body=None, token=None):
        seen.update(method=method, path=path, body=body, token=token)
        return 200, {"access_token": "access-1", "expires_in": 3600}

    monkeypatch.setattr(gate, "exchange", fake)
    token, max_age, error = gate.sign_in("shop@example.com", "secret-pass")
    assert error == ""
    assert token == "access-1"
    assert max_age == 3600
    assert seen["path"] == "/token?grant_type=password"
    assert seen["body"] == {"email": "shop@example.com", "password": "secret-pass"}


def test_supabase_bad_password_is_a_plain_sentence(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setattr(
        gate,
        "exchange",
        lambda *_a, **_k: (400, {"error_description": "Invalid login credentials"}),
    )
    token, _max_age, error = gate.sign_in("shop@example.com", "wrong")
    assert token is None
    assert error == "Email or password is wrong."


def test_supabase_session_checks_the_user_endpoint(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    gate._USER_CACHE.clear()
    calls = []

    def fake(method, path, body=None, token=None):
        calls.append((path, token))
        return 200, {"id": "user-1"}

    monkeypatch.setattr(gate, "exchange", fake)
    assert gate.signed_in("access-1")
    assert gate.signed_in("access-1")
    assert calls == [("/user", "access-1")]
    assert not gate.signed_in("")


def test_signup_without_a_session_asks_for_email_confirmation(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setattr(gate, "exchange", lambda *_a, **_k: (200, {"id": "user-1"}))
    token, _max_age, error = gate.sign_up("shop@example.com", "secret-pass")
    assert token is None
    assert error == "Check your email to confirm the account, then sign in."


def test_login_route_sets_the_course_cookie(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    response = login_submit(username="SE123", email="", password="SE123")
    assert response.status_code == 303
    cookie = next(value.decode() for key, value in response.raw_headers if key == b"set-cookie")
    assert cookie.startswith(f"{gate.COOKIE}={gate.course_token()}")
    assert "HttpOnly" in cookie


def test_register_creates_a_shop_login(monkeypatch, tmp_path):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setattr(gate, "ACCOUNTS_FILE", tmp_path / "shop_accounts.json")
    page = _login_html().body.decode()
    assert "Register" in page
    assert 'action="/signup"' not in page
    response = signup_submit(username="maheen", email="", password="shop-pass", confirm="shop-pass")
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    token, _max_age, error = gate.sign_in("Maheen", "shop-pass")
    assert error == ""
    assert token == gate.course_token()
    taken = signup_submit(username="developer", email="", password="shop-pass", confirm="shop-pass")
    assert taken.status_code == 200
    assert "taken" in taken.body.decode()
    mismatch = signup_submit(username="alvin", email="", password="shop-pass", confirm="other-pass")
    assert mismatch.status_code == 200
    assert "do not match" in mismatch.body.decode()
