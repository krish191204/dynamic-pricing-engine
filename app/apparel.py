"""Apparel industry layer — how outside readings touch the forecast.

THE BIG PICTURE (three data flows the project talks about)
---------------------------------------------------------
  Flow 1 · Shop sales file     →  four-week mean  =  forecast_base   (your data only)
  Flow 2 · Cached apparel CPI →  industry_move  →  nudges level down/up (not a dollar price)
  Flow 3 · Cached post score   →  sentiment      →  nudges level again

  forecast_units = forecast_base × demand_level

  Pricing still uses forecast_units. The CPI index is never fed to match_market as a shelf price.
  POST /runs and POST /curve never open the network; they only read the CSV files below.

Files (offline after you seed or refresh)
---------------------------------------
  data/apparel/cpi_apparel.csv      month,index   — FRED CPIAPPSL (seasonally adjusted)
  data/apparel/sentiment.csv        week_start,score,posts,query — last row wins on a run

Refresh (separate commands, not during a run)
---------------------------------------------
  python3 -m app.apparel_refresh cpi
  TWITTERAPI_IO_KEY=… python3 -m app.apparel_refresh posts --query "brand name"
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

# --- Named assumptions (printed on the page; not fitted from this shop) ---

# If US apparel CPI rose 1% over 3 months, expected units fall by 0.30% (not 1%).
INDUSTRY_PASS_THROUGH = 0.30

# Post score runs −1…+1. Score +1 lifts expected units 5%; −1 lowers 5%.
SENTIMENT_LIFT = 0.05

# One month of industry data cannot move the shop forecast by more than ±20%.
LEVEL_FLOOR = 0.80
LEVEL_CEILING = 1.20

# twitterapi.io refresh stops here so bonus credits are not burned in one go.
POST_CAP = 200

ROOT = Path(__file__).resolve().parents[1]
CPI_PATH = ROOT / "data" / "apparel" / "cpi_apparel.csv"
SENTIMENT_PATH = ROOT / "data" / "apparel" / "sentiment.csv"

_WORD = re.compile(r"[a-z]+")
# Small word lists; whole words only. "cheap" is intentionally not negative.
_POSITIVE = frozenset({"love", "loved", "great", "good", "beautiful", "perfect", "buy", "best", "amazing"})
_NEGATIVE = frozenset({"hate", "hated", "bad", "disappointing", "disappointed", "worst", "ugly", "awful", "return"})


@dataclass(frozen=True)
class ApparelSignals:
    """Everything a pricing run is allowed to know about the industry (from disk, not live APIs)."""

    move: float = 0.0  # fractional CPI change latest vs three months earlier, e.g. 0.004
    index: float | None = None  # latest CPI level (index points, not dollars)
    month: str = ""  # latest month YYYY-MM for the label on the page
    score: float = 0.0  # −1…+1 from sentiment.csv (or 0 if missing)
    posts: int = 0  # how many posts were scored in that row
    hits: int = 0  # sentiment-word hits in that row (for shrink)
    query: str = ""  # search query stored when refresh ran (audit only)
    note: str = ""  # human sentence when CPI could not be applied


def demand_level(industry_move: float, score: float) -> float:
    """Combine CPI move and post score into one multiplier (clamp 0.8…1.2).

    Formula on the plan:
      level = (1 - 0.30 * industry_move) * (1 + 0.05 * score)
    """
    score = max(-1.0, min(1.0, float(score)))
    level = (1 - INDUSTRY_PASS_THROUGH * float(industry_move)) * (1 + SENTIMENT_LIFT * score)
    return max(LEVEL_FLOOR, min(LEVEL_CEILING, level))


def score_texts(text: str) -> tuple[float, int]:
    """Raw score in −1…+1 and the sentiment-word hit count."""
    hits_pos = 0
    hits_neg = 0
    for word in _WORD.findall((text or "").lower()):
        if word in _POSITIVE:
            hits_pos += 1
        elif word in _NEGATIVE:
            hits_neg += 1
    hits = hits_pos + hits_neg
    if hits == 0:
        return 0.0, 0
    raw = max(-1.0, min(1.0, (hits_pos - hits_neg) / hits))
    return raw, hits


def parse_cpi_csv(text: str) -> list[tuple[str, float]]:
    """Read our month,index file or a raw FRED download (observation_date,CPIAPPSL)."""
    rows: list[tuple[str, float]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("observation") or line.lower().startswith("month"):
            continue
        left, right = (line.split(",") + [""])[:2]
        if right.strip() in {"", "."}:  # FRED uses '.' for missing months
            continue
        month = left.strip()[:7]  # 2026-10-01 → 2026-10
        rows.append((month, float(right)))
    rows.sort()
    return rows


def _month_date(month: str) -> date:
    year, mon = month.split("-")
    return date(int(year), int(mon), 1)


def _minus_months(day: date, count: int) -> date:
    month = day.month - count
    year = day.year
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def industry_move(rows: list[tuple[str, float]]) -> tuple[float, float | None, str, str]:
    """Percent change from the month three steps back to the latest month.

    October vs July for a shop forecast that thinks in recent weeks — not a full year.
    Returns (move, latest_index, latest_month, note_if_not_applied).
    """
    if not rows:
        return 0.0, None, "", "The apparel price index was not applied."
    latest_month, latest = rows[-1]
    target = _minus_months(_month_date(latest_month), 3).strftime("%Y-%m")
    earlier = {month: value for month, value in rows}
    if target not in earlier or earlier[target] == 0:
        return 0.0, latest, latest_month, "The apparel index does not go back three months, so it was not applied."
    move = (latest - earlier[target]) / earlier[target]
    return move, latest, latest_month, ""


def parse_sentiment_csv(text: str) -> list[tuple[str, float, int, int, str]]:
    rows: list[tuple[str, float, int, int, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("week"):
            continue
        parts = line.split(",")
        while len(parts) < 5:
            parts.append("")
        week, score, posts = parts[0], parts[1], parts[2]
        if len(parts) >= 5 and parts[4].strip():
            hits = int(float(parts[3] or 0))
            query = parts[4]
        else:
            hits = 0
            query = parts[3] if len(parts) > 3 else ""
        rows.append((week, float(score or 0), int(float(posts or 0)), hits, query))
    return rows


def sentiment_history(text: str | None = None, path: Path | None = None) -> list[tuple[str, float, int]]:
    if text is None:
        path = SENTIMENT_PATH if path is None else path
        if not path.is_file():
            return []
        text = path.read_text(encoding="utf-8")
    rows = parse_sentiment_csv(text)
    return [(week, score, hits) for week, score, posts, hits, query in rows]


def read_signals(
    cpi_path: Path | None = None,
    sentiment_path: Path | None = None,
) -> ApparelSignals:
    """What ForecastAgent calls once per run. Missing files → move 0, score 0 (level 1 if move 0 and score 0)."""
    cpi_path = CPI_PATH if cpi_path is None else cpi_path
    sentiment_path = SENTIMENT_PATH if sentiment_path is None else sentiment_path
    move, index, month, note = 0.0, None, "", "The apparel price index was not applied."
    if cpi_path.is_file():
        move, index, month, note = industry_move(parse_cpi_csv(cpi_path.read_text(encoding="utf-8")))
    score, posts, hits, query = 0.0, 0, 0, ""
    if sentiment_path.is_file():
        parsed = parse_sentiment_csv(sentiment_path.read_text(encoding="utf-8"))
        if parsed:
            _week, score, posts, hits, query = parsed[-1]
    return ApparelSignals(
        move=move,
        index=index,
        month=month,
        score=max(-1.0, min(1.0, score)),
        posts=posts,
        hits=int(hits or 0),
        query=query,
        note=note,
    )


def texts_from_pages(pages: list[dict], cap: int = POST_CAP) -> list[str]:
    """Pull tweet text from twitterapi.io JSON pages; stop at cap (200)."""
    texts: list[str] = []
    for page in pages:
        for tweet in page.get("tweets") or []:
            if len(texts) >= cap:
                return texts
            if isinstance(tweet, dict) and tweet.get("text"):
                texts.append(str(tweet["text"]))
    return texts


def curve_for(
    forecast_base: float,
    current_price: float,
    drop: float,
    stock: float,
    cost: float,
    horizon: float,
    industry_move_value: float,
    sentiment: float,
    anchors: list[float] | None = None,
    sentiment_hits: int = 0,
    beta: float = 0.05,
    beta_status: str = "prior",
) -> dict:
    """POST /curve — recompute the units estimate from the cached post score."""
    from app.desk import apply_news_forecast
    from app.pricing_math import price_curve

    news = apply_news_forecast(
        float(forecast_base),
        float(industry_move_value),
        float(sentiment),
        int(sentiment_hits),
        float(beta),
        beta_status,
    )
    return {
        "forecast_units": news.forecast_units,
        "demand_level": news.demand_level,
        "units_from_shop": news.units_from_shop,
        "units_from_cpi": news.units_from_cpi,
        "units_from_posts": news.units_from_posts,
        "sentiment_score": news.shrunk,
        "sentiment_hits": news.sentiment_hits,
        "price_curve": price_curve(
            current_price, news.forecast_units, drop, stock, cost, horizon, anchors=anchors
        ),
    }