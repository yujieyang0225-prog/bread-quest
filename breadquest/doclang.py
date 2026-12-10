"""German or English documents? A recommendation per role, made at triage, that forks the application.

Three outcomes (the "fork"):
    DE      German CV (Lebenslauf from resume/master.de.md) and German letter (Anschreiben)
    MIXED   German letter, English CV (German ad from an international team)
    EN      English CV and English letter

Signals, strongest first: what the ad asks for ("Bewerbung auf Deutsch", "application in English"), the language the
ad is written in, the team's working language, whether fluent German is required, the candidate's German level
(profile [candidate] languages). The result is advice with its reasons; the candidate can override it with
`set KEY doc_lang=EN`.
"""
from __future__ import annotations

import re

from . import ws

DE_WORDS = set("und der die das mit für wir sie ist ein eine zu auf von nicht bei oder im dein deine ihr ihre du uns "
               "unser unsere werden wird sowie bist hast idealerweise kenntnisse aufgaben profil".split())
EN_WORDS = set("and the with for we you is a an to of our your in on will are be this that as experience skills "
               "team role responsibilities requirements".split())

ASK_DE = re.compile(r"(bewerbung|unterlagen|anschreiben|lebenslauf)\w*[^.\n]{0,40}\b(auf|in) deutsch|"
                    r"deutschsprachige[n]? (bewerbung|unterlagen)", re.I)
ASK_EN = re.compile(r"(application|cv|resume|cover letter)s?[^.\n]{0,40}\bin english|"
                    r"(bewerbung|unterlagen|lebenslauf)\w*[^.\n]{0,40}\b(auf|in) englisch|englischsprachige[n]? (bewerbung|unterlagen)", re.I)
GERMAN_REQUIRED = re.compile(r"(fließend|fliessend|verhandlungssicher|sehr gut|exzellent)\w*\s+(e\s+)?deutsch|"
                             r"deutsch\w*\s+(\w+\s+)?(fließend|verhandlungssicher|c1|c2|muttersprach)|"
                             r"fluent (in )?german|german \(?(c1|c2|fluent|native)|business[- ]fluent german|"
                             r"german (and english )?(language skills )?(is |are )?(required|a must|mandatory)", re.I)
GERMAN_OPTIONAL = re.compile(r"german (is |would be )?(not required|a plus|an advantage|nice to have|beneficial)|"
                             r"no german (is )?(required|needed)|deutsch\w* (von vorteil|wünschenswert|ist ein plus)", re.I)
ENGLISH_TEAM = re.compile(r"(arbeitssprache|working language|company language|unternehmenssprache)[^.\n]{0,25}(englisch|english)|"
                          r"international(es|en)? team|english[- ]speaking (team|environment)|"
                          r"(englisch|english) (ist )?(unsere |our )?(arbeits|working|company)", re.I)

LEVELS = {"a1": 1, "a2": 2, "b1": 3, "b2": 4, "c1": 5, "c2": 6, "native": 7, "muttersprache": 7, "fluent": 5,
          "fließend": 5, "basic": 2, "grundkenntnisse": 2, "intermediate": 3, "advanced": 5}


def detect(text: str) -> tuple[str, float]:
    """('DE' | 'EN', share of German stopwords among the German + English stopwords found)."""
    words = re.findall(r"[a-zäöüß]+", text.lower())
    de = sum(w in DE_WORDS for w in words)
    en = sum(w in EN_WORDS for w in words)
    share = de / (de + en) if de + en else 0.5
    return ("DE" if share >= 0.5 else "EN"), round(share, 2)


def german_level(languages: list[str] | None = None) -> int | None:
    """0–7 from the profile, e.g. "German (B2)" -> 4; None when German is not listed."""
    for entry in languages if languages is not None else ws.CANDIDATE.get("languages", []):
        e = entry.lower()
        if "german" in e or "deutsch" in e:
            found = [v for k, v in LEVELS.items() if re.search(rf"\b{re.escape(k)}\b", e)]
            return max(found) if found else 3
    return None


def recommend(ad: str, languages: list[str] | None = None) -> dict:
    """{'fork': DE|MIXED|EN, 'cv': DE|EN, 'letter': DE|EN, 'confidence': high|medium, 'reasons': [...], 'notes': [...]}"""
    lang, share = detect(ad)
    level = german_level(languages)
    reasons, notes = [f"ad written in {'German' if lang == 'DE' else 'English'} ({int(share * 100)}% German function words)"], []
    if ASK_DE.search(ad):
        fork, conf = "DE", "high"
        reasons.insert(0, "the ad asks for German application documents")
    elif ASK_EN.search(ad):
        fork, conf = "EN", "high"
        reasons.insert(0, "the ad asks for English application documents")
    elif lang == "DE":
        if ENGLISH_TEAM.search(ad):
            fork, conf = "MIXED", "medium"
            reasons.append("English working language / international team: an English CV is accepted, the letter in German shows respect for the ad")
        else:
            fork, conf = "DE", "high"
            reasons.append("German ad without an English-team signal: German documents read as the expected format")
    else:
        fork, conf = "EN", "high"
        if GERMAN_REQUIRED.search(ad):
            notes.append("fluent German is required: keep English documents, show the German level clearly under Languages")
    if GERMAN_REQUIRED.search(ad) and lang == "DE":
        reasons.append("fluent German is required")
    if GERMAN_OPTIONAL.search(ad):
        reasons.append("German is optional")
    if fork in ("DE", "MIXED") and level is not None and level < 4:
        notes.append("your German is below B2 in the profile: have a fluent speaker read the letter, and expect parts of"
                     " the interview in German")
        conf = "medium"
    if fork in ("DE", "MIXED") and level is None:
        notes.append("German is not in profile [candidate] languages: add it with a level, or this fork may not fit")
    if fork == "DE" and not ws.path("master_cv_de").exists():
        notes.append(f"no German master CV yet ({ws.path('master_cv_de').relative_to(ws.HOME)}): create it once with "
                     "your AI (same evidence IDs), or apply with the English CV (fork MIXED)")
    cv, letter = {"DE": ("DE", "DE"), "MIXED": ("EN", "DE"), "EN": ("EN", "EN")}[fork]
    return {"fork": fork, "cv": cv, "letter": letter, "confidence": conf, "reasons": reasons, "notes": notes}


def summary(rec: dict) -> str:
    label = {"DE": "German CV + German letter", "MIXED": "English CV + German letter", "EN": "English CV + English letter"}
    out = [f"Recommended: {rec['fork']} ({label[rec['fork']]}) · confidence {rec['confidence']}"]
    out += [f"  why: {r}" for r in rec["reasons"]] + [f"  note: {n}" for n in rec["notes"]]
    return "\n".join(out)


def split(fork: str | None) -> tuple[str, str]:
    """(cv language, letter language) for a stored fork; EN when unknown."""
    return {"DE": ("DE", "DE"), "MIXED": ("EN", "DE")}.get((fork or "").upper(), ("EN", "EN"))
