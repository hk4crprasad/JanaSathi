import re

from app.db import Complaint
from app.flow import engine, places

DEVANAGARI = re.compile("[ऀ-ॿ]")
ODIA = re.compile("[଀-୿]")


def to_details_asking_duration(c):
    """Language -> issue without a duration -> village -> block, so the next question is the duration."""
    c.say("English")
    c.say("There is no water in our village")
    c.say("Kendupali")
    out = c.say("Attabira block")
    assert out["state"] == "DETAILS" and engine.asking_slot(c.row) == "duration"
    return out


def test_odia_water_demo_reaches_final(convo):
    out = convo.play("or")
    assert out["state"] == "FINAL" and out["step"] == 4
    assert out["slots"]["category"]["value"] == "water"
    assert out["slots"]["village"]["value"] == "Kendupali"
    assert out["slots"]["district"]["value"] == "Bargarh"  # derived from the block
    assert out["slots"]["duration"]["value"] == "5 days"
    assert ODIA.search(out["reply_text"])  # replies stay in Odia
    c = convo.db.query(Complaint).filter_by(session_id=convo.row.id).one()
    assert c.status == "finalized" and c.consent is True and c.category == "water"
    assert "Kendupali" in c.text_en and "Attabira" in c.text_en and "5 days" in c.text_en
    assert ODIA.search(c.text_or) and "Kendupali" in c.text_or
    got = out["complaint"]
    assert (got["id"], got["text_en"], got["text_or"]) == (c.id, c.text_en, c.text_or)
    assert got["pdf_url"] == f"/api/complaint/{c.id}/pdf"
    for text in [*convo.replies, c.text_en, c.text_or]:
        assert "submitted" not in text.lower()


def test_hinglish_complaint_reaches_final(convo):
    out = convo.play("hinglish")
    assert out["state"] == "FINAL" and out["language"] == "hi"
    assert out["slots"]["category"]["value"] == "electricity"
    assert out["slots"]["duration"]["value"] == "3 days"
    assert DEVANAGARI.search(out["reply_text"])
    assert convo.db.query(Complaint).filter_by(session_id=convo.row.id).count() == 1


def test_all_four_slots_are_asked_one_at_a_time(convo):
    convo.say("English")
    out = convo.say("There is no water")
    assert "village" in out["reply_text"].lower() and out["state"] == "DETAILS"
    out = convo.say("Kendupali")
    assert "block" in out["reply_text"].lower()
    out = convo.say("Sohela")  # a block, but 'Sohela block' wasn't said: still accepted when asked
    assert "days" in out["reply_text"]  # district was derived, duration is next
    out = convo.say("3 days")
    assert out["state"] == "REVIEW"
    assert "Kendupali village, Sohela block, Bargarh district" in out["reply_text"]


def test_wrong_village_corrected_in_review(convo):
    convo.play("or", limit=4)  # stops one step before the yes
    assert convo.row.state == "REVIEW"
    out = convo.say("change village")
    assert out["state"] == "DETAILS" and "village" not in out["slots"]
    out = convo.say("English")  # language can change anywhere; state is kept
    assert out["state"] == "DETAILS"
    out = convo.say("Rampur")
    assert out["state"] == "REVIEW"
    assert "Rampur" in out["reply_text"] and "Kendupali" not in out["reply_text"]
    out = convo.say("yes")
    assert out["state"] == "FINAL"
    assert "Rampur" in out["complaint"]["text_en"]


def test_wrong_number_corrected_by_voice(convo):
    convo.play("or", limit=4)
    out = convo.say("ଦିନ ବଦଳାଅ")
    assert out["state"] == "DETAILS" and "duration" not in out["slots"]
    out = convo.say("ସାତ ଦିନ")
    assert out["state"] == "REVIEW" and out["slots"]["duration"]["value"] == "7 days"
    assert "7" in out["reply_text"]


def test_no_in_review_asks_what_to_change(convo):
    convo.play("or", limit=4)
    out = convo.say("ନା")
    assert out["state"] == "REVIEW" and "ବଦଳାଇବେ" in out["reply_text"]
    out = convo.say("village")  # a bare slot name counts as "change village"
    assert out["state"] == "DETAILS" and "village" not in out["slots"]


def test_number_confirmation_five_or_nine(convo):
    to_details_asking_duration(convo)
    out = convo.say("panch ya nau din")
    assert out["state"] == "DETAILS" and out["needs_confirmation"] == ["duration"]
    assert "5 days" in out["reply_text"] and "9 days" in out["reply_text"]
    assert out["slots"]["duration"]["confirmed"] is False
    out = convo.say("nau")
    assert out["state"] == "REVIEW" and out["slots"]["duration"]["value"] == "9 days"
    assert out["needs_confirmation"] == []


def test_confirm_yes_and_no_for_a_low_confidence_slot(convo):
    convo.say("English")
    convo.say("The road is broken")
    convo.say("Kendupali")
    out = convo.say("Atabira")  # misspelled block: fuzzy match must be confirmed
    assert out["needs_confirmation"] == ["block"] and "Attabira" in out["reply_text"] and "correct" in out["reply_text"]
    out = convo.say("no")
    assert "block" not in out["slots"] and "Which block" in out["reply_text"]
    convo.say("Atabira")
    out = convo.say("yes")
    assert out["slots"]["block"]["confirmed"] and out["slots"]["district"]["value"] == "Bargarh"
    assert out["needs_confirmation"] == [] and "days" in out["reply_text"]


def test_cancel_in_odia(convo):
    convo.say("ଓଡ଼ିଆ")
    out = convo.say("ବାତିଲ")
    assert out["state"] == "CANCELLED" and out["step"] == -1 and ODIA.search(out["reply_text"])
    assert convo.say("hello")["state"] == "CANCELLED"  # nothing restarts it


def test_language_switch_mid_flow_keeps_state(convo):
    to_details_asking_duration(convo)
    out = convo.say("Hindi mein bolo")
    assert out["state"] == "DETAILS" and out["language"] == "hi"
    assert DEVANAGARI.search(out["reply_text"])
    assert out["slots"]["village"]["value"] == "Kendupali"
    out = convo.say("Odia re kuha")
    assert out["language"] == "or" and ODIA.search(out["reply_text"])


def test_silence_keeps_state_and_counts_attempts(convo):
    convo.say("English")
    convo.say("No water")
    out = convo.say("", silence=True)
    assert out["error_code"] == "NO_SPEECH" and out["state"] == "DETAILS"
    assert out["reply_text"].startswith("I didn't hear anything, please speak again.")
    assert out["show_typing"] is False
    out = convo.say("", silence=True)
    assert out["show_typing"] is True and out["state"] == "DETAILS"


def test_two_garbled_turns_offer_typing(convo):
    to_details_asking_duration(convo)
    out = convo.say("asdf qwer")
    assert out["show_typing"] is False and out["state"] == "DETAILS"
    assert "did not understand" in out["reply_text"]
    out = convo.say("zxcv bnm")
    assert out["show_typing"] is True and "type" in out["reply_text"]
    out = convo.say("4 days")  # the conversation was never reset
    assert out["state"] == "REVIEW" and out["show_typing"] is False


def test_fuzzy_place_names():
    assert places.match_block("Atabira")[0] == "Attabira"
    assert places.match_block("Attabira")[2] == 1.0
    assert places.match_district("Baragarh")[0] == "Bargarh"
    assert places.confidence(0.93) < 0.75 < places.confidence(1.0)
    assert places.find_places("Bargarh", focus="district")["block"] is None
    assert places.find_places("Bargarh block")["district"] is None


def test_keyterms_limits():
    for district in (None, "Ganjam", "Bargarh"):
        terms = places.keyterms(district)
        assert 0 < len(terms) <= 50 and all(len(t) <= 64 for t in terms)
    assert "Attabira" in places.keyterms("Bargarh") and len(places.keyterms()) == 30


def test_first_empty_turn_greets_then_language_is_asked_again_if_unclear(convo):
    out = convo.say("")
    assert out["state"] == "LANGUAGE" and "Odia, Hindi or English" in out["reply_text"]
    out = convo.say("hmm")
    assert out["state"] == "LANGUAGE" and "Odia, Hindi or English" in out["reply_text"]


def test_issue_described_before_language_is_chosen(convo):
    out = convo.say("ଆମ ଗାଁରେ ପାଞ୍ଚ ଦିନ ହେଲା ପାଣି ଆସୁନି")
    assert out["state"] == "DETAILS" and out["language"] == "or"
    assert out["slots"]["category"]["value"] == "water" and out["slots"]["duration"]["value"] == "5 days"


def test_repeat_and_session_restore_view(convo):
    to_details_asking_duration(convo)
    out = convo.say("repeat")
    assert "days" in out["reply_text"]
    view = engine.view(convo.row)
    assert view["reply_text"] == out["reply_text"] and view["show_typing"] is False


def test_llm_quirks_seen_live(convo, monkeypatch):
    """Real sarvam-105b replies: a generic "ଆମ ଗାଁ" village, and change:<slot> intents carrying the new value."""
    from app import config
    from app.llm import client as llm

    replies = iter([
        {"intent": "provide_info", "category": "water", "slots": {"village": {"value": "ଆମ ଗାଁ", "confidence": 0.9},
                                                                   "duration": {"value": "5 days", "confidence": 0.9}}},
        {"intent": "change:village", "slots": {"village": {"value": "Kendupali", "confidence": 0.9}}},
        {"intent": "change:block", "slots": {"block": {"value": "Attabira", "confidence": 0.9}}},
    ])
    monkeypatch.setattr(config, "llm_provider", lambda: "sarvam")
    monkeypatch.setattr(llm, "extract", lambda **kw: llm.Extraction(**next(replies)))
    convo.say("Odia")
    out = convo.say("ଆମ ଗାଁରେ 5 ଦିନ ହେଲା ପାଣି ଆସୁନି।")
    assert "village" not in out["slots"]
    out = convo.say("ଆମ ଗାଁର ନାଁ Kendupali.")
    assert out["slots"]["village"]["value"] == "Kendupali"
    out = convo.say("ଅଟ୍ଟାବିୟ block.")
    assert out["slots"]["block"]["value"] == "Attabira"
    assert out["slots"]["district"]["value"] == "Bargarh"
    assert out["state"] == "REVIEW"
