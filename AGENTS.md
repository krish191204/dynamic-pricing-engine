# AGENTS.md — Apparel desk plan (next iteration)

Operating plan for the ten-agent app. Scope owner: Krish. Requirements owner: Maheen. Do not invent new formulas; only wire, explain, and UI-surface **established** maths already in `desk.py`, `pricing_math.py`, and `factor_desk.py` (or the same named ratios from economics / quant literature).

**Start here:** read [`docs/HANDOFF.md`](docs/HANDOFF.md) first. It has the state of the repo, how to run and test it, and the iCloud problem that makes git and the old `.venv` stall on Krish's Mac.

## 0. Rules for any agent working here

- Canonical repo: `~/Projects/dynamic-pricing-engine` (not synced to iCloud). `~/Desktop/dynamic-pricing-engine` is the old copy, with files evicted to iCloud. `~/Desktop/SE Project/dynamic_pricing_engine` is an old October copy. Do not edit either.
- No live network call inside `POST /runs` (C1). CPI and posts come from `data/apparel/*.csv`. Refresh them only with `python3 -m app.apparel_refresh …`, outside a run.
- Never put `TWITTERAPI_IO_KEY`, `SESSION_SECRET`, `.env`, or `~/.kaggle/kaggle.json` contents in git, docs, HTML, or chat (C4).
- pytest stays offline and green. No test calls twitterapi.io.
- Do not commit, push, or force-push unless Krish asks. No co-author trailers in commits.
- New maths needs a named concept in §3 first. Otherwise it is out of scope (§6).
- Page copy says "you" / "the shop", never "manager", and "plan for the weeks left", never "season path". Code names (`season_path`, `manager_override`) stay.

---

## 1. Product plan (what we are building toward)

**One sentence.** Recommend a **week-1 shelf price** for **one apparel SKU**: the first week of a plan for the weeks left before the stock loses value, built from shop sales plus cached CPI and post nudges, with a plan-vs-hold proof — never a till write.

### Status (25 Nov 2026)

| Area | State |
|---|---|
| Desk maths (bridge, β, plan, replay) | Done in `d09bb0b` (18 Nov) |
| Cost vs 20% fence (S4) | Fixed 25 Nov |
| Price-step hierarchy (UI list below) | Done 25 Nov |
| Tests | 51 offline, green on 25 Nov (clean venv) |
| Posts cache | Still the zero seed row. twitterapi.io answered 503 on 24 Nov |
| Remotes | Origin `apparel-desk` = `d09bb0b`. GitHub `main` is stale at `9a9d8d4` (2 Nov, before the pivot) |
| Report, recording, deck | Not started in the repo. Due 8 Dec |

### Deliverables (5 — logbooks are not deliverables)

1. Running wizard + API  
2. Repo + README (on GitHub by 8 Dec)  
3. Offline pytest suite + CI workflow (`.github/workflows/tests.yml`)  
4. Course report (≤ 1000 words)  
5. Recording (15–25 min) / deck  

### Scope — how specific

| In (Phase 1) | Out (deferred) |
|---|---|
| One SKU per run | Multi-SKU basket optimisation |
| Upload / paste / Kaggle sample | Live competitor or till API **inside** a run |
| Typed market, stock, cost, horizon, drop % | Fitted elasticity replacing typed drop |
| Cached CPI + sentiment; offline refresh | Auto-apply price / saved runs / approvals |
| Week-1 charge of the weeks-left plan + replay + insights | ML forecast replacing four-week mean |
| Guardrail: cost floor + 20% step | Full mobile redesign |

### UI changes (keep nine steps; change hierarchy) — all done 25 Nov

1. Decision hero: badge, "Charge now · week 1 of the plan for the N weeks left", the figure, one decision sentence.
2. Plan table (week by week) and the plan-vs-hold line right under the hero. The four single-week rules sit under Show working.
3. Strip under the figure: four-week mean, CPI units, posts units, hits, β value and status.
4. Badge: "Recommendation only · nothing is sent to a till" (C2).
5. What-if block labelled "moves this chart only. The charge above stays." Sliders call `POST /curve`; the run's numbers never change; "Back to the run" resets.
6. Show working stays collapsed for audit / factor desk / invoices.
7. Trust step shows dropped-row and warning counts; the list stays under Show working.

### User requirements — screen-specific shall table

Maheen locks these. Each row says where it shows and what checks it.

| ID | The system shall… | Where | Checked by |
|---|---|---|---|
| S1 | show the week-1 charge, then the week-by-week plan and the plan-vs-hold line, before any audit maths | Price step | `test_page.py`, UI script |
| S2 | show the forecast bridge: four-week mean, CPI part, posts part, β value and status | Price strip, Forecast step | UI script |
| S3 | never present CPI or posts as a candidate shelf price | Flow cards ("index", "mood") | UI script |
| S4 | keep the week-1 charge at or above unit cost and within 20% of the current price; when no price meets both, stop the run and say why | Pricing + Guardrail | `test_pipeline.py` |
| S5 | state that the output is a recommendation only | Price badge | `test_page.py` |
| S6 | use only local/cached signals during `POST /runs` (C1) | Data / Forecast agents | whole suite runs offline |
| S7 | show dropped-row and warning counts on Trust, with the list under Show working | Trust step | UI script |
| S8 | let the what-if sliders change only the chart; with no cached posts, count a score as 20 posts (half weight) and say so | Price what-if | `test_page.py`, `test_api.py` |

### Decisions taken 25 Nov (reopen only with Krish and Maheen)

| # | Question | Decision | Alternative |
|---|---|---|---|
| D1 | "Season" confused readers | Page says "plan for the weeks left"; code keeps `season_*` | — |
| D2 | Who is the user? | "You" / the shop. No "manager" on the page | — |
| D3 | Cost more than 20% above the shelf price | Run stops with an error naming both numbers | Charge cost and warn that the step is over 20% |
| D4 | Approve / override | Deferred. `manager_override` stays API-only; the badge says "Recommendation only" | Label-only Approve button, no saving |
| D5 | Dropped rows | Count on Trust, list under Show working | — |
| D6 | Posts slider with no cached posts | Counts as 20 posts (the shrink prior: half weight) and says so | Disable the slider until posts exist |
| D7 | Stats step | Keep as step 9, "Optional detail" | Move behind Show working |
| D8 | Twitter demo | Refresh the cache before recording; the paste box is the fallback. Free credits end about 18 Dec | — |
| D9 | Session cookie key | `SESSION_SECRET` env var, else random per start (C4) | — |
| D10 | Which remote to submit | GitHub (course asks for GitHub). Push to GitHub `main` before 8 Dec, on Krish's go-ahead | Submit the Origin link |

### Testing plan

| Layer | Cases | File |
|---|---|---|
| Unit `desk` | Shrink; β prior / estimated / rejected; path respects cost + 20%; replay needs five weeks | `test_desk.py` |
| Unit `apparel` | CPI parse; sentiment score + hits; refresh helpers; no key leaves the file alone | `test_apparel.py` |
| Pipeline | Kaggle 799 → plan; price ≥ cost and ≤ 1.2 × current; cost above the fence stops the run; guardrail caps first and floors last | `test_pipeline.py`, `test_kaggle_sample.py` |
| Routes | `/health` 10 agents; `/runs` and `/curve` need the cookie; Kaggle sample run offline; `/curve` with 0 hits leaves posts out, 20 hits = half weight | `test_api.py` |
| Page | Recommendation badge; what-if label; no "season path" copy; JS word lists equal `apparel.py`; no demand formula in JS | `test_page.py` |
| UI script (manual) | Login → sample → price → what-if → reset → Trust; hard-reload after editing the page | `docs/HANDOFF.md` §4 |

### Defer (write on report slide)

Live fetch in-run; saved runs; approve + persisted overrides; multi-SKU; till writeback; fitted elasticity; SE123 → real auth; pixel-perfect mobile.

---

## 2. Pipeline (unchanged order)

```text
Requirements → Data → Cleaning → Transform → Forecast → Inventory
→ Pricing → Guardrail → Evaluation → Dashboard
```

Shared clipboard: `RunContext`. Forecast and Pricing call `desk.py`. Factor desk diagnostics stay non-binding on the charge.

---

## 3. Quant and economic ratios we use (no invented maths)

Only **named, established** tools. Constants already in code stay as calibration, not new theory.

### A. Demand baseline — simple moving average

- **What:** Arithmetic mean of the last **four** weekly quantities.  
- **Where:** `ForecastAgent` → `forecast_base`.  
- **Literature status:** Standard short-window SMA / level baseline. Not ARIMA, not ML.

### B. Inflation / cost pass-through

- **What:** Apparel CPI period move scaled by a pass-through coefficient (`INDUSTRY_PASS_THROUGH = 0.30`).  
  `cpi_factor = 1 − 0.30 × industry_move`.  
- **Where:** `desk.apply_news_forecast`.  
- **Literature status:** Incomplete **cost pass-through** (macro / IO): retail prices and demand respond only partly to industry inflation. We do **not** treat CPI as a shelf price (C1).

### C. Sentiment shrinkage (empirical-Bayes style)

- **What:**  
  `raw` from scored hits;  
  `shrunk = raw × hits / (hits + 20)` (then clamp to [−1, 1]).  
- **Where:** `desk.shrink_score`.  
- **Literature status:** Same family as **James–Stein / empirical Bayes** shrinkage toward a prior (here zero) when sample size (`hits`) is small. Prior strength 20 is a fixed hyperparameter already in the desk.

### D. News sensitivity β (regression slope + shrinkage to prior)

- **What:** Align weekly units to lagged shrunk sentiment; residual % vs prior four-week mean; **Spearman Rank IC** gate; if earned, blend OLS-style slope with prior β using `n/(n+k)` (k = 8), clamp to [−0.20, 0.20]. Statuses: `prior` | `estimated` | `rejected`.  
- **Where:** `desk.estimate_beta` / `apply_news_forecast`.  
- **Literature status:** Standard predictive **beta** / sensitivity; IC gate and shrinkage blend are quant-factor hygiene, not a new model class.

### E. Forecast bridge identity

- **What:**  
  `forecast_units = forecast_base × cpi_factor × (1 + β × shrunk)`,  
  then clamp level ratio to **[0.80, 1.20]** (winsor-style bounds).  
  Decompose into `units_from_shop` + `units_from_cpi` + `units_from_posts`.  
- **Where:** `desk.apply_news_forecast`. The page never recomputes it; the what-if chart asks `POST /curve`.  
- **Literature status:** Multiplicative shock decomposition; bound = simple **winsorisation** of the demand level.

### F. Own-price demand response (typed arc elasticity proxy)

- **What:** Operator types “sales fall if price rises 10%” = `drop`.  
  `factor = 1 + ((p − current)/current) × (−drop/10)`.  
- **Where:** `pricing_math.score_price`, `desk.week_demand`.  
- **Literature status:** Linearised **own-price elasticity** / arc response around current price. We **do not** re-estimate elasticity from history to set the charge (C3).

### G. Newsvendor-style profit with total loss on leftover

- **What:**  
  `profit = (price − cost) × sellable − cost × wasted`,  
  leftover stock written off at unit cost.  
- **Where:** `score_price`; plan end-stock value = 0.  
- **Literature status:** Classic **newsvendor / clearance** accounting (salvage ≈ 0).

### H. Finite-horizon markdown path (backward induction)

- **What:** Discrete stock grid; candidate prices from `price_curve`; DP from salvage week; week-1 price is the charge; later steps ≤ 20% from previous; never under cost.  
- **Where:** `desk.season_path` → `PricingAgent`.  
- **Literature status:** Standard **dynamic programming / backward induction** for finite-horizon pricing with inventory (retail markdown literature). Not a black-box optimiser with a custom loss.

### I. Rule replay (counterfactual on typed demand)

- **What:** Same demand function: path profit vs hold `current` every week.  
- **Where:** `desk.rule_replay` / workbook.  
- **Literature status:** Simple **counterfactual policy comparison** (treatment = path, control = hold).

### J. Factor-desk diagnostics (do not set the price)

| Ratio | Definition we use | Role |
|---|---|---|
| **Coverage** | Share of usable week pairs | Data quality |
| **Rank IC** | Spearman corr(factor_t, units_{t+1}) | Predictive rank association |
| **ICIR** | mean(Rank IC) / std(Rank IC) | Stability of IC (information ratio on ICs) |
| **Q5 − Q1** | Mean forward units in top quintile of factor minus bottom | Quintile **long–short spread** |
| **No lookahead** | Factor at t uses only week-t fields; target is t+1 | Standard panel hygiene |

- **Where:** `factor_desk.score_sku_factors` (Show working / trust).  
- **Literature status:** Equity quant **factor checklist** (Rank IC, ICIR, quintile spreads), applied to one SKU panel with target = next week’s units — same checklist family as QuantSkills-style factor scoring, not a new alpha.

### K. Guardrail ratios (business constraints)

- Price ≥ **unit cost** (margin floor).  
- Single step ≤ **20%** from reference price.  
- Order: the 20% cap runs first and the cost floor last, so the result is never under cost. When no price meets both fences (cost more than 20% above the shelf price), `PricingAgent` stops the run (S4, D3).  
- **Literature status:** Common retail **pricing fences**; implementation constraint, not a forecasting law.

---

## 4. Agent ownership map

| Agent | Uses which quant | Must not do |
|---|---|---|
| Requirements | — | Invent prices |
| Data / Cleaning / Transform | — | Change demand law |
| Forecast | A–E (SMA, pass-through, shrink, β, bridge) | Fetch live CPI/Twitter |
| Inventory | Stock alerts only | Override path price |
| Pricing | F–I (elasticity proxy, newsvendor, DP path, replay) | Replace typed drop with fitted elasticity; return a price when no week-1 price is legal |
| Guardrail | K | Quietly disable path rules |
| Evaluation | Hold-out / honesty messaging | Retune β |
| Dashboard | Surface A–K in decision vs Show working | Hide that output is a recommendation |
| Factor desk (via workbook) | J | Bind suggested_price to Rank IC |

---

## 5. Implementation order (from 25 Nov)

1. Done: price-step hierarchy, S4 fence fix, route and page tests (51 green).
2. Fix the working copy (HANDOFF §2): stop iCloud evicting the repo, rebuild `.venv`, confirm `git status` returns.
3. Commit the 25 Nov work on `main`; push to Origin `apparel-desk` and GitHub `main` (Krish's go-ahead).
4. Maheen locks S1–S8. Thomas runs the manual UI script on the real repo and records the result.
5. Refresh posts once twitterapi.io answers (D8); re-run the Kaggle sample and check the strip and β status.
6. Report: §3 as "Models and ratios", S1–S8 as requirements, Defer list as Phase 2. Recording: Krish opens and closes; Alvin or Hei drives the demo.

| Date | Milestone |
|---|---|
| 30 Nov | Steps 2–4 done |
| 8 Dec | Report (≤ 1000 words), 15–25 min recording, GitHub link |

---

## 6. Explicit non-goals (math)

Do not add in Phase 1: ARIMA/Prophet, logit demand, optimal experimental design, Black–Scholes, CAPM betas on returns, custom loss networks, or any ratio not listed in §3. If a new constant appears, it must map to an existing named concept above and stay documented in `docs/APPAREL.md`.
