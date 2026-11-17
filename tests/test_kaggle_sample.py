from pathlib import Path

from app.orchestrator import run_analysis

SKU = Path(__file__).resolve().parents[1] / "data" / "apparel" / "kaggle_sku_799.csv"
SOURCE = Path(__file__).resolve().parents[1] / "data" / "apparel" / "SOURCE.txt"


def test_kaggle_sku_799_file_is_present_and_attributed():
    assert SKU.is_file()
    assert SOURCE.is_file()
    text = SOURCE.read_text(encoding="utf-8")
    assert "kaggle.com" in text
    assert "shilongzhuang" in text


def test_kaggle_sku_799_runs_season_path():
    result = run_analysis(
        str(SKU),
        "799",
        stock_on_hand=80,
        unit_cost=120,
        weeks_until_value_loss=6,
        competitor_price=250,
        sales_drop_percent=15,
    )
    assert result["errors"] == []
    board = result["dashboard"]
    assert len(board["history"]) >= 8
    assert board["forecast_base"] == 21.5
    assert board["price_action"] == "season"
    assert board["suggested_price"] >= 120
    assert board["suggested_price"] <= board["current_price"] * 1.2 + 0.05
    assert board["insights"]
    assert any("Charge" in line for line in board["insights"])
