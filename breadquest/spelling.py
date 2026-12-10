"""British vs American spelling: detect which one a posting uses, find the other one in a CV or letter, convert.

An ATS often matches the posting's exact word ("visualization"), so a CV for an American-spelling posting should not
say "visualisation". Only a curated list of word families
is touched, so ordinary words that end in -ise ("precise", "noise", "expertise") are never changed.
"""
import re

# -ise/-ize families (stem without the s/z): visualise/visualize, analysed/analyzed, optimisation/optimization …
IZE_STEMS = ("visuali", "optimi", "analy", "organi", "prioriti", "standardi", "digitali", "minimi", "maximi",
             "characteri", "summari", "utili", "normali", "initiali", "synchroni", "customi", "speciali",
             "recogni", "categori", "authori", "moderni", "finali", "centrali", "generali", "stabili",
             "parameteri", "tokeni", "vectori", "quanti", "industriali", "capitali", "operationali",
             "conceptuali", "contextuali", "emphasi", "familiari", "localiz", "monetiz")
IZE_ENDINGS = r"(?:e|ed|es|ing|ation|ations|er|ers)"
_IZE = re.compile(r"\b(" + "|".join(s for s in IZE_STEMS if not s.endswith("z")) + r")([sz])(" + IZE_ENDINGS + r")\b",
                  re.I)
# Whole-word pairs: (British, American)
PAIRS = (("labelled", "labeled"), ("labelling", "labeling"), ("modelling", "modeling"), ("modelled", "modeled"),
         ("signalling", "signaling"), ("travelled", "traveled"), ("travelling", "traveling"),
         ("cancelled", "canceled"), ("levelled", "leveled"), ("fuelled", "fueled"), ("totalled", "totaled"),
         ("behaviour", "behavior"), ("behaviours", "behaviors"), ("colour", "color"), ("colours", "colors"),
         ("licence", "license"), ("programme", "program"), ("programmes", "programs"), ("catalogue", "catalog"),
         ("analogue", "analog"), ("defence", "defense"), ("favour", "favor"), ("favourite", "favorite"),
         ("honour", "honor"), ("labour", "labor"), ("neighbour", "neighbor"), ("modelling", "modeling"))


def _case(src: str, new: str) -> str:
    if src.isupper():
        return new.upper()
    if src[:1].isupper():
        return new[:1].upper() + new[1:]
    return new


def find(text: str, variant: str) -> list[str]:
    """Words in `text` spelled the `variant` way ("UK" or "US"), in order of appearance, deduplicated."""
    hits = []
    for m in _IZE.finditer(text):
        if (m.group(2).lower() == "s") == (variant == "UK"):
            hits.append(m.group(0))
    idx = 0 if variant == "UK" else 1
    for pair in PAIRS:
        for m in re.finditer(rf"\b{pair[idx]}\b", text, re.I):
            hits.append(m.group(0))
    seen, out = set(), []
    for h in hits:
        if h.lower() not in seen:
            seen.add(h.lower()); out.append(h)
    return out


def detect(text: str) -> str | None:
    """'US' or 'UK' if the text uses only one of the two (at least one word); None if neither or mixed."""
    us, uk = len(find(text, "US")), len(find(text, "UK"))
    if us and not uk:
        return "US"
    if uk and not us:
        return "UK"
    return None


def convert(text: str, target: str) -> str:
    """Rewrite the listed word families into `target` ("US" or "UK"). Other text is left alone."""
    z = "z" if target == "US" else "s"
    text = _IZE.sub(lambda m: m.group(1) + (z.upper() if m.group(2).isupper() else z) + m.group(3), text)
    src, dst = (0, 1) if target == "US" else (1, 0)
    for pair in PAIRS:
        text = re.sub(rf"\b{pair[src]}\b", lambda m, p=pair: _case(m.group(0), p[dst]), text, flags=re.I)
    return text
