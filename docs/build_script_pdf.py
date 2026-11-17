#!/usr/bin/env python3
"""Build the presenter-script PDF from the markdown source.

Usage:  python3 -I build.py <input.md> <output.pdf>

Kept in its own empty directory and run with -I, so nothing in the
document's directory can be picked up as an import.
"""

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

import markdown
import websocket

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# House palette: warm off-white field, blue accent, dark ink.
CSS = """
@page { size: A4; }

:root {
  --field:  #F9F9F7;
  --card:   #FFFFFF;
  --ink:    #0B0B0B;
  --accent: #2A78D6;
  --soft:   #EAF2FC;
  --muted:  #6E6E68;
  --rule:   #E3E2DD;
  --handover: #1F7A5C;
  --handover-soft: #E7F4EF;
}

* { box-sizing: border-box; }

html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }

body {
  margin: 0;
  background: var(--field);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", "Segoe UI", Arial, sans-serif;
  font-size: 10.2pt;
  line-height: 1.58;
  -webkit-font-smoothing: antialiased;
}

/* ---------- cover ---------- */

.cover { padding: 4mm 0 0; page-break-after: always; break-after: page; }

.eyebrow {
  font-size: 7.6pt; font-weight: 700; letter-spacing: .16em;
  text-transform: uppercase; color: var(--accent); margin: 0 0 6mm;
}

.cover h1 {
  font-size: 30pt; line-height: 1.08; letter-spacing: -.022em;
  font-weight: 700; margin: 0 0 4mm; max-width: 150mm;
}

.cover .lede {
  font-size: 12.5pt; line-height: 1.45; color: #33332F; max-width: 132mm; margin: 0 0 8mm;
}

.cover-rule { height: 3px; background: var(--accent); width: 34mm; margin: 0 0 8mm; }

.metastrip {
  display: flex; flex-wrap: wrap; border: 1px solid var(--rule);
  border-radius: 5px; overflow: hidden; background: var(--card); margin: 0 0 7mm;
}

.metastrip > div {
  flex: 1 1 33%; padding: 4.5mm 5mm; border-right: 1px solid var(--rule);
}
.metastrip > div:last-child { border-right: 0; }

.metastrip .k {
  font-size: 7.4pt; letter-spacing: .13em; text-transform: uppercase;
  color: var(--muted); font-weight: 700; margin-bottom: 1.6mm;
}
.metastrip .v { font-size: 11.5pt; font-weight: 600; letter-spacing: -.01em; }
.metastrip .s { font-size: 8.6pt; color: var(--muted); margin-top: 1.6mm; }

.howto {
  border-left: 3px solid var(--accent); background: var(--card);
  padding: 4.5mm 5mm; border-radius: 0 5px 5px 0; font-size: 9.6pt; color: #33332F;
}
.howto b { color: var(--ink); }

.glance { margin-top: 9mm; }
.glance-head {
  font-size: 7.6pt; font-weight: 700; letter-spacing: .16em; text-transform: uppercase;
  color: var(--accent); margin: 0 0 3mm;
}
.glance table { margin: 0; font-size: 9.2pt; }
.glance td { padding: 1.9mm 3mm; }
.glance .b {
  width: 9mm; font-weight: 700; color: var(--accent); font-size: 8.4pt;
}
.glance .w { width: 20mm; font-weight: 600; }
.glance .s { width: 34mm; color: var(--muted); font-size: 8.6pt; }
.glance .c { width: 14mm; text-align: right; color: var(--muted); font-size: 8.6pt; }
.glance tr:last-child td { border-bottom: 0; }
.glance.wide .b { width: 22mm; }
.glance.wide .c { width: 20mm; }
.glance.wide .s { width: 30mm; }

/* ---------- structure ---------- */

h2.major {
  font-size: 16.5pt; letter-spacing: -.015em; font-weight: 700;
  margin: 0 0 4mm; padding: 0 0 2.6mm; border-bottom: 2px solid var(--accent);
  break-after: avoid; page-break-after: avoid;
}
h2.major .num { color: var(--accent); margin-right: 3mm; }

.blockhead {
  background: var(--accent); color: #fff; border-radius: 5px;
  padding: 3.6mm 5mm; margin: 0 0 4.5mm; break-after: avoid; page-break-after: avoid;
}
.blockhead .who { font-size: 13pt; font-weight: 700; letter-spacing: -.012em; }
.blockhead .what { font-size: 8.8pt; opacity: .88; margin-top: 1.2mm; }
.blockhead .clock {
  float: right; font-size: 9.4pt; font-weight: 700; opacity: .95;
  background: rgba(255,255,255,.19); padding: 1.2mm 3mm; border-radius: 3px;
}

section.slide {
  break-inside: avoid; page-break-inside: avoid;
  margin: 0 0 1mm;
}

.slidehead {
  border-left: 3px solid var(--accent); padding: 0 0 0 3.5mm; margin: 6mm 0 3mm;
  break-after: avoid; page-break-after: avoid;
}
.slidehead .n {
  font-size: 7.6pt; font-weight: 700; letter-spacing: .15em; text-transform: uppercase;
  color: var(--accent); display: block; margin-bottom: .8mm;
}
.slidehead .t { font-size: 12.4pt; font-weight: 700; letter-spacing: -.013em; }
.slidehead .clock {
  float: right; font-size: 9pt; font-weight: 700; color: var(--muted);
  background: #EFEEE9; padding: 1mm 2.6mm; border-radius: 3px; letter-spacing: .02em;
}

hr.rule { border: 0; border-top: 1px solid var(--rule); margin: 5.5mm 0; }

/* ---------- the spoken line ---------- */

blockquote {
  margin: 0 0 3.2mm; padding: 3.6mm 5mm; background: var(--card);
  border-left: 3px solid var(--accent); border-radius: 0 5px 5px 0;
  font-size: 11pt; line-height: 1.62; color: #14140F;
  break-inside: avoid; page-break-inside: avoid;
}
blockquote p { margin: 0 0 2.6mm; }
blockquote p:last-child { margin-bottom: 0; }
blockquote ul, blockquote ol { margin: 1.6mm 0 0; padding-left: 5.5mm; }
blockquote li { margin-bottom: 1mm; }

/* ---------- presenter notes ---------- */

aside.note {
  background: #F2F1EC; border-left: 2px solid #C9C7BE; border-radius: 0 4px 4px 0;
  padding: 3mm 4.4mm; margin: 0 0 3.2mm; font-size: 9.4pt; line-height: 1.5; color: #3A3A34;
  break-inside: avoid; page-break-inside: avoid;
}
aside.note .tag {
  display: inline-block; font-size: 7pt; font-weight: 700; letter-spacing: .14em;
  text-transform: uppercase; color: #6E6E68; margin-right: 2.4mm;
}
aside.note p { margin: 0 0 1.8mm; }
aside.note p:last-child { margin-bottom: 0; }
aside.note ul { margin: 1.2mm 0 0; padding-left: 4.5mm; }
aside.note li { margin-bottom: .8mm; }

aside.handover {
  background: var(--handover-soft); border-left: 2px solid var(--handover);
  border-radius: 0 4px 4px 0; padding: 3.2mm 4.4mm; margin: 0 0 4mm;
  font-size: 9.6pt; color: #17453A; break-inside: avoid;
}
aside.handover .tag {
  display: inline-block; font-size: 7pt; font-weight: 700; letter-spacing: .14em;
  text-transform: uppercase; color: var(--handover); margin-right: 2.4mm;
}
aside.handover p { margin: 0; }
aside.handover em { font-style: italic; }

/* ---------- general text ---------- */

p { margin: 0 0 3mm; }
ul, ol { margin: 0 0 3mm; padding-left: 5.5mm; }
li { margin-bottom: 1.2mm; }
strong { font-weight: 650; }
em { font-style: italic; }
code {
  font-family: "SF Mono", Menlo, Consolas, monospace; font-size: .87em;
  background: #EFEEE9; padding: .4mm 1.1mm; border-radius: 3px; color: #1F3D6E;
}
pre {
  background: var(--card); border: 1px solid var(--rule); border-radius: 5px;
  padding: 3.5mm 4.5mm; overflow: hidden; margin: 0 0 3.5mm;
  font-size: 9pt; line-height: 1.5;
}
pre code { background: none; padding: 0; color: var(--ink); font-size: 9pt; }

table {
  width: 100%; border-collapse: collapse; margin: 0 0 4mm; font-size: 9.4pt;
  background: var(--card); border: 1px solid var(--rule); border-radius: 5px;
  break-inside: avoid; page-break-inside: avoid;
}
th {
  background: var(--soft); text-align: left; font-size: 8pt; letter-spacing: .1em;
  text-transform: uppercase; font-weight: 700; color: #1F3D6E;
  padding: 2.4mm 3mm; border-bottom: 1px solid #C9DDF6;
}
td { padding: 2.2mm 3mm; border-bottom: 1px solid var(--rule); vertical-align: top; }
tr:last-child td { border-bottom: 0; }
td:first-child { font-weight: 600; }

h3 {
  font-size: 11.6pt; font-weight: 700; letter-spacing: -.01em;
  margin: 5mm 0 2mm; color: var(--accent); break-after: avoid; page-break-after: avoid;
}
h3:first-child { margin-top: 0; }
"""

COVER = """
<div class="cover">
  <p class="eyebrow">Comp 3500S &middot; Software Engineering &middot; Group Project 15</p>
  <h1>Dynamic pricing and<br>predictive inventory engine</h1>
  <p class="lede">Presenter's script. One product goes in &mdash; one sales file, plus the stock
  and the cost you already know. Three answers come out: units next week, a price today, and a
  stock alert. A person approves it.</p>
  <div class="cover-rule"></div>
  <div class="metastrip">
    <div>
      <div class="k">Slot</div>
      <div class="v">10 minutes</div>
      <div class="s">9:02 speaking, the rest clicks</div>
    </div>
    <div>
      <div class="k">Speakers</div>
      <div class="v">8 people, 8 blocks</div>
      <div class="s">Thomas opens, Alex closes</div>
    </div>
    <div>
      <div class="k">Deck</div>
      <div class="v">25 slides</div>
      <div class="s">One script, one demo case</div>
    </div>
  </div>
  <div class="howto">
    <b>How to use this.</b> Read your own block. Read it twice, out loud, with a timer. The
    grey <b>NOTE</b> boxes are for you, not for the room. Section 1 is the fallback: if you are
    asked something and your mind goes blank, those seven sentences are the whole project.
    Section 5 is the questions they will ask, and every answer names a file, a test, or a number.
  </div>
  <div class="glance">
    <div class="glance-head">The run at a glance</div>
    <table>
      <tr><td class="b">A</td><td class="w">Thomas</td><td>Opening &mdash; what it is, what we looked at</td><td class="s">Slides 1&ndash;4</td><td class="c">1:22</td></tr>
      <tr><td class="b">B</td><td class="w">Albin</td><td>Requirement engineering</td><td class="s">Slides 5&ndash;6</td><td class="c">0:54</td></tr>
      <tr><td class="b">C</td><td class="w">Krish</td><td>The shape of the system</td><td class="s">Slides 7, 8, 9, 17</td><td class="c">1:15</td></tr>
      <tr><td class="b">D</td><td class="w">Sufiyaan</td><td>The data going in</td><td class="s">Slides 10, 13, 14</td><td class="c">1:02</td></tr>
      <tr><td class="b">E</td><td class="w">Maheen</td><td>The answers and the decision</td><td class="s">Slides 11, 12, 15, 16</td><td class="c">1:50</td></tr>
      <tr><td class="b">F</td><td class="w">Rohan</td><td>The stack and the deployment</td><td class="s">Slides 18&ndash;20</td><td class="c">1:08</td></tr>
      <tr><td class="b">G</td><td class="w">Yuuncho</td><td>Testing and the published error rate</td><td class="s">Slides 21&ndash;22</td><td class="c">0:47</td></tr>
      <tr><td class="b">H</td><td class="w">Alex</td><td>What comes next, and the close</td><td class="s">Slides 23&ndash;25</td><td class="c">0:44</td></tr>
    </table>
  </div>
</div>
"""


def render_md(text):
    """Markdown -> HTML, with wrappers the stylesheet knows how to style."""
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "sane_lists"],
        output_format="html5",
    )

    lines = text.split("\n")
    out = []
    buf = []
    slide = None  # list of html when inside a slide section

    def flush():
        if buf:
            html = md.convert("\n".join(buf)).strip()
            if html:
                emit(html)
            buf.clear()

    def emit(html):
        if slide is not None:
            slide.append(html)
        else:
            out.append(html)

    def close_slide():
        nonlocal slide
        if slide is not None:
            out.append('<section class="slide">%s</section>' % "".join(slide))
            slide = None

    def inline(body):
        rendered = md.convert(body).strip()
        return re.sub(r"^<p>(.*)</p>$", r"\1", rendered, flags=re.S)

    def inline_nolabel(body):
        """Same, but drops the leading *Note:* label - the tag already says NOTE."""
        stripped = re.sub(r"^<em>.*?</em>\s*", "", inline(body), count=1)
        return re.sub(r"^([a-z])", lambda m: m.group(1).upper(), stripped, count=1)

    i = 0
    while i < len(lines):
        line = lines[i]

        # Presenter note: one or more paragraphs, ended by a blank line.
        if re.match(r"^\*(Note:|Notes for you, not for the room:|Notes)\*", line):
            flush()
            block = [line]
            i += 1
            while i < len(lines) and lines[i].strip():
                block.append(lines[i])
                i += 1
            emit(
                '<aside class="note"><span class="tag">NOTE</span>%s</aside>'
                % inline_nolabel("\n".join(block))
            )
            continue

        # Handover cue.
        if line.startswith("**Handover"):
            flush()
            m = re.match(r"\*\*Handover\s*(?:→\s*([^:*]+?))?\s*:?\*\*\s*(.*)$", line)
            who = (m.group(1) or "").strip() if m else ""
            body = m.group(2) if m else line
            tag = "Handover → %s" % who if who else "Handover"
            emit(
                '<aside class="handover"><span class="tag">%s</span>%s</aside>'
                % (tag, inline(body))
            )
            i += 1
            continue

        # Major section.
        if line.startswith("## "):
            flush()
            close_slide()
            title = line[3:].strip()
            m = re.match(r"^(\d+)\.\s*(.*)$", title)
            if m:
                emit(
                    '<h2 class="major"><span class="num">%s</span>%s</h2>'
                    % (m.group(1), m.group(2))
                )
            else:
                emit('<h2 class="major">%s</h2>' % title)
            i += 1
            continue

        # Speaker block header.
        if line.startswith("### Block "):
            flush()
            close_slide()
            parts = [p.strip() for p in line[4:].strip().split("—")]
            who = parts[1] if len(parts) > 1 else ""
            what = parts[2] if len(parts) > 2 else ""
            clock = parts[3] if len(parts) > 3 else ""
            emit(
                '<div class="blockhead"><span class="clock">%s</span>'
                '<div class="who">%s</div><div class="what">%s</div></div>'
                % (clock, who, what)
            )
            i += 1
            continue

        # Slide header.
        if line.startswith("#### "):
            flush()
            close_slide()
            title = line[5:].strip()
            clock = ""
            m = re.search(r"\((\d+:\d\d)\)\s*$", title)
            if m:
                clock = m.group(1)
                title = title[: m.start()].strip()
            n = ""
            rest = title
            if title.lower().startswith("slide "):
                n = title[6:].split("—")[0].strip()
                rest = title.split("—", 1)[1].strip() if "—" in title else ""
            slide = [
                '<div class="slidehead"><span class="clock">%s</span>'
                '<span class="n">Slide %s</span><span class="t">%s</span></div>'
                % (clock, n, rest)
            ]
            i += 1
            continue

        if line.startswith("---"):
            flush()
            close_slide()
            emit('<hr class="rule">')
            i += 1
            continue

        buf.append(line)
        i += 1

    flush()
    close_slide()
    return "\n".join(out)


def build_html(md_path, cover_html=COVER):
    with open(md_path, encoding="utf-8") as fh:
        text = fh.read()
    # Drop the H1 and everything up to the first rule: the cover replaces it.
    text = re.sub(r"^# .*?\n", "", text, count=1)
    text = re.sub(r"\A.*?(?=\n---\n)", "", text, count=1, flags=re.S)
    body = render_md(text)
    # Checkboxes: "[ ]" -> a real box.
    body = body.replace("<li>[ ] ", '<li class="task">&#9744; ').replace(
        "<li>[x] ", '<li class="task">&#9745; '
    )
    doc = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Dynamic pricing and predictive inventory engine — Presenter's script</title>"
        "<style>%s</style></head><body>%s%s</body></html>"
    )
    return doc % (CSS, cover_html, body)


def chrome_to_pdf(html_path, pdf_path, footer_label=None):
    """Drive headless Chrome over CDP so we get real page numbers in the footer."""
    profile = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome-profile")
    shutil.rmtree(profile, ignore_errors=True)
    port = 9333 + (os.getpid() % 400)

    proc = subprocess.Popen(
        [
            CHROME,
            "--headless",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-crash-reporter",
            "--disable-breakpad",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-component-update",
            "--disable-background-networking",
            "--disable-features=Translate,OptimizationHints,MediaRouter",
            "--password-store=basic",
            "--use-mock-keychain",
            "--hide-scrollbars",
            "--remote-debugging-port=%d" % port,
            "--remote-allow-origins=*",
            "--user-data-dir=" + profile,
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    target = None
    for _ in range(240):
        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:%d/json/list" % port, timeout=5
            ) as resp:
                targets = json.load(resp)
            pages = [t for t in targets if t.get("type") == "page"]
            if pages:
                target = pages[0]
                break
        except Exception:
            pass
        time.sleep(0.25)
    if target is None:
        proc.kill()
        raise RuntimeError("Chrome did not expose a page target on port %d" % port)

    try:
        ws = websocket.create_connection(
            target["webSocketDebuggerUrl"], timeout=60, suppress_origin=True
        )

        counter = [0]

        def send(method, params=None):
            counter[0] += 1
            ws.send(json.dumps({"id": counter[0], "method": method, "params": params or {}}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == counter[0]:
                    if "error" in msg:
                        raise RuntimeError("%s failed: %s" % (method, msg["error"]))
                    return msg.get("result", {})

        send("Page.enable")
        send("Page.navigate", {"url": "file://" + os.path.abspath(html_path)})
        time.sleep(3.5)

        label = footer_label or "Presenter's script"
        footer = (
            "<div style='width:100%;font-size:7.6pt;font-family:Helvetica,Arial,sans-serif;"
            "color:#8C8C84;padding:0 0.55in;display:flex;justify-content:space-between;'>"
            "<span>Group 15 &middot; Dynamic pricing and predictive inventory engine "
            "&middot; " + label + "</span>"
            "<span>Page <span class='pageNumber'></span> of "
            "<span class='totalPages'></span></span></div>"
        )

        result = send(
            "Page.printToPDF",
            {
                "printBackground": True,
                "paperWidth": 8.268,
                "paperHeight": 11.693,
                "marginTop": 0.46,
                "marginBottom": 0.55,
                "marginLeft": 0.55,
                "marginRight": 0.55,
                "displayHeaderFooter": True,
                "headerTemplate": "<div></div>",
                "footerTemplate": footer,
                "preferCSSPageSize": False,
            },
        )
        with open(pdf_path, "wb") as fh:
            fh.write(base64.b64decode(result["data"]))
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


def main():
    if len(sys.argv) not in (3, 4, 5):
        print(__doc__)
        return 2
    md_path, pdf_path = sys.argv[1], sys.argv[2]
    cover = COVER
    if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
        with open(sys.argv[3], encoding="utf-8") as fh:
            cover = fh.read()
    footer_label = sys.argv[4] if len(sys.argv) > 4 else None
    html_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "script.html")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(build_html(md_path, cover))
    chrome_to_pdf(html_path, pdf_path, footer_label)
    print("wrote %s" % pdf_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
