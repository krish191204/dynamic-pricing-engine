"""Static checks on index.html: the wording the shall table depends on."""

import re
from pathlib import Path

from app import apparel

PAGE = Path(__file__).resolve().parents[1] / "app" / "static" / "index.html"


def _page() -> str:
    return PAGE.read_text(encoding="utf-8")


def _words(name: str) -> set[str]:
    match = re.search(rf"const {name} = \[(.*?)\];", _page(), re.S)
    assert match, f"{name} not found in index.html"
    return set(re.findall(r'"([a-z]+)"', match.group(1)))


def test_paste_word_lists_match_python():
    assert _words("POSITIVE_WORDS") == set(apparel._POSITIVE)
    assert _words("NEGATIVE_WORDS") == set(apparel._NEGATIVE)


def test_price_step_says_recommendation_only():
    assert "Recommendation only" in _page()


def test_sliders_are_labelled_what_if_only():
    page = _page()
    assert "What-if · moves this chart only. The charge above stays." in page
    assert "The charge above did not change." in page


def test_no_season_wording_on_the_page():
    assert "Season path" not in _page()
    assert "season path" not in _page()


def test_help_explains_the_step_you_are_on():
    page = _page()
    assert 'aria-label="Help"' in page
    assert "Nothing here is sent to a till." in page
    assert "The charge uses that percent." in page
    assert "The sliders move the chart only." in page
    assert "They are units, not a shelf price." in page
    assert "manager" not in page.lower()


def test_page_does_not_recompute_the_demand_level():
    # The level formula lives in app/desk.py only; the page asks POST /curve.
    assert "0.3 *" not in _page()
