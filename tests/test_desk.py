from app.desk import (
    PRIOR_BETA,
    apply_news_forecast,
    estimate_beta,
    season_path,
    shrink_score,
)
from app.desk import rule_replay  # noqa: F401 — exported for pipeline tests
from datetime import date

from app.context import WeekPoint


def test_shrink_one_love_is_not_full_prior():
    raw = 1.0
    shrunk = shrink_score(raw, 1)
    assert abs(shrunk - 1 / 21) < 1e-6
    news = apply_news_forecast(100.0, 0.0, raw, 1, PRIOR_BETA, "prior")
    lift = news.forecast_units / 100 - 1
    assert lift < 0.01


def test_beta_prior_with_few_rows():
    beta, status, ic = estimate_beta([], [10.0, 11, 12, 13, 14])
    assert beta == PRIOR_BETA
    assert status == "prior"
    assert ic is None


def test_beta_estimated_when_positive_ic_series():
    weekly = [100.0, 102, 104, 106, 108, 112, 116, 120, 124, 128, 132, 136]
    rows = []
    for index in range(len(weekly)):
        raw = 0.8 if index % 2 == 0 else -0.5
        rows.append((f"2024-01-{index + 1:02d}", raw, 40))
    beta, status, ic = estimate_beta(rows, weekly)
    assert status == "estimated"
    assert beta != PRIOR_BETA


def test_beta_rejected_when_ic_negative():
    weekly = [100.0, 90, 80, 70, 60, 50, 40, 30, 20, 10, 5, 2]
    rows = [(f"2024-02-{i:02d}", 1.0, 25) for i in range(1, 13)]
    beta, status, ic = estimate_beta(rows, weekly)
    assert status in {"rejected", "prior"}
    if ic is not None and ic <= -0.05:
        assert status == "rejected"
        assert beta == 0.0


def test_season_path_first_price_within_twenty_percent():
    plan = season_path(80.0, 65.0, 15.0, 400, 40, 4)
    assert plan.weeks
    assert plan.first_price >= 40
    assert plan.first_price <= 80 * 1.2 + 0.01
    assert len(plan.weeks) == min(12, 4)


def test_rule_replay_needs_five_weeks():
    weeks = [
        WeekPoint(date(2024, 1, 1), 50, 70),
        WeekPoint(date(2024, 1, 8), 55, 70),
        WeekPoint(date(2024, 1, 15), 60, 70),
        WeekPoint(date(2024, 1, 22), 58, 70),
    ]
    out = rule_replay(weeks, 400, 40, 15, 4)
    assert out["usable"] is False