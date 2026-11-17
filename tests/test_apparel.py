from pathlib import Path

import io
import sys

from app.apparel import (
    CPI_PATH,
    SENTIMENT_PATH,
    ApparelSignals,
    demand_level,
    industry_move,
    parse_cpi_csv,
    read_signals,
    score_texts,
    texts_from_pages,
)
from app.desk import apply_news_forecast, shrink_score
from app.apparel_refresh import refresh_cpi, refresh_posts
from app.orchestrator import run_analysis


def test_demand_level_formula():
    assert demand_level(0, 0) == 1.0
    assert demand_level(0, 1) == 1.05
    assert abs(demand_level(0.01, 0) - 0.997) < 0.001
    assert demand_level(2.0, 0) == 0.80
    assert demand_level(-2.0, 1) == 1.20


def test_parse_cpi_fred_header():
    snippet = "observation_date,CPIAPPSL\n2026-07-01,136.434\n2026-10-01,136.985\n"
    rows = parse_cpi_csv(snippet)
    move, idx, month, note = industry_move(rows)
    assert month == "2026-10"
    assert idx == 136.985
    assert move > 0


def test_read_signals_missing_cpi(tmp_path: Path, monkeypatch):
    missing = tmp_path / "cpi.csv"
    sentiment = tmp_path / "sentiment.csv"
    sentiment.write_text("week_start,score,posts,hits,query\n2026-11-10,0,0,0,\n", encoding="utf-8")
    signals = read_signals(cpi_path=missing, sentiment_path=sentiment)
    assert signals.move == 0
    assert signals.score == 0


def test_score_texts_words():
    assert score_texts("love this jacket") == (1.0, 1)
    assert score_texts("hate it disappointing") == (-1.0, 2)
    assert score_texts("") == (0.0, 0)


def test_refresh_cpi_writes_month_index(tmp_path: Path):
    body = "observation_date,CPIAPPSL\n2026-09-01,100\n2026-10-01,101\n"
    dest = tmp_path / "cpi_apparel.csv"
    count = refresh_cpi(body, path=dest)
    assert count == 2
    text = dest.read_text(encoding="utf-8")
    assert text.startswith("month,index")
    assert "2026-10,101" in text


def test_refresh_posts_positive_and_negative(tmp_path: Path):
    path = tmp_path / "sentiment.csv"
    path.write_text("week_start,score,posts,hits,query\n", encoding="utf-8")
    pos = [{"tweets": [{"text": "love this jacket"}], "has_next_page": False}]
    score, count = refresh_posts(pos, "brand -filter:replies", path=path)
    assert score > 0
    assert count == 1
    neg = [{"tweets": [{"text": "hate disappointing"}], "has_next_page": False}]
    score2, _ = refresh_posts(neg, "brand", path=path)
    assert score2 < 0


def test_texts_from_pages_stops_at_cap():
    page = {"tweets": [{"text": f"tweet {i}"} for i in range(30)], "has_next_page": True}
    assert len(texts_from_pages([page], cap=200)) == 30
    assert len(texts_from_pages([page], cap=5)) == 5


def test_seeded_files_present():
    assert CPI_PATH.is_file()
    assert SENTIMENT_PATH.is_file()
    signals = read_signals()
    assert signals.index is not None
    assert signals.month


def test_texts_from_pages_stops_at_200_despite_has_next():
    page = {
        "tweets": [{"text": f"tweet {i}"} for i in range(20)],
        "has_next_page": True,
        "next_cursor": "more",
    }
    pages = [page] * 20
    assert len(texts_from_pages(pages, cap=200)) == 200


def test_posts_refresh_without_key_leaves_file(tmp_path: Path, monkeypatch):
    path = tmp_path / "sentiment.csv"
    before = "week_start,score,posts,hits,query\n2026-11-10,0,0,0,\n"
    path.write_text(before, encoding="utf-8")
    monkeypatch.delenv("TWITTERAPI_IO_KEY", raising=False)
    monkeypatch.setattr("app.apparel_refresh.SENTIMENT_PATH", path)
    from app.apparel_refresh import main

    buf = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buf)
    main(["posts", "--query", "jacket brand"])
    assert path.read_text(encoding="utf-8") == before
    assert "No TWITTERAPI_IO_KEY" in buf.getvalue()


def test_jacket_forecast_base_unchanged_sentiment_one_shifts_units(monkeypatch):
    from app.agents import forecast_agent

    seeded = read_signals()
    monkeypatch.setattr(
        forecast_agent,
        "read_signals",
        lambda: ApparelSignals(
            move=seeded.move,
            index=seeded.index,
            month=seeded.month,
            score=1.0,
            posts=1,
            hits=1,
            query="demo",
            note=seeded.note,
        ),
    )
    result = run_analysis(
        "data/sample_sales.csv",
        "JACKET-01",
        stock_on_hand=400,
        unit_cost=40,
        weeks_until_value_loss=4,
        competitor_price=70,
        sales_drop_percent=15,
    )
    board = result["dashboard"]
    assert board["forecast_base"] == 65.0
    news = apply_news_forecast(65.0, seeded.move, 1.0, 1, 0.05, "prior")
    assert board["forecast_units"] == news.forecast_units
    assert shrink_score(1.0, 1) < 0.1
    assert board["price_action"] == "season"