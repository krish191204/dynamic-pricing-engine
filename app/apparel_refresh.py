"""Refresh the two apparel cache files. Never called from POST /runs.

Usage (from repo root, with venv active):

  python3 -m app.apparel_refresh cpi
      → downloads FRED CPIAPPSL graph CSV into data/apparel/cpi_apparel.csv

  TWITTERAPI_IO_KEY=… python3 -m app.apparel_refresh posts --query "nike jacket"
      → fetches up to 200 tweets via twitterapi.io, scores them, appends one row
        to data/apparel/sentiment.csv

If TWITTERAPI_IO_KEY is missing or the call fails, the sentiment file is left unchanged
and the command exits 0 so scripts do not break.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from app.apparel import CPI_PATH, POST_CAP, SENTIMENT_PATH, parse_cpi_csv, score_texts, texts_from_pages

# Public graph export — no API key. Not the paid FRED JSON API.
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAPPSL"
SEARCH_URL = "https://api.twitterapi.io/twitter/tweet/advanced_search"


def posts_query(raw: str, now: datetime | None = None) -> str:
    """Build a twitterapi.io query: Latest, no replies, last 7 days via since_time (unix)."""
    query = (raw or "").strip()
    if not query:
        raise SystemExit("Pass --query with the brand or the garment name.")
    if "-filter:replies" not in query:
        query = f"{query} -filter:replies"
    clock = now or datetime.now(timezone.utc)
    since = int((clock - timedelta(days=7)).timestamp())
    query = f"{query} since_time:{since}"
    if len(query) > 512:
        raise SystemExit("Query is longer than 512 characters.")
    return query


def write_cpi(rows: list[tuple[str, float]], path=CPI_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["month,index"]
    lines.extend(f"{month},{value}" for month, value in rows)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def refresh_cpi(body: str, path=CPI_PATH) -> int:
    """Parse a FRED CSV string and overwrite cpi_apparel.csv. Tests pass body without HTTP."""
    rows = parse_cpi_csv(body)
    if not rows:
        raise SystemExit("The apparel index file had no months.")
    write_cpi(rows, path)
    return len(rows)


def append_sentiment(
    score: float,
    posts: int,
    hits: int,
    query: str,
    path=SENTIMENT_PATH,
    today: datetime | None = None,
) -> None:
    """Append one week row. Run uses the last row in the file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clock = today or datetime.now(timezone.utc)
    monday = (clock.date() - timedelta(days=clock.weekday())).isoformat()
    line = f"{monday},{score:.4f},{posts},{hits},{query.replace(',', ' ')}\n"
    if not path.is_file():
        path.write_text("week_start,score,posts,hits,query\n" + line, encoding="utf-8")
        return
    text = path.read_text(encoding="utf-8")
    if "hits" not in text.splitlines()[0].lower():
        text = "week_start,score,posts,hits,query\n"
    path.write_text(text + line, encoding="utf-8")


def refresh_posts(pages: list[dict], query: str, path=SENTIMENT_PATH) -> tuple[float, int]:
    """Score tweet bodies from API pages; append to sentiment.csv."""
    texts = texts_from_pages(pages, POST_CAP)
    raw, hits = score_texts("\n".join(texts))
    append_sentiment(raw, len(texts), hits, query, path)
    return raw, len(texts)


def _download(url: str, headers: dict[str, str] | None = None) -> str:
    request = urllib.request.Request(url, headers=headers or {"User-Agent": "dynamic-pricing-engine"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def fetch_posts(query: str, key: str) -> list[dict]:
    """Live twitterapi.io pagination. Key only in x-api-key header — never log the key."""
    pages: list[dict] = []
    cursor = ""
    collected = 0
    while collected < POST_CAP and len(pages) < 15:
        params = {"query": query, "queryType": "Latest", "cursor": cursor}
        url = SEARCH_URL + "?" + urllib.parse.urlencode(params)
        raw = _download(url, {"x-api-key": key, "User-Agent": "dynamic-pricing-engine"})
        page = json.loads(raw)
        if isinstance(page, dict) and page.get("error"):
            raise SystemExit(f"twitterapi.io refused the search: {page.get('message') or page.get('error')}")
        pages.append(page)
        batch = texts_from_pages([page], POST_CAP - collected)
        collected += len(batch)
        nxt = page.get("next_cursor")
        if collected >= POST_CAP or not page.get("has_next_page") or not nxt or nxt == cursor:
            break
        cursor = nxt
    return pages


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in {"cpi", "posts"}:
        raise SystemExit("Use: python3 -m app.apparel_refresh cpi|posts --query \"brand\"")
    if args[0] == "cpi":
        count = refresh_cpi(_download(FRED_URL))
        print(f"Wrote {count} months to {CPI_PATH}")
        return
    query_arg = ""
    if "--query" in args:
        query_arg = args[args.index("--query") + 1]
    built = posts_query(query_arg)
    key = os.environ.get("TWITTERAPI_IO_KEY", "").strip()
    if not key:
        print("No TWITTERAPI_IO_KEY. Sentiment file left as it is.")
        return
    try:
        pages = fetch_posts(built, key)
    except SystemExit:
        raise
    except Exception as exc:
        print(f"Post refresh failed ({exc}). Sentiment file left as it is.")
        return
    score, count = refresh_posts(pages, built)
    print(f"Appended score {score:.2f} from {count} posts.")


if __name__ == "__main__":
    main()