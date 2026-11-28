"""Odisha district/block lookup. Fuzzy matching uses stdlib difflib; no network."""
import difflib
import json
import re
from pathlib import Path

_DATA = json.loads(
    (Path(__file__).parent.parent / "data" / "odisha_places.json").read_text(encoding="utf-8")
)["districts"]


def _n(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


_DISTRICTS: dict[str, str] = {}  # normalized name/alias -> official district name
_BLOCKS: dict[str, list[tuple[str, str]]] = {}  # normalized block -> [(block, district)]
for _d in _DATA:
    for _name in (_d["name"], *_d.get("aliases", [])):
        _DISTRICTS[_n(_name)] = _d["name"]
    for _b in _d["blocks"]:
        _BLOCKS.setdefault(_n(_b), []).append((_b, _d["name"]))

# Words that must never be fuzzy-matched against place names.
_NOISE = {"block", "district", "jilla", "zila", "gaon", "gaan", "village", "mein", "hai", "the", "and", "near"}
_BLOCK_WORDS = ("block", "ବ୍ଲକ", "ब्लॉक")


def _candidates(text: str) -> list[str]:
    words = [w for w in re.findall(r"[a-z]+", text.lower()) if w not in _NOISE]
    cands = [_n(text)] if len(words) <= 3 else []
    cands += words + [a + b for a, b in zip(words, words[1:])]
    return [c for c in dict.fromkeys(cands) if len(c) >= 3]


def _best(cands: list[str], keys: list[str]) -> tuple[str | None, float]:
    best, best_score = None, 0.0
    for c in cands:
        # Very short words only count when they match exactly.
        hit = difflib.get_close_matches(c, keys, n=1, cutoff=1.0 if len(c) < 4 else 0.6)
        if hit:
            score = difflib.SequenceMatcher(None, c, hit[0]).ratio()
            if score > best_score:
                best, best_score = hit[0], score
    return best, best_score


def match_district(text: str) -> tuple[str | None, float]:
    key, score = _best(_candidates(text), list(_DISTRICTS))
    return (_DISTRICTS[key], score) if key else (None, 0.0)


def match_block(text: str, district: str | None = None) -> tuple[str | None, str | None, float]:
    """Returns (block, district, score). district is None when the block name exists in several districts."""
    keys = [k for k, v in _BLOCKS.items() if district is None or any(d == district for _, d in v)]
    key, score = _best(_candidates(text), keys)
    if not key:
        return None, None, 0.0
    options = [(b, d) for b, d in _BLOCKS[key] if district is None or d == district]
    return options[0][0], (options[0][1] if len(options) == 1 else None), score


def confidence(score: float) -> float:
    """Exact official spelling is trusted; a near miss or weak match must be confirmed (< 0.75)."""
    if score >= 0.99:
        return 0.9
    if score >= 0.85:
        return 0.7
    return 0.6 if score >= 0.6 else 0.0


def find_places(text: str, focus: str | None = None) -> dict:
    """Scan an utterance. Weak matches (0.6-0.85) only count when `focus` says that slot is being asked."""
    floor = lambda slot: 0.6 if focus == slot else 0.85  # noqa: E731
    dname, dscore = match_district(text)
    block, bdist, bscore = match_block(text)
    d = (dname, dscore) if dname and dscore >= floor("district") else None
    b = (block, bdist, bscore) if block and bscore >= floor("block") else None
    # "Bargarh" is both a district and a block: use the focus, or the word "block", to pick one.
    if d and b and d[1] >= 0.99 and b[2] >= 0.99 and _DISTRICTS.get(_n(b[0])) == d[0]:
        wants_block = focus == "block" or any(w in text.lower() for w in _BLOCK_WORDS)
        d, b = (None, b) if wants_block else (d, None)
    return {"district": d, "block": b}


def district_of(block: str) -> str | None:
    options = _BLOCKS.get(_n(block), [])
    return options[0][1] if len(options) == 1 else None


def district_or(name: str) -> str:
    return next((d["name_or"] for d in _DATA if d["name"] == name), name)


def keyterms(district: str | None = None) -> list[str]:
    """STT vocabulary: that district's blocks plus all district names, capped at 50 terms of <=64 chars."""
    names = [d["name"] for d in _DATA]
    own = next((d for d in _DATA if d["name"] == district), None)
    terms = [own["name"], *own["blocks"], *names] if own else names
    return [t for t in dict.fromkeys(terms) if len(t) <= 64][:50]
