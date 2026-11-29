"""Static checks on index.html: the wording the shall table depends on."""

from pathlib import Path

from app import apparel

PAGE = Path(__file__).resolve().parents[1] / "app" / "static" / "index.html"


def _page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_page_does_not_score_posts_itself():
    page = _page()
    assert "POSITIVE_WORDS" not in page
    assert "Post mood" not in page
    assert "half weight" not in page
    assert apparel._POSITIVE and apparel._NEGATIVE


def test_price_step_says_recommendation_only():
    assert "Recommendation only" in _page()


def test_sliders_are_labelled_what_if_only():
    page = _page()
    assert "What-if · moves this chart only. The charge above stays." in page
    assert "The charge above stays" in page
    assert "Post mood" not in page


def test_help_explains_the_step_you_are_on():
    page = _page()
    assert 'aria-label="Help"' in page
    assert "Nothing here is sent to a till." in page
    assert "The charge uses that percent." in page
    assert "The chart does not change the charge." in page
    assert "They are units, not a shelf price." in page
    assert "manager" not in page.lower()


def test_no_season_wording_on_the_page():
    assert "Season path" not in _page()
    assert "season path" not in _page()


def test_sample_on_the_page_is_sku_89():
    page = _page()
    assert "Use the sample (women’s clothing, SKU 89)" in page
    assert 'form.product_code.value = "89"' in page
    assert 'form.stock_on_hand.value = "6"' in page
    assert 'form.unit_cost.value = "100"' in page


def test_page_does_not_recompute_the_demand_level():
    # The level formula lives in app/desk.py only; the page asks POST /curve.
    assert "0.3 *" not in _page()
