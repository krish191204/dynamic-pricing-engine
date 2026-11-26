"""Arena: pricing rules. Owner: Sunny.

Recommends the first week of a season markdown path.
Still scores hold, markdown, raise, and market for the table.
"""

from __future__ import annotations

from app.agents.base import Agent
from app.context import RunContext
from app.desk import rule_replay, season_path
from app.pricing_math import score_price


class PricingAgent(Agent):
    name = "pricing"
    arena = "pricing"
    owner = "Sunny"

    def run(self, ctx: RunContext) -> RunContext:
        if ctx.failed:
            return ctx
        forecast = ctx.forecast_units or 0
        current = ctx.current_price or 0
        drop = ctx.sales_drop_percent if ctx.sales_drop_percent is not None else 0
        horizon = ctx.weeks_until_value_loss or 0
        candidates = [
            ("hold", current),
            ("mark_down", round(current * 0.85, 2)),
            ("raise", round(current * 1.10, 2)),
        ]
        if ctx.competitor_price and ctx.competitor_price > 0:
            candidates.append(("match_market", round(ctx.competitor_price, 2)))

        options = []
        for action, price in candidates:
            if current <= 0:
                continue
            move = (price - current) / current
            if abs(move) > 0.20:
                price = round(current * (1 + 0.20 * (1 if move > 0 else -1)), 2)
            scored = score_price(
                price,
                current,
                forecast,
                drop,
                ctx.stock_on_hand,
                ctx.unit_cost,
                horizon,
            )
            if scored is None:
                continue
            scored["action"] = action
            options.append(scored)
        ctx.price_options = options

        if current > 0 and ctx.unit_cost > current * 1.5:
            ctx.errors.append(
                f"Unit cost {ctx.unit_cost:g} is far above the price in the sales history ({current:g}). "
                "Those are not the same product. Untick the sample, or paste a history whose prices match this cost."
            )
            return ctx

        plan = season_path(
            current,
            forecast,
            drop,
            ctx.stock_on_hand,
            ctx.unit_cost,
            horizon,
        )
        if not plan.weeks and ctx.stock_on_hand > 0 and ctx.unit_cost > current:
            ctx.errors.append(
                f"Unit cost {ctx.unit_cost:g} is more than 20% above the current price {current:g}. "
                "No week-1 price covers cost inside the 20% step, so there is nothing safe to recommend. "
                "Check the unit cost against the prices in the sales file."
            )
            return ctx
        ctx.price_action = "season"
        ctx.suggested_price = plan.first_price
        ctx.season_weeks = plan.weeks
        ctx.season_path_profit = plan.path_profit
        ctx.season_hold_profit = plan.hold_profit
        ctx.season_horizon = plan.horizon
        ctx.backtest = rule_replay(
            ctx.weekly,
            ctx.stock_on_hand,
            ctx.unit_cost,
            drop,
            horizon,
        )
        delta = round(plan.path_profit - plan.hold_profit, 2)
        sign = "above" if delta >= 0 else "below"
        ctx.pricing_reason = (
            f"The plan for the {plan.horizon} weeks left starts at {plan.first_price:g}. "
            f"Its profit {plan.path_profit:g} is {sign} holding {current:g} "
            f"every week ({plan.hold_profit:g}) by {abs(delta):g} on the same demand rule."
        )
        self.note(ctx, ctx.price_action)
        return ctx