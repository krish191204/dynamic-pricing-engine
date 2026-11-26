from pathlib import Path

from app.agents.guardrail_agent import GuardrailAgent
from app.context import RunContext
from app.desk import season_path
from app.orchestrator import run_analysis

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_sales.csv"


def assert_season_board(board, *, unit_cost, weeks_until_value_loss):
    assert board["price_action"] == "season"
    current = board["current_price"]
    plan = season_path(
        current,
        board["forecast_units"],
        board["sales_drop_percent"],
        board["stock_on_hand"],
        unit_cost,
        weeks_until_value_loss,
    )
    assert board["suggested_price"] == plan.first_price
    assert board["suggested_price"] >= unit_cost
    assert board["suggested_price"] <= current * 1.2 + 0.02
    assert board["season_horizon"] == min(12, max(1, int(round(weeks_until_value_loss))))
    backtest = " ".join(board["workbook"].get("backtest", {}).get("lines", []))
    assert "On the demand curve you typed" in backtest


def analyse(csv_path, product, **extra):
    fields = {
        "stock_on_hand": 0,
        "unit_cost": 0,
        "weeks_until_value_loss": 4,
        "competitor_price": 70,
        "sales_drop_percent": 15,
    }
    fields.update(extra)
    return run_analysis(
        str(csv_path),
        product,
        fields.pop("stock_on_hand"),
        fields.pop("unit_cost"),
        **fields,
    )


def test_refuses_to_forecast_without_market_inputs():
    result = run_analysis(str(SAMPLE), "ANY-SKU", stock_on_hand=10, unit_cost=5)
    assert any("market price" in error for error in result["errors"])
    assert any("loses its value" in error for error in result["errors"])
    assert result["dashboard"]["status"] == "failed"


def test_ten_agents_run_and_recommend_markdown_when_stock_is_high():
    result = analyse(SAMPLE, "JACKET-01", stock_on_hand=400, unit_cost=40)
    assert result["errors"] == []
    assert len(result["agent_log"]) == 10
    board = result["dashboard"]
    assert board["forecast_base"] == 65.0
    assert board["beta_status"] == "prior"
    assert board["beta"] == 0.05
    assert_season_board(board, unit_cost=40, weeks_until_value_loss=4)
    assert board["inventory_alert"] == "clear"
    assert board["status"] == "pending"
    assert board["workbook"].get("season", {}).get("lines")


def test_cancelled_invoice_is_dropped():
    result = analyse(SAMPLE, "JACKET-01", stock_on_hand=400, unit_cost=40)
    dropped = result["dashboard"]["dropped"]
    assert any("cancelled" in line for line in dropped)
    assert any("HAT-02" in line for line in dropped)
    assert result["dashboard"]["dropped_rows"] == 2


def test_unknown_product_is_not_mixed_with_other_rows():
    flawed = Path(__file__).resolve().parents[1] / "data" / "flawed_sales.csv"
    result = analyse(
        flawed,
        "Fresh bread",
        stock_on_hand=200,
        unit_cost=1.2,
        weeks_until_value_loss=2,
        competitor_price=1.8,
        sales_drop_percent=15,
    )
    assert result["dashboard"]["status"] == "failed"
    assert any("BREAD-01" in error and "CAKE-02" in error for error in result["errors"])


def test_flawed_bread_file_stays_on_one_product_and_names_problems():
    flawed = Path(__file__).resolve().parents[1] / "data" / "flawed_sales.csv"
    result = analyse(
        flawed,
        "bread-01",
        stock_on_hand=200,
        unit_cost=1.2,
        weeks_until_value_loss=2,
        competitor_price=1.8,
        sales_drop_percent=15,
    )
    assert result["errors"] == []
    board = result["dashboard"]
    assert board["product_code"] == "BREAD-01"
    assert board["forecast_base"] == 27.5
    assert board["forecast_units"] == 27.47
    assert board["current_price"] == 2.81
    assert_season_board(board, unit_cost=1.2, weeks_until_value_loss=2)
    assert all(week["week"] != "2024-04-01" for week in board["history"])
    text = " ".join(board["warnings"] + board["dropped"])
    assert "CAKE-02" in text
    assert "03/04/2024" in text
    assert "does not equal" in text
    assert "weak guess" in board["evaluation"]


def test_thin_stock_can_raise_when_forecast_jumps(tmp_path: Path):
    csv_path = tmp_path / "surge.csv"
    # Earlier weeks are quiet, last four weeks jump.
    lines = ["date,product,price,quantity,invoice"]
    quiet = ["2024-08-05", "2024-08-12", "2024-08-19", "2024-08-26"]
    busy = ["2024-09-02", "2024-09-09", "2024-09-16", "2024-09-23"]
    for index, day in enumerate(quiet):
        lines.append(f"{day},PHONE-1,100,20,Q{index}")
    for index, day in enumerate(busy):
        lines.append(f"{day},PHONE-1,100,80,B{index}")
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = analyse(
        csv_path,
        "PHONE-1",
        stock_on_hand=30,
        unit_cost=50,
        weeks_until_value_loss=12,
        competitor_price=110,
        sales_drop_percent=10,
    )
    assert result["dashboard"]["price_action"] == "season"
    assert result["dashboard"]["inventory_alert"] == "reorder"


def test_guardrail_blocks_price_below_cost(tmp_path: Path):
    csv_path = tmp_path / "cheap.csv"
    lines = ["date,product,price,quantity,invoice"]
    days = ["2024-08-05", "2024-08-12", "2024-08-19", "2024-08-26", "2024-09-02"]
    for index, day in enumerate(days):
        qty = 10 if index < 4 else 2
        lines.append(f"{day},MUG-1,10,{qty},M{index}")
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # Cost is above the current price, so a markdown would fall through the floor.
    result = analyse(
        csv_path,
        "MUG-1",
        stock_on_hand=500,
        unit_cost=12,
        weeks_until_value_loss=8,
        competitor_price=9,
        sales_drop_percent=10,
    )
    assert result["dashboard"]["suggested_price"] >= 12


def test_cost_above_the_20_percent_fence_stops_the_run(tmp_path: Path):
    csv_path = tmp_path / "dear.csv"
    lines = ["date,product,price,quantity,invoice"]
    days = ["2024-08-05", "2024-08-12", "2024-08-19", "2024-08-26", "2024-09-02"]
    for index, day in enumerate(days):
        lines.append(f"{day},MUG-1,10,10,M{index}")
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # Cost 13 vs shelf 10: no price is both at least cost and within 20% of 10.
    result = analyse(
        csv_path,
        "MUG-1",
        stock_on_hand=50,
        unit_cost=13,
        weeks_until_value_loss=4,
        competitor_price=12,
        sales_drop_percent=10,
    )
    assert result["dashboard"]["status"] == "failed"
    assert any("more than 20% above" in error for error in result["errors"])


def test_guardrail_never_ends_under_cost():
    ctx = RunContext(product_code="MUG-1", stock_on_hand=10, unit_cost=13, csv_path="unused.csv")
    ctx.current_price = 10
    ctx.suggested_price = 10
    GuardrailAgent().run(ctx)
    assert ctx.suggested_price >= 13
    assert ctx.blocked


def test_guardrail_caps_a_big_raise_at_20_percent():
    ctx = RunContext(product_code="MUG-1", stock_on_hand=10, unit_cost=5, csv_path="unused.csv")
    ctx.current_price = 10
    ctx.suggested_price = 20
    GuardrailAgent().run(ctx)
    assert ctx.suggested_price == 12
    assert not ctx.blocked


def test_uci_hanging_heart_sample_raises_and_asks_to_reorder():
    uci = Path(__file__).resolve().parents[1] / "data" / "uci_85123A.csv"
    result = analyse(
        uci,
        "85123A",
        stock_on_hand=400,
        unit_cost=1.2,
        weeks_until_value_loss=8,
        competitor_price=2.55,
        sales_drop_percent=15,
    )
    assert result["errors"] == []
    assert len(result["agent_log"]) == 10
    board = result["dashboard"]
    assert len(board["history"]) == 53
    assert board["forecast_base"] == 908.5
    assert board["forecast_units"] == 907.4
    assert board["current_price"] == 2.87
    assert_season_board(board, unit_cost=1.2, weeks_until_value_loss=8)
    assert board["mape"] == 32.1
    assert "weak guess" not in board["evaluation"]
    assert board["inventory_alert"] == "reorder"
    assert board["weeks_of_cover"] == 0.44
    hold = next(option for option in board["price_options"] if option["action"] == "hold")
    assert hold["profit"] == 668
    dropped = " ".join(board["dropped"])
    assert "cancelled" in dropped
    assert "71053" in dropped
    assert board["dropped_rows"] == 68
    assert any("mixes prices" in note for note in board["warnings"])
