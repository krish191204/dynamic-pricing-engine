# Handoff — 25 Nov 2026

For the next person or agent on the apparel pricing desk. Read this, then [`AGENTS.md`](../AGENTS.md) (plan, shall table, maths A–K, decisions).

## 1. Where things stand

- Live repo: `~/Projects/dynamic-pricing-engine`. It is not on the iCloud Desktop. Cloned from Origin `apparel-desk` (`d09bb0b`, 18 Nov) on 26 Nov, with the 25 Nov work copied on top.
- Do not edit `~/Desktop/dynamic-pricing-engine`. iCloud has evicted much of it, including files that hold this work, and its `.git` does not answer. `~/Desktop/SE Project/dynamic_pricing_engine` is an old October copy.
- GitHub `main` was older (`9a9d8d4`, 2 Nov, before the apparel pivot) until this commit is pushed.
- Tests: 51 pass offline in under a second in this copy's `.venv` (26 Nov). The old Desktop `.venv` also passed, in about 8 minutes (§2).
- Posts cache `data/apparel/sentiment.csv` is still the zero seed row. twitterapi.io answered 503 on 24 Nov. The key loads from the environment; it is not in any file in the repo.
- Due: 8 Dec — report (≤ 1000 words), 15–25 min recording, GitHub link.

## 2. iCloud (why this copy exists)

On 26 Nov the Mac's disk was 98% full (5.6 GB free) and iCloud storage was full. The Desktop copy was losing files to iCloud, so this repo was cloned into `~/Projects`, which is not synced. macOS fetches evicted files back slowly, and anything that reads them stalls.

The Desktop copy was left in place. On 25 Nov it already had:

- 268 files in `.git`. `git status` did not return within 25 seconds; `git log` stalled.
- About 3,800 files in `.venv` (fastapi, starlette, pydantic, uvicorn, pytest, …). The suite still passed there but took about 8 minutes instead of one second; server starts were unreliable.
- `__pycache__` files in `app/` and `tests/`, evicted during the session.
- By 26 Nov, source had followed: `app/main.py`, `pricing_agent.py`, `workbook.py`, `README.md`, `docs/PLAN.md` and most tests were iCloud-only too. The copies used here came from a temp folder made on 25 Nov, plus the files still on disk (`AGENTS.md`, `docs/HANDOFF.md`, `index.html`).

Check from the repo root (0 is healthy):

```bash
find . -flags +dataless | wc -l
```

Still worth doing, separate from this repo: free local disk (aim for 20 GB+) and iCloud space. This copy does not depend on that.

The venv in this copy is new. Rebuild it rather than copying the Desktop one:

```bash
rm -rf .venv && python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Workaround used on 25 Nov, which changed nothing in the repo: copy `app tests data requirements.txt` to `$TMPDIR/dpe-check`, build `$TMPDIR/dpe-venv`, and run pytest and uvicorn from there. Both are disposable.

## 3. What changed on 25 Nov (this commit)

| File | Change |
|---|---|
| `app/agents/pricing_agent.py` | Stops the run with a plain error when no week-1 price is both ≥ cost and within 20% of the shelf price. Before, cost between 1.2× and 1.5× the shelf price ended **below cost** (shelf 10, cost 13 → 12). Reason text says "plan for the weeks left". |
| `app/agents/guardrail_agent.py` | 20% cap first, cost floor last, so the result can never end under cost. |
| `app/workbook.py` | "What matters" and the workbook title say "plan for the weeks left". |
| `app/main.py` | Session cookie key comes from `SESSION_SECRET`, else a random key per start (C4). A restart signs everyone out. |
| `app/static/index.html` | Price step: badge, hero, strip with β, plan table, "What matters", then a separate what-if block with "Back to the run". Removed the page's copy of the demand formula (it used a fixed β 0.05 and no shrink). What-if no longer overwrites the run's numbers. Trust shows dropped-row and warning counts. Removed duplicate element IDs. Fixed the chart caption grammar. |
| `tests/test_pipeline.py` | +3: the fence stops the run; the guardrail never ends under cost; the 20% cap. |
| `tests/test_api.py` (new) | 5 route tests, calling the functions directly (no `httpx` needed). |
| `tests/test_page.py` (new) | 5 static checks on `index.html`. |
| `AGENTS.md` (untracked) | Plan: rules, status, S1–S8, decisions D1–D10, test map, next steps. |
| `docs/HANDOFF.md` (new) | This file. |
| `docs/PLAN.md`, `README.md` | Removed "a manager approves" and the saved-runs milestone, pointed to `AGENTS.md`, listed the new tests. |

Also untracked from before: `docs/PRESENTATION_SCRIPT.pdf`, `docs/SECTION2_NOTES.pdf`.

Suggested commit message (no co-author trailer): `Show the charge first on the price step; stop runs when cost breaks the 20% fence`

## 4. Run and test

```bash
.venv/bin/python -m pytest tests -q -p no:cacheprovider
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Use the venv's Python. The system `python3` is Anaconda and has no uvicorn.
- Sign in with SE123 / SE123.
- From an agent shell, plain background launches died. What worked: start uvicorn with `subprocess.Popen([...], start_new_session=True)`, poll `/health`, and keep the PID in `/tmp/pricing-engine.pid`.
- After editing `index.html`, hard-reload. The browser served a cached page once on 25 Nov.

### Manual UI script (S1, S2, S7, S8) — passed 25 Nov in the temp copy

1. Sign in, tick the Kaggle sample, Continue, Continue, Get a price.
2. Price step reads, top to bottom: weak-forecast caution (last-week miss 115.9%), badge, "Charge now · week 1 of the plan for the 6 weeks left", **330.13**, decision sentence, strip "Priced on 21.47 units/week: your four-week mean 21.5 · apparel CPI −0.03 · posts +0 (none cached, β 0.050 prior)".
3. Plan table: week 1 330.13, weeks 2–5 382.66. Plan profit 20,719.16 vs 13,076.00 for keeping last week's price.
4. Post mood to +0.8: the note says 21.9 units/week (the run used 21.47), counted as 20 posts. The figure stays 330.13. "Back to the run" resets the slider, note and chart.
5. Trust: "0 rows dropped and 2 warnings raised."

## 5. Next steps, in order

1. Done 26 Nov: the live copy is `~/Projects/dynamic-pricing-engine`.
2. Push this commit: Origin `apparel-desk`, then GitHub `main` (only if GitHub `main` is an ancestor, so the push fast-forwards). `~/.config` is root-owned on this Mac, so GitHub pushes go through the `gh` login stored elsewhere:

   ```bash
   export GH_CONFIG_DIR="$HOME/.local/share/gh"; export PATH="$HOME/.local/bin:$PATH"
   git -c credential.helper= -c credential.helper='!gh auth git-credential' push github main
   ```
3. Maheen locks S1–S8 in `AGENTS.md`. Thomas reruns §4 on the real repo.
4. Retry the posts refresh when twitterapi.io is up: `python3 -m app.apparel_refresh posts --query "…"`, key from the environment only.
5. Report and recording for 8 Dec (`AGENTS.md` §5 step 6).

## 6. Loose ends noticed, not changed

- `GuardrailAgent.owner` is "Krish" while its docstring says "Yuncho with Sunny". `docs/TEAM.md` should decide.
- `DashboardAgent`'s docstring still says "manager view". Internal only.
- The Market step says "After the run we also read that same idea off your weeks, and show both." Check the Stats step still shows that before the demo.
