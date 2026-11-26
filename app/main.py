"""The doors the browser uses. Phase 1 only.

This file is the back office: it does not price anything itself. It
receives a form, chooses which sales table to use, and calls
run_analysis (the ten clerks). Nothing here writes to a shop till.

Start it with:
    python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Then open http://127.0.0.1:8000
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from html import escape
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.apparel import curve_for
from app.orchestrator import run_analysis

# FastAPI turns the functions below into HTTP addresses (routes).
app = FastAPI(title="Dynamic pricing and inventory engine", version="0.1.0")

ROOT = Path(__file__).resolve().parents[1]
# Default built-in sample: real Kaggle women's clothing sales, SKU 799 (on disk).
SAMPLE = ROOT / "data" / "kaggle_sku_799.csv"
UCI_SAMPLE = ROOT / "data" / "uci_85123A.csv"
JACKET_SAMPLE = ROOT / "data" / "sample_sales.csv"
KAGGLE_SKU = ROOT / "data" / "apparel" / "kaggle_sku_799.csv"
UPLOADS = ROOT / "data" / "uploads"
PAGE = Path(__file__).resolve().parent / "static" / "index.html"
LOGIN_PAGE = Path(__file__).resolve().parent / "static" / "login.html"

# sample_id → (csv, product_code, optional sentiment path)
SAMPLES = {
    "kaggle": (SAMPLE if SAMPLE.is_file() else KAGGLE_SKU, "799", None),
    "uci": (UCI_SAMPLE, "85123A", None),
    "jacket": (JACKET_SAMPLE, "JACKET-01", None),
}

# Course gate. Not a user database.
LOGIN_USER = "SE123"
LOGIN_PASS = "SE123"
COOKIE = "session"
# Signs the cookie so a made-up value is rejected. C4: the key is never in git.
# Set SESSION_SECRET to keep sign-ins across restarts; otherwise each start picks a random key.
COOKIE_SECRET = os.environ.get("SESSION_SECRET", "").encode() or secrets.token_bytes(32)
TOKEN = hmac.new(COOKIE_SECRET, b"ok", hashlib.sha256).hexdigest()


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
    return secrets.compare_digest(request.cookies.get(COOKIE) or "", TOKEN)


def _login_html(error: str = "") -> HTMLResponse:
    html = LOGIN_PAGE.read_text(encoding="utf-8")
    block = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    return HTMLResponse(html.replace("<!--ERROR-->", block))


def _need_sign_in() -> JSONResponse:
    return JSONResponse({"errors": ["Sign in again."]}, status_code=401)


@app.get("/health")
def health() -> dict:
    """Tiny check that the process is up. Used by a human or a monitor, not by the page."""
    return {"status": "ok", "agents": 10}


@app.get("/login")
def login_form(request: Request):
    if _signed_in(request):
        return RedirectResponse("/", status_code=303)
    return _login_html()


@app.post("/login")
def login_submit(username: str = Form(""), password: str = Form("")):
    user_ok = secrets.compare_digest(username.strip(), LOGIN_USER)
    pass_ok = secrets.compare_digest(password, LOGIN_PASS)
    if not (user_ok and pass_ok):
        return _login_html("Username or password is wrong.")
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(
        COOKIE,
        TOKEN,
        httponly=True,
        samesite="lax",
        max_age=14 * 24 * 3600,
        path="/",
    )
    return response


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
        csv_file, product_code, sentiment_file = SAMPLES[sample_id]
        csv_path = str(csv_file)
        sentiment_path = str(sentiment_file) if sentiment_file else None
        display_code = body.product_code or product_code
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
    """Same cookie as /runs. Lets the UI reshape the chart when post mood changes."""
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
