"""Arena: demand forecast.

Predicts next week's unit sales as the mean of the last four weeks.
Explainable on purpose: a marker can recompute it by hand.
"""

from __future__ import annotations

from pathlib import Path

from app.agents.base import Agent
from app.apparel import read_signals, sentiment_history
from app.context import RunContext
from app.desk import apply_news_forecast, estimate_beta


class ForecastAgent(Agent):
    name = "forecast"
    arena = "demand forecast"
    owner = "Alvin"

    def run(self, ctx: RunContext) -> RunContext:
        if ctx.failed:
            return ctx
        last_four = [point.quantity for point in ctx.weekly[-4:]]
        base = round(sum(last_four) / len(last_four), 2)
        ctx.forecast_base = base

        sentiment_file = Path(ctx.sentiment_path) if ctx.sentiment_path else None
        signals = read_signals(sentiment_path=sentiment_file) if sentiment_file else read_signals()
        ctx.apparel_move = round(signals.move, 6)
        ctx.apparel_index = signals.index
        ctx.apparel_month = signals.month
        ctx.apparel_note = signals.note
        ctx.sentiment_score = signals.score
        ctx.sentiment_posts = signals.posts
        ctx.sentiment_hits = signals.hits
        ctx.sentiment_query = signals.query

        weekly_qty = [point.quantity for point in ctx.weekly]
        history = sentiment_history(path=sentiment_file) if sentiment_file else sentiment_history()
        beta, beta_status, rank_ic = estimate_beta(history, weekly_qty)
        ctx.beta = beta
        ctx.beta_status = beta_status
        ctx.beta_rank_ic = rank_ic

        news = apply_news_forecast(
            base,
            signals.move,
            signals.score,
            signals.hits,
            beta,
            beta_status,
            rank_ic,
        )
        ctx.forecast_units = news.forecast_units
        ctx.demand_level = news.demand_level
        ctx.sentiment_shrunk = news.shrunk
        ctx.units_from_shop = news.units_from_shop
        ctx.units_from_cpi = news.units_from_cpi
        ctx.units_from_posts = news.units_from_posts

        earlier = [point.quantity for point in ctx.weekly[:-4]] or last_four
        ctx.recent_average = round(sum(earlier) / len(earlier), 2)
        shown = ", ".join(f"{qty:g}" for qty in last_four)
        ctx.forecast_method = f"mean of the last 4 weeks ({shown})"
        if abs(news.demand_level - 1.0) > 1e-4:
            ctx.forecast_method += f"; news level {news.demand_level:.4f} → {ctx.forecast_units:g} units"
        ctx.current_price = ctx.weekly[-1].avg_price
        prior = last_four[:-1]
        if prior:
            baseline = sum(prior) / len(prior)
            last = last_four[-1]
            if baseline and (last < 0.5 * baseline or last > 2 * baseline):
                ctx.warnings.append(
                    f"Last week sold {last:g} units. The three weeks before it averaged {baseline:.1f}. "
                    "The forecast is the average of all four, so one odd week moves it."
                )
        self.note(ctx, f"forecast {ctx.forecast_units} units")
        return ctx