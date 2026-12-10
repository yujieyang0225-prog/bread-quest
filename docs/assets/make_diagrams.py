"""Draw the README pictures from one palette, so they always match.

    python3 docs/assets/make_diagrams.py        # writes banner.svg, flow.svg, evidence.svg, today.svg

Three actors, one colour each, in every picture:
    You          amber   decisions only you make (pick roles, approve changes, apply, send)
    Your AI      violet  judgment and writing (interview, scoring, review, drafts)
    Bread Quest  teal    the tool: fetching, files, checks, dashboard
Every SVG follows light or dark mode (prefers-color-scheme). Plain SVG, no fonts to load, no scripts.
All data shown is made up.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

OUT = Path(__file__).parent
FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
ACTORS = {  # key: (label, colour, dark-mode colour, pill text colour)
    "you": ("You", "#C77D12", "#E8A33D", "#FFFFFF"),
    "ai": ("Your AI", "#6C63C7", "#9D97F0", "#FFFFFF"),
    "tool": ("Bread Quest", "#1F8A76", "#3FB39E", "#FFFFFF"),
}

CSS = f"""
text {{ font-family: {FONT}; }}
.mono {{ font-family: {MONO}; }}
.bg {{ fill: #FFFFFF; stroke: #D0D7DE; }}
.ink {{ fill: #1F2328; }}
.muted {{ fill: #59636E; }}
.line {{ stroke: #8C959F; fill: none; }}
.head {{ fill: #8C959F; }}
.row {{ fill: #F6F8FA; }}
.on {{ fill: #FFFFFF; }}
""" + "".join(f"""
.{k}-card {{ fill: {c}; fill-opacity: .09; stroke: {c}; }}
.{k}-pill {{ fill: {c}; }}
.{k}-dot {{ fill: {c}; }}
.{k}-ink {{ fill: {c}; }}""" for k, (_, c, _d, _t) in ACTORS.items()) + """
@media (prefers-color-scheme: dark) {
  .bg { fill: #0D1117; stroke: #30363D; }
  .ink { fill: #E6EDF3; }
  .muted { fill: #9198A1; }
  .line { stroke: #6E7681; }
  .head { fill: #6E7681; }
  .row { fill: #161B22; }
  .on { fill: #0D1117; }
""" + "".join(f"""  .{k}-card {{ fill: {d}; fill-opacity: .14; stroke: {d}; }}
  .{k}-pill, .{k}-dot {{ fill: {d}; }}
  .{k}-ink {{ fill: {d}; }}
""" for k, (_, _c, d, _t) in ACTORS.items()) + "}\n"


def svg(w: int, h: int, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{escape(title)}">\n<title>{escape(title)}</title>\n<style>{CSS}</style>\n'
            f'<rect class="bg" x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14"/>\n{body}</svg>\n')


def t(x, y, s, size=16, cls="ink", weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'class="{cls}" {extra}>{escape(s)}</text>\n')


def pill(x, y, actor, size=13):
    """A filled tag; returns (svg, width). x, y = left, baseline-centre."""
    label, _c, _d, ink = ACTORS[actor]
    w = round(len(label) * size * 0.62 + 18)
    return (f'<rect class="{actor}-pill" x="{x}" y="{y - 11}" width="{w}" height="22" rx="11"/>\n'
            f'<text x="{x + w / 2}" y="{y + 4.5}" font-size="{size}" font-weight="600" text-anchor="middle" '
            f'class="on">{escape(label)}</text>\n', w)


def pills_right(xr, y, actors):
    out, x = "", xr
    for a in reversed(actors):
        s, w = pill(0, y, a)
        x -= w
        out += pill(x, y, a)[0]
        x -= 6
    return out


def legend(x, y):
    out = t(x, y + 5, "Who does it:", 14, "muted")
    x += 92
    for a in ACTORS:
        s, w = pill(x, y, a)
        out += s
        x += w + 8
    return out


def arrow(x1, y1, x2, y2):
    return (f'<line class="line" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2 - 7}" stroke-width="2"/>\n'
            f'<path class="head" d="M{x2 - 6},{y2 - 9} L{x2 + 6},{y2 - 9} L{x2},{y2} Z"/>\n')


# ---------- banner ----------

def banner() -> str:
    w, h = 1200, 300
    b = t(64, 112, "Bread Quest", 64, weight=700)
    b += t(66, 158, "An evidence-first job search, run by the AI you already use.", 26, "muted")
    b += t(66, 194, "It finds roles and tailors your CV and letters from facts you confirmed. You decide and you send.",
           19, "muted")
    stages = [("Find", "tool"), ("Choose", "you"), ("Tailor", "ai"), ("Send", "you"), ("Track", "tool")]
    x, y = 66, 238
    for i, (name, a) in enumerate(stages):
        cw = 150
        b += f'<rect class="{a}-card" x="{x}" y="{y}" width="{cw}" height="38" rx="19" stroke-width="1.5"/>\n'
        b += f'<circle class="{a}-dot" cx="{x + 20}" cy="{y + 19}" r="6"/>\n'
        b += t(x + 34, y + 25, name, 18, weight=600)
        if i < len(stages) - 1:
            b += f'<path class="head" d="M{x + cw + 8},{y + 13} L{x + cw + 18},{y + 19} L{x + cw + 8},{y + 25} Z"/>\n'
        x += cw + 26
    lx = 944
    for a in ACTORS:
        label = ACTORS[a][0]
        b += f'<circle class="{a}-dot" cx="{lx}" cy="{80 + 30 * list(ACTORS).index(a)}" r="7"/>\n'
        b += t(lx + 16, 86 + 30 * list(ACTORS).index(a), label, 18, weight=600)
    return svg(w, h, b, "Bread Quest: find, choose, tailor, send, track. You decide and you send.")


# ---------- the loop ----------

STAGES = [
    ("0", "Set up", "once", ["you", "ai"],
     ["An interview turns your experience into confirmed facts,",
      "then into a master CV where every line cites one."]),
    ("1", "Find", "every morning", ["tool", "ai"],
     ["Job feeds, web searches and job boards. Each new role is",
      "opened, checked and scored against your facts."]),
    ("2", "Choose", "2 minutes", ["you"],
     ["A short table of the best new roles. You answer “1, 3”.",
      "Only those get an application folder."]),
    ("3", "Tailor", "per application", ["ai", "you", "tool"],
     ["Hiring-manager review, numbered CV changes you accept",
      "or reject, a short letter, then 15+ automatic checks."]),
    ("4", "Send", "by you", ["you", "tool"],
     ["You apply on the employer's site. Bread Quest keeps",
      "a frozen copy of exactly what you sent."]),
    ("5", "Track and learn", "ongoing", ["tool", "ai"],
     ["Employer mail matched to applications, follow-ups,",
      "interview prep, and a dashboard of what works."]),
]


def flow() -> str:
    w, cx, cw, ch, gap, top = 680, 76, 580, 96, 26, 64
    b = legend(cx, 34)
    ys = [top + i * (ch + gap) for i in range(len(STAGES))]
    for i, (num, name, when, actors, lines) in enumerate(STAGES):
        y = ys[i]
        lead = actors[0]
        b += f'<rect class="{lead}-card" x="{cx}" y="{y}" width="{cw}" height="{ch}" rx="12" stroke-width="1.5"/>\n'
        b += f'<circle class="{lead}-dot" cx="{cx + 30}" cy="{y + 30}" r="15"/>\n'
        b += t(cx + 30, y + 36, num, 16, "on", weight=700, anchor="middle")
        b += (f'<text x="{cx + 56}" y="{y + 36}" font-size="20" font-weight="700" class="ink">{escape(name)}'
              f'<tspan dx="10" font-size="15" font-weight="400" class="muted">{escape(when)}</tspan></text>\n')
        b += pills_right(cx + cw - 16, y + 30, actors)
        for k, line in enumerate(lines):
            b += t(cx + 56, y + 64 + k * 21, line, 16, "muted")
        if i < len(STAGES) - 1:
            b += arrow(cx + cw / 2, y + ch, cx + cw / 2, ys[i + 1])
    # loop back: Track and learn -> Find
    y5, y1 = ys[5] + ch / 2, ys[1] + ch / 2
    b += (f'<path class="line" d="M{cx},{y5} H{cx - 34} V{y1} H{cx - 8}" stroke-width="2" stroke-dasharray="5 5"/>\n'
          f'<path class="head" d="M{cx - 9},{y1 - 6} L{cx},{y1} L{cx - 9},{y1 + 6} Z"/>\n')
    b += (f'<text x="{cx - 44}" y="{(y1 + y5) / 2}" font-size="14" class="muted" text-anchor="middle" '
          f'transform="rotate(-90 {cx - 44} {(y1 + y5) / 2})">next morning</text>\n')
    h = ys[-1] + ch + 30
    return svg(w, h, b, "How Bread Quest works: set up once, then find, choose, tailor, send, track, every day")


# ---------- the evidence chain ----------

CHAIN = [
    ("Your answer", ["you"], "“I automated our regression tests. A release check went", "from 2 days to 3 hours.”", False),
    ("Evidence entry E2", ["ai", "you"], "situation · action · result · numbers · proof", "confirmed: yes  (only you can confirm)", False),
    ("Master CV", ["ai"], "Automated 40 regression tests in Python, cutting a", "release check from 2 days to 3 hours. [E2]", True),
    ("Tailored CV", ["ai", "you"], "Same fact in the job ad's words, proposed as change C3.", "You accept, edit or reject it. Still cites [E2].", False),
    ("app check", ["tool"], "Unknown or unconfirmed ID: fails. “I am learning X”: fails.", "Letter numbers differ from the CV: fails.", False),
]


def evidence() -> str:
    w, cx, cw, ch, gap, top = 680, 50, 580, 92, 22, 64
    b = legend(cx, 34)
    for i, (name, actors, l1, l2, mono) in enumerate(CHAIN):
        y = top + i * (ch + gap)
        lead = actors[0]
        b += f'<rect class="{lead}-card" x="{cx}" y="{y}" width="{cw}" height="{ch}" rx="12" stroke-width="1.5"/>\n'
        b += t(cx + 20, y + 32, name, 19, weight=700)
        b += pills_right(cx + cw - 16, y + 26, actors)
        cls = "muted mono" if mono else "muted"
        size = 14.5 if mono else 16
        b += t(cx + 20, y + 59, l1, size, cls) + t(cx + 20, y + 80, l2, size, cls)
        if i < len(CHAIN) - 1:
            b += arrow(cx + cw / 2, y + ch, cx + cw / 2, y + ch + gap)
    h = top + len(CHAIN) * (ch + gap) - gap + 28
    return svg(w, h, b, "The evidence chain: from your answer to a checked CV line")


# ---------- a morning, as a conversation ----------

ROLES = [("1", "Working Student Embedded Software", "Acme Robotics", "82", "today", "EN"),
         ("2", "Internship Computer Vision", "Initech AI", "76", "1 day", "MIXED"),
         ("3", "Working Student Test Automation", "Northwind Sensors", "71", "today", "DE"),
         ("4", "Internship Control Systems", "Globex Mobility", "64", "3 days", "DE"),
         ("5", "Working Student ML Tooling", "Hooli Cloud", "58", "today", "EN")]


def bubble(x, y, w, lines, actor, right=False):
    h = 18 + 23 * len(lines)
    bx = x if not right else x - w
    out = f'<rect class="{actor}-card" x="{bx}" y="{y}" width="{w}" height="{h}" rx="12" stroke-width="1.2"/>\n'
    for k, line in enumerate(lines):
        out += t(bx + 16, y + 27 + 23 * k, line, 16)
    return out, h


def today() -> str:
    w = 760
    b = legend(24, 34)
    y = 62

    def say(actor, lines, right):
        nonlocal b, y
        width = max(len(s) for s in lines) * 8.4 + 36
        s, h = bubble(w - 24 if right else 24, y, width, lines, actor, right)
        b += s
        y += h + 14

    say("you", ["show today's jobs"], True)
    say("ai", ["Mail first: Acme Robotics invited you to an interview on Thursday, 14:00.",
               "Shall I record it and add it to the follow-ups?"], False)
    say("you", ["yes"], True)
    # the table, drawn by the tool
    th = 34 + 30 * len(ROLES) + 34
    b += f'<rect class="tool-card" x="24" y="{y}" width="{w - 48}" height="{th}" rx="12" stroke-width="1.2"/>\n'
    b += t(40, y + 26, "12 new roles since yesterday · best 5 · python3 -m breadquest today list", 14, "muted")
    cols = [40, 66, 360, 548, 604, 676]
    heads = ["#", "Role", "Company", "Fit", "Posted", "Docs"]
    yy = y + 56
    for c, hd in zip(cols, heads):
        b += t(c, yy, hd, 14, "muted", weight=600)
    for k, row in enumerate(ROLES):
        ry = yy + 30 * (k + 1)
        if k % 2 == 0:
            b += f'<rect class="row" x="32" y="{ry - 20}" width="{w - 64}" height="28" rx="5"/>\n'
        for c, val in zip(cols, row):
            b += t(c, ry, val, 15, weight=600 if c == 548 else 400)
    y += th + 14
    say("you", ["1, 3"], True)
    say("ai", ["Created 2 application folders (Acme Robotics in English, Northwind in German).",
               "Next: the hiring-manager review for #1. Start now?"], False)
    b += t(w - 24, y + 8, "made-up example", 13, "muted", anchor="end")
    return svg(w, y + 26, b, "A morning with Bread Quest: you ask for today's jobs, pick two, and get two folders")


if __name__ == "__main__":
    for name, fn in [("banner", banner), ("flow", flow), ("evidence", evidence), ("today", today)]:
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print(f"wrote docs/assets/{name}.svg")
