"""`explore`: find which role directions (lanes) fit, from real job ads and the evidence bank (B2).

Flow (the agent's `explore` mode):
  1. From the evidence bank the agent proposes 3 to 5 directions, e.g. "embedded software", "data analysis".
  2. For each direction it saves about 20 live job ads as text into output/explore/<direction>/ (via the sources,
     the web-search sweep or pasted ads).
  3. `explore stats` counts the terms that recur across each direction's ads and marks which ones the evidence
     already supports. Unsupported terms go to output/explore/learning-list.md: an internal list only, never
     written into a CV or a letter.
  4. The candidate picks lanes; `lanes add` writes them to config/lanes.json, which drives search screening and
     scoring from then on (rules.lane).

    python3 -m breadquest explore stats [--min-share 0.25]
    python3 -m breadquest lanes show | add NAME --keywords a,b --strong c [--exclude x,y] | remove NAME
"""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path

from . import evidence, ws

STOP = set("""a about above across after all also an and any are as at be been being both but by can could do does
each etc for from get good has have how if in including into is it its like may more most must need new no not of
on one or other our out over own per please plus role roles same should so some such team teams than that the their
them then there these they this those through to under up us use using via was we well were what when where which
while who will with within work working would you your yourself year years experience knowledge skills ability
strong excellent able plus ideal candidate apply application job position student students internship intern
working-student werkstudent company offer offers benefits salary hours week flexible office remote hybrid opportunity
opportunities looking join responsibilities requirements qualifications tasks profile who what why m f d w x all
genders gender diverse diversity equal people culture environment growth develop development support supporting
der die das und oder mit für von zu im in auf bei als ein eine einer eines einem den dem des ist sind wir ihr ihre
sie du dein deine dich dir uns unser unsere unserer bist hast haben wird werden kann können sowie gute sehr
erste ersten aufgaben profil bieten wen suchen studium studiengang kenntnisse erfahrung erfahrungen bereich
bereichen idealerweise zudem bzw z b etc mindestens wochenstunden stunden woche""".split())
WORD = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-z0-9ÄÖÜäöüß+#./-]*[A-Za-z0-9+#]|[A-Za-z]")
DIR = ws.output("explore")


def _terms(text: str) -> set[str]:
    words = [w.lower().strip(".-/") for w in WORD.findall(text)]
    words = [w for w in words if len(w) > 1 and w not in STOP and not w.isdigit()]
    grams = set(words)
    grams |= {f"{a} {b}" for a, b in zip(words, words[1:]) if a not in STOP and b not in STOP}
    return grams


def stats(root: Path = DIR, min_share: float = 0.25, evidence_text: str | None = None) -> dict:
    """{direction: {"ads": n, "terms": [(term, share, supported)]}} for every sub-folder of output/explore/."""
    if evidence_text is None:
        evidence_text = "\n".join(e["text"] for e in evidence.load())
        mc = ws.path("master_cv")
        evidence_text += "\n" + (mc.read_text(encoding="utf-8") if mc.exists() else "")
    ev = evidence_text.lower()
    out = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir()) if root.exists() else []:
        ads = [f.read_text(encoding="utf-8", errors="replace") for f in sorted(d.glob("*")) if f.suffix in (".md", ".txt")]
        if not ads:
            continue
        counts = Counter(t for ad in ads for t in _terms(ad))
        need = max(2, round(min_share * len(ads)))
        terms = [(t, c / len(ads), bool(re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", ev)))
                 for t, c in counts.most_common() if c >= need]
        # a bigram that always occurs with its parts says nothing new
        keep = [x for x in terms if " " not in x[0] or x[1] >= min_share * 1.5]
        out[d.name] = {"ads": len(ads), "terms": keep[:40]}
    return out


def report(result: dict, today: dt.date | None = None) -> tuple[Path, Path]:
    today = today or dt.date.today()
    DIR.mkdir(parents=True, exist_ok=True)
    lines = [f"# Direction check · {today}", "",
             "Terms that recur across each direction's job ads, and whether your evidence already shows them. "
             "Coverage = share of the top terms your evidence supports. This ranks directions; it does not decide.", ""]
    learn = [f"# Learning list · {today}", "", "Internal only: terms the target ads ask for that no evidence supports "
             "yet. Never put these into a CV or a letter until real evidence exists.", ""]
    ranking = []
    for name, r in result.items():
        top = r["terms"][:20]
        cov = sum(s for _, _, s in top) / len(top) if top else 0
        ranking.append((cov, name))
        lines += [f"## {name} · {r['ads']} ads · coverage {cov:.0%}", "", "| Term | In % of ads | Your evidence |",
                  "|---|---:|---|"]
        lines += [f"| {t} | {share:.0%} | {'yes' if s else '—'} |" for t, share, s in top]
        lines.append("")
        missing = [t for t, _, s in top if not s]
        if missing:
            learn += [f"## {name}", "", *[f"- {t}" for t in missing], ""]
    lines[3:3] = ["Ranking: " + ", ".join(f"{n} ({c:.0%})" for c, n in sorted(ranking, reverse=True)), ""]
    a, b = DIR / f"directions-{today}.md", DIR / "learning-list.md"
    a.write_text("\n".join(lines), encoding="utf-8")
    b.write_text("\n".join(learn), encoding="utf-8")
    return a, b


# ---------- lanes.json ----------

def lanes_path() -> Path:
    return ws.config("lanes.json")


def lanes_load(path: Path | None = None) -> dict:
    path = path or lanes_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"lanes": [], "exclude": []}


def _patterns(words: list[str]) -> list[str]:
    """Plain words become word-boundary regexes; anything that already looks like a regex is kept."""
    return [w if re.search(r"[\\|()\[\]]", w) else r"\b" + re.escape(w.strip()) for w in words if w.strip()]


def lanes_add(name: str, keywords: list[str], strong: list[str] | None = None, exclude: list[str] | None = None,
              path: Path | None = None) -> dict:
    data = lanes_load(path)
    data["lanes"] = [l for l in data["lanes"] if l["name"] != name] + [
        {"name": name, "keywords": _patterns(keywords), "strong": _patterns(strong or [])}]
    data["exclude"] = sorted(set(data.get("exclude", [])) | set(_patterns(exclude or [])))
    for p in data["exclude"] + [k for l in data["lanes"] for k in l["keywords"] + l["strong"]]:
        re.compile(p)
    path = path or lanes_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def lanes_remove(name: str, path: Path | None = None) -> dict:
    data = lanes_load(path)
    data["lanes"] = [l for l in data["lanes"] if l["name"] != name]
    (path or lanes_path()).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data
