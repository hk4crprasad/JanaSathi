"""Conversation state machine: WELCOME -> LANGUAGE -> ISSUE -> DETAILS -> REVIEW -> FINAL (+ CANCELLED).

The engine owns the state and every reply (templates in text.py, in the user's language).
The extractor (LLM, or rules as fallback) only reports what the user said.

Session storage (no schema change):
  slots    = {name: {value, confidence, confirmed[, alternatives]}}, plus "category" and "issue" entries
  attempts = {slot: failed_count, "_confirm": {slot, value, alternatives}}
"""
import copy
import logging

from sqlalchemy.orm import object_session

from app import config, routes
from app.db import Complaint, SessionRow
from app.flow import places, rules
from app.flow import text as T
from app.llm import client as llm

log = logging.getLogger("janasathi.flow")

STEPS = {"WELCOME": 0, "LANGUAGE": 0, "ISSUE": 1, "DETAILS": 2, "REVIEW": 3, "FINAL": 4, "CANCELLED": -1}
REQUIRED = ("village", "block", "district", "duration")
OPTIONAL = ("landmark", "people_affected", "name", "phone")
SLOT_NAMES = REQUIRED + OPTIONAL
LOW = 0.75  # below this a slot must be confirmed by the user


def _short_lang(code: str | None) -> str | None:
    """'od-IN' / 'odia' / 'or' -> 'or'; 'hi-IN' -> 'hi'; 'en-IN' -> 'en'; anything else -> None."""
    return {"or": "or", "od": "or", "hi": "hi", "en": "en"}.get((code or "").lower()[:2])


# ----------------------------------------------------------------- read-only helpers


def _next_question(slots: dict, lang: str | None) -> tuple[str, str, dict | None]:
    """(state, question, pending_confirm) for the first required slot that is not confirmed yet."""
    for s in REQUIRED:
        e = slots.get(s)
        if e and e.get("confirmed"):
            continue
        if not e:
            return "DETAILS", T.say(f"ask_{s}", lang), None
        alts = e.get("alternatives") or []
        if len(alts) >= 2:
            q = T.say("confirm_number", lang, a=T.fmt_duration(alts[0], lang), b=T.fmt_duration(alts[1], lang))
        else:
            value = T.fmt_duration(e["value"], lang) if s == "duration" else e["value"]
            q = T.say("confirm_slot", lang, label=T.SLOT_LABEL[s][lang or "en"], value=value)
        return "DETAILS", q, {"slot": s, "value": e["value"], "alternatives": alts}
    return "REVIEW", T.summary(lang, slots), None


def _question(state: str, slots: dict, lang: str | None) -> str:
    """The question the user is currently expected to answer (also used for 'repeat' and session restore)."""
    if state in ("WELCOME", "LANGUAGE"):
        return T.say("welcome", lang)
    if state == "ISSUE":
        return T.say("ask_issue", lang)
    if state == "FINAL":
        return T.say("final", lang)
    if state == "CANCELLED":
        return T.say("cancelled", lang)
    return _next_question(slots, lang)[1]


def _key(state: str, slots: dict, att: dict) -> str | None:
    """Which attempts counter belongs to the question being asked now."""
    if state in ("WELCOME", "LANGUAGE"):
        return "language"
    if state == "ISSUE":
        return "issue"
    if state == "DETAILS":
        pend = att.get("_confirm")
        return pend["slot"] if pend else next((s for s in REQUIRED if not slots.get(s, {}).get("confirmed")), None)
    return "review" if state == "REVIEW" else None


def asking_slot(row: SessionRow) -> str | None:
    """Required slot being asked, 'confirm' if a yes/no is pending, else None. Used to pick the next sample line."""
    if row.state != "DETAILS":
        return None
    if (row.attempts or {}).get("_confirm"):
        return "confirm"
    return _key(row.state, row.slots or {}, row.attempts or {})


def _complaint_row(row: SessionRow) -> Complaint | None:
    db = object_session(row)
    if db is None:
        return None
    return (
        db.query(Complaint).filter_by(session_id=row.id).order_by(Complaint.created_at.desc()).first()
    )


def _complaint_view(c: Complaint | None) -> dict | None:
    if c is None:
        return None
    return {
        "id": c.id,
        "text_en": c.text_en,
        "text_or": c.text_or,
        "pdf_url": f"/api/complaint/{c.id}/pdf",
        "routes": routes.routes_for(c.category),
    }


def view(row: SessionRow) -> dict:
    """Extra fields for GET /api/session/{id}, so the frontend can restore and re-show the question."""
    slots, att = row.slots or {}, row.attempts or {}
    key = _key(row.state, slots, att)
    out = {
        "reply_text": _question(row.state, slots, row.language),
        "needs_confirmation": [att["_confirm"]["slot"]] if att.get("_confirm") else [],
        "show_typing": bool(key and att.get(key, 0) >= 2),
    }
    if row.state == "FINAL":
        out["complaint"] = _complaint_view(_complaint_row(row))
    return out


# ---------------------------------------------------------------------- one turn


class _Turn:
    def __init__(self, row: SessionRow, text: str, lang_hint: str | None):
        self.row, self.text, self.hint = row, text, _short_lang(lang_hint)
        self.state = row.state
        self.lang = row.language
        self.slots = copy.deepcopy(row.slots or {})
        self.att = copy.deepcopy(row.attempts or {})
        self.llm_invalid = False
        self.complaint: dict | None = None

    @property
    def L(self) -> str:
        return self.lang or "en"

    def advance(self) -> str:
        """Move to the next question (DETAILS) or to the summary (REVIEW) and return its text."""
        self.state, question, pend = _next_question(self.slots, self.lang)
        self.att.pop("_confirm", None)
        if pend:
            self.att["_confirm"] = pend
        return question

    def fail(self, key: str | None, error: str | None = None) -> tuple[str, str | None]:
        """Nothing usable heard: count it, keep the state, ask again (and offer typing from the 2nd miss)."""
        if key:
            self.att[key] = self.att.get(key, 0) + 1
        reply = T.say("repeat_please", self.lang) + " " + _question(self.state, self.slots, self.lang)
        return self._typing(reply, key), error

    def _typing(self, reply: str, key: str | None) -> str:
        return reply + " " + T.say("typing_offer", self.lang) if key and self.att.get(key, 0) >= 2 else reply


def handle_turn(row: SessionRow, transcript: str, *, silence: bool = False, lang_hint: str | None = None) -> dict:
    text = (transcript or "").strip()
    t = _Turn(row, text, lang_hint)
    error = None

    if t.state in ("FINAL", "CANCELLED"):
        reply = _question(t.state, t.slots, t.lang)
        t.complaint = _complaint_view(_complaint_row(row)) if t.state == "FINAL" else None
    elif not text and not silence and t.state == "WELCOME":
        t.state, reply = "LANGUAGE", T.say("welcome", t.lang)  # first call from the page: just greet
    elif silence or not text:
        key = _key(t.state, t.slots, t.att)
        t.att[key or "review"] = t.att.get(key or "review", 0) + 1
        reply, error = t._typing(T.say("no_speech", t.L), key or "review"), "NO_SPEECH"
    else:
        reply, error = _handle_text(t)
    return _finish(t, reply, error)


def _handle_text(t: _Turn) -> tuple[str, str | None]:
    confirming = bool(t.att.get("_confirm"))
    asking = _key(t.state, t.slots, t.att)
    intent = T.detect_intent(t.text, t.state, confirming)
    ext = None
    if intent == "provide_info":
        ext = _extract(t, asking)
        intent = _llm_intent(ext.intent, t.state, confirming) or "provide_info"

    if intent == "cancel":
        t.state = "CANCELLED"
        return T.say("cancelled", t.L), None
    if intent.startswith("switch_lang:"):
        t.lang = intent.split(":")[1]
        if t.state in ("WELCOME", "LANGUAGE"):
            t.state = "ISSUE"
            return T.say("lang_ok", t.lang, name=T.LANG_NAME[t.lang]) + " " + T.say("ask_issue", t.lang), None
        return _question(t.state, t.slots, t.lang), None
    if intent == "repeat":
        return _question(t.state, t.slots, t.lang), None
    if t.state in ("WELCOME", "LANGUAGE"):
        return _language_turn(t, ext)
    if t.state == "ISSUE":
        return _issue_turn(t, ext)
    return _details_turn(t, intent, ext, asking)


def _extract(t: _Turn, asking: str | None) -> llm.Extraction:
    if config.llm_provider() != "rule-based":
        confirmed = {k: v["value"] for k, v in t.slots.items() if v.get("confirmed")}
        try:
            return _normalize(llm.extract(state=t.state, slots=confirmed, language=t.lang, asking_slot=asking,
                                          transcript=t.text))
        except llm.LLMInvalid:
            t.llm_invalid = True
            log.warning("LLM returned invalid JSON twice; using rules")
        except llm.LLMUnavailable as e:
            log.warning("LLM unavailable (%s); using rules", e)
    return rules.extract(t.text, t.state, asking)


def _normalize(ext: llm.Extraction) -> llm.Extraction:
    """Snap LLM block/district to official spellings; unknown or near-miss names get confirmed with the user."""
    for name in ("block", "district"):
        sv = ext.slots.get(name)
        if not sv:
            continue
        if name == "block":
            official, _, score = places.match_block(sv.value)
        else:
            official, score = places.match_district(sv.value)
        if official:
            sv.value, sv.confidence = official, min(sv.confidence, places.confidence(score))
        else:
            sv.confidence = min(sv.confidence, 0.6)
    village = ext.slots.get("village")
    if village and all(rules.is_generic_word(w) for w in T.tokens(village.value)):
        del ext.slots["village"]  # "ଆମ ଗାଁ" / "our village" is not a name
    ext.category = (ext.category or "").lower() or None
    if ext.category and ext.category not in T.CATEGORIES:
        ext.category = "other"
    ext.language_detected = _short_lang(ext.language_detected)
    return ext


def _llm_intent(intent: str, state: str, confirming: bool) -> str | None:
    """Honour an LLM-detected intent that the keyword lists missed (e.g. a rare way to say yes)."""
    if intent in ("cancel", "repeat") or (intent in ("yes", "no") and (confirming or state == "REVIEW")):
        return intent
    kind, _, arg = intent.partition(":")
    if (kind == "switch_lang" and arg in T.LANGS) or (kind == "change" and arg in REQUIRED and state in ("DETAILS", "REVIEW")):
        return intent
    return None


def _language_turn(t: _Turn, ext: llm.Extraction) -> tuple[str, str | None]:
    detected = T.script_lang(t.text) or ext.language_detected
    if ext.category:  # the user went straight to describing the problem
        t.lang = detected or t.hint or t.lang or "en"
        t.state = "ISSUE"
        return _issue_turn(t, ext)
    if detected:
        t.lang, t.state = detected, "ISSUE"
        return T.say("lang_ok", t.lang, name=T.LANG_NAME[t.lang]) + " " + T.say("ask_issue", t.lang), None
    return t.fail("language", "LLM_INVALID" if t.llm_invalid else None)


def _issue_turn(t: _Turn, ext: llm.Extraction) -> tuple[str, str | None]:
    category = ext.category
    if category not in T.CATEGORIES:
        category = "other" if t.att.get("issue", 0) >= 1 else None  # unclear twice: file it as "other"
    if category is None:
        return t.fail("issue", "LLM_INVALID" if t.llm_invalid else None)
    t.slots["category"] = {"value": category, "confidence": 1.0, "confirmed": True}
    t.slots["issue"] = {"value": t.text[:300], "confidence": 1.0, "confirmed": True}
    t.att["issue"] = 0
    _apply_slots(t, ext, asking=None)
    return T.say("issue_echo", t.lang, category=T.cat_name(category, t.lang)) + " " + t.advance(), None


def _apply_slots(t: _Turn, ext: llm.Extraction, asking: str | None, overwrite: bool = False) -> set[str]:
    """Store extracted slots. A confirmed slot is only replaced when it is the one being asked or on review."""
    applied = set()
    for name, sv in ext.slots.items():
        value = sv.value.strip()
        cur = t.slots.get(name)
        if name not in SLOT_NAMES or not value or (cur and cur.get("confirmed") and name != asking and not overwrite):
            continue
        alts = ext.alternatives.get(name, [])[:2]
        entry = {"value": value, "confidence": sv.confidence, "confirmed": sv.confidence >= LOW and not alts}
        if alts:
            entry["alternatives"] = alts
        t.slots[name] = entry
        applied.add(name)
        if entry["confirmed"]:
            _after_confirmed(t.slots, name)
    return applied


def _after_confirmed(slots: dict, name: str) -> None:
    # A block name is unique in almost every case, so its district needs no extra question.
    if name == "block" and "district" not in slots:
        district = places.district_of(slots["block"]["value"])
        if district:
            slots["district"] = {"value": district, "confidence": 0.9, "confirmed": True}


def _details_turn(t: _Turn, intent: str, ext: llm.Extraction | None, asking: str | None) -> tuple[str, str | None]:
    pend = t.att.get("_confirm")

    if intent.startswith("change:"):
        slot = intent.split(":")[1]
        for s in ("block", "district") if slot == "block" else (slot,):  # a new block means a new district
            t.slots.pop(s, None)
            t.att.pop(s, None)
        if ext and ext.slots.get(slot):  # "change village to Kendupali": keep the new value said with it
            _apply_slots(t, ext, asking=slot)
        return t.advance(), None
    if intent == "yes" and pend:
        t.slots[pend["slot"]]["confirmed"] = True
        t.slots[pend["slot"]].pop("alternatives", None)
        t.att[pend["slot"]] = 0
        _after_confirmed(t.slots, pend["slot"])
        return t.advance(), None
    if intent == "yes" and t.state == "REVIEW":
        return _finalize(t), None
    if intent == "no" and pend:
        t.slots.pop(pend["slot"], None)
        return t.advance(), None
    if intent == "no" and t.state == "REVIEW":
        return T.say("ask_change", t.lang), None

    # provide_info: the user said something that should fill or correct a slot
    ext = ext or _extract(t, asking)
    applied = _apply_slots(t, ext, asking, overwrite=t.state == "REVIEW")
    useful = applied & set(REQUIRED) if t.state == "REVIEW" else applied
    if not useful:
        return t.fail(asking, "LLM_INVALID" if t.llm_invalid else None)
    if asking in applied:
        t.att[asking] = 0
    return t.advance(), None


def _finalize(t: _Turn) -> str:
    db = object_session(t.row)
    fields = {k: v["value"] for k, v in t.slots.items() if v.get("confirmed")}
    fields["language"] = t.L
    c = Complaint(
        session_id=t.row.id,
        category=fields.get("category"),
        fields=fields,
        text_en=T.letter("en", fields),
        text_or=T.letter("or", fields),
        consent=True,  # the user said yes to the read-back
        status="finalized",
    )
    db.add(c)
    db.flush()  # assigns c.id; the caller commits
    t.complaint = _complaint_view(c)
    t.state = "FINAL"
    return T.say("final", t.lang)


def _finish(t: _Turn, reply: str, error: str | None) -> dict:
    row = t.row
    row.state, row.language, row.slots, row.attempts = t.state, t.lang, t.slots, t.att
    key = _key(t.state, t.slots, t.att)
    pend = t.att.get("_confirm")
    out = {
        "transcript": t.text,
        "reply_text": reply,
        "reply_audio": None,  # main.py fills this from TTS
        "state": t.state,
        "language": t.lang,
        "slots": t.slots,
        "needs_confirmation": [pend["slot"]] if pend else [],
        "error_code": error,
        "show_typing": bool(key and t.att.get(key, 0) >= 2),
        "step": STEPS[t.state],
    }
    if t.state == "FINAL":
        out["complaint"] = t.complaint
    return out
