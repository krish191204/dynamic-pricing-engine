"""Route functions called directly: no socket, no network."""

from starlette.requests import Request

from app import main


def _request(signed_in: bool = True) -> Request:
    cookie = f"{main.COOKIE}={main.TOKEN}" if signed_in else ""
    return Request({"type": "http", "method": "POST", "path": "/", "headers": [(b"cookie", cookie.encode())]})


def _curve_body(**extra) -> main.CurveRequest:
    fields = {
        "forecast_base": 10,
        "current_price": 10,
        "sales_drop_percent": 10,
        "stock_on_hand": 50,
        "unit_cost": 5,
        "weeks_until_value_loss": 4,
    }
    fields.update(extra)
    return main.CurveRequest(**fields)


def test_health_reports_ten_agents():
    assert main.health() == {"status": "ok", "agents": 10}


def test_curve_and_runs_need_sign_in():
    assert main.rescore_curve(_curve_body(), _request(signed_in=False)).status_code == 401
    run = main.RunRequest(
        product_code="799",
        stock_on_hand=80,
        unit_cost=120,
        weeks_until_value_loss=6,
        competitor_price=250,
        sales_drop_percent=15,
        use_sample=True,
    )
    assert main.create_run(run, _request(signed_in=False)).status_code == 401


def test_kaggle_sample_run_is_a_recommendation():
    run = main.RunRequest(
        product_code="799",
        stock_on_hand=80,
        unit_cost=120,
        weeks_until_value_loss=6,
        competitor_price=250,
        sales_drop_percent=15,
        use_sample=True,
    )
    board = main.create_run(run, _request())["dashboard"]
    assert board["price_action"] == "season"
    assert board["status"] == "pending"
    assert board["suggested_price"] >= 120
    assert board["suggested_price"] <= board["current_price"] * 1.2 + 0.02


def test_curve_without_hits_leaves_posts_out():
    data = main.rescore_curve(_curve_body(sentiment=1.0, sentiment_hits=0), _request())
    assert data["sentiment_score"] == 0
    assert data["forecast_units"] == 10


def test_curve_with_twenty_hits_gives_half_weight():
    data = main.rescore_curve(_curve_body(sentiment=1.0, sentiment_hits=20), _request())
    assert data["sentiment_score"] == 0.5
    assert data["forecast_units"] == round(10 * (1 + 0.05 * 0.5), 2)
    assert data["price_curve"]
