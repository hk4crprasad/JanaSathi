"""The ONE scripted demo. Used by mock STT (audio in demo mode) and by the frontend "Play sample" buttons.

shortcut: place names are written in Latin script because rule-based mode cannot match Odia-script
place names; with an LLM key the engine would transliterate them. Upgrade when Odia names are in the data.
"""

SCRIPTS = {
    "or": {
        "WELCOME": "ଓଡ଼ିଆ",
        "ISSUE": "ଆମ ଗାଁରେ ପାଞ୍ଚ ଦିନ ହେଲା ପାଣି ଆସୁନି",
        "village": "ଆମ ଗାଁର ନାଁ Kendupali",
        "block": "Attabira block",
        "district": "Bargarh",
        "duration": "ପାଞ୍ଚ ଦିନ",
        "REVIEW": "ହଁ",
    },
    "hinglish": {
        "WELCOME": "Hindi",
        "ISSUE": "Hamare gaon mein teen din se bijli nahi hai",
        "village": "Gaon ka naam Kendupali hai",
        "block": "Attabira block",
        "district": "Bargarh",
        "duration": "teen din",
        "REVIEW": "haan",
    },
}


def sample_line(script: str, state: str, asking_slot: str | None = None) -> str:
    """Next canned utterance. asking_slot is a required slot, or "confirm" when a yes/no is pending."""
    lines = SCRIPTS.get(script, SCRIPTS["or"])
    if state in ("WELCOME", "LANGUAGE"):
        return lines["WELCOME"]
    if state == "ISSUE":
        return lines["ISSUE"]
    if state == "DETAILS":
        return lines["REVIEW"] if asking_slot == "confirm" else lines.get(asking_slot or "", "")
    return lines["REVIEW"] if state == "REVIEW" else ""
