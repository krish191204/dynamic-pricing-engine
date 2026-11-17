# Handoff — apparel pricing desk

Implement this file in `/Users/krishsinha/Desktop/dynamic-pricing-engine`. Do not ask which design to use. Do not redesign the page. When `pytest` is green and the done-check at the bottom passes, stop.

Ignore `SE Project/dynamic_pricing_engine`. Do not put `TWITTERAPI_IO_KEY` in git, in this file, or in the HTML.

## Product

A manager prices one apparel item for the rest of a season. Shop sales are the baseline. The US apparel index and tweets are news on top of that baseline, and tweets only change the forecast after they have predicted residuals. The charge is the first week of a markdown path, not the winner of “15% off / 10% up”. The proof is a replay of that rule against always holding last week’s price.

## What is already there

`run_analysis` in `app/orchestrator.py` walks ten agents in `app/agents/__init__.py`. Do not add an eleventh.

`ForecastAgent` writes `forecast_base` as the mean of the last four weekly quantities. `PricingAgent` then picks among hold, 15% down, 10% up, and the typed market dollar, using `score_price` in `app/pricing_math.py`. Unsold stock is a total loss at unit cost. `GuardrailAgent` lifts a price under cost and caps one step at 20% from `current_price`. `app/factor_desk.py` already reports Rank IC, ICIR, and Q5−Q1 of shelf price against next week’s units. `app/workbook.py` renders through the existing `workHtml` blocks. `app/apparel.py` reads cached CPI and one sentiment score. A run does not call the network.

Keep the agents, the login, the nine steps, and `score_price`.

## Rules

| ID | What it means now |
|---|---|
| C1 | `POST /runs` and `POST /curve` do not fetch a price. Market price stays the typed dollar. The CPI index is never a candidate price. |
| C2 | The charge is a recommendation. |
| C3 | `forecast_base` stays the four-week mean. That is the baseline, not the charge. The typed sales-fall percent stays the only price slope inside `score_price`. Do not fit a new elasticity and then price off it. |
| C4 | Secrets stay out of git. |

`INDUSTRY_PASS_THROUGH` stays 0.30. The prior tweet lift stays 0.05. Do not raise it to make the chart move.

## Build `app/desk.py`

Pure functions. No HTTP. Tests call them with lists and dicts.

### Shrink

```text
raw = 0 if hits == 0 else clamp((pos − neg) / hits, −1, 1)
shrunk = clamp(raw × hits / (hits + 20), −1, 1)
```

One “love” is about a twentieth of a signal. `score_texts` returns the raw score and the hit count. `data/apparel/sentiment.csv` gains a `hits` column. A row without it counts as 0 hits. The seeded row stays score 0, posts 0, hits 0.

### News coefficient

`beta` is the fraction of baseline units added when the shrunk score is +1.

- Fewer than 8 sentiment rows: `beta = 0.05`, status `prior`. Say so in the note.
- Eight or more rows, aligned by `week_start` to shop weeks: residual percent at week t is `(units_t − mean of the previous four units) / that mean`. Factor is the shrunk score on the previous sentiment row. Rank IC uses the existing Spearman helper in `app/factor_desk.py`.
- If the IC is missing or below 0.05, keep `beta = 0.05` and status `prior`. The history did not earn a new coefficient.
- If the IC is ≤ −0.05, `beta = 0` and status `rejected`. Hot posts lined up with weaker residuals, so they do not raise the forecast.
- If the IC is above 0.05, fit the slope of residual percent on the lagged shrunk score. `beta = (n/(n+8)) × slope + (8/(n+8)) × 0.05`, then clamp to [−0.20, 0.20]. Status `estimated`.

```text
cpi_factor = 1 − 0.30 × industry_move
forecast_units = forecast_base × cpi_factor × (1 + beta × shrunk)
```

Then clamp the ratio `forecast_units / forecast_base` to [0.80, 1.20] and round units to 2 d.p. Store `units_from_shop`, `units_from_cpi`, and `units_from_posts` so they sum to `forecast_units` within 0.05. `ForecastAgent` calls this. It does not fetch.

### Season path

One week of demand at price `p`, given last week’s price `current` and weekly units `forecast`:

```text
factor = 1 + ((p − current) / current) × (−drop / 10)
week_demand = max(0, forecast × factor)
```

`drop` is the typed sales-fall percent. Horizon `H = min(12, max(1, round(weeks_until_value_loss)))`. Stock is an integer grid. Step is 1 when stock ≤ 250, otherwise `ceil(stock / 200)`.

Prices are the distinct prices from `price_curve` at the live forecast. Backward induction from the salvage week. Leftover stock at the end is worth zero, and the stock was already paid for, so path profit is `sum(price × units_sold) − cost × starting_stock`. Each week sells `min(stock, week_demand)` and carries the rest. The first week’s price may not move more than 20% from `current` and may not sit under `cost`. Later weeks may move at most 20% from the previous chosen price and may not sit under `cost`.

Return the path (at most `H` steps: price, expected units sold, stock after) and the first price. `PricingAgent` sets `suggested_price` to that first price. It still fills `price_options` with the four old candidates so the table remains. `price_action` is `season`. In `app/static/index.html`, add `season: "Season path"` to the `names` map. That is the only copy change required for the table.

`pricing_reason` names the first price, the horizon, and the path profit minus the profit of holding `current` for every remaining week on the same demand function.

`GuardrailAgent` still runs. Because the path already respects cost and the 20% first step, it should not move the price on these fixtures. If it does, keep the guardrail and mention the note.

### Rule replay

Walk `ctx.weekly` from the fifth week to the last week that has a next week. At each week, baseline is the mean of the previous four quantities, the shelf is that week’s average price, and the forecast is that baseline (no tweets: the file has no score per past week). Run the same path one week forward with the typed stock, cost, drop, and horizon. Record model profit of the chosen price and model profit of holding the shelf. Sum both.

This is a replay on the typed demand curve, not cash that was observed. The workbook line starts with “On the demand curve you typed”.

Also compute Rank IC of shelf price vs next week’s units via `score_sku_factors`. If that IC is above 0.05, add: “Shelf price lined up with busier next weeks, so this history does not identify a cut.” Do not switch the live price because of that sentence.

## Workbook

Add two blocks the price step already knows how to print. In `fillPrice`, after the existing `workHtml` calls, render `workHtml(book.season)` and `workHtml(book.backtest)`. No new step, no new chart library.

Season block, one line per path week, then the profit-versus-hold sentence.

Backtest block: number of weeks replayed, total model profit of the rule, total model profit of holding, the difference, and the IC sentence when it applies. If there are fewer than five weeks, say the replay needs five weeks.

Forecast block keeps the four-week sum, then the bridge (shop, CPI, posts, total), then beta’s status in the words `prior`, `estimated`, or `rejected`, with hits and the shrunk score.

## Slider

`POST /curve` keeps rescoring the chart. Body gains optional `sentiment_hits` (default 0). Shrinking happens in `curve_for`, not in the browser. The slider still walks the curve it was given. Dragging posts calls `/curve` as it does now.

## Tests

Update `tests/test_pipeline.py` and `tests/test_factor_desk.py`. They currently lock jacket `suggested_price == 70` and UCI `suggested_price == 3.16`. Those locks are the old four-button rule. Replace them with:

- `forecast_base` is still 65 on the jacket, 27.5 on bread, 908.5 on UCI.
- `suggested_price` equals the first step of the season path, is at least unit cost, and is within 20% of `current_price`.
- The path length is `min(12, round(horizon))`.
- With the seeded sentiment file (one row, zero hits), beta status is `prior` and beta is 0.05.
- A unit test with eight synthetic weeks where a higher lagged score precedes a higher residual moves beta off 0.05 and sets status `estimated`. A series with the opposite sign sets status `rejected` and beta 0.
- One hit on “love” does not apply the full 5%.
- Jacket and UCI workbooks contain “On the demand curve you typed”.
- No test opens a socket.

## Order

1. `app/desk.py` and its tests, with no pipeline change.
2. `ForecastAgent` uses the news formula. Dashboard and workbook print the bridge and the beta status.
3. `PricingAgent` uses the season path. Workbook prints the path and the replay. HTML prints the two new blocks and the `season` label.
4. `POST /curve` shrinks with hits.
5. Full `pytest`. Then one jacket run and one UCI run through `run_analysis`, and read the workbook strings.

## Done

`pytest` is green. A jacket run shows a season path, a replay against hold, and a forecast bridge whose beta status is `prior`. The first path price is the suggested price. The page is still the same nine-step wizard.

## Out of scope

A new landing screen, an eleventh agent, a fitted slope in place of the typed percent, scraping x.com, official X / SocialData / Sorsa, an equity factor factory, and treating the CPI index as a dollar.
