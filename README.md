# Dynamic pricing engine (apparel desk)

A **recommendation tool** for pricing one apparel product over the weeks left before its stock loses value. It stands in for a pricing person a small shop cannot hire. Nothing is written to a till.

Working on the code? Read [`AGENTS.md`](AGENTS.md) (plan, requirements, maths) and [`docs/HANDOFF.md`](docs/HANDOFF.md) (current state, how to run) first.

## Overall purpose

1. Read a sales history for **one SKU**.
2. Forecast next week’s units from the **four-week mean**, then nudge that baseline with **cached apparel CPI** and **cached post sentiment** (tweets only move the forecast after they have earned a coefficient).
3. Recommend a **week-1 charge**: the first week of a **plan for the weeks left** (a markdown path), not “pick the best of hold / 15% off / match market”.
4. Show the charge first, with a *recommendation only* badge and the forecast it was priced on. Then the week-by-week plan, a short **What matters** list, a **replay** of the rule vs always holding last week's price, and a what-if chart that never changes the charge.

Login for the course demo: username **`SE123`**, password **`SE123`**. No account database; a cookie gates the wizard.

Constraints (see `docs/PLAN.md` / `docs/APPAREL.md`):

- **C1** — Runs do not fetch live market prices. You type the market dollar. CPI is never a shelf price.
- **C2** — Output is a recommendation.
- **C3** — Forecast base stays the four-week mean; the typed “sales fall if price rises 10%” stays the demand slope inside scoring.
- **C4** — Secrets stay out of git (use `.env` locally; see `.env.example`). The login cookie is signed with `SESSION_SECRET` if set, otherwise a random key per start.

---

## Quick start

```bash
git clone https://github.com/krish191204/dynamic-pricing-engine.git
cd dynamic-pricing-engine
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 → sign in → tick **Use the Kaggle women’s clothing sample (SKU 799)** → Continue → **Get a price**.

```bash
python3 -m pytest tests -q        # unit + pipeline tests (no network)
curl http://127.0.0.1:8000/health # {"status":"ok","agents":10}
```

Optional offline refreshes (not during a run):

```bash
python3 -m app.apparel_refresh cpi
TWITTERAPI_IO_KEY=… python3 -m app.apparel_refresh posts --query "brand"
python3 -m app.kaggle_sample      # re-download Kaggle extract (needs ~/.kaggle/kaggle.json)
```

---

## What each top-level piece does

| Path | Role |
|---|---|
| `app/` | Application code: HTTP API, ten agents, pricing math, apparel desk |
| `data/` | Sample sales files and cached apparel signals (CPI, sentiment, Kaggle extract) |
| `docs/` | Product plan, apparel handoff, course notes |
| `tests/` | Pytest suite — must stay green; no socket opens in tests |
| `requirements.txt` | Python dependencies (FastAPI, uvicorn, multipart, pytest) |
| `.env.example` | Empty `TWITTERAPI_IO_KEY=` template — copy to `.env` locally; never commit real keys |
| `README.md` | This file |

---

## `app/` — runtime

| File | What it does |
|---|---|
| `main.py` | FastAPI doors: `/login`, `/`, `/runs`, `/curve`, `/uploads`, `/health`. Picks the sales file (upload, paste, or built-in sample). |
| `orchestrator.py` | Builds one `RunContext` and walks the ten agents in order. |
| `context.py` | Shared clipboard for one run (sales, forecast, season path, beta, dashboard). |
| `intake.py` | Parses CSV/TSV/text into dated lines; maps common column names. |
| `pricing_math.py` | `score_price` and `price_curve` — demand factor from typed drop %, profit with leftover stock = loss at cost. |
| `workbook.py` | Plain-language working + **manager insights** for the page. Does not pick a different price. |
| `factor_desk.py` | Rank IC / ICIR / Q5−Q1 of shelf price vs next week’s units (QuantSkills-style checklist on this SKU). |
| `desk.py` | Apparel **pricing desk**: shrink sentiment, estimate β, news forecast bridge, season path DP, rule replay. |
| `apparel.py` | Read CPI + sentiment CSVs; `score_texts`; `curve_for` for `POST /curve`. No network. |
| `apparel_refresh.py` | Offline commands to refresh FRED CPI and optional twitterapi.io posts into cache files. |
| `kaggle_sample.py` | Download/convert the Kaggle women’s clothing sales dataset into `data/`. |
| `__main__.py` | `python3 -m app` — terminal run of the jacket fixture. |
| `static/index.html` | The nine-step wizard UI (no build step). |
| `static/login.html` | Course login page. |

### `app/agents/` — ten specialists (no eleventh)

| File | Arena |
|---|---|
| `requirements_agent.py` | Required inputs present |
| `data_agent.py` | Load / accept the sales table |
| `cleaning_agent.py` | Drop bad rows; keep one product |
| `transform_agent.py` | Bucket into Monday weeks |
| `forecast_agent.py` | Four-week mean + news forecast (CPI × β × shrunk score) |
| `inventory_agent.py` | Weeks of cover → reorder / clear / ok |
| `pricing_agent.py` | Season path → week-1 `suggested_price`; keeps four old options for the table |
| `guardrail_agent.py` | Cost floor and 20% step cap |
| `evaluation_agent.py` | Hold-out miss (MAPE) on the latest week |
| `dashboard_agent.py` | Pack JSON for the page + workbook |
| `base.py` / `__init__.py` | Agent base class and ordered list |

### `app/forecasting/`

| File | What it does |
|---|---|
| `arena.py` / `series.py` | Earlier forecast-arena experiments; live pricing still uses the four-week mean + desk |

---

## `data/` — files the app reads

| File | What it is |
|---|---|
| `kaggle_sku_799.csv` | **Default web sample** — real Kaggle women’s clothing sales, SKU `799` (on disk). |
| `apparel/kaggle_sku_799.csv` | Same extract under `apparel/` (kept with the download script). |
| `apparel/kaggle_women_clothing_sales.csv` | Full converted Kaggle table (all SKUs). |
| `apparel/SOURCE.txt` | Attribution + re-download instructions for the Kaggle set. |
| `apparel/cpi_apparel.csv` | Cached US apparel CPI (FRED CPIAPPSL). |
| `apparel/sentiment.csv` | Cached weekly post scores (`week_start,score,posts,hits,query`). |
| `uci_85123A.csv` | UCI Online Retail extract (hanging-heart holder) — optional comparison file. |
| `sample_sales.csv` | Short jacket fixture for terminal / older tests. |
| `sample_oat.csv` / `sample_straw.csv` | Extra course samples. |
| `flawed_sales.csv` | Deliberately messy file for cleaning tests. |
| `uploads/` | Runtime uploads (gitignored). |

---

## `docs/` — design and course material

| File | What it is |
|---|---|
| `APPAREL.md` | Handoff spec for the apparel pricing desk (shrink, β, season path, replay). |
| `HANDOFF.md` | State of the repo for the next person or agent: what changed, how to run, what is next. |
| `PLAN.md` | Phase plan and constraints. |
| `DATA.md` | Data notes. |
| `TEAM.md` / `PROFILES.md` | Team / ownership notes. |
| `PRESENTATION_SCRIPT.md` / `SECTION2_NOTES.md` | Course presentation material. |
| `build_script_pdf.py` | Helper to build PDF notes (optional). |

---

## `tests/` — what is locked

| File | Covers |
|---|---|
| `test_pipeline.py` | Full agent chain; week-1 charge from the plan; cost vs the 20% fence; guardrail order; bread / UCI / jacket fixtures |
| `test_api.py` | Route functions called directly: `/health`, sign-in gate, Kaggle run, `/curve` shrink by hits |
| `test_page.py` | `index.html` wording: recommendation badge, what-if label, word lists match `apparel.py` |
| `test_desk.py` | Shrink, β prior/estimated/rejected, season path, replay needs five weeks |
| `test_apparel.py` | CPI parse, sentiment score+hits, refresh helpers |
| `test_kaggle_sample.py` | Kaggle SKU 799 on disk + runs a season path |
| `test_pricing_math.py` | Curve points match scored options |
| `test_factor_desk.py` | Spearman / Rank IC helpers |
| `test_intake.py` | Headers, missing price, UCI-style columns |

---

## How a run flows

```text
Sales file  →  intake / clean / weekly buckets
           →  forecast_base (4-week mean)
           →  × CPI factor × (1 + β × shrunk posts)  →  forecast_units
           →  plan for the weeks left (season_path) on typed demand → week-1 price
           →  guardrails → dashboard + insights + workbook
```

`POST /curve` only rescores the chart when the posts slider moves; it does not re-fetch the network or re-run all agents.

---

## Built-in sample (Kaggle)

Source: [Women Clothing Ecommerce Sales Data](https://www.kaggle.com/datasets/shilongzhuang/-women-clothing-ecommerce-sales-data) (shilongzhuang).

Ticking the sample on the page uses `data/kaggle_sku_799.csv` and fills stock **80**, cost **120**, **6** weeks until value loss, market **250**, sales-fall **15%**. Leave “Price now if the report has no price” empty.

---

## License / secrets

Do not commit `.env`, `TWITTERAPI_IO_KEY`, or `~/.kaggle/kaggle.json`. Course login is intentional demo gatekeeping, not production auth.
