"""The doors the browser uses. Phase 1 only.

This file is the back office: it does not price anything itself. It
receives a form, chooses which sales table to use, and calls
run_analysis (the ten clerks). Nothing here writes to a shop till.

Start it with:
    python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Then open http://127.0.0.1:8000
"""

from __future__ import annotations

import secrets
from html import escape
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from app import auth_gate
from app.apparel import curve_for
from app.dev_pages import by_slug, home_html, page_html
from app.orchestrator import run_analysis

# FastAPI turns the functions below into HTTP addresses (routes).
app = FastAPI(title="Dynamic pricing and inventory engine", version="0.1.0")

ROOT = Path(__file__).resolve().parents[1]
# Page sample: real Kaggle women's clothing sales. SKU 89 is the one the
# checkbox fills. The file also holds SKU 799, which the pipeline test uses.
SAMPLE = ROOT / "data" / "apparel" / "kaggle_women_clothing_sales.csv"
UCI_SAMPLE = ROOT / "data" / "uci_85123A.csv"
JACKET_SAMPLE = ROOT / "data" / "sample_sales.csv"
KAGGLE_SKU = ROOT / "data" / "apparel" / "kaggle_sku_799.csv"
UPLOADS = ROOT / "data" / "uploads"
PAGE = Path(__file__).resolve().parent / "static" / "index.html"
LOGIN_PAGE = Path(__file__).resolve().parent / "static" / "login.html"

# sample_id → (csv, product_code, optional sentiment path)
SAMPLES = {
    "kaggle": (SAMPLE if SAMPLE.is_file() else KAGGLE_SKU, "89", None),
    "uci": (UCI_SAMPLE, "85123A", None),
    "jacket": (JACKET_SAMPLE, "JACKET-01", None),
}

# Course gate when Supabase is not configured. See app/auth_gate.py.
auth_gate.load_dotenv(ROOT)
COOKIE = auth_gate.COOKIE
TOKEN = auth_gate.course_token()


class RunRequest(BaseModel):
    """JSON body of POST /runs. Field() rejects numbers that cannot be a shop input."""

    product_code: str
    stock_on_hand: float = Field(ge=0)
    unit_cost: float = Field(ge=0)
    weeks_until_value_loss: float = Field(gt=0)
    competitor_price: float = Field(gt=0)  # Typed by the operator. There is no live feed (C1).
    sales_drop_percent: float = Field(ge=0)  # Guess: sales fall this many % if price rises 10%.
    stated_price: float | None = Field(default=None, gt=0)
    csv_path: str | None = None
    report_text: str | None = None
    use_sample: bool = False
    sample_id: str | None = None  # kaggle | uci | jacket
    manager_override: str | None = None  # API-only: hold, mark_down, or raise. The form does not send this.


class CurveRequest(BaseModel):
    """POST /curve — browser posts slider / paste.

    The page already has forecast_base and industry_move from the last POST /runs.
  It sends a new sentiment (−1…1); we return a fresh price_curve without re-running agents.
    """

    forecast_base: float = Field(gt=0)
    current_price: float = Field(gt=0)
    sales_drop_percent: float = Field(ge=0)
    stock_on_hand: float = Field(ge=0)
    unit_cost: float = Field(ge=0)
    weeks_until_value_loss: float = Field(gt=0)
    industry_move: float = 0.0
    sentiment: float = Field(default=0.0, ge=-1, le=1)
    sentiment_hits: int = Field(default=0, ge=0)
    beta: float = Field(default=0.05, ge=-0.20, le=0.20)
    beta_status: str = Field(default="prior")
    suggested_price: float | None = Field(default=None, gt=0)
    competitor_price: float | None = Field(default=None, gt=0)


def _signed_in(request: Request) -> bool:
    return auth_gate.signed_in(request.cookies.get(COOKIE))


def _home_for(token: str) -> str:
    return "/dev" if auth_gate.is_developer(token) else "/"


def _login_html(error: str = "", mode: str = "signin") -> HTMLResponse:
    html = LOGIN_PAGE.read_text(encoding="utf-8")
    block = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    signup = mode == "signup"
    if auth_gate.configured():
        ask = "Create an account with your email." if signup else "Sign in with your email."
        form = _account_form("/signup" if signup else "/login", "Register" if signup else "Sign in", confirm=signup)
        link = (
            '<p class="ask"><a href="/login">Already have an account? Sign in</a></p>'
            if signup
            else '<a class="register" href="/login?mode=signup">Register</a>'
        )
    else:
        if signup:
            ask = "Pick a username and password. You land on the shop wizard."
            form = """<form method="post" action="/signup">
        <label>Username<input name="username" autocomplete="username" required /></label>
        <label>Password<input name="password" type="password" autocomplete="new-password" required /></label>
        <label>Confirm password<input name="confirm" type="password" autocomplete="new-password" required /></label>
        <button type="submit">Register</button>
      </form>"""
            link = '<p class="ask"><a href="/login">Already have an account? Sign in</a></p>'
        else:
            ask = "Shop: SE123 / SE123. Developer: developer / SE123."
            form = """<form method="post" action="/login">
        <label>Username<input name="username" autocomplete="username" required /></label>
        <label>Password<input name="password" type="password" autocomplete="current-password" required /></label>
        <button type="submit">Sign in</button>
      </form>"""
            link = '<a class="register" href="/login?mode=signup">Register</a>'
    html = (
        html.replace("<!--TITLE-->", "Register" if signup else "Sign in")
        .replace("<!--ASK-->", ask)
        .replace("<!--ERROR-->", block)
        .replace("<!--FORM-->", form + link)
    )
    return HTMLResponse(html)


def _account_form(action: str, button: str, confirm: bool = False) -> str:
    again = ""
    if confirm:
        again = """<label>Confirm password<input name="confirm" type="password" autocomplete="new-password" required /></label>
        """
    return f"""<form method="post" action="{action}">
        <label>Email<input name="email" type="email" autocomplete="username" required /></label>
        <label>Password<input name="password" type="password" autocomplete="{'new-password' if confirm else 'current-password'}" required /></label>
        {again}<button type="submit">{button}</button>
      </form>"""


def _session_cookie(response: RedirectResponse, token: str, max_age: int) -> RedirectResponse:
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="lax",
        max_age=max_age,
        path="/",
    )
    return response


def _need_sign_in() -> JSONResponse:
    return JSONResponse({"errors": ["Sign in again."]}, status_code=401)


@app.get("/health")
def health() -> dict:
    """Tiny check that the process is up. Used by a human or a monitor, not by the page."""
    return {"status": "ok", "agents": 10}


@app.get("/login")
def login_form(request: Request, mode: str = ""):
    if _signed_in(request):
        return RedirectResponse(_home_for(request.cookies.get(COOKIE) or ""), status_code=303)
    return _login_html(mode="signup" if mode == "signup" else "signin")


@app.post("/login")
def login_submit(username: str = Form(""), email: str = Form(""), password: str = Form("")):
    token, max_age, error = auth_gate.sign_in((email or username).strip(), password)
    if error or not token:
        return _login_html(error or "Email or password is wrong.")
    return _session_cookie(RedirectResponse(_home_for(token), status_code=303), token, max_age)


@app.post("/signup")
def signup_submit(
    username: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    confirm: str = Form(""),
):
    if not auth_gate.configured():
        error = auth_gate.register(username, password, confirm)
        if error:
            return _login_html(error, mode="signup")
        token, max_age, error = auth_gate.sign_in(username.strip(), password)
        if error or not token:
            return _login_html(error or "That username could not be registered.", mode="signup")
        return _session_cookie(RedirectResponse(_home_for(token), status_code=303), token, max_age)
    if confirm and not secrets.compare_digest(password, confirm):
        return _login_html("Those passwords do not match.", mode="signup")
    token, max_age, error = auth_gate.sign_up(email.strip(), password)
    if error:
        emailed = error.startswith("Check your email")
        return _login_html(error, mode="signin" if emailed else "signup")
    if not token:
        return _login_html("That email could not be registered.", mode="signup")
    return _session_cookie(RedirectResponse(_home_for(token), status_code=303), token, max_age)


@app.get("/dev")
def developer_home(request: Request):
    if not _signed_in(request):
        return RedirectResponse("/login", status_code=303)
    if not auth_gate.is_developer(request.cookies.get(COOKIE)):
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(home_html())


@app.get("/dev/{slug}")
def developer_page(request: Request, slug: str):
    if not _signed_in(request):
        return RedirectResponse("/login", status_code=303)
    if not auth_gate.is_developer(request.cookies.get(COOKIE)):
        return RedirectResponse("/", status_code=303)
    page = by_slug(slug)
    if page is None:
        return RedirectResponse("/dev", status_code=303)
    return HTMLResponse(page_html(page))


@app.post("/logout")
def logout() -> RedirectResponse:
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(COOKIE, path="/")
    return response


@app.get("/")
def home(request: Request):
    if not _signed_in(request):
        return RedirectResponse("/login", status_code=303)
    return FileResponse(PAGE)


@app.post("/uploads")
async def upload(request: Request, file: UploadFile = File(...)) -> dict:
    if not _signed_in(request):
        return _need_sign_in()
    UPLOADS.mkdir(parents=True, exist_ok=True)
    dest = UPLOADS / Path(file.filename or "upload.csv").name
    dest.write_bytes(await file.read())
    return {"csv_path": str(dest)}


@app.post("/runs")
def create_run(body: RunRequest, request: Request) -> dict:
    if not _signed_in(request):
        return _need_sign_in()
    pasted = (body.report_text or "").strip()
    sample_id = (body.sample_id or "").strip().lower() or None
    if body.use_sample and not sample_id:
        sample_id = "kaggle"
    # A paste or an upload wins over a built-in sample.
    if pasted or (body.csv_path and not body.use_sample and not sample_id):
        sample_id = None
        body.use_sample = False
    sentiment_path = None
    if sample_id and sample_id in SAMPLES:
        csv_file, default_code, sentiment_file = SAMPLES[sample_id]
        csv_path = str(csv_file)
        sentiment_path = str(sentiment_file) if sentiment_file else None
        product_code = (body.product_code or "").strip() or default_code
        display_code = product_code
    elif body.report_text and body.report_text.strip():
        UPLOADS.mkdir(parents=True, exist_ok=True)
        pasted_file = UPLOADS / "pasted-report.txt"
        pasted_file.write_text(body.report_text, encoding="utf-8")
        csv_path = str(pasted_file)
        product_code = body.product_code
        display_code = product_code
    else:
        csv_path = body.csv_path or ""
        product_code = body.product_code
        display_code = product_code
    result = run_analysis(
        csv_path=csv_path,
        product_code=product_code,
        stock_on_hand=body.stock_on_hand,
        unit_cost=body.unit_cost,
        manager_override=body.manager_override,
        weeks_until_value_loss=body.weeks_until_value_loss,
        competitor_price=body.competitor_price,
        sales_drop_percent=body.sales_drop_percent,
        stated_price=body.stated_price,
        sentiment_path=sentiment_path,
    )
    if sample_id and result.get("dashboard"):
        result["dashboard"]["product_code"] = display_code
        result["dashboard"]["sample_id"] = sample_id
    return result


@app.post("/curve")
def rescore_curve(body: CurveRequest, request: Request) -> dict:
    """Same cookie as /runs. Applies the cached post score to the units estimate."""
    if not _signed_in(request):
        return _need_sign_in()
    anchors = [body.current_price]
    if body.suggested_price:
        anchors.append(body.suggested_price)
    if body.competitor_price:
        anchors.append(body.competitor_price)
    return curve_for(
        body.forecast_base,
        body.current_price,
        body.sales_drop_percent,
        body.stock_on_hand,
        body.unit_cost,
        body.weeks_until_value_loss,
        body.industry_move,
        body.sentiment,
        anchors=anchors,
        sentiment_hits=body.sentiment_hits,
        beta=body.beta,
        beta_status=body.beta_status,
    )
