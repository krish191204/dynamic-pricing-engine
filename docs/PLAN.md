# Project plan

One apparel product in, three answers out: units next week, a week-1 price (the first week of a plan for the weeks left), and a stock alert (reorder, clear, or ok). The price is a recommendation only. Nothing changes a live shop. The current iteration plan is [AGENTS.md](../AGENTS.md); the state of the repo is in [HANDOFF.md](HANDOFF.md).

## Dates

| When | Milestone | Proof |
|---|---|---|
| 15 Nov | One real product runs end to end, and every agent has a test | `pytest` green; golden file matches `expected.json` |
| 30 Nov | Price step shows the charge first (badge, forecast strip, plan table, what-if chart); shall table S1–S8 locked. Saved runs and approval moved to Phase 2 | `pytest` green; manual UI script in [HANDOFF.md](HANDOFF.md) passes on the Kaggle sample |
| 8 Dec | Report (1000 words), 15–25 min recording, final logbook | Submitted |

Phase 2 (many products, competitor prices, fancier forecasts, live price changes) is described in the report only.

## Constraints (Release 1)

These are limits on the system, not missing features. They can be checked.

| ID | Class | Constraint |
|---|---|---|
| C1 | External / domain | The system shall not fetch a competitor, wholesale, or till price from a live network API during a run. The operator types **Market price now**. A shop of this size has no reliable public feed, and a stale API would look more certain than a number the owner just saw on a shelf. |
| C2 | External | A suggested price shall not be written to a till, a shop website, or any other live selling system. Status stays a recommendation. |
| C3 | Product | Next-week demand shall be the mean of the last four weekly quantities, not a fitted live model. The sales-fall percent the operator typed is the only demand slope. |
| C4 | Organisational | Database passwords and session secrets shall not be stored in git. A host without those variables still opens the pricing page. |

C1 is why a real-time market API is out of this release. It can be discussed in the report as Phase 2. It is not an open bug.

C3 still applies to the baseline and the slope. The four-week mean is the shop baseline. The typed sales-fall percent is the only price slope. The charge itself is the first week of the season path in [APPAREL.md](APPAREL.md). A pricing run reads local files only.

## Apparel industry layer

Follow [APPAREL.md](APPAREL.md). That file is the handoff. The page stays. The charge becomes the first step of a markdown path over the weeks until the stock loses its value. Tweets use a 5% prior until eight weekly scores earn a coefficient against residual units. The proof on the page is a replay of the rule against always holding, on the typed demand curve.

| Reading | Source | In the forecast |
|---|---|---|
| US apparel CPI (`CPIAPPSL`, seasonally adjusted) | `data/apparel/cpi_apparel.csv` | Three-month move, pass-through 0.30. Not a garment price. |
| Post score | `data/apparel/sentiment.csv` | Shrunk by hits. Coefficient is the prior 0.05 until the history estimates it. |

## Who depends on whom

```mermaid
flowchart LR
  Maheen[Maheen requirements] --> Sufiyaan[Sufiyaan data]
  Sufiyaan --> Yuncho[Yuncho cleaning]
  Yuncho --> Rohan[Rohan weekly series]
  Rohan --> Sunny[Sunny forecast and price]
  Sunny --> Krish[Krish inventory and chain]
  Yuncho --> Krish
  Krish --> Hei[Hei dashboard]
  Alex[Alex API] --> Alvin[Alvin page flow]
  Hei --> Alvin
  Alvin --> Thomas[Thomas test lead]
  Sunny --> Thomas
  Rohan --> Thomas
```

Thomas reviews every pull request first. A vague answer goes on the "not yet grounded" list in [PROFILES.md](PROFILES.md) and stays out of the demo until it names a file, a test, or a number.

## Order of work

1. Sufiyaan exports one real product. Rohan checks it has at least 12 weeks.
2. Yuncho freezes the drop rules. Sunny freezes the three price rules as named constants.
3. Thomas freezes the golden file from that product.
4. Alex keeps `/runs`, `/curve`, and the samples working. Alvin keeps the page flow. Hei shows the forecast bar and the checks. (Saved runs and the approval name moved to Phase 2.)
5. Krish keeps the agent order and writes each scope decision in one line.

## Out of scope until the report

Competitor feeds, automatic price changes, a forecast fancier than the four-week mean, and more than one product in one run. The page may show the latest week beside the four-week mean. That is a comparison, not a second model.

## Next on the page

> Written before the apparel pivot and kept for the record. [AGENTS.md](../AGENTS.md) replaces this list. Saved runs, Approve, and Override are Phase 2. The 8 Dec demo uses the Kaggle SKU 799 sample.

The price is already there. The next work makes a bad file obvious, then makes a run something a manager can save and sign.

### By 15 Nov — the result argues with itself

Proof: the `BREAD-01` / `BREAD01` paste. Today the headline says "Raise to 2.2" and the miss of 225% sits underneath. The 100-unit week is never named as a second code.

1. If the miss is 50% or more, or the last week is far from the three before it, the headline is "Weak guess". The price stays on the page, under that headline.
2. Show two forecasts side by side: the four-week mean, and the latest week alone. On that paste the numbers are 32.5 and 10.
3. Before pricing, list every product code in the file with its row count. If two codes become the same once spaces and hyphens are removed, stop and ask which code to use.
4. Name these checks on the page, each with the invoice or the week: repeated invoice, invoice dropped because it starts with C, unit price disagreeing with the sales amount, a slash date that could be day/month or month/day, and a suggested price pulled back under cost by the 20% cap.

### By 30 Nov — a run can be reopened

1. Save the product, the file name, the typed numbers, the forecast, the price, and the warnings. Reloading the page shows that run.
2. Add a name and two actions: Approve, or Override (hold, mark down, or raise). The saved run keeps the price from before the override.
3. One control recalculates the four profits when stock, weeks until value is lost, market price, or the sales-fall percent changes. The history stays fixed.

### By 8 Dec — one demo path

Record two files only. A steady file whose codes and prices agree, with a small miss and a real price. Then the `BREAD01` file: weak guess, the 100-unit week labelled as the other code, approval left pending.
