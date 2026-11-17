# Section 2 notes — System modelling and design

**Slides 7–17. Krish has 7, 8, 9, 17. Sufiyaan has 10, 13, 14. Maheen has 11, 12, 15, 16.**

Read this before you rehearse. It explains what the two diagram types are, what every box and
arrow on your slides means, and what to say. You do not need to know UML. You need three things:
what a use case diagram answers, what a sequence diagram answers, and the five parts of the
system.

---

## 1. The 60-second version

Section 2 is the design. It answers two questions, and it answers them with two different
diagrams.

**What can the manager do?** That is the **use case diagram** on slide 8 — one actor, seven
things they can do, and a dashed line around everything that is ours.

**What happens when they do it?** That is the **sequence diagram** — on slide 17 for the whole
run, and on slides 9, 10, 11, 13, 14, 15 and 16 for one piece of it each.

That is the whole section. Every other slide is a zoom into one part of the same system.

---

## 2. The two kinds of diagram, and the difference

**Use case diagram — the shop window.** It shows what the customer can ask for. It does not
show order, time, or code. It is the list of things the system promises to do.

**Sequence diagram — the scene.** It shows who calls whom, in what order, with every message
named. It is the script for one scene of the system.

| | Use case diagram | Sequence diagram |
|---|---|---|
| The question it answers | What can be done? | What happens, in what order? |
| Reading it | Left to right, no order | Top to bottom, that **is** the order |
| Shape | Ovals and a stick figure | Boxes and arrows, numbered |
| How many we have | 1 big one (slide 8) + 7 small ones | 8 (slides 9, 10, 11, 13, 14, 15, 16, 17) |
| Slide 17 vs the others | — | Slide 17 is the **whole** run. The rest are **zooms** of it |

**If someone asks you the difference, say that in one sentence:** *"A use case diagram says what
the manager can do. A sequence diagram says what happens when they do it, and in what order."*

---

## 3. The vocabulary — the only words you need

| Word | What it actually means | Where you see it in section 2 |
|---|---|---|
| **Actor** | The stick figure. The person who uses the system. | The **Manager**. There is only one, and there is only one product. |
| **Use case** | An oval. One thing the actor can do. Always a verb phrase — "Upload sales file", never "Upload". | Seven ovals on slide 8, and two on each later slide. |
| **System boundary** | The dashed rectangle. Inside it is ours; outside it is not. | "Pricing and Inventory Engine" on slide 8. |
| **Lifeline** | The vertical dashed line under each box in a sequence diagram. It shows that participant's life during **one** run. | Under Manager, Page, FastAPI, Orchestrator, Ten agents, RunContext on slide 17. |
| **Message** | An arrow, with a number and a name. One call. | "2 POST /runs (product_code, stock_on_hand, unit_cost)". |
| **Solid arrow** | A call. "I am asking you to do this." | Manager → Page, Page → FastAPI. |
| **Dashed arrow** | A reply. "Here is the answer." | FastAPI → Page "200 OK", Orchestrator → FastAPI "(dashboard, agent_log, errors)". |
| **alt frame** | The box that says "if this, then that". | "alt [Run succeeded]" / "alt [Run failed]" on slide 11; "alt [Credentials wrong]" / "alt [Credentials right]" on slide 9. |
| **Frame** | A named box around a group of messages. | "Getting a file in" on slide 10. |
| **Guardrail** | Our word, not a UML word. The rule that can overrule the pricing agent. | Slide 15 — cost floor and the 20% cap. |

**There is no "include" or "extend" arrow anywhere in this section.** If someone asks, the
answer is that we did not use them, because every use case here is a direct thing the manager
does — none of them is a special case of another.

---

## 4. The five parts of the system

Every box on every sequence diagram in section 2 is one of these. Learn this table and you can
read any slide.

| Part | What it is | Where it lives | What it does **not** do |
|---|---|---|---|
| **Manager** | A person. Not in the code at all. | — | Never sees the agents. Never touches a till. |
| **Page** | The screen. One HTML file, no build step. | `app/static/index.html` | Never prices anything. It draws what the API hands it. |
| **FastAPI** | The doors. The routes, the cookie, the upload. | `app/main.py` | Never prices anything. It calls the orchestrator and returns the answer. |
| **Orchestrator** | The manager of the ten. Walks them in a fixed order. | `app/orchestrator.py` | Never prices anything itself. It only runs the chain. |
| **Ten agents** | The work. One file each. | `app/agents/*.py` | Each does one job and writes on the clipboard. |
| **RunContext** | The clipboard. One per run. Everything the run knows. | `app/context.py` | Never decides anything. It just holds the facts. |

**The three sentences that explain the whole design:**

1. The page, the API, and the agents are three separate pieces. The page draws, the API routes,
   the agents calculate.
2. **One RunContext is passed down the chain.** Every agent reads some fields and fills others.
   Nobody keeps their own copy.
3. The manager never sees any of it. The manager sees a page with one sentence on it.

**The clipboard line is the one to remember** — `app/context.py` says it in its own docstring:
*"one clipboard for one Sunday-night decision. Agents must not make a second clipboard; they
write on this one."*

---

## 5. How the ten agents fit together

The order is fixed in `app/agents/__init__.py`. A later agent reads what an earlier one wrote.

| # | Agent | What it adds | Slide that shows it |
|---|---|---|---|
| 1 | requirements | Rejects invalid input with a plain sentence | — |
| 2 | data | Reads the file, works out which column is which | 10, 13 |
| 3 | cleaning | Drops cancelled, non-positive, and other-product rows | 13 |
| 4 | transform | One quantity and one average price per Monday week | 14 |
| 5 | forecast | Mean of the last four weekly quantities | 14 |
| 6 | inventory | Weeks of cover, and reorder / clear / ok | 11 |
| 7 | pricing | Four candidate prices, and the one with the highest profit | 12, 15 |
| 8 | guardrail | Lifts a price under cost, then caps a one-step move at 20% | 15 |
| 9 | evaluation | The hold-out miss on the latest week | 11 |
| 10 | dashboard | The object the page draws | 11, 16 |

**Two rules, and they are the whole design:**

**Rule 1 — the order is fixed.** The chain in `app/orchestrator.py` walks `AGENTS` in order. Each
agent reads the fields the previous ones wrote on the context.

**Rule 2 — the first error stops the run, but the dashboard still runs.** In the code:

```python
for agent in AGENTS:
    if ctx.failed and agent.name != "dashboard":
        continue
    agent.run(ctx)
```

So a bad file means agents 3 to 9 are skipped, agent 10 still runs, and the page gets a failed
view with the reason on it — not a blank screen or a crash. **That is the single most important
idea in section 2, and it is the sentence under slide 17.** If you only remember one thing from
this section, remember this one.

---

## 6. Slide by slide

### Slide 8 — Main general use case diagram — *Krish*

**On the screen:** a stick figure labelled **Manager** on the left, a dashed rectangle labelled
**Pricing and Inventory Engine**, and seven ovals inside it.

**The seven use cases — learn these names, they are on screen and people count them:**

1. Upload sales file
2. Run an analysis
3. View next-week forecast
4. View price recommendation
5. Approve or override price
6. Review stock alert
7. View forecast error rate

**What it means:** the manager does seven things. That is the entire contract with the user.
Everything else in the system exists to serve one of those seven.

**Say:** *"One actor, seven things they can do, one product, one decision. Everything behind the
dashed line is ours — the ten agents live inside the boundary and the manager never sees them.
The boundary is the point: the manager deals with one decision, not ten agents."*

**Know:** the seven ovals each get their own slide later in this section. Use case 1 and 2 →
slides 10 and 13. Use case 3 → slide 14. Use cases 4 → slides 12 and 15. Use case 5 → slide 16.
Use cases 6 and 7 → slide 11. **If you say "seven" and point at seven ovals, you are right.**

---

### Slide 9 — Sign in — *Krish*

**On the screen:** a small use case box "Signing in" with two ovals — **Sign in** (with the
course credentials) and **Sign out** (end the session). On the right, a sequence diagram with
four participants: Manager, Login page, FastAPI, Session cookie. Bottom left, a picture of the
sign-in form.

**The five steps:**
1. Manager → Login page: open `/`, get sent to `/login`
2. Login page → FastAPI: `POST /login` with the username and password
3. FastAPI → Session cookie: sign the cookie value
4. Two branches: **wrong** → the same page again with the reason; **right** → `303 /` with the
   cookie set
5. The page now loads

**What it means:** the sign-in is a **gate, not an account store**. There is no user table, no
sign-up, and no password hash — one course credential, checked, and a signed cookie.

**Say:** *"This is the gate in front of the whole system. It's a course gate, not an account
store — there's no user table and no sign-up page. The cookie is signed, so a made-up value is
rejected. It's httponly, so page JavaScript can't read it. It's samesite lax, and it lives
fourteen days. Every page and API route checks it. Health doesn't, because health is about the
process, not the person."*

**Know:** the cookie is signed with an HMAC, not encrypted — `secrets.compare_digest` compares
it against the expected value, so a forged cookie is rejected. If asked "is that secure?",
answer honestly: it is a course gate, it is not hardened for the public internet, and it is
bound to `127.0.0.1` only.

---

### Slide 10 — Starting a run — *Sufiyaan*

**On the screen:** a use case box "Starting a run" with **Start an analysis** (press Run
recommendation) and **Choose the sales file** (`csv_path` on the API). On the right, a sequence
diagram inside a frame called **"Getting a file in"**, with Manager, Page, FastAPI, Data agent,
RunContext. Bottom left, the real form.

**The six steps:**
1. Manager → Page: choose a file, or paste the table
2. Page → FastAPI: `POST /uploads`, or send `report_text`
3. FastAPI → Data agent: read the file and find the columns
4. Data agent → RunContext: write the rows, or the warnings
5. Data agent → FastAPI: the rows, or the errors
6. FastAPI → Page: the page draws the result

**What it means:** there are three ways in — a file, a paste, or the built-in sample — and a
fixed priority: **a paste beats a chosen file, and both beat the sample.** That is deliberate.
If the manager pasted something, they meant their data, so we never quietly mix ours in.

**Say:** *"Three ways in: a file, a paste, or the built-in sample. The priority is fixed — a
pasted table beats a chosen file, and both beat the sample. If you paste, you meant your data,
so we don't quietly mix ours in with it. Anything uploaded lands in `data/uploads`, and that
folder is gitignored, so nothing a manager uploads can end up in our repository."*

**Know:** the form sends eight things — product code, stock on hand, unit cost, weeks until
stock loses value, market price now, sales fall if price rises 10%, and either a file or a
pasted table. The market price is **typed**, never fetched. That is constraint C1 in
`docs/PLAN.md`.

---

### Slide 13 — Load the sales file — *Sufiyaan*

**On the screen:** a use case box "Load the sales file" with **Upload sales file** (choose a CSV)
and **See rejected rows** (with the reason). On the right, a sequence diagram with Manager, Page,
FastAPI, Data agent, RunContext.

**The six steps:**
1. Manager → Page: choose a CSV and press Run
2. Page → FastAPI: `POST /runs`
3. FastAPI → Data agent: read the file
4. Data agent → RunContext: write `raw_rows`
5. Data agent → FastAPI: rows, or an error
6. FastAPI → Page: the dashboard payload

**What it means:** the reader does not care what your columns are called. It looks for a date
column and a quantity column under any of a long list of names — `date`, `sold on`,
`invoice date`; `quantity`, `qty`, `units sold`. **The first match wins.** So if your file says
"Description" before "StockCode", the description becomes the product.

**Say:** *"Any column naming is accepted — date, sold on, invoice date; quantity, qty, units
sold. The first match wins. And a month only counts when every fact about it is present, so a
row with a blank date or a cancelled invoice gets dropped. But it isn't hidden: rejected rows
are counted and listed with the reason. On the jacket sample that's two rows — one cancelled
invoice, and one row for a different product."*

**Know:** a row is dropped when the invoice starts with `C` (the cancellation mark), when the
quantity is zero or negative, when the price is zero or negative, or when it is a different
product. Fewer than four clean rows is a hard error that names the codes in the file.

---

### Slide 14 — The forecast — *Sufiyaan*

**On the screen:** a use case box "The forecast" with **View forecast** (next week's units) and
**View method** (mean of the last 4 weeks). On the right, a sequence diagram with Forecast
agent, RunContext, Transform agent.

**The four steps:**
1. Forecast agent → RunContext: read `weekly`
2. read the last four weeks
3. write `forecast_units = 65`
4. Transform agent wrote the weekly series (this happened earlier, before the forecast agent)

**Note the order of the boxes.** Transform agent is on the *right* and its arrow is step 4 —
that is because the transform agent ran **before** the forecast agent. Reading a sequence
diagram top to bottom is the order, not left to right. This is the single most common way
people misread these diagrams.

**What it means:** the forecast is the arithmetic mean of the last four weekly quantities.

```
120 + 70 + 45 + 25  =  260
260 / 4            =  65 units
```

**Say:** *"This is the whole model. The last four weekly quantities — 120, 70, 45, 25 — added
and divided by four. That's 65 units for next week. No fitted model, no machine learning. You
can do it with a calculator, and if a manager disputes the number they can check it in ten
seconds. The downside is honest and it's printed on the page: one unusual week moves the mean.
Here the last week sold 25 against an average of 78.3 for the three before it, and the page says
so instead of hiding it."*

**Know:** weeks start on **Monday**, and each sale is added to the Monday of its week. Weeks
with no sales are left out — they are not stored as zero. The forecast uses the **mean of the
last four weekly quantities**, rounded to two decimals.

---

### Slide 11 — The results page — *Maheen*

**On the screen:** a use case box "The results page" with **Open the results page** (forecast,
price, reason) and **Read the error rate** (MAPE on the latest week). On the right, a sequence
diagram with Manager, Page, FastAPI, Dashboard agent. Bottom left, a picture of the real result
page.

**The five steps, with the branch:**
1. Manager → Page: press Run recommendation
2. Page → FastAPI: `POST /runs (product_code, stock_on_hand, unit_cost)`
3. FastAPI → Dashboard agent: run the ten agents
4. Dashboard agent → FastAPI: `(dashboard, agent_log, errors)`
5. **alt [Run succeeded]:** draw the forecast, price and the reason.
   **alt [Run failed]:** draw the reason, not a blank screen.

**What it means:** step 5 is the two branches, and they are the point of the slide. Whether the
run works or fails, the page draws something. A failed run shows the reason; it never shows a
blank screen.

**Say:** *"This is what the manager sees. One sentence at the top with the decision and the
money. One graph — the line is profit, the bars are units left, and the dashed line marks the
suggested price. Then the arithmetic underneath, so the number is never taken on trust. A
slider from unit cost upward, which shows what another price would do without changing the
suggestion. And the error rate sits next to the forecast it belongs to, not in an appendix."*

**Know:** the three chips at the top of the page are the status, the price action, and the
stock alert — for the jacket: `pending`, `match market`, `clear`. The error rate is **MAPE**,
the mean absolute percentage error, and it is on the same screen as the forecast because it
belongs to it.

---

### Slide 12 — Four prices, scored — *Maheen*

**On the screen:** the table, the two bullets, and the reason sentence.

| Choice | Price | Demand | Sellable | Wasted | Profit |
|---|---|---|---|---|---|
| Hold | 85.00 | 65.0 | 260.0 | 140.0 | 6,100.00 |
| Mark down 15% | 72.25 | 79.6 | 318.5 | 81.5 | 7,011.62 |
| Raise 10% | 93.50 | 55.2 | 221.0 | 179.0 | 4,663.50 |
| Match market | 70.00 | 82.2 | 328.8 | 71.2 | **7,017.65** |

**What it means.** Three ideas, and they are the whole slide.

**Idea 1 — four candidates, nothing in between.** Hold, mark down 15%, raise 10%, match the
market. We do not search prices in between. That is a choice: a manager can hold four prices in
their head.

**Idea 2 — demand moves with the price.** How much demand falls is the number the manager typed
("sales fall 15% if the price rises 10%"). The arithmetic:

```
move          = (candidate price − current price) / current price
demand factor = 1 + move × (−sales fall / 10)
demand        = forecast × factor
```

A 10% rise with a 15% fall gives a factor of 0.85, so 65 × 0.85 = 55.2. A 15% markdown gives
1.225, so 65 × 1.225 = 79.6.

**Idea 3 — wasted stock is not free.** This is the bit that surprises people:

```
sellable = min(stock, demand × weeks until the stock loses value)
wasted   = stock − sellable
profit   = (price − unit cost) × sellable − unit cost × wasted
```

Unsold stock is written off at unit cost. That is why **the most expensive price is the worst
one** — the raise wastes 179 units and earns the least.

**Say:** *"Four candidate prices, and nothing in between is searched. Hold at 85. Mark down 15%
to 72.25. Raise 10% to 93.50. Match the market at 70. The market price wins, so that's what's
suggested. Hold at 85 sells 260 and wastes 140, profit 6100. The markdown sells 318.5, profit
7011.62. The raise sells 221 and wastes 179, profit 4663.50. Match market at 70 sells 328.8,
profit 7017.65. Two things to point at. First, wasted is not free — unsold stock is written off
at unit cost, and that's exactly why the most expensive price is the worst one. Second, the
slider uses the same function, so a price on the chart is the same price as a row in this
table. And the reason is one sentence, and it's generated, not written by hand."*

**Know:** the four prices come from the **current price**, which is the latest week's average
price, not the last invoice's price. And a candidate more than 20% away from the current price
is pulled back to a 20% step **before** it is scored.

---

### Slide 15 — The price recommendation — *Maheen*

**On the screen:** a use case box "The price recommendation" with **View price action** (hold,
mark down, raise) and **Read the reason** (why it fired). On the right, a sequence diagram with
Pricing agent, Guardrail agent, RunContext.

**The five steps:**
1. Pricing agent → RunContext: read forecast, cover and current price
2. write `mark_down, 72.25`
3. Guardrail agent → RunContext: check the cost floor and the 20% cap
4. write the guardrail notes
5. the price, with its reason

**What it means:** two agents in a row, and the second one can overrule the first. **Pricing
proposes. The guardrail decides whether that proposal is allowed.** And whichever one wins, the
reason is written down.

**The two guardrail numbers:**
- **The cost floor.** A suggested price below unit cost is raised to unit cost, and the action
  becomes `hold`.
- **The 20% cap.** No suggested price may be more than 20% away from the current price.

**The order matters and it is a known trap:** the floor runs **first**, then the cap. So a
history price of 10 with a unit cost of 15 gets lifted to 15 and then capped back to 12 — which
is under cost. The README says this out loud, and both notes appear on the result.

**Say:** *"Four candidates are scored and the highest profit wins. Nothing in between is
searched, and that's a constraint we chose, not an oversight — a manager can hold four prices
in their head. Pricing proposes, but it doesn't decide. The guardrail can overrule it: a price
under cost is lifted to cost, and no move is more than 20% in one step. And the reason is always
attached to the number, so when the guardrail overrules pricing, that gets written down too."*

**Know:** the guardrail numbers belong to Yuuncho. If someone asks how 20% and the cost floor
are set, hand it to him.

---

### Slide 16 — Approval and override — *Maheen*

**On the screen:** a use case box "Approval and override" with **Approve price** (send the
decision) and **Override price** (the manager's call). On the right, a sequence diagram with
Manager, Page, FastAPI, Dashboard agent.

**The five steps:**
1. Manager → Page: press Approve markdown
2. Page → FastAPI: `POST /runs` with `manager_override`
3. FastAPI → Dashboard agent: apply the override
4. Dashboard agent → FastAPI: `status = overridden`
5. FastAPI → Page: the page redraws

**What it means:** an override takes `hold`, `mark_down` or `raise`, and it sets the price to the
current price, 85% of it, or 110% of it. **Two rules survive an override:** the cost floor still
applies, and the status is recorded.

**Say:** *"The page has no approve button. The API does. That's deliberate — the manager reads
and agrees, and the record is made in the system rather than by clicking through a screen. An
override takes hold, mark down, or raise, and sets the price to the current price, 85% of it, or
110% of it. Two rules survive an override: the cost floor still applies, and the status is
recorded as overridden."*

**Know:** this is functional requirement five — *"Keep every recommendation pending until a
manager approves or overrides it."* A normal run's status is `pending`. Nothing is written to a
till, ever; that is constraint C2.

**Watch out — the diagram on this slide shows the manager pressing a button on the page.** The
code agrees with the bullet, not the diagram: `manager_override` is an API-only field, and the
form does not send it. If someone spots it, say: *"The diagram shows the intent — the page is
where the decision is read. The shipped version has the override as a field on `POST /runs`,
and putting the control on the page is on the 30 November list."* Do not claim the button
exists today.

---

### Slide 17 — Overview sequence diagram — *Krish*

**On the screen:** the full run, with six participants and ten numbered messages.

**The six participants:** Manager, Page, FastAPI, Orchestrator, Ten agents, RunContext.

**The ten messages:**

| # | From | To | Message |
|---|---|---|---|
| 1 | Manager | Page | press Run recommendation |
| 2 | Page | FastAPI | `POST /runs (product_code, stock_on_hand, unit_cost)` |
| 3 | FastAPI | Orchestrator | `run_analysis(...)` |
| 4 | Orchestrator | Ten agents | for agent in AGENTS: `agent.run(ctx)` |
| 5 | Ten agents | (themselves) | each agent reads and writes the notebook |
| 6 | Orchestrator | Ten agents | one agent failed: skip the rest |
| 7 | Ten agents | (themselves) | the dashboard agent always runs |
| 8 | Orchestrator | FastAPI | `(dashboard, agent_log, errors)` |
| 9 | FastAPI | Page | 200 OK |
| 10 | Page | Manager | the forecast, the price and the reason |

**What it means, in one line:** the manager presses a button, the page posts it, the API calls
the orchestrator, the orchestrator walks the ten agents over one shared context, and the answer
comes back out.

**Message 5 is worth understanding.** "Each agent reads and writes the notebook" — the
notebook is the **RunContext**. Every agent takes the same clipboard, reads what it needs, and
writes what it found. That is why there is no message from an agent to an agent: they do not
talk to each other, they all talk to the clipboard.

**Messages 6 and 7 are the whole point of the slide.** The first error stops the chain, but the
dashboard agent always runs, so a failed run still explains itself.

**Say:** *"This is one run, start to finish, with every message named. There's one rule worth
remembering. The first error stops the run. The dashboard is the exception — it still runs. So a
failed run explains itself on the page instead of returning a blank screen. That's the
difference between a tool that breaks and a tool that tells you what to fix."*

**Know:** you can read this diagram straight off the code. Message 4 is the `for agent in
AGENTS` loop in `app/orchestrator.py`. Message 7 is the `agent.name != "dashboard"` exception.
Message 8 is the return value of `run_analysis`.

---

## 7. The numbers for section 2

If you are asked anything numerical in section 2, it will be one of these.

| Thing | Value |
|---|---|
| Weekly sales, jacket | 160, 140, 140, 120, 70, 45, 25 |
| Last four weeks | 120, 70, 45, 25 |
| **Forecast** | **65 units** — (120+70+45+25) / 4 |
| Current price (latest week's average) | 85.00 |
| The four candidates | 85.00, 72.25, 93.50, 70.00 |
| Their demands | 65.0, 79.6, 55.2, 82.2 |
| Their sellable | 260.0, 318.5, 221.0, 328.8 |
| Their wasted | 140.0, 81.5, 179.0, 71.2 |
| **Their profits** | **6100.00, 7011.62, 4663.50, 7017.65** |
| Winner | match market at 70.00 |
| Stock / cost / weeks / market / sales fall | 400 / 40 / 4 / 70 / 15% |
| Weeks of cover | 6.15 (400 ÷ 65) |
| Stock alert | clear (cover 6.15 > 4 weeks) |
| Hold-out miss | 275% — guessed 93.8, actual 25 |
| Rows dropped | 2 — `C1015` cancelled, `A2001` another product |
| Seven use cases | 7 |
| Ten agents | 10 |
| Routes | 6 URLs, 7 handlers |

---

## 8. Questions they will ask about section 2

**"What's the difference between a use case diagram and a sequence diagram?"**
A use case diagram says what the manager can do. A sequence diagram says what happens when they
do it, in what order. Slide 8 is the first kind, slide 17 is the second, and the slides in
between are zooms of the second.

**"Why is there only one actor?"**
Because this release is one product, one file, one decision. More than one product in a run is
Phase 2 and it is written down in `docs/PLAN.md`.

**"Why ten agents? Isn't that over-engineered for one page?"**
Each agent does one job and lives in one file, so a rule can be changed in one place and
tested on its own. The tests count the ten entries in `agent_log`. And because the dashboard
still runs after a failure, a broken rule produces a page that says what is wrong instead of a
crash.

**"What is RunContext, and why pass one object everywhere?"**
It is the shared state for one run — the forecast, the price, the warnings, the errors. Passing
one object means the agents do not have to know about each other. An agent reads the fields it
needs and writes the ones it owns. The docstring calls it "one clipboard for one Sunday-night
decision."

**"What happens if an agent fails?"**
The first error stops the chain. Every later agent except the dashboard is skipped. The
dashboard still runs, so the page gets a failed view listing the reason. The API still returns
HTTP 200 with the errors in the body.

**"How does the sequence diagram map onto the code?"**
Message for message. Message 4 is the `for agent in AGENTS` loop in `app/orchestrator.py`.
Message 7 is the `agent.name != "dashboard"` exception on the next line. Message 2 is
`create_run` in `app/main.py`. Message 8 is the return value of `run_analysis`.

**"Why does the page have no approve button?"**
Deliberate. The recommendation stays `pending` until a manager acts, and the action is a field
on `POST /runs`, not a click on a screen. Putting the control on the page is on the 30 November
list. And an override can never go under cost, whatever the manager picks.

**"What does 'alt' mean on the sequence diagrams?"**
An alternative branch — if this condition, then that. On slide 9 it is "if the credentials are
wrong, show the reason again; if they are right, set the cookie". On slide 11 it is "if the run
succeeded, draw the answer; if it failed, draw the reason".

**"What is a guardrail, and why do you need one?"**
Our word for a rule that can overrule the pricing agent. Two of them: a suggested price cannot
be below unit cost, and no move can be more than 20% in one step. They exist so the system
cannot recommend something a manager would be embarrassed to sign.

**"Why is the profit formula written that way?"**
Because unsold stock is not free. `profit = (price − unit cost) × sellable − unit cost × wasted`.
Without the second term the highest price would always win, which is why the raise loses on
the jacket even though it is the highest price.

**"How do you know the use case diagram is right?"**
Every oval is served by a route and an agent you can point at. "Upload sales file" is `POST
/uploads` and the data agent. "Run an analysis" is `POST /runs` and the orchestrator. "Approve
or override price" is the `manager_override` field on `POST /runs` and the dashboard agent.

**"Why does the forecast use four weeks?"**
So it can be recomputed by hand, and so the same method can be tested against the last week
and given an error rate. A model you cannot explain to the manager is worse than a mean you
can check with a calculator.

---

## 9. Three traps in this section

**Trap 1 — slide 16's diagram shows an approve button on the page.** The code does not have one.
The override is an API field. If someone points it out, use the line in the slide 16 notes
above. Do not defend the diagram as shipped behaviour.

**Trap 2 — slide 9 says "Every route checks it".** `/health` deliberately does not, because it
reports on the process rather than the person, and the README says so. Say "every page and API
route checks it — health doesn't".

**Trap 3 — counting the use cases wrong.** There are seven, and they are listed in section 6.
Point at each one as you name it.

---

## 10. How to rehearse this section

1. Read sections 3, 4 and 5 — the vocabulary, the five parts, and the ten agents. That is the
   part you need in your head.
2. Read your own slides in section 6 out loud, twice, with a timer.
3. Read section 7 once. Those are the numbers.
4. Read section 8 once. If you can answer all of those out loud, you can answer anything in
   this section.
5. One of you should be able to draw the six boxes of slide 17 on a whiteboard without looking.
   If you can do that, you understand this section better than the slide does.
