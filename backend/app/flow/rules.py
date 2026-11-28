"""Rule-based extractor: same output shape as the LLM, used when no LLM key is set or the LLM fails.

shortcut: place names are matched in Latin script only (odisha_places.json is Latin), so Odia-script
village/block/district names are not recognised here; LLM mode transliterates them. Upgrade by adding
Odia-script names to the data file.
"""
import re

from app.flow import places
from app.flow import text as T
from app.llm.client import Extraction, SlotValue

CATEGORY_WORDS = {
    "water": ["pani", "paani", "water", "tubewell", "borewell", "handpump", "nalkup", "nalakup", "nalkupa", "nalakupa", "peyajal",
              "ପାଣି", "ନଳକୂପ", "ପେୟଜଳ", "पानी", "नलकूप", "हैंडपंप"],
    "roads": ["rasta", "raasta", "sadak", "road", "pothole", "gadda", "gaddha",
              "ରାସ୍ତା", "ସଡ଼କ", "ଗାତ", "सड़क", "रास्ता", "गड्ढा", "गड्ढे"],
    "streetlights": ["light", "batti", "bati", "streetlight", "ବତି", "ବତୀ", "ଆଲୋକ", "बत्ती", "लाइट"],
    "electricity": ["bijli", "bijuli", "current", "power", "electricity", "ବିଜୁଳି", "ବିଦ୍ୟୁତ", "बिजली", "करंट"],
    "drainage": ["nala", "nali", "naali", "drain", "drainage", "sewage", "sewer", "garbage", "kachra",
                 "ନାଳ", "ନାଳୀ", "ନର୍ଦ୍ଦମା", "ଆବର୍ଜନା", "नाली", "नाला", "कचरा"],
}
_CATEGORY = {c: [T.norm(w) for w in ws] for c, ws in CATEGORY_WORDS.items()}

NUMBERS = {
    1: ["one", "ek", "eka", "ଏକ", "एक"],
    2: ["two", "do", "dui", "ଦୁଇ", "दो"],
    3: ["three", "teen", "tin", "tini", "ତିନି", "ତିନୋଟି", "तीन"],
    4: ["four", "char", "chaar", "chari", "ଚାରି", "चार"],
    5: ["five", "panch", "pancha", "paanch", "ପାଞ୍ଚ", "पांच", "पाँच"],
    6: ["six", "che", "chha", "chhaa", "chhe", "ଛଅ", "छह", "छः", "छे"],
    7: ["seven", "saat", "sat", "sata", "ସାତ", "सात"],
    8: ["eight", "aath", "ath", "atha", "ଆଠ", "आठ"],
    9: ["nine", "nau", "nou", "naw", "ନଅ", "नौ"],
    10: ["ten", "das", "dasa", "dus", "ଦଶ", "दस"],
}
_NUMBER = {T.norm(w): n for n, ws in NUMBERS.items() for w in ws}
_NINE_NEEDS_UNIT = "na"  # "na" is also "no", so it only counts as 9 right before a unit word
_CONNECT = {T.norm(w) for w in ["ya", "ba", "kiba", "or", "ki", "to", "ଅଥବା", "ବା", "କିମ୍ବା", "या", "अथवा"]}
_UNITS = {
    "day": ["din", "dina", "dino", "day", "ଦିନ", "दिन"],
    "week": ["hafta", "hafte", "saptah", "saptaha", "week", "ସପ୍ତାହ", "हफ्त", "सप्ताह"],
    "month": ["mahina", "mahine", "masa", "maasa", "month", "ମାସ", "महीन", "माह"],
}
_UNIT = [(u, T.norm(w)) for u, ws in _UNITS.items() for w in ws]

VILLAGE_CUES = [T.norm(w) for w in ["gaon", "gaan", "gram", "village", "ଗାଁ", "ଗ୍ରାମ", "गांव", "गाँव", "गाव", "ग्राम"]]
NAME_CUES = [T.norm(w) for w in ["naam", "nam", "naan", "name", "ନାମ", "ନାଁ", "नाम"]]
PLACE_CUES = {T.norm(w) for w in ["block", "district", "jilla", "zila", "ବ୍ଲକ", "ଜିଲ୍ଲା", "ब्लॉक", "जिला"]}
# Glue words around a name. Skipped before the name, and they end it after.
_GLUE = {T.norm(w) for w in ["re", "mein", "me", "main", "ra", "ro", "ka", "ki", "ke", "hai", "he", "hela", "hue",
                             "is", "are", "the", "in", "of", "from", "at", "called", "named", "my", "our", "amara",
                             "hamara", "hamare", "ଅଟେ", "ରେ", "ର", "ହେ", "ଅଛି", "ହେଉଛି", "में", "का", "की", "के",
                             "है", "हैं", "ଆମ", "ଆମର", "मेरा", "हमारा", "and", "aur"]}
_STOP_AFTER = {T.norm(w) for w in ["nahi", "nahin", "no", "se", "tak", "bahut", "ନାହିଁ", "नहीं", "से"]}
_ALL_CATEGORY = {w for ws in _CATEGORY.values() for w in ws}


def _m(tok: str, w: str) -> bool:
    """Native-script keywords may carry any suffix (ପାଣିରେ); Latin ones only a few romanised endings,
    so a village called "Panikoili" is not read as the word "pani"."""
    if not w.isascii():
        return tok.startswith(w)
    return re.fullmatch(re.escape(w) + "(?:s|re|ku|ru|ra|ko)?", tok) is not None


def _number(tok: str, before_unit: bool) -> int | None:
    if tok.isdigit():
        return int(tok) if 0 < int(tok) < 1000 else None
    if tok == _NINE_NEEDS_UNIT and before_unit:
        return 9
    return _NUMBER.get(tok)


def _unit(tok: str) -> str | None:
    return next((u for u, w in _UNIT if _m(tok, w)), None)


def _category(toks: list[str]) -> str | None:
    hits = {c: sum(any(_m(t, w) for w in ws) for t in toks) for c, ws in _CATEGORY.items()}
    best = max(hits.values())
    return next(c for c in _CATEGORY if hits[c] == best) if best else None  # ties: first listed wins


def _duration(toks: list[str], asking: str | None) -> tuple[list[int], str] | None:
    for i, t in enumerate(toks):
        unit = _unit(t)
        if not unit:
            continue
        found, j = [], i - 1
        while j >= 0:
            n = _number(toks[j], before_unit=True)
            if n:
                found.insert(0, n)
            elif toks[j] not in _CONNECT:
                break
            j -= 1
        if found:
            return list(dict.fromkeys(found)), unit
    if asking == "duration":  # a bare "nau" / "5" answering "how many days?"
        found = [n for t in toks if (n := _number(t, before_unit=False))]
        if found:
            return list(dict.fromkeys(found)), "day"
    return None


def _fmt(n: int, unit: str) -> str:
    return f"{n} {unit}{'' if n == 1 else 's'}"


def _is_cue(tok: str, cues: list[str]) -> bool:
    return any(_m(tok, c) for c in cues)


def is_generic_word(tok: str) -> bool:
    return tok in _GLUE or _is_cue(tok, VILLAGE_CUES + NAME_CUES)


def _is_break(tok: str) -> bool:
    return (
        tok in _GLUE or tok in _STOP_AFTER or tok in PLACE_CUES or _number(tok, True) is not None
        or _unit(tok) is not None or any(_m(tok, w) for w in _ALL_CATEGORY)
    )


def _is_place(tok: str) -> bool:
    """Exact official block/district name, e.g. the "Attabira" in "Kendupali, Attabira block"."""
    return len(tok) >= 3 and tok.isascii() and (places.match_block(tok)[2] >= 0.99 or places.match_district(tok)[1] >= 0.99)


def _show(raw: list[str]) -> str:
    return " ".join(w.title() if w.isascii() else w for w in raw)


def _village(raw: list[str], toks: list[str], asking: str | None) -> str | None:
    for i, t in enumerate(toks):
        is_name_cue = _is_cue(t, NAME_CUES)
        if not (is_name_cue or _is_cue(t, VILLAGE_CUES)) or t.endswith(("ରେ", "re")):  # "ଗାଁରେ" = in the village
            continue
        out: list[int] = []  # indexes of name tokens
        for k in range(i + 1, len(toks)):
            u = toks[k]
            if _is_cue(u, NAME_CUES + VILLAGE_CUES):
                is_name_cue = is_name_cue or _is_cue(u, NAME_CUES)
                continue
            if (_is_break(u) or _is_place(u)) and not (u in _GLUE and not out):
                break
            if u in _GLUE:
                continue
            out.append(k)
            if len(out) == 3:
                break
        # Free-text "gaon X" in a long sentence is risky, so without "naam" it needs a capital or native script.
        if out and (asking == "village" or is_name_cue or any(not raw[k].islower() for k in out)):
            return _show([raw[k] for k in out])
    if asking == "village":  # the whole reply is the name: "Kendupali", "Kendupali gaon"
        out = [(raw[k], _is_place(u)) for k, u in enumerate(toks)
               if not _is_break(u) and not _is_cue(u, NAME_CUES + VILLAGE_CUES)]
        names = [w for w, is_place in out if not is_place] or [w for w, _ in out]
        if 1 <= len(names) <= 4:
            return _show(names)
    return None


def extract(text: str, state: str, asking_slot: str | None = None) -> Extraction:
    raw, toks = T.words(text), T.tokens(text)
    slots: dict[str, SlotValue] = {}
    alternatives: dict[str, list[str]] = {}

    if d := _duration(toks, asking_slot):
        nums, unit = d
        slots["duration"] = SlotValue(value=_fmt(nums[0], unit), confidence=0.9 if len(nums) == 1 else 0.5)
        if len(nums) > 1:
            alternatives["duration"] = [_fmt(n, unit) for n in nums]

    if v := _village(raw, toks, asking_slot):
        slots["village"] = SlotValue(value=v, confidence=0.85)

    # While asking for the village, a bare place-looking name is the village, not a block.
    if not (asking_slot == "village" and not any(t in PLACE_CUES for t in toks)):
        found = places.find_places(text, focus=asking_slot)
        if found["block"]:
            slots["block"] = SlotValue(value=found["block"][0], confidence=places.confidence(found["block"][2]))
        if found["district"]:
            slots["district"] = SlotValue(value=found["district"][0], confidence=places.confidence(found["district"][1]))

    if m := re.search(r"(?<!\d)[6-9]\d{9}(?!\d)", re.sub(r"[\s-]", "", text)):
        slots["phone"] = SlotValue(value=m[0], confidence=0.9)

    return Extraction(
        category=_category(toks),
        slots=slots,
        language_detected=T.script_lang(text),
        alternatives=alternatives,
    )
