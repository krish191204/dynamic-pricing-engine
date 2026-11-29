"""Three clothing SKUs chosen because each one breaks a different check.

799 is already covered. The other long-enough SKUs mostly confirm that a
finished run stays inside the fences. These three do not:

- 77: the fitted slope is positive, so it is not a sales-fall.
- 708: one invoice is 899, more than double the usual shelf near 280.
- 1719: six weeks, R² 0.75, and a slope near -8. The workbook still calls that
  usable. The charge must keep the typed 15%.
"""

import csv
from pathlib import Path

from app.desk import season_path
from app.orchestrator import run_analysis

CLOTHING = Path(__file__).resolve().parents[1] / "data" / "apparel" / "kaggle_women_clothing_sales.csv"


def _prices(sku: str) -> list[float]:
    found = []
    with CLOTHING.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["product"].strip() == sku:
                found.append(float(row["price"]))
    return found


def _run(sku: str):
    low = min(price for price in _prices(sku) if price > 0)
    cost = round(low * 0.4, 2)
    result = run_analysis(
        str(CLOTHING),
        sku,
        stock_on_hand=40,
        unit_cost=cost,
        weeks_until_value_loss=6,
        competitor_price=low,
        sales_drop_percent=15,
    )
    assert result["errors"] == []
    board = result["dashboard"]
    assert board["suggested_price"] >= cost
    assert board["suggested_price"] <= board["current_price"] * 1.2 + 0.02
    plan = season_path(
        board["current_price"],
        board["forecast_units"],
        15,
        board["stock_on_hand"],
        cost,
        6,
    )
    assert board["suggested_price"] == plan.first_price
    return board, cost


def test_positive_slope_is_not_called_a_cut():
    board, _cost = _run("77")
    fit = board["workbook"]["from_your_weeks"]
    assert fit["elasticity"] > 0
    assert fit["r_squared"] >= 0.15
    assert fit["usable"] is False
    note = fit["note"].lower()
    assert "cut" not in note
    assert "not a sales-fall" in note
    assert "weak guess" in board["evaluation"]


def test_one_invoice_far_above_the_shelf_is_named():
    prices = _prices("708")
    assert prices.count(899) == 1
    board, _cost = _run("708")
    fit = board["workbook"]["from_your_weeks"]
    warnings = " ".join(board["warnings"])
    assert "899" in warnings
    assert "still in the weeks" in warnings
    assert fit["r_squared"] < 0.15
    assert "sketch" in fit["note"]
    assert "weak guess" in board["evaluation"]


def test_steep_short_fit_does_not_replace_the_typed_percent():
    board, _cost = _run("1719")
    fit = board["workbook"]["from_your_weeks"]
    assert fit["weeks_used"] < 8
    assert fit["usable"] is True
    assert fit["r_squared"] >= 0.15
    assert fit["elasticity"] < -5
    assert fit["implied_drop_percent"] > 40
    assert "sketch" not in fit["note"]
    assert "weak guess" not in board["evaluation"]
    assert "percent you typed" in " ".join(board["workbook"]["demand"]["lines"])
