"""CV and cover-letter polish checks.

1. Niche names explained at first mention. A recruiter cannot tell what "Atlas", "Pulsar C1" or "Cognigy" is.
   `output/resume/name-glosses.md` lists each such name with the plain words that explain it ("neuromorphic chip",
   "chatbot platform"); the first mention of the name in the CV, and again in the letter, must have one of those
   words nearby. The name itself always stays (it is what an interviewer asks about).
   Names that look niche but have no glossary row are only warned about.
2. The letter agrees with the CV. A number in the letter whose noun appears in the CV with a different number
   (letter "60 automated tests", CV "63 automated tests") fails; a duration in the letter ("four years") must match
   a date range in the CV. A number the CV does not show at all is a warning.
All functions take plain text so they are easy to test; apps.check() gathers the texts.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from . import ws

ROOT = ws.HOME
GLOSSES = ws.path("glosses")
WINDOW = 150            # characters around the first mention in which an explaining word must appear

WORDNUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
           "ten": 10, "eleven": 11, "twelve": 12, "ein": 1, "eine": 1, "einem": 1, "einen": 1, "zwei": 2, "drei": 3,
           "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "zwölf": 12}
STOP = {"a", "an", "the", "of", "and", "in", "on", "at", "to", "for", "with", "by", "from", "und", "der", "die",
        "das", "mit", "in", "im", "von", "zu", "für", "auf", "bei", "per", "each", "every", "over", "about"}
# Names that look niche to the regex but every technical recruiter knows (or that are not names at all).
COMMON = {"M.Sc", "B.Sc", "MSc", "BSc", "AI", "ML", "LLM", "LLMs", "API", "APIs", "CAN", "PCB", "PCBs", "IMU",
          "IMUs", "SPI", "UART", "GPIO", "LED", "LEDs", "USB", "CSV", "SQL", "MATLAB", "ROS", "NumPy", "GitHub",
          "LinkedIn", "OpenAI", "PyQt6", "MCU", "MCUs", "SDK", "IDE", "UDP", "TCP", "LTE", "WiFi", "BMW", "NVIDIA",
          "STM32", "ESP32", "KiCad", "PyTorch", "TensorFlow", "JavaScript", "TypeScript", "MS", "CI", "CD",
          "EE", "IT", "GPT", "GmbH", "AG", "SE", "QA", "DE", "EN", "UK", "US", "EU", "C1", "B2", "C2", "B1",
          "IQR", "MAE", "RMSE", "GPU", "CPU", "FPGA", "ADC", "DAC", "I2C", "I²C", "SMD", "THT", "PDF", "HTML",
          "CSS", "REST", "JSON", "YAML", "XML", "MF4", "MAT", "DBC", "OLED", "RTOS", "FreeRTOS", "Linux", "macOS",
          "int8", "uint8", "int16", "uint16", "int32", "float32", "fp16", "MS-Office", "p50", "p90",
          "p95", "p99"}
COMMON |= set(ws.PROFILE.get("cv", {}).get("known_names", []))   # e.g. your university's short name
SKILLS_HEADING = re.compile(r"\n\s*(?:Skills|Kenntnisse|Technical Skills)\s*\n")
NAME_LIKE = re.compile(r"(?<![\w-])(?:[A-Z][a-z]+[A-Z][A-Za-z0-9]*|[A-Za-z]+[-]?\d[A-Za-z0-9]*|[A-Z]{3,}[a-z0-9]*)(?![\w-])")


# ---------- 1. glossary ----------

def load_glosses(path: Path = GLOSSES) -> dict[str, list[str]]:
    """{name: [explaining words, lower case]} from the table rows `| Name | word / word | evidence |`."""
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or cells[0].lower() in ("name", "") or set(cells[0]) <= set("-: "):
            continue
        name = cells[0].strip("`")
        words = [w.strip().lower() for w in cells[1].split("/") if w.strip()]
        if words:
            out[name] = words
    return out


def flow(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _first(name: str, text: str) -> re.Match | None:
    return re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w])", text)


def without_skills(cv: str) -> str:
    """The CV text before its Skills section: a tool list there is read as a list, the rule is for the prose."""
    m = SKILLS_HEADING.search(cv)
    return cv[:m.start()] if m else cv


def unexplained(text: str, glosses: dict[str, list[str]], window: int = WINDOW) -> list[str]:
    """Glossary names whose first mention in `text` has none of their explaining words within `window` chars.
    Pass a CV through without_skills() first."""
    text = flow(text)
    bad = []
    for name, words in glosses.items():
        m = _first(name, text)
        if not m:
            continue
        around = (text[max(0, m.start() - window):m.start()] + " " + text[m.end():m.end() + window]).lower()
        if not any(re.search(r"(?<![a-z0-9])" + re.escape(w), around) for w in words):
            bad.append(f"{name} (add e.g. \"{words[0]}\")")
    return bad


def unknown_names(text: str, glosses: dict[str, list[str]], known_text: str = "") -> list[str]:
    """Name-like tokens with no glossary row that the posting (known_text) does not use either."""
    text = flow(re.sub(r"\S+@\S+|\S+\.(?:com|de|org|io)\S*", " ", text))   # e-mail addresses and links
    known = set(glosses) | COMMON
    known_lower = known_text.lower()
    seen = []
    for m in NAME_LIKE.finditer(text):
        tok = m.group(0)
        if tok in known or tok in seen or re.fullmatch(r"\d.*|(?:19|20)\d\d", tok):
            continue
        if any(tok.startswith(g) or g.startswith(tok) for g in glosses) or re.match(r"GPT-?\d", tok) \
                or any(tok.startswith(c) and len(c) >= 4 for c in COMMON):
            continue
        if re.search(r"(?<![a-z0-9])" + re.escape(tok.lower()) + r"(?![a-z0-9])", known_lower):
            continue                     # the posting uses it, so the screener knows it
        seen.append(tok)
    return seen


# ---------- 2. letter vs CV ----------

NUM = re.compile(r"(?<![\w.,-])(\d{1,3}(?:,\d{3})+|\d+(?:[.,]\d+)?)(\s?%)?(?![\w.,]*\d)")
WORDNUM_RE = re.compile(r"\b(" + "|".join(sorted(WORDNUM, key=len, reverse=True)) + r")\b", re.I)


def _val(tok: str) -> float:
    t = tok.lower()
    if t in WORDNUM:
        return float(WORDNUM[t])
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", t):         # 3,000 = three thousand
        return float(t.replace(",", ""))
    return float(t.replace(",", "."))


def numbers(text: str) -> list[tuple[float, bool, list[str], str]]:
    """[(value, is_percent, the next content words, phrase)] for every stand-alone number (years skipped).
    A German letter writes 2.396 where the English CV writes 2,396: see _digits()."""
    text = flow(text)
    out = []
    for m in NUM.finditer(text):
        raw = m.group(1)
        if re.fullmatch(r"(?:19|20)\d\d", raw):
            continue
        tail = re.findall(r"[A-Za-zÄÖÜäöüß-]+", text[m.end():m.end() + 40])
        nouns = [w.lower() for w in tail[:3] if w.lower() not in STOP]
        out.append((_val(raw), bool(m.group(2)), nouns, text[m.start():m.end() + 25].strip()))
    return out


def letter_conflicts(letter: str, cv: str) -> tuple[list[str], list[str]]:
    """(fails, warnings): a letter number whose noun the CV pairs with a different number fails; a number the
    CV does not show at all is a warning. Durations are left to duration_problems()."""
    fails, warns = [], []
    cv_nums = numbers(cv)
    cv_values = {(v, p) for v, p, _, _ in cv_nums}
    cv_digits = {_digits(ph) for _, _, _, ph in cv_nums}
    for v, pct, nouns, phrase in numbers(letter):
        if nouns and re.match(r"(years?|months?|jahre?n?|monate?n?)$", nouns[0]):
            continue
        if (v, pct) in cv_values or _digits(phrase) in cv_digits:
            continue
        rivals = [p2 for v2, pct2, n2, p2 in cv_nums if pct2 == pct and v2 != v and nouns and set(nouns) & set(n2)]
        if rivals:
            fails.append(f"letter \"{phrase}\" vs CV \"{rivals[0]}\"")
        else:
            warns.append(f"letter number not shown in the CV: \"{phrase}\"")
    return fails, warns


def _digits(phrase: str) -> str:
    """The leading number of a phrase without separators: "2.396 Fenster" and "2,396 windows" → "2396"."""
    m = re.match(r"[\d.,]+", phrase)
    return re.sub(r"[.,]", "", m.group(0).rstrip(".,")) if m else phrase


RANGE = re.compile(r"(\d{2})/(\d{4})\s*[–-]\s*(?:(\d{2})/(\d{4})|present|heute|now)", re.I)
DURATION = re.compile(r"(?:(over|more than|almost|nearly|about|around|über|mehr als|fast|knapp|rund)\s+)?"
                      r"(\d+(?:[.,]5)?|" + WORDNUM_RE.pattern[3:-3] + r")(\s+and a half|einhalb)?\s+"
                      r"(years?|jahre?n?|months?|monate?n?)\b", re.I)


def cv_ranges(cv: str, today: dt.date | None = None) -> list[int]:
    """Lengths in months of every MM/YYYY – MM/YYYY (or present) range in the CV, inclusive."""
    today = today or dt.date.today()
    out = []
    for m in RANGE.finditer(cv):
        m1, y1 = int(m.group(1)), int(m.group(2))
        m2, y2 = (int(m.group(3)), int(m.group(4))) if m.group(3) else (today.month, today.year)
        out.append((y2 - y1) * 12 + (m2 - m1) + 1)
    return out


def duration_problems(letter: str, cv: str, today: dt.date | None = None) -> list[str]:
    """Durations in the letter that no CV date range supports (±6 months; "over N years" needs ≥ N years)."""
    ranges = cv_ranges(cv, today)
    bad = []
    for m in DURATION.finditer(flow(letter)):
        qual, num, half, unit = m.group(1), m.group(2), m.group(3), m.group(4).lower()
        months = _val(num) * (12 if unit.startswith(("year", "jahr")) else 1) + (6 if half else 0)
        q = (qual or "").lower()
        if q in ("over", "more than", "über", "mehr als"):
            ok = any(r >= months for r in ranges)
        else:
            ok = any(abs(r - months) <= 6 for r in ranges)
        if not ok:
            bad.append(f"\"{m.group(0)}\" (CV ranges: {', '.join(f'{r} months' for r in ranges) or 'none'})")
    return bad
