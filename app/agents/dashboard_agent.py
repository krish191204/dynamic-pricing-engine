"""Arena: dashboard and approval. Owners: Hei and Alvin.

Builds the manager view and applies an optional override.
Prices stay recommendations until a person approves them.
"""

from __future__ import annotations

from app.agents.base import Agent
from app.context import RunContext
from app.pricing_math import price_curve
from app.workbook import explain_run, manager_insights


class DashboardAgent(Agent):
    name = "dashboard"
    arena = "dashboard"
    owner = "Hei"

    def run(self, ctx: RunContext) -> RunContext:
        if ctx.failed:
            ctx.approval_status = "failed"
            ctx.dashboard = {"status": "failed", "errors": ctx.errors}
            return ctx
        action = ctx.price_action
        status = "pending"
        # The form does not send an override yet. The API accepts hold, mark_down, or raise.
        if ctx.manager_override:
            action = ctx.manager_override
            status = "overridden"
            if action == "hold":
                ctx.suggested_price = ctx.current_price
            elif action == "mark_down" and ctx.current_price is not None:
                ctx.suggested_price = round(ctx.current_price * 0.85, 2)
            elif action == "raise" and ctx.current_price is not None:
                ctx.suggested_price = round(ctx.current_price * 1.10, 2)
            # Same 15% / 10% steps as pricing. A markdown that lands under cost is lifted.
            if ctx.suggested_price is not None and ctx.suggested_price < ctx.unit_cost:
                ctx.suggested_price = round(ctx.unit_cost, 2)
                ctx.guardrail_notes.append("Override was lifted to unit cost.")
        ctx.approval_status = status
        ctx.price_action = action
        curve = price_curve(
            ctx.current_price,
            ctx.forecast_units or 0,
            ctx.sales_drop_percent if ctx.sales_drop_percent is not None else 0,
            ctx.stock_on_hand,
            ctx.unit_cost,
            ctx.weeks_until_value_loss or 0,
            anchors=[ctx.suggested_price, ctx.current_price, ctx.competitor_price],
        )
        ctx.dashboard = {
            "status": status,
            "product_code": ctx.product_code,
            "history": [
                {"week": point.week_start.isoformat(), "quantity": point.quantity, "avg_price": point.avg_price}
                for point in ctx.weekly
            ],
            "forecast_units": ctx.forecast_units,
            "forecast_base": ctx.forecast_base,  # for three-flow panel + POST /curve
            "forecast_method": ctx.forecast_method,
            # Apparel fields: index.html flows panel and workbook (not used as dollar prices)
            "apparel_index": ctx.apparel_index,
            "apparel_month": ctx.apparel_month,
            "apparel_move": ctx.apparel_move,
            "apparel_note": ctx.apparel_note,
            "sentiment_score": ctx.sentiment_shrunk if ctx.sentiment_hits else ctx.sentiment_score,
            "sentiment_raw": ctx.sentiment_score,
            "sentiment_posts": ctx.sentiment_posts,
            "sentiment_hits": ctx.sentiment_hits,
            "sentiment_query": ctx.sentiment_query,
            "demand_level": ctx.demand_level,
            "beta": ctx.beta,
            "beta_status": ctx.beta_status,
            "season_horizon": ctx.season_horizon,
            "season_weeks": list(ctx.season_weeks),
            "season_path_profit": ctx.season_path_profit,
            "season_hold_profit": ctx.season_hold_profit,
            "units_from_shop": ctx.units_from_shop,
            "units_from_cpi": ctx.units_from_cpi,
            "units_from_posts": ctx.units_from_posts,
            "sentiment_shrunk": ctx.sentiment_shrunk,
            "price_action": action,
            "current_price": ctx.current_price,
            "suggested_price": ctx.suggested_price,
            "pricing_reason": ctx.pricing_reason,
            "inventory_alert": ctx.inventory_alert,
            "inventory_reason": ctx.inventory_reason,
            "weeks_of_cover": ctx.weeks_of_cover,
            "guardrails": ctx.guardrail_notes,
            "evaluation": ctx.evaluation_note,
            "mape": ctx.mape,
            "backtest": {
                "usable": bool((ctx.backtest or {}).get("usable")),
                "steps": (ctx.backtest or {}).get("steps"),
                "delta": (ctx.backtest or {}).get("delta"),
                "rule_profit": (ctx.backtest or {}).get("rule_profit"),
                "hold_profit": (ctx.backtest or {}).get("hold_profit"),
                "note": (ctx.backtest or {}).get("note") or "",
            },
            "dropped_rows": len(ctx.dropped),
            "dropped": [
                f"Invoice {item['invoice']}: {item['reason']}" if item.get("invoice") else item["reason"]
                for item in ctx.dropped
            ],
            "warnings": list(ctx.warnings),
            "weeks_until_value_loss": ctx.weeks_until_value_loss,
            "competitor_price": ctx.competitor_price,
            "sales_drop_percent": ctx.sales_drop_percent,
            "price_options": ctx.price_options,
            "price_curve": curve,
            "stock_on_hand": ctx.stock_on_hand,
            "unit_cost": ctx.unit_cost,
            "intake_note": ctx.intake_note,
            # Plain-language sums plus the factor-desk report. Does not change the price.
            "workbook": explain_run(ctx),
            "insights": manager_insights(ctx),
        }
        self.note(ctx, f"view ready, approval {status}")
        return ctx
