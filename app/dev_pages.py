"""Ten pages behind the personal developer sign-in.

The shop login never reaches these. Each page is that person's part,
one report paragraph, and the line they say if they present.
"""

from __future__ import annotations

from html import escape

PAGES = (
    {
        "slug": "krish",
        "name": "Krish",
        "title": "Scope",
        "part": "Owns app/orchestrator.py and app/desk.py. The ten agents stay in one order. Forecast and Pricing call the desk. The first error stops the chain, and the dashboard still runs.",
        "report": "I kept one pipeline for one product. The charge is week 1 of a plan for the weeks left. Shop sales stay a four-week mean. Cached CPI and posts only nudge that forecast. The result is a recommendation.",
        "say": "One product, one charge for this week, nothing sent to a till. I will close on what we left out.",
    },
    {
        "slug": "maheen",
        "name": "Maheen",
        "title": "Requirements",
        "part": "Owns app/agents/requirements_agent.py. A run still needs a file, stock, cost, weeks left, and the sales-fall percent. CPI is never a shelf price. There is still no approve button.",
        "report": "The shop types the facts the file cannot know. The charge stays a recommendation. The typed sales-fall percent is the slope. A price index is not offered as a price.",
        "say": "The page will not price until those inputs are there, and it will not pretend the result was sent to a till.",
    },
    {
        "slug": "sufiyaan",
        "name": "Sufiyaan",
        "title": "Data",
        "part": "Owns the clothing extract and data/apparel/SOURCE.txt. The sample checkbox loads that cited file. Invented rows stay out. The download key stays off the page and out of git.",
        "report": "The demo file is real clothing sales we can cite. The same rows can be downloaded again from the source note. The shop can paste their own file instead.",
        "say": "The sample is a real extract, not rows we typed to make the demo look tidy.",
    },
    {
        "slug": "alex",
        "name": "Alex",
        "title": "The doors",
        "part": "Owns app/main.py. No agent of his own. POST /runs takes an upload, a paste, or the sample and walks the ten agents. POST /curve only moves the what-if chart. A run does not fetch CPI or posts.",
        "report": "The page calls the service. The service walks the agents and returns the board, the ten notes, and the errors. Reloading loses the run. We did not save runs in this phase.",
        "say": "Nothing on the page calculates the charge. It asks the service, and the service does not call the network during a run.",
    },
    {
        "slug": "yuncho",
        "name": "Yuncho",
        "title": "Cleaning and guardrails",
        "part": "Owns app/agents/cleaning_agent.py and app/agents/guardrail_agent.py. Bad invoice lines are dropped with a reason. Trust shows the count. The list sits under Show working. The 20% cap runs first and the cost floor last. If no price can meet both, the run stops and names both numbers.",
        "report": "Dirty rows are counted and named. The charge stays at or above unit cost and within 20% of the current price. When those two fences cannot both be met, the run stops.",
        "say": "A bad row is not silent, and a price under cost does not get through.",
    },
    {
        "slug": "rohan",
        "name": "Rohan",
        "title": "Weeks",
        "part": "Owns app/agents/transform_agent.py. Invoice lines become Monday weeks, oldest first. Empty weeks are left out, not stored as zero. The typed product code matches without caring about capitals.",
        "report": "The forecast never sees invoice lines. It sees weekly totals. The clothing sample has enough weeks for the four-week mean and for the plan-versus-hold comparison.",
        "say": "We turn the file into weeks before anyone averages it.",
    },
    {
        "slug": "sunny",
        "name": "Sunny",
        "title": "Forecast and price",
        "part": "Owns app/agents/forecast_agent.py and app/agents/pricing_agent.py. The forecast base is the last four weeks. The charge is week 1 of the plan, using the percent the shop typed. The four single-week rules stay under Show working and do not set the charge.",
        "report": "Next week's units start as the mean of the last four weeks. The price is the first week of a plan for the weeks left, scored with the sales-fall percent the shop typed. Keeping last week's price is the comparison.",
        "say": "We do not pick from four buttons. We price week 1, and we show it against leaving the price where it is.",
    },
    {
        "slug": "hei",
        "name": "Hei",
        "title": "The result",
        "part": "Owns app/agents/dashboard_agent.py and the result side of app/static/index.html. The price step leads with the charge, then the week-by-week plan, then one comparison with keeping last week's price. The audit stays under Show working.",
        "report": "The shop sees one number, the plan under it, and one money comparison with last week's price. The checks and the extra sums are one click away.",
        "say": "The first thing on the price step is the charge. The working is there, closed.",
    },
    {
        "slug": "alvin",
        "name": "Alvin",
        "title": "The flow",
        "part": "Owns the form in app/static/index.html. Nine steps remain. The sample checkbox fills stock, cost, weeks, and the market price. The what-if slider moves the chart only, and the page says so.",
        "report": "One page takes the file and the typed inputs, then walks the steps. The sample fills the demo inputs. Moving a slider does not change the charge.",
        "say": "I drive it. Sample, then the charge, then a slider, then back. The charge stays put.",
    },
    {
        "slug": "thomas",
        "name": "Thomas",
        "title": "Tests",
        "part": "Owns app/agents/evaluation_agent.py and tests/. Tests stay offline. They lock the plan charge, the fences, and the files where a fitted slope must not replace the typed percent. A large last-week miss stays on the page.",
        "report": "The suite runs without the network. It checks that the charge is week 1 of the plan, that the fences hold, and that a steep short fit does not replace the percent the shop typed. A bad miss is printed.",
        "say": "When last week's guess was far off, the page says the figure is rough. We do not hide that.",
    },
)


def by_slug(slug: str) -> dict | None:
    for page in PAGES:
        if page["slug"] == slug:
            return page
    return None


def _shell(title: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)}</title>
  <link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;700&amp;display=swap" rel="stylesheet" />
  <style>
    body {{ margin: 0; font: 15px/1.5 Geist, Inter, system-ui, sans-serif; color: #0a0a0a; background: #f2f4f7; }}
    header {{ display: flex; justify-content: space-between; align-items: center; height: 48px; padding: 0 24px; background: #fff; border-bottom: 1px solid #e6e6e6; }}
    a {{ color: inherit; }}
    main {{ max-width: 640px; margin: 32px auto; padding: 0 24px 48px; }}
    .sheet {{ background: #fff; border: 1px solid #e6e6e6; border-radius: 8px; padding: 24px; }}
    h1 {{ margin: 0; font-size: 16px; font-weight: 500; }}
    h2 {{ margin: 0 0 8px; font-size: 28px; font-weight: 500; letter-spacing: -0.03em; }}
    ol {{ margin: 16px 0 0; padding: 0; list-style: none; }}
    li {{ margin: 0; border-top: 1px solid #e6e6e6; }}
    li a {{ display: block; padding: 12px 0; text-decoration: none; }}
    h3 {{ margin: 20px 0 6px; font-size: 13px; font-weight: 500; letter-spacing: 0.04em; text-transform: uppercase; color: #6b6b6b; }}
    p {{ margin: 0; }}
    .nav {{ color: #6b6b6b; font-size: 14px; }}
  </style>
</head>
<body>
  <header>
    <h1>Developer</h1>
    <span class="nav"><a href="/dev">Ten pages</a> · <a href="/">Shop page</a></span>
  </header>
  <main><div class="sheet">{body}</div></main>
</body>
</html>"""


def home_html() -> str:
    items = []
    for index, page in enumerate(PAGES, start=1):
        items.append(
            f'<li><a href="/dev/{page["slug"]}">{index}. {escape(page["name"])} — {escape(page["title"])}</a></li>'
        )
    body = "<h2>Ten pages</h2><p>Pick a name. The shop login does not open this list.</p><ol>" + "".join(items) + "</ol>"
    return _shell("Developer", body)


def page_html(page: dict) -> str:
    body = (
        f'<h2>{escape(page["name"])}</h2>'
        f'<p>{escape(page["title"])}</p>'
        f'<h3>Your part</h3><p>{escape(page["part"])}</p>'
        f'<h3>Report</h3><p>{escape(page["report"])}</p>'
        f'<h3>Say</h3><p>{escape(page["say"])}</p>'
    )
    return _shell(page["name"], body)
