"""Season pricing desk: news forecast, markdown path, rule replay."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.factor_desk import spearman
from app.pricing_math import price_curve, score_price

INDUSTRY_PASS_THROUGH = 0.30
PRIOR_BETA = 0.05
BETA_CLAMP = 0.20
LEVEL_FLOOR = 0.80
LEVEL_CEILING = 1.20
SHRINK_PRIOR = 20
MIN_SENTIMENT_ROWS = 8


@dataclass(frozen=True)
class NewsForecast:
    forecast_units: float
    forecast_base: float
    units_from_shop: float
    units_from_cpi: float
    units_from_posts: float
    demand_level: float
    beta: float
    beta_status: str  # prior | estimated | rejected
    shrunk: float
    raw_score: float
    sentiment_hits: int
    rank_ic: float | None


@dataclass(frozen=True)
class SeasonPlan:
    first_price: float
    path_profit: float
    hold_profit: float
    weeks: list[dict[str, Any]]  # price, sold, stock_after
    horizon: int


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def shrink_score(raw: float, hits: int) -> float:
    hits = int(hits)
    if hits <= 0:
        return 0.0
    return clamp(raw * hits / (hits + SHRINK_PRIOR), -1.0, 1.0)


def week_demand(price: float, current: float, forecast: float, drop: float) -> float:
    if current <= 0:
        return 0.0
    move = (price - current) / current
    factor = 1 + move * (-float(drop) / 10)
    return max(0.0, float(forecast) * factor)


def _legal_price(price: float, ref: float, cost: float) -> bool:
    if price < cost - 1e-9:
        return False
    if ref <= 0:
        return ref == 0
    return abs(price - ref) / ref <= 0.2001


def _stock_index(levels: list[float], stock: float) -> int:
    return min(range(len(levels)), key=lambda index: abs(levels[index] - stock))


def estimate_beta(
    sentiment_rows: list[tuple[str, float, int]],
    weekly_qty: list[float],
) -> tuple[float, str, float | None]:
    """sentiment_rows: (week_start, raw_score, hits) oldest first."""
    if len(sentiment_rows) < MIN_SENTIMENT_ROWS or len(weekly_qty) < 5:
        return PRIOR_BETA, "prior", None

    residuals: list[float] = []
    factors: list[float] = []
    for index in range(4, len(weekly_qty)):
        base = sum(weekly_qty[index - 4 : index]) / 4
        if base <= 0:
            continue
        residual = (weekly_qty[index] - base) / base
        sent_index = index - 1
        if sent_index >= len(sentiment_rows):
            break
        _week, raw, hits = sentiment_rows[sent_index]
        factor = shrink_score(raw, hits)
        residuals.append(residual)
        factors.append(factor)

    if len(residuals) < 5:
        return PRIOR_BETA, "prior", None

    ic = spearman(factors, residuals)
    if ic is None or ic < 0.05:
        if ic is not None and ic <= -0.05:
            return 0.0, "rejected", ic
        return PRIOR_BETA, "prior", ic

    n = len(residuals)
    mean_f = sum(factors) / n
    mean_r = sum(residuals) / n
    var_f = sum((value - mean_f) ** 2 for value in factors)
    if var_f < 1e-12:
        return PRIOR_BETA, "prior", ic
    slope = sum((factors[i] - mean_f) * (residuals[i] - mean_r) for i in range(n)) / var_f
    weight = n / (n + 8)
    beta = weight * slope + (1 - weight) * PRIOR_BETA
    beta = clamp(beta, -BETA_CLAMP, BETA_CLAMP)
    return beta, "estimated", ic


def apply_news_forecast(
    forecast_base: float,
    industry_move: float,
    raw_score: float,
    hits: int,
    beta: float,
    beta_status: str,
    rank_ic: float | None = None,
) -> NewsForecast:
    base = float(forecast_base)
    shrunk = shrink_score(raw_score, hits)
    cpi_factor = 1 - INDUSTRY_PASS_THROUGH * float(industry_move)
    after_cpi = base * cpi_factor
    raw_units = after_cpi * (1 + float(beta) * shrunk)
    ratio = raw_units / base if base > 0 else 1.0
    ratio = clamp(ratio, LEVEL_FLOOR, LEVEL_CEILING)
    forecast_units = round(base * ratio, 2)
    units_from_shop = round(base, 2)
    units_from_cpi = round(after_cpi - base, 2)
    units_from_posts = round(forecast_units - after_cpi, 2)
    return NewsForecast(
        forecast_units=forecast_units,
        forecast_base=round(base, 2),
        units_from_shop=units_from_shop,
        units_from_cpi=units_from_cpi,
        units_from_posts=units_from_posts,
        demand_level=round(ratio, 4),
        beta=round(float(beta), 4),
        beta_status=beta_status,
        shrunk=round(shrunk, 4),
        raw_score=round(float(raw_score), 4),
        sentiment_hits=int(hits),
        rank_ic=None if rank_ic is None else round(rank_ic, 3),
    )


def _candidate_prices(
    current: float,
    forecast: float,
    drop: float,
    stock: float,
    cost: float,
    horizon: float,
) -> list[float]:
    curve = price_curve(current, forecast, drop, stock, cost, horizon, anchors=[current])
    prices = sorted({round(point["price"], 2) for point in curve})
    if not prices:
        prices = [round(current, 2)]
    if len(prices) > 18:
        step = max(1, len(prices) // 18)
        prices = [prices[i] for i in range(0, len(prices), step)]
    if round(current, 2) not in prices:
        prices.append(round(current, 2))
        prices.sort()
    return prices


def season_path(
    current: float,
    forecast: float,
    drop: float,
    stock: float,
    cost: float,
    horizon: float,
) -> SeasonPlan:
    """Backward induction on stock buckets. First-week price is the recommendation."""
    current = float(current)
    forecast = float(forecast)
    drop = float(drop or 0)
    start_stock = float(stock)
    cost = float(cost)
    weeks_h = min(12, max(1, int(round(float(horizon)))))

    prices = _candidate_prices(current, forecast, drop, start_stock, cost, horizon)
    price_index = {price: index for index, price in enumerate(prices)}

    if start_stock <= 250:
        stock_levels = [float(level) for level in range(int(start_stock) + 1)]
    else:
        step = max(1, int(math.ceil(start_stock / 200)))
        stock_levels = [float(value) for value in range(0, int(start_stock) + 1, step)]
        if stock_levels[-1] != start_stock:
            stock_levels.append(start_stock)

    memo: dict[tuple[int, int, int], tuple[float, tuple[Any, ...]]] = {}

    def solve(week: int, stock_i: int, last_price_i: int) -> tuple[float, tuple[Any, ...]]:
        key = (week, stock_i, last_price_i)
        if key in memo:
            return memo[key]
        stock_left = stock_levels[stock_i]
        if week >= weeks_h or stock_left <= 0:
            memo[key] = (0.0, ())
            return memo[key]

        ref = current if week == 0 else prices[last_price_i]
        best_value = -1e30
        best_path: tuple[Any, ...] = ()

        for price in prices:
            if week == 0:
                if not _legal_price(price, current, cost):
                    continue
            elif not _legal_price(price, ref, cost):
                continue
            demand_ref = current if week == 0 else prices[last_price_i]
            demand = week_demand(price, demand_ref, forecast, drop)
            sold = min(stock_left, demand)
            revenue = price * sold
            next_stock = stock_left - sold
            next_i = _stock_index(stock_levels, next_stock)
            sub_value, sub_tail = solve(week + 1, next_i, price_index[price])
            total = revenue + sub_value
            step_record = (round(price, 2), round(sold, 2), round(next_stock, 2))
            path = (step_record,) + sub_tail
            if total > best_value:
                best_value = total
                best_path = path

        if not best_path:
            memo[key] = (0.0, ())
            return memo[key]
        memo[key] = (best_value, best_path)
        return memo[key]

    start_pi = price_index.get(round(current, 2), 0)
    path_value, path_steps = solve(0, _stock_index(stock_levels, start_stock), start_pi)
    path_profit = round(path_value - cost * start_stock, 2)

    hold_value = 0.0
    stock_left = start_stock
    for _week in range(weeks_h):
        if stock_left <= 0:
            break
        scored = score_price(current, current, forecast, drop, stock_left, cost, 1)
        if not scored:
            break
        sold = scored["sellable"]
        hold_value += current * sold
        stock_left -= sold
    hold_profit = round(hold_value - cost * start_stock, 2)

    weeks: list[dict[str, Any]] = []
    for price, sold, stock_after in path_steps[:weeks_h]:
        weeks.append({"price": price, "sold": sold, "stock_after": stock_after})
    first_price = weeks[0]["price"] if weeks else round(current, 2)

    return SeasonPlan(
        first_price=first_price,
        path_profit=path_profit,
        hold_profit=hold_profit,
        weeks=weeks,
        horizon=weeks_h,
    )


def rule_replay(
    weekly: list[Any],
    stock: float,
    cost: float,
    drop: float,
    horizon: float,
) -> dict[str, Any]:
    """Replay on the typed demand curve. Forecast at each week is the four-week mean only."""
    if len(weekly) < 5:
        return {
            "usable": False,
            "note": "The replay needs at least five weeks of sales history.",
        }

    qty = [float(point.quantity) for point in weekly]
    prices = [float(point.avg_price) for point in weekly]
    rule_total = 0.0
    hold_total = 0.0
    steps = 0

    for index in range(4, len(weekly) - 1):
        base = sum(qty[index - 4 : index]) / 4
        shelf = prices[index]
        if shelf <= 0 or base <= 0:
            continue
        plan = season_path(shelf, base, drop, stock, cost, 1)
        rule_scored = score_price(plan.first_price, shelf, base, drop, stock, cost, 1)
        hold_scored = score_price(shelf, shelf, base, drop, stock, cost, 1)
        if rule_scored and hold_scored:
            rule_total += rule_scored["profit"]
            hold_total += hold_scored["profit"]
            steps += 1

    ic = None
    if len(qty) >= 5:
        forward = qty[1:]
        shelf_factor = prices[:-1]
        pairs = [(left, right) for left, right in zip(shelf_factor, forward) if left > 0 and right > 0]
        if len(pairs) >= 4:
            ic = spearman([left for left, _right in pairs], [right for _left, right in pairs])

    return {
        "usable": steps > 0,
        "steps": steps,
        "rule_profit": round(rule_total, 2),
        "hold_profit": round(hold_total, 2),
        "delta": round(rule_total - hold_total, 2),
        "rank_ic": ic,
        "note": "",
    }