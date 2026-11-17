# Presentation script — Dynamic pricing and predictive inventory engine

**Slot:** 10 minutes. **Target:** 9 minutes of speaking, 1 minute of clicks and pauses.
**Speakers:** 8 people, 8 blocks. Thomas opens, Alex closes.

Read your own block. Read it twice, out loud, with a timer. Do not read the notes at the bottom
of your block — those are for you, not for the room.

---

## 1. The one-page brief (everyone memorises this)

If you are asked anything and your mind goes blank, you can always fall back on these seven
sentences. They are the whole project.

1. **One product in, three answers out:** how many units will sell next week, what price to
   charge today, and whether to reorder, clear, or leave the stock.
2. **The forecast is a mean.** The last four weekly quantities, added and divided by four.
   `120 + 70 + 45 + 25`, over four, is **65 units**. That is the entire model.
3. **Four candidate prices are scored** — hold, mark down 15%, raise 10%, match the market.
   Nothing in between is searched. The highest profit wins.
4. **Unsold stock is not free.** It is written off at unit cost, so the highest price can lose.
5. **A person approves.** Nothing is written to a till. The status stays `pending` until a
   manager overrides it through the API.
6. **The page prints the arithmetic next to the number,** so nothing has to be taken on trust.
7. **The forecast error rate is published on the page,** next to the forecast it belongs to.

---

## 2. The one demo case (everybody knows these numbers)

This is the jacket sample in `data/sample_sales.csv`. It is the case we walk through, and it is
locked into `tests/test_pipeline.py`. If you only remember one run, remember this one.

| Thing | Value | Where it comes from |
|---|---|---|
| Product | `JACKET-01` | `data/sample_sales.csv` |
| Weekly sales (Mon to Sun) | 160, 140, 140, 120, 70, 45, 25 | 7 weeks, Sep–Oct 2024 |
| Last four weeks | 120, 70, 45, 25 | the forecast window |
| **Next week's forecast** | **65 units** | (120+70+45+25) / 4 |
| Current price (last week's average) | 85.00 | last week average |
| Stock on hand | 400 | typed by the manager |
| Unit cost | 40 | typed by the manager |
| Weeks until stock loses value | 4 | typed by the manager |
| Market price now | 70 | typed by the manager (there is no live feed) |
| Sales fall if price rises 10% | 15% | typed by the manager |
| **Price recommended** | **70.00 — match the market** | highest profit of the four |
| Profit at 70 | 7017.65 | (70 − 40) × 328.8 − 40 × 71.2 |
| Weeks of cover | 6.15 | 400 / 65 |
| Stock alert | **clear** | cover 6.15 weeks > 4 weeks until value is lost |
| **Hold-out miss** | **275%** | guessed 93.8, actual 25 → "treat the price as a weak guess" |
| Rows dropped | 2 | `C1015` cancelled, `A2001` a different product (`HAT-02`) |

**The other two demo cases**, in case you are asked:

- **UCI hanging heart** (`data/uci_85123A.csv`, the page's built-in sample): forecast **908.5**
  = (1326+904+731+673)/4. Stock 400, cost 1.20, 8 weeks, market 2.55, 15% fall → **raises to
  3.16**, profit 784, sells all 400, alert **reorder** (0.44 weeks of cover), miss **32.1%**.
  Real data — Chen (2015), UCI Online Retail, CC BY 4.0.
- **Flawed bread** (`data/flawed_sales.csv`): forecast 27.5, current price 2.81, markdown to
  **2.39**, miss 337.5% → weak guess. Four rows dropped: cancelled, non-positive quantity,
  non-positive price, a different product (`CAKE-02`).

**Commands, in case someone says "show us":**

```bash
python3 -m app                                    # prints the jacket dashboard, no browser
python3 -m pytest tests -q                        # 18 passed, ~0.15s
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000   # the page
```

---

## 3. Timing table

| # | Slides | Speaker | Block | Time |
|---|---|---|---|---|
| A | 1, 2, 3, 4 | Thomas | Opening: what it is, what we looked at | 1:22 |
| B | 5, 6 | Albin | Requirement engineering | 0:54 |
| C | 7, 8, 9, 17 | Krish | The shape of the system | 1:15 |
| D | 10, 13, 14 | Sufiyaan | The data going in | 1:02 |
| E | 11, 12, 15, 16 | Maheen | The answers and the decision | 1:50 |
| F | 18, 19, 20 | Rohan | The stack and the deployment | 1:08 |
| G | 21, 22 | Yuuncho | Testing and the published error rate | 0:47 |
| H | 23, 24, 25 | Alex | What comes next, and the close | 0:44 |
| | | | **Total speaking** | **9:02** |

**If you are running long, cut in this order:** slide 13, then slide 16, then compress slide 19
into one sentence each box. The talk survives without all three.

**Handover rule:** the next speaker starts before the previous one finishes their last sentence.
The last words of each block are a handover line — say them, and the next person is already
talking.

---

## 4. The script

### Block A — Thomas — slides 1, 2, 3, 4 — 1:22

---

#### Slide 1 — Title (0:22)

> Good morning. We're Group 15, and our project is a dynamic pricing and predictive inventory
> engine.
>
> One product goes in — one sales file, plus the stock and the cost you already know. Three
> answers come out: how many units will sell next week, what price to charge today, and whether
> the stock needs reordering, clearing, or nothing at all.
>
> And the last thing on the screen is a person's name, because a person approves the price.
> Nothing is written to a till.

*Note:* names are listed under the title. Check the spellings against `docs/TEAM.md` before you
rehearse — the slide and this script don't agree on every one of them.

---

#### Slide 2 — Contents (0:06)

> Five sections: what the system must do and must not get wrong, how it's modelled and designed,
> what we built on and how it's deployed, how we tested it, and what comes next.

*Note:* do not read the five subtitles. Click straight through to section one.

---

#### Slide 3 — What we looked at before writing code (0:30)

> Before we wrote any code we looked at three things. Two were tools we could actually reach.
> Lightspeed and Shopify both put a price next to the cost and the stock, so the decision is on
> the screen and not in a report. Grocery markdown tools are even simpler — mark down when weeks
> of cover get high, reorder when cover gets low. Both of them need a live shop feed, and we
> don't have one.
>
> The third was our own first idea: a retail upload tool built around customer groups and a
> grid. It answered a question nobody was asking, so we dropped it in the second week of October
> and pivoted.
>
> The pivot is the two questions on the right. How many units will sell next week, and what
> should I charge today?

---

#### Slide 4 — The good part and the part they hide (0:24)

> We couldn't see anybody's backend, so we built the simpler version and said so out loud.
>
> The good part of those tools: the decision comes before the chart, the number sits next to the
> reason, and the tool tells you when it's unsure.
>
> What they hide: how the number was produced, and whether it's a rule or a black box. You
> cannot check what you cannot explain.
>
> So three decisions. Rules instead of a model. A manager in the loop instead of auto-repricing.
> And the method printed next to the number, so it can be checked with a calculator.

**Handover → Albin:** *"So here is what we told it to do, and what we told it not to get wrong."*

---

### Block B — Albin — slides 5, 6 — 0:54

---

#### Slide 5 — Section divider: Requirement engineering (0:02)

> Section one. Requirement engineering — what the system must do, and what it must not get wrong.

---

#### Slide 6 — Five functional, five non-functional (0:52)

> Five functional requirements, and they are written as testable sentences.
>
> One: accept a sales table, uploaded or pasted, and report every rejected row with its reason.
> Two: produce a next-week forecast — the mean of the last four weekly quantities, with those
> four numbers shown on the page. Three: score four candidate prices and recommend the one with
> the highest profit. Four: say how long the stock lasts, and whether to reorder, clear, or leave
> it. Five: keep every recommendation pending until a manager approves or overrides it.
>
> The right-hand column is the one we argued about. **Explainability:** the forecast is a mean
> you can recompute, and every price shows its demand, its profit and its waste. **Performance:**
> the dashboard loads in under three seconds. **Reliability:** a failed run shows the reason
> instead of a crash. **Maintainability:** one context, ten agents, one file each. **Security:**
> every route sits behind a signed session cookie.

*Notes for you, not for the room:*
- If someone asks **how a manager approves today** — through the API. The page deliberately has
  no approve button; Maheen covers that on slide 16.
- The lockout row on that table is a target for the next release. It is **not in the code yet**.
  If anyone reads it out, say so plainly: *"That's the target, not built yet."* Don't defend it
  as if it exists.

**Handover → Krish:** *"Let me show you the shape we drew for all of that."*

---

### Block C — Krish — slides 7, 8, 9, 17 — 1:15

---

#### Slide 7 — Section divider: System modelling and design (0:02)

> Section two. System modelling and design.

---

#### Slide 8 — Main general use case diagram (0:25)

> One actor, and seven things they can do. One user, one product, one decision.
>
> Upload a sales file. Run an analysis. View the next-week forecast. View the price
> recommendation. Approve or override the price. Review the stock alert. View the forecast error
> rate. That is the whole contract with the manager.
>
> Everything behind the dashed line is ours. The ten agents that do the work live inside the
> boundary, and the manager never sees them. That boundary is the whole point of the diagram —
> the manager deals with one decision, not ten agents.

*Note:* point at each oval as you name it. The seven names are in `docs/SECTION2_NOTES.md`
section 6 if you want them written down.

---

#### Slide 9 — Sign in (0:18)

> This is the gate in front of the whole system. It's a course gate, not an account store —
> there's no user table and no sign-up page.
>
> The cookie is signed, so a made-up value is rejected. It's httponly, so page JavaScript can't
> read it. It's samesite lax, and it lives fourteen days. Every page and API route checks it.
> Health doesn't, because health is about the process, not the person.

---

#### Slide 17 — Overview sequence diagram (0:30)

> This is one run, start to finish, with every message named: page to API, API to the agents,
> agents to the files, and back again with the answer.
>
> There's one rule worth remembering. The first error stops the run. The dashboard is the
> exception — it still runs. So a failed run explains itself on the page instead of returning a
> blank screen. That's the difference between a tool that breaks and a tool that tells you what
> to fix.

*Note:* this is your block because you own the orchestrator. The chain, the order, and the rule
that the dashboard still runs after a failure are all yours.

**Handover → Sufiyaan:** *"That's the shape. Now let's put a file into it."*

---

### Block D — Sufiyaan — slides 10, 13, 14 — 1:02

---

#### Slide 10 — Starting a run (0:17)

> Three ways in: a file, a paste, or the built-in sample. And there's a fixed priority — a pasted
> table beats a chosen file, and both beat the sample. That's deliberate. If you paste, you meant
> your data, so we don't quietly mix ours in with it.
>
> Anything uploaded lands in `data/uploads`, and that folder is gitignored, so nothing a manager
> uploads can end up in our repository.

---

#### Slide 13 — Load the sales file (0:19)

> Any column naming is accepted — date, sold on, invoice date; quantity, qty, units sold. The
> first match wins.
>
> And a month only counts when every fact about it is present, so a row with a blank date or a
> cancelled invoice gets dropped. But it isn't hidden: rejected rows are counted and listed with
> the reason. On the jacket sample that's two rows — one cancelled invoice, and one row for a
> different product.

*Note:* this is the slide that proves the file is real. If anyone asks where the data came from,
it's the UCI Online Retail set — Chen (2015), CC BY 4.0 — and the citation is in `docs/DATA.md`.
We used one product out of it, `85123A`, a white hanging-heart t-light holder, and it's the
sample on the page.

---

#### Slide 14 — The forecast (0:26)

> This is the whole model. The last four weekly quantities — 120, 70, 45, 25 — added and divided
> by four. That's **65 units** for next week.
>
> No fitted model, no machine learning. You can do it with a calculator, and if a manager
> disputes the number they can check it in ten seconds.
>
> The downside is honest and it's printed on the page: one unusual week moves the mean. Here the
> last week sold 25 against an average of 78.3 for the three before it, and the page says so
> instead of hiding it.

*Note:* if they ask about the real product's forecast instead of the jacket's, it's **908.5** —
(1326 + 904 + 731 + 673) over four, from the UCI extract you exported. Same method, more weeks.

**Handover → Maheen:** *"So that's what goes in. Here's what comes out."*

---

### Block E — Maheen — slides 11, 12, 15, 16 — 1:50

---

#### Slide 11 — The results page (0:22)

> This is what the manager sees. One sentence at the top with the decision and the money. One
> graph — the line is profit, the bars are units left, and the dashed line marks the suggested
> price. Then the arithmetic underneath, so the number is never taken on trust.
>
> A slider from unit cost upward, which shows what another price would do without changing the
> suggestion. And the error rate sits next to the forecast it belongs to, not in an appendix.

*Note:* this page is where all five functional requirements land. The sentence is requirement
three, the forecast bar is requirement two, the stock line is requirement four, and the
"what we checked" box is requirement one.

---

#### Slide 12 — Four prices, scored (0:45)

> Four candidate prices, and nothing in between is searched.
>
> Hold at 85. Mark down 15% to 72.25. Raise 10% to 93.50. Match the market at 70.
>
> The market price wins, so that's what's suggested. Hold at 85 sells 260 and wastes 140, profit
> 6100. The markdown sells 318.5, profit 7011.62. The raise sells 221 and wastes 179, profit
> 4663.50. Match market at 70 sells 328.8, profit **7017.65**.
>
> Two things to point at. First, **wasted is not free** — unsold stock is written off at unit
> cost, and that's exactly why the most expensive price is the worst one. Second, the slider uses
> the same function, so a price on the chart is the same price as a row in this table.
>
> And the reason is one sentence, and it's generated, not written by hand: *"Compared hold, a 15%
> markdown, a 10% rise, and the market price 70. The highest profit is 7017.65 at 70."*

*Note:* if you are behind, don't read all four rows. Read the winner and the loser. The other two
are on the slide.

---

#### Slide 15 — The price recommendation (0:24)

> Four candidates are scored and the highest profit wins. Nothing in between is searched, and
> that's a constraint we chose, not an oversight — a manager can hold four prices in their head.
>
> Pricing proposes, but it doesn't decide. The guardrail can overrule it: a price under cost is
> lifted to cost, and no move is more than 20% in one step. And the reason is always attached to
> the number, so when the guardrail overrules pricing, that gets written down too.

---

#### Slide 16 — Approval and override (0:19)

> The page has no approve button. The API does. That's deliberate — the manager reads and agrees,
> and the record is made in the system rather than by clicking through a screen.
>
> An override takes hold, mark down, or raise, and sets the price to the current price, 85% of
> it, or 110% of it. Two rules survive an override: the cost floor still applies, and the status
> is recorded as overridden.

*Note:* slide 16 is requirement five. A recommendation stays `pending` until a manager acts, and
the status becomes `overridden` when they do. Yuuncho owns the cost floor and the 20% step, so if
anyone asks how those two numbers are set, hand them to him.

**Handover → Rohan:** *"That's the design. Here's what we actually built it on."*

---

### Block F — Rohan — slides 18, 19, 20 — 1:08

---

#### Slide 18 — Section divider: System implementation (0:02)

> Section three. System implementation — the stack we built on, and how it's deployed.

---

#### Slide 19 — Development stack (0:34)

> Five boxes.
>
> **Frontend:** one HTML file, plain CSS and JavaScript, no build step, so an edit shows on
> refresh. **Backend:** Python 3 and FastAPI — one language across the whole stack, a signed
> session cookie, and a small number of routes. **Analysis:** the standard library, plus our own
> intake module. No pandas, no numpy — the headers, the dates and the prices are worked out by
> hand, which is why we can show the working.
>
> **Testing:** pytest, and a CI workflow that runs the suite on every push to main. Eighteen
> tests, and they run in about a tenth of a second because there's no network and no database.
> **Interface:** REST over JSON. Upload, paste, run, health. A small surface, and it's documented
> in the README.

*Notes for you, not for the room:*
- The **Analysis** box is yours. The weekly series is `csv` and `datetime` and a dict — no
  pandas anywhere — and the four test weeks were hand-summed in a spreadsheet and put in a test
  so the code has to match the spreadsheet to the unit.
- If you're asked how many routes — **six URLs** (health, login, logout, the page, uploads,
  runs), **seven handlers**, because login has a GET and a POST.

---

#### Slide 20 — Deployment stack (0:32)

> We looked hard at our options here, because some of the non-functional requirements push you
> towards infrastructure we'd then have to run.
>
> **What we achieve:** it runs on any laptop with Python. No database, no queue, no cloud
> account. It binds to `127.0.0.1`, so the server never faces the public network. Uploads are
> gitignored. Failures explain themselves — the page always draws something. And it's
> reproducible: the same file always gives the same answer.
>
> **What we don't achieve:** no uptime guarantee, because this is a Release 1 and not a service.
> No horizontal scale — one product at a time. No account store; the sign-in is a course gate, not
> user accounts. And no run history — closing the page drops the result.

*Note:* the last line on that slide points at a decisions document. The reasoning is written down
in **`docs/PLAN.md`** — constraints C1 to C4 — and in `docs/TEAM.md`. Name those two files if
anyone asks where the reasoning lives.

**Handover → Yuuncho:** *"So how do we know any of it works?"*

---

### Block G — Yuuncho — slides 21, 22 — 0:47

---

#### Slide 21 — Section divider: Software validation and testing (0:02)

> Section four. Software validation and testing.

---

#### Slide 22 — Software validation (0:45)

> Three levels of testing, and then we publish a number.
>
> **Development:** unit tests — pytest, eighteen of them. Integration: the whole pipeline on one
> file, end to end. Acceptance: the jacket case, reproduced by hand.
>
> **System:** hold-out evaluation. We hide the newest week, make the same mean, and compare it
> against what actually happened. The error rate is published on the page, next to the forecast
> it belongs to, and at 50% or more it prints a weak-guess caution. On our jacket sample the
> miss is **275%** — so the page tells the manager this price is a weak guess, and the price
> still stands. That's deliberate. We don't hide the price because we know it's shaky; we show
> both.
>
> **User:** every recommendation waits for a manager, the override is logged, and the cost floor
> still applies to an override. And we ran it on three real products: the jacket, the UCI
> hanging-heart holder, and a deliberately flawed bread file.

*Notes for you, not for the room:*
- The drop rules and the two guardrail numbers are yours — the floor is unit cost, and the
  maximum step is 20%. If anyone asks how a row gets dropped or why a price was pulled back,
  that's your agent, and the counts per reason are in the report.
- 275% is the jacket. The UCI product's miss is 32.1%. If you're asked which product we demo,
  say the jacket, because it's the one a marker can check with a calculator.

**Handover → Alex:** *"Last section. Here's what it does next."*

---

### Block H — Alex — slides 23, 24, 25 — 0:44

---

#### Slide 23 — Section divider: Software evolution (0:02)

> Section five. Software evolution.

---

#### Slide 24 — Software evolution (0:30)

> Four items, in order, and each one small enough to actually finish.
>
> **15 November:** one real product end to end — every agent has a test, and a golden file whose
> expected result is locked down. **30 November:** a run you can reopen. Saved runs, an approval
> name, and one control that recalculates the four profits when a number changes. **8 December:**
> one demo path — the report, the recording, and the final logbook. Two files only: a steady one,
> and the weak-guess one.
>
> And then the things we cut: competitor feeds, automatic price changes, a fancier forecast, and
> more than one product in a run. Those are Phase 2. They're in the plan, not forgotten.

*Note:* the 30 November item is yours — saved runs means the API grows a `GET /runs/{id}` and a
small table to store them, and that's `app/main.py`. It is deliberately the last thing, because
the first release has to run without a database.

---

#### Slide 25 — Close (0:12)

> One number. One decision. One person who says yes.
>
> Thank you. We're happy to take questions.

---

## 5. Questions they will ask

**Answer the question you know. If you don't, say "I'll come back to you with that" and move on.
A grounded answer names a file, a test, or a number. Those two sentences are the whole project —
say them if you're lost.**

### On the model

**"Why not use a real forecasting model?"**
It's a deliberate constraint, C3 in `docs/PLAN.md`. The forecast is the mean of the last four
weekly quantities, so a manager can recompute it with a calculator. A model that scored better
and couldn't be explained would be worse for this user. A fancier forecast is Phase 2 — the model
arena code is written at `app/forecasting/arena.py`, but it is not wired into the pipeline yet,
so the pipeline still uses the four-week mean.

**"Where does the competitor price come from?"**
The manager types it. Constraint C1: we don't fetch a live price during a run. A shop this size
has no reliable public feed, and a stale API would look more certain than a number the owner
just saw on a shelf.

**"Where does the 15% sales fall come from?"**
Also typed in, by the manager. It's an assumption, and the page says so — there's a plain line on
the results page telling you the reaction uses the number you typed. We never hide an assumption.

**"Isn't 'match the market' just copying the competitor?"**
The four candidates are fixed: hold, −15%, +10%, and the market price. We score all four and
take the highest profit. On the jacket the market price wins because wasted stock is penalised at
cost, so the lower price sells more and wastes less. It won on the arithmetic, not because we
followed it.

### On accuracy

**"How accurate is the forecast, really?"**
Published, on the page, next to the forecast it belongs to. It's a hold-out: hide the newest
week, apply the same mean, compare against what happened. Jacket: 275% off. UCI hanging heart:
32.1% off. At 50% or more it prints a weak-guess caution, and the price still stands.

**"What's the weakest part of the system?"**
The forecast. It can't tell you last week was an outlier — it averages it and warns. Our own
demo misses by 275%. That's exactly why the caution is on the page instead of buried, and why
the price stays pending until a person approves it.

### On the engineering

**"What if the file is wrong or dirty?"**
Errors, not crashes. Every rejected row is dropped with a reason and listed on the page. Fewer
than four clean rows is a hard error that names the product codes in the file and how many rows
each has.

**"Does it change prices automatically?"**
No. Status stays `pending`. Nothing writes to a till, a shop website, or any live selling system —
that's constraint C2. The override is API-only and it's logged, and the cost floor still applies
to it.

**"Why one product at a time?"**
Phase 1 scope. One file, one product, one decision. More than one product per run is on the
Phase 2 list in `docs/PLAN.md`.

**"Why FastAPI, and why plain HTML?"**
Small surface, one language across the stack, no build step. The test for it is that a new
teammate clones the repo, runs `python3 -m app`, and sees the jacket result in under five
minutes.

**"How do you know it's reproducible?"**
Same file, same answer. The jacket case is locked into `tests/test_pipeline.py`, and the whole
suite runs in about a tenth of a second with no network and no database. CI runs it on every
push.

**"How do you test it?"**
Eighteen pytest tests across four files — pipeline, intake, pricing math, factor desk. The
pipeline tests cover the agent chain, the jacket, the real UCI product, a product that isn't in
the file, the flawed bread file, a raise on thin stock, and the cost floor.

**"Is it secure?"**
Honestly — it's a course gate, and it isn't hardened for the public internet. The cookie is
signed with an HMAC, httponly, samesite lax, and expires in fourteen days; every route checks it
except `/health`. There's no account store and no database, so there's no credential store to
breach. And it's bound to `127.0.0.1` only, so it never faces the public network. It isn't
meant to be exposed.

**"Why is there no database?"**
No run history yet — that's the 30 November milestone. Staying file-free means it runs anywhere
with Python, there's nothing to migrate, and there's no database password to leak.

### On the team

**"Who owns which part?"**
One agent per file, and it's written down in `docs/TEAM.md` and `docs/PROFILES.md`. Alex owns the
service, Maheen the requirements, Sufiyaan the data, Yuncho cleaning and guardrails, Rohan the
weekly series, Sunny pricing and forecast, Hei the dashboard, Alvin the page flow, Thomas the
tests, Krish the scope and the agent order. That's who owns the **code** — it's not the same as
who's speaking today.

**"How do you work together?"**
Branches and pull requests. Thomas reviews every pull request first, and can block a merge. Red
tests don't merge. New behaviour without a test doesn't merge either. Monday the full suite runs
and the result gets posted; Friday the sample run gets posted and the scope decisions get
written down.

---

## 6. Before you present — check this list

- [ ] **Fix the spellings on the title slide.** The title slide spells two names differently
      from this script — `Sufiyan` against `Sufiyaan`, and `Yunchho` against `Yuuncho`. Pick one
      spelling for each person and make the slide, this script, and `docs/TEAM.md` agree.
- [ ] **Know your own block's numbers.** Blocks D, E and G have numbers on them that someone
      might check. Everything else you can answer with the brief in section 1.
- [ ] **All eight of you read section 1 out loud** so you can hand over to each other without a
      pause.
- [ ] **Rehearse once with a timer**, out loud, standing up. Nine minutes. If it comes out at
      eleven, cut slides 13 and 16.
- [ ] **Open the app once before you walk in** so you know the page loads: `python3 -m uvicorn
      app.main:app --host 127.0.0.1 --port 8000`, then sign in with `SE123` / `SE123`.
- [ ] **Run the tests once** so you can say "eighteen, all green" without checking.
- [ ] **Decide who touches the laptop.** One person clicks through, or each speaker clicks their
      own slides. Not both.
- [ ] **Check `git status`.** Three agent files currently have uncommitted edits that change the
      `owner` field, and they contradict `docs/TEAM.md`. Commit them or revert them before you
      present, so "who owns what" has one answer.
- [ ] **Commit `.github/workflows/tests.yml`.** The CI workflow exists but isn't committed yet,
      so it isn't running on GitHub either. One `git add` and the "CI on every push" line is
      true.

---

## 7. Two things to be careful about

1. **The lockout row on slide 6.** A failed-login lockout after five attempts is written on that
   table, and it is not in the code — there is no counter in `app/main.py`. It is a target for
   the next release. If anyone reads it out, say so plainly rather than defending it.
2. **Slide 20 points at `docs/decisions.md`,** which doesn't exist. The reasoning is in
   `docs/PLAN.md` (constraints C1 to C4) and `docs/TEAM.md`. Name those two instead.
