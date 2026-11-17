"""Shared state passed through the ten specialist agents.

Think of RunContext as one clipboard for one Sunday-night decision.
SalesRow is one invoice line. WeekPoint is one Monday bucket. Agents
must not make a second clipboard; they write on this one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass
class SalesRow:
    """One usable line from the sales table, after intake has named the columns."""

    sold_on: date
    product_code: str
    unit_price: float
    quantity: float
    invoice: str = ""


@dataclass
class WeekPoint:
    """Units and average price for the week that starts on this Monday."""

    week_start: date
    quantity: float
    avg_price: float


@dataclass
class RunContext:
    """One analysis run. Agents read and fill their own fields."""

    product_code: str
    stock_on_hand: float
    unit_cost: float
    csv_path: str
    # Optional override for apparel sentiment.csv (scenario fixtures).
    sentiment_path: str | None = None
    # How long until unsold stock is worth nothing (spoilage, season, expiry).
    weeks_until_value_loss: float | None = None
    # A price observed in the market right now. The user supplies it.
    competitor_price: float | None = None
    # If our price rises 10%, sales fall by this many percent.
    sales_drop_percent: float | None = None
    # Used when the sales report has quantities and dates but no price column.
    stated_price: float | None = None
    intake_note: str = ""
    warnings: list[str] = field(default_factory=list)
    # Optional manager override after a recommendation: hold | mark_down | raise
    manager_override: str | None = None
    price_options: list[dict[str, Any]] = field(default_factory=list)

    raw_rows: list[SalesRow] = field(default_factory=list)  # every parsed line
    clean_rows: list[SalesRow] = field(default_factory=list)  # one product, after drops
    dropped: list[dict[str, Any]] = field(default_factory=list)  # invoice + reason
    weekly: list[WeekPoint] = field(default_factory=list)  # Monday buckets, oldest first

    # --- Forecast: shop base, then apparel multiplier (see app/apparel.py) ---
    forecast_units: float | None = None  # base × demand_level; PricingAgent reads this
    forecast_base: float | None = None  # pure four-week mean from ctx.weekly (C3)
    forecast_method: str = ""
    # CPI side (flow 2). index is NOT a dollar price for this SKU.
    apparel_move: float = 0.0
    apparel_index: float | None = None
    apparel_month: str = ""
    apparel_note: str = ""  # shown when CPI file missing or history too short
    # Posts side (flow 3). Slider on the page can override until next refresh.
    sentiment_score: float = 0.0
    sentiment_posts: int = 0
    sentiment_hits: int = 0
    sentiment_shrunk: float = 0.0
    sentiment_query: str = ""
    demand_level: float = 1.0
    beta: float = 0.05
    beta_status: str = "prior"
    beta_rank_ic: float | None = None
    units_from_shop: float | None = None
    units_from_cpi: float | None = None
    units_from_posts: float | None = None
    recent_average: float | None = None  # mean of the weeks before those four

    weeks_of_cover: float | None = None
    inventory_alert: str = ""
    inventory_reason: str = ""

    price_action: str = ""  # hold | mark_down | raise | season
    season_weeks: list[dict[str, Any]] = field(default_factory=list)
    season_path_profit: float | None = None
    season_hold_profit: float | None = None
    season_horizon: int = 0
    backtest: dict[str, Any] = field(default_factory=dict)
    current_price: float | None = None
    suggested_price: float | None = None
    pricing_reason: str = ""

    guardrail_notes: list[str] = field(default_factory=list)
    blocked: bool = False

    mape: float | None = None
    evaluation_note: str = ""

    approval_status: str = "pending"  # pending | approved | overridden
    dashboard: dict[str, Any] = field(default_factory=dict)

    errors: list[str] = field(default_factory=list)
    agent_log: list[str] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        # Any message in errors stops the later agents. Dashboard still runs.
        return bool(self.errors)
