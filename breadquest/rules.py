"""Title-level screening: is it a student job, which lane, where, and any hard exclusions.

Only titles and locations are judged here. Hours, mandatory-internship wording, bachelor-only
requirements and the real fit need the full job description, which the daily agent reads.

Discovery is deliberately inclusive: a title is excluded here only for hard blockers (not one of the
chosen role types, thesis-only, mandatory internship, outside the search area, no lane keyword).

Everything personal comes from the search config (`[search]` in sources.toml, merged with profile.toml
[search] and config/lanes.json by run.load_config):
    home = [48.137, 11.575]          # centre of the search area (lat, lon)
    home_names = ["München", ...]    # city names that count as home
    commute_towns = [...]            # towns reachable by commute
    radius_km = 40                   # anything else within this radius is kept but flagged "check commute"
    categories = ["working_student", "internship", "research_assistant", "entry_level"]
    lanes = [{name, keywords, strong}], exclude = [...]   # field filters (lanes.json, written by `explore`)
Without lanes the built-in technical lanes (engineering, ai_data) below are used.
"""

import difflib
import math
import re
import unicodedata

DEFAULT_CATEGORIES = ("working_student", "internship", "research_assistant")

GENDER_TAG = re.compile(r"\(\s*[a-z]{1,3}\s*(?:/\s*[a-z]{1,3}\s*){1,3}\)|\b[mwdfx]{1,3}/[mwdfx]{1,3}(?:/[mwdfx]{1,3})?\b|:in\b|\*in\b|/-?in\b", re.I)

THESIS = re.compile(r"thesis|masterarbeit|bachelorarbeit|abschlussarbeit|studienarbeit|masterand|diplomarbeit", re.I)
INTERN = re.compile(r"praktik|\bintern\b|\binternship|\bpraktikum", re.I)
WORKING_STUDENT = re.compile(r"werkstudent|working[\s-]?student|studentische|student(?:ische)? (?:assistant|aushilfe)|"
                             r"hilfskraft|\bhiwi\b|aushilfe|^student\b|\bstudent\s*\(|student job|studentenjob", re.I)
MANDATORY = re.compile(r"pflichtpraktik|mandatory intern|curricular intern", re.I)
ENTRY_LEVEL = re.compile(r"\bjunior\b|\bgraduate\b|berufseinsteiger|einsteiger|absolvent|entry[\s-]?level|"
                         r"new grad|\bassociate\b|trainee", re.I)
NOT_STUDENT = re.compile(r"\btrainee\b|ausbildung|azubi|auszubildende|duales studium|dual student|schülerprakti(?:kum|kant)|pupil", re.I)

ENGINEERING = re.compile(
    r"embedded|firmware|mikrocontroller|microcontroller|\bmcu\b|stm32|software|\btest|validier|validation|verifi|"
    r"\bhil\b|\bsil\b|hardware-in-the-loop|prüfstand|messtechnik|measurement|sensor|robot|automatisierung|automation|"
    r"regelung|\bcontrol(?:s| systems?)?\b|mechatroni|elektrotechnik|electrical|elektronik|electronic|signal|vision|perception|"
    r"medizintechnik|medical|biomedical|linux|python|c\+\+|antenna|antenne|navigation|satellit|raumfahrt|space|drone|\buav\b|\bugv\b|"
    r"autonom|\badas\b|telemetr|digital twin|simulation|\biot\b|\bedge\b|hardware|entwicklung|development|engineer|ingenieur|"
    r"digitali[sz]|informatik|information technology|computer science|"
    # also: semiconductors, power/RF, photonics, energy, mobility, medtech, cloud
    r"halbleiter|semiconductor|\bchip|silicon|asic|analog|mixed[\s-]?signal|\brf\b|hochfrequenz|power electronics|"
    r"leistungselektronik|batter|energ|photon|optic|optik|laser|quantum|quanten|physik|physics|automotive|fahrzeug|vehicle|"
    r"mobility|aerospace|luft- und raumfahrt|avionic|robot|\bros\b|slam|lidar|radar|kamera|camera|audio|dsp|neuro|"
    r"biomedi|health ?tech|medtech|cloud|devops|platform|backend|frontend|full[\s-]?stack|cyber|security|network|netzwerk|"
    r"solution engineer|application engineer|field application|applications engineer|research", re.I)
AI_DATA = re.compile(
    r"\bai\b|\bki\b|künstliche intelligenz|artificial intelligence|gen(?:erative)?[\s-]?ai|generativ|\bllm|machine learning|"
    r"\bml\b|deep learning|\bdata|\bdaten|analytics|\bagent|\bnlp\b|computer vision", re.I)
# AI terms strong enough to keep a role that also has a business word in its title.
AI_STRONG = re.compile(r"\bai\b|\bki\b|ki-|künstliche intelligenz|artificial intelligence|gen(?:erative)?[\s-]?ai|generativ|"
                       r"\bllm|machine learning|\bml\b|deep learning|data scien|data engineer|computer vision|\bagent", re.I)
NON_ENGINEERING = re.compile(
    r"verkauf|\bsales\b|vertrieb|marketing|\bhr\b|human resources|personal(?:abteilung|wesen)?\b|recruit|talent|buchhaltung|"
    r"accounting|controlling|finance|finanz|einkauf|procurement|purchasing|office|assistenz|assistant to|telefonzentrale|"
    r"event|kommunikation|communications|legal|\brecht|steuer|\btax\b|audit|facility|gebäude|strateg|business development|"
    r"customer service|kundenservice|it-support|it support|logistik|logistics|social media|content|redaktion|"
    r"projektmanagement|project management|produktmanagement|product management|quality communications|governance|"
    r"compliance|data protection|datenschutz|media|stammdaten|auftragsabwicklung|export|beschaffung|entgelt|"
    r"abrechnung|payroll|disposition", re.I)
HARDWARE_DESIGN = re.compile(r"\bpcb\b|leiterplatte|layout|schaltplan|schaltungsentwicklung|fpga|vhdl|verilog|asic|"
                             r"löten|soldering|hardwareentwicklung|hardware development|hardware design|elektronikentwicklung", re.I)
SOFTWARE_SIDE = re.compile(r"software|firmware|embedded|python|test|validier|validation|automation|data|\bai\b|\bki\b", re.I)
STRONG = re.compile(r"embedded|firmware|mikrocontroller|microcontroller|stm32|\bhil\b|\bsil\b|hardware-in-the-loop|"
                    r"prüfstand|messtechnik|sensor|robot|validier|validation|verifi|\btest|automatisierung|regelung|"
                    r"mechatroni|perception|signal|medizintechnik|medical", re.I)


def fold(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def norm_title(title):
    t = GENDER_TAG.sub(" ", title or "")
    t = re.sub(r"\s*\([^()]*\)\s*$", " ", t)           # trailing "(Oberpfaffenhofen)"
    t = fold(t)
    t = re.sub(r"working[\s-]?students?|werkstudent(?:in|en)?|studentische[rn]? (?:aushilfe|hilfskraft|mitarbeiter)", "werkstudent", t)
    t = re.sub(r"[^a-z0-9+#]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


LEGAL = re.compile(r"\b(gmbh|ag|se|kg|kgaa|mbh|co|ltd|inc|e v|ev|holding|deutschland|germany|group|technologies|"
                   r"defence and space|operations|international)\b")


def employer_token(name):
    """First significant word of the employer name: 'Airbus Defence and Space GmbH' -> 'airbus'."""
    words = [w for w in LEGAL.sub(" ", re.sub(r"[^a-z0-9 ]+", " ", fold(name))).split() if len(w) > 1]
    return words[0] if words else ""


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")


def same_job(title_a, title_b, threshold=0.85):
    a, b = norm_title(title_a), norm_title(title_b)
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= threshold


def category(title, hint=None):
    """working_student | research_assistant | internship | thesis | entry_level | None (not an early-career job)."""
    if ENTRY_LEVEL.search(title or "") and not re.search(r"werkstudent|working student|praktik|intern", title or "", re.I):
        return "entry_level"
    if NOT_STUDENT.search(title or ""):
        return None
    if THESIS.search(title):
        return "thesis"
    ws = WORKING_STUDENT.search(title)
    if ws:
        if re.search(r"aushilfe|hilfskraft|hiwi|^student\b|student\s*\(|student assistant", title, re.I) and not re.search(r"werkstudent|working student", title, re.I):
            return "research_assistant"
        return "working_student"
    if INTERN.search(title) or re.search(r"masterstudent", title, re.I):
        return "internship"
    return None


def _compile(words):
    return re.compile("|".join(words), re.I) if words else None


def custom_lanes(cfg):
    """[(name, keywords_re, strong_re)], exclude_re from cfg['lanes'] / cfg['exclude'], or None for the built-in lanes."""
    if not cfg or not cfg.get("lanes"):
        return None
    key = id(cfg)
    if _LANE_CACHE.get("key") != key:
        _LANE_CACHE.update(key=key, lanes=[(l["name"], _compile(l.get("keywords", [])), _compile(l.get("strong", [])))
                                          for l in cfg["lanes"]], exclude=_compile(cfg.get("exclude", [])))
    return _LANE_CACHE


_LANE_CACHE: dict = {}


def strong(title, cfg=None):
    cl = custom_lanes(cfg)
    if cl is None:
        return bool(STRONG.search(title))
    return any(s and s.search(title) for _, _, s in cl["lanes"])


def non_field(title, cfg=None):
    cl = custom_lanes(cfg)
    if cl is None:
        return NON_ENGINEERING.search(title)
    return cl["exclude"].search(title) if cl["exclude"] else None


def lane(title, cfg=None):
    """(lane name | None, reason). None means the title matches none of the chosen fields."""
    cl = custom_lanes(cfg)
    if cl is not None:
        non = non_field(title, cfg)
        hits = [(n, k, s) for n, k, s in cl["lanes"] if k and k.search(title)]
        if non and not any(s and s.search(title) for _, _, s in hits):
            return None, f"excluded field ({non.group(0)})"
        if hits:
            best = next(((n, k, s) for n, k, s in hits if s and s.search(title)), hits[0])
            return best[0], None
        return None, "no lane keyword in title"
    eng, ai, non = ENGINEERING.search(title), AI_DATA.search(title), NON_ENGINEERING.search(title)
    if non and not (AI_STRONG.search(title) or STRONG.search(title)):
        return None, f"not engineering ({non.group(0)})"
    if eng and (STRONG.search(title) or not ai):
        return "engineering", None
    if ai:
        return "ai_data", None
    return None, "no engineering or AI/data keyword in title"


def area(city, lat, lon, cfg):
    """home | commute | check | outside. Old configs with munich_names / sbahn_towns still work."""
    c = fold(city or "")
    if cfg.get("remote_only"):
        return "home" if "remote" in c or not c else "outside"
    if any(fold(n) in c for n in cfg.get("home_names", []) + cfg.get("munich_names", [])):
        return "home"
    if any(fold(t) in c for t in cfg.get("commute_towns", []) + cfg.get("sbahn_towns", [])):
        return "commute"
    if lat is not None and lon is not None and cfg.get("home"):
        km = haversine(tuple(cfg["home"]), (lat, lon))
        return "check" if km <= cfg["radius_km"] else "outside"
    return "check" if not c or c in ("germany", "deutschland", "bavaria", "bayern") or "remote" in c else "outside"


def haversine(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def screen(title, city, lat, lon, cfg, hint=None, employer_feed=False):
    """Return dict(category, lane, area, excluded=reason|None, flags=[...], prescore=int).

    employer_feed=True means the posting comes from a tech employer's own job feed that we chose to track:
    a student title without any field keyword ("Working Student - Microfactory") is then kept as a lead
    to be checked, instead of being dropped as it would be from a general job board."""
    cat = category(title, hint)
    ln, why = lane(title, cfg)
    wanted = cfg.get("categories", DEFAULT_CATEGORIES)
    ar = area(city, lat, lon, cfg)
    flags, excluded = [], None
    hw_design = bool(HARDWARE_DESIGN.search(title)) and not SOFTWARE_SIDE.search(title)
    if cat is None:
        excluded = "not one of the chosen role types"
    elif cat not in wanted and cat != "thesis":
        excluded = f"{cat.replace('_', ' ')} not in the chosen role types"
    elif cat == "thesis":
        excluded = "thesis only"
    elif MANDATORY.search(title):
        excluded = "mandatory internship only"
    elif ar == "outside":
        excluded = f"outside the search area ({city})"
    elif ln is None and not hw_design and not (employer_feed and why.startswith("no ")):
        excluded = why
    if custom_lanes(cfg) is not None:
        hw_design = False
    if ln is None and hw_design:
        ln = "engineering"
    if ar == "check":
        flags.append("check commute/location")
    if hw_design:
        flags.append("hardware-design focus (lower preference)")
    unclear = ln is None and not hw_design and not excluded
    if unclear:
        flags.append("field unclear from title (tech employer feed): check the JD")
    score = 0
    if not excluded:
        score += 30 if strong(title, cfg) else 10
        score += 15 if ln == "engineering" or (custom_lanes(cfg) and ln == cfg["lanes"][0]["name"]) else 10
        score += {"working_student": 20, "research_assistant": 18, "internship": 18, "entry_level": 18}.get(cat, 0)
        score += {"home": 10, "commute": 8, "check": 2}.get(ar, 0)
        if non_field(title, cfg):
            score -= 15
        if hw_design:
            score -= 10
        if unclear:
            score -= 10
    return {"category": cat, "lane": ln, "area": ar, "excluded": excluded, "flags": flags, "prescore": score}
