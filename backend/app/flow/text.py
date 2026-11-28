"""Reply templates (en / hi / or), keyword sets and intent detection.

Languages: "or" = Odia script, "hi" = Devanagari, "en" = English.
Place names (village/block/district) stay in Latin script in every language.
"""
import re
import unicodedata

LANGS = ("or", "hi", "en")
LANG_NAME = {"or": "ଓଡ଼ିଆ", "hi": "हिंदी", "en": "English"}
CATEGORIES = ("water", "roads", "streetlights", "electricity", "drainage", "other")

# ---------------------------------------------------------------- tokenizing


def _split(text: str) -> list[str]:
    """Words in original case. \\b is useless for Indic matras (they are not \\w), so split by hand."""
    t = unicodedata.normalize("NFC", text or "")
    words = re.findall(r"[\wऀ-ॣ०-ॿ଀-୿‌‍]+", t)
    # Drop a trailing virama (ଠିକ୍ == ଠିକ) and zero-width joiners so spellings compare equal.
    return [re.sub("[्୍]$", "", w.replace("‌", "").replace("‍", "")) for w in words]


def words(text: str) -> list[str]:
    return _split(text)


def tokens(text: str) -> list[str]:
    return [w.lower() for w in _split(text)]


def norm(word: str) -> str:
    return (tokens(word) or [""])[0]


def phrases(*items: str) -> list[tuple[str, ...]]:
    return [tuple(tokens(i)) for i in items]


def has(toks: list[str], items: list[tuple[str, ...]], prefix: bool = False) -> bool:
    """Contiguous phrase match. prefix=True lets native-script keywords carry suffixes (ଗାଁରେ ~ ଗାଁ)."""

    def eq(t: str, k: str) -> bool:
        return t == k or (prefix and not k.isascii() and t.startswith(k))

    for p in items:
        n = len(p)
        if n and any(all(eq(toks[i + j], p[j]) for j in range(n)) for i in range(len(toks) - n + 1)):
            return True
    return False


def script_lang(text: str) -> str | None:
    odia = sum("଀" <= c <= "୿" for c in text)
    deva = sum("ऀ" <= c <= "ॿ" for c in text)
    if not odia and not deva:
        return None
    return "or" if odia >= deva else "hi"


# ------------------------------------------------------------------ keywords

YES = phrases(
    "yes", "yeah", "yep", "ok", "okay", "correct", "sahi", "haan", "haa", "han", "ha", "ji", "theek", "thik",
    "ହଁ", "ହଂ", "ହଉ", "ଠିକ", "ଠିକ୍", "हाँ", "हां", "हा", "जी", "ठीक", "सही",
)
NO = phrases(
    "no", "nope", "nahi", "nahin", "nai", "na", "galat", "wrong", "incorrect",
    "ନା", "ନାହିଁ", "ନୁହେଁ", "नहीं", "नही", "ना", "गलत",
)
CANCEL = phrases(
    "cancel", "band karo", "bandh karo", "raddh", "radd", "ବନ୍ଦ କର", "ବାତିଲ", "रद्द", "बंद करो", "रद्द करो",
)
REPEAT = phrases(
    "repeat", "say again", "once more", "phir se", "dobara", "dubara", "ପୁଣି କୁହ", "ଆଉ ଥରେ", "फिर से", "दोबारा",
)
LANG_WORDS = {
    "or": phrases("odia", "oriya", "odiya", "ଓଡ଼ିଆ", "ଓଡିଆ"),
    "hi": phrases("hindi", "ହିନ୍ଦୀ", "हिंदी", "हिन्दी"),
    "en": phrases("english", "inglish", "ଇଂରାଜୀ", "ଇଂରେଜୀ", "अंग्रेज़ी", "अंग्रेजी"),
}
CHANGE_VERBS = phrases(
    "change", "badlo", "badal", "badlao", "badle", "edit", "sudharo", "ବଦଳ", "ସଂଶୋଧନ", "बदल", "सुधार",
)
SLOT_WORDS = {
    "village": phrases("village", "gaon", "gaan", "gram", "ଗାଁ", "ଗ୍ରାମ", "गांव", "गाँव", "ग्राम"),
    "block": phrases("block", "ବ୍ଲକ", "ब्लॉक", "ब्लाक"),
    "district": phrases("district", "jilla", "zila", "jila", "ଜିଲ୍ଲା", "जिला", "ज़िला"),
    "duration": phrases("duration", "din", "dina", "day", "days", "number", "ଦିନ", "दिन"),
}


def detect_intent(text: str, state: str, confirming: bool = False) -> str:
    """cancel | switch_lang:<l> | change:<slot> | repeat | yes | no | provide_info.

    yes/no only count in REVIEW or while a confirmation is pending (confirming=True), because
    "nahi" is also an ordinary word inside a complaint ("bijli nahi hai").
    """
    toks = tokens(text)
    if not toks:
        return "provide_info"
    if has(toks, CANCEL, prefix=True):
        return "cancel"
    for lang, items in LANG_WORDS.items():
        if has(toks, items, prefix=True):
            return f"switch_lang:{lang}"
    if state in ("DETAILS", "REVIEW"):
        slot = next((s for s, items in SLOT_WORDS.items() if has(toks, items, prefix=True)), None)
        verb = has(toks, CHANGE_VERBS, prefix=True)
        if slot and (verb or (state == "REVIEW" and len(toks) == 1)):
            return f"change:{slot}"
    if len(toks) <= 4 and has(toks, REPEAT, prefix=True):
        return "repeat"
    if state == "REVIEW" or confirming:
        if state == "REVIEW" and has(toks, CHANGE_VERBS, prefix=True):
            return "no"
        if has(toks, NO):
            return "no"
        if has(toks, YES):
            return "yes"
    return "provide_info"


# ------------------------------------------------------------------ templates

CAT = {
    "water": {"en": "Water", "hi": "पानी", "or": "ପାଣି"},
    "roads": {"en": "Road", "hi": "सड़क", "or": "ରାସ୍ତା"},
    "streetlights": {"en": "Streetlight", "hi": "सड़क की बत्ती", "or": "ରାସ୍ତା ଆଲୋକ"},
    "electricity": {"en": "Electricity", "hi": "बिजली", "or": "ବିଜୁଳି"},
    "drainage": {"en": "Drainage", "hi": "नाली", "or": "ନାଳୀ"},
    "other": {"en": "Civic", "hi": "नागरिक सुविधा", "or": "ନାଗରିକ ସେବା"},
}
SLOT_LABEL = {
    "village": {"en": "Village", "hi": "गाँव", "or": "ଗାଁ"},
    "block": {"en": "Block", "hi": "ब्लॉक", "or": "ବ୍ଲକ"},
    "district": {"en": "District", "hi": "ज़िला", "or": "ଜିଲ୍ଲା"},
    "duration": {"en": "Duration", "hi": "अवधि", "or": "ଅବଧି"},
}
UNIT = {
    "day": {"en": "day", "hi": "दिन", "or": "ଦିନ"},
    "week": {"en": "week", "hi": "हफ़्ते", "or": "ସପ୍ତାହ"},
    "month": {"en": "month", "hi": "महीने", "or": "ମାସ"},
}

T = {
    "welcome": {
        "en": "Namaskar! I can help report a problem like water, roads or lights. Odia, Hindi or English?",
        "hi": "नमस्कार! मैं पानी, सड़क या बिजली जैसी समस्या दर्ज करने में मदद कर सकता हूँ। ओड़िया, हिंदी या अंग्रेज़ी?",
        "or": "ନମସ୍କାର! ମୁଁ ପାଣି, ରାସ୍ତା କିମ୍ବା ବତି ଭଳି ସମସ୍ୟା ଜଣାଇବାରେ ସାହାଯ୍ୟ କରିପାରିବି। ଓଡ଼ିଆ, ହିନ୍ଦୀ ନା ଇଂରାଜୀ?",
    },
    "lang_ok": {"en": "Okay, {name}.", "hi": "ठीक है, {name}।", "or": "ଠିକ୍ ଅଛି, {name}।"},
    "ask_issue": {
        "en": "What happened? Please tell me the problem.",
        "hi": "क्या हुआ? कृपया समस्या बताइए।",
        "or": "କଣ ହୋଇଛି? ଦୟାକରି ସମସ୍ୟା କୁହନ୍ତୁ।",
    },
    "issue_echo": {
        "en": "{category} problem noted.",
        "hi": "{category} की समस्या दर्ज की।",
        "or": "{category} ସମସ୍ୟା ଲେଖାଗଲା।",
    },
    "ask_village": {
        "en": "Which village is this? Please say the village name.",
        "hi": "यह किस गाँव की बात है? गाँव का नाम बताइए।",
        "or": "କେଉଁ ଗାଁର କଥା? ଦୟାକରି ଗାଁର ନାମ କୁହନ୍ତୁ।",
    },
    "ask_block": {"en": "Which block is it in?", "hi": "यह किस ब्लॉक में है?", "or": "ଏହା କେଉଁ ବ୍ଲକରେ?"},
    "ask_district": {"en": "Which district?", "hi": "कौन सा ज़िला?", "or": "କେଉଁ ଜିଲ୍ଲା?"},
    "ask_duration": {
        "en": "For how many days has this been going on?",
        "hi": "यह समस्या कितने दिनों से है?",
        "or": "କେତେ ଦିନ ହେଲା ଏହି ସମସ୍ୟା ଅଛି?",
    },
    "confirm_slot": {
        "en": "{label} {value} — correct?",
        "hi": "{label} {value} — क्या यह सही है?",
        "or": "{label} {value} — ଠିକ୍ ଅଛି କି?",
    },
    "confirm_number": {
        "en": "Did you say {a} or {b}?",
        "hi": "क्या आपने {a} कहा या {b}?",
        "or": "ଆପଣ {a} କହିଲେ ନା {b}?",
    },
    "summary": {
        "en": "Your complaint: {category} problem in {village} village, {block} block, {district} district. "
        "It has been going on for {duration}. Is this correct? Say yes, or say what to change.",
        "hi": "आपकी शिकायत: {district} ज़िला, {block} ब्लॉक, {village} गाँव में {category} की समस्या। "
        "यह {duration} से चल रही है। क्या यह सही है? हाँ बोलिए, या बताइए क्या बदलना है।",
        "or": "ଆପଣଙ୍କ ଅଭିଯୋଗ: {district} ଜିଲ୍ଲା, {block} ବ୍ଲକ, {village} ଗାଁରେ {category} ସମସ୍ୟା। "
        "ଏହା {duration} ହେଲା ଚାଲିଛି। ଏହା ଠିକ୍ କି? ହଁ କୁହନ୍ତୁ, କିମ୍ବା କଣ ବଦଳାଇବେ କୁହନ୍ତୁ।",
    },
    "ask_change": {
        "en": "Okay. What do you want to change: village, block, district or days?",
        "hi": "ठीक है। क्या बदलना है: गाँव, ब्लॉक, ज़िला या दिन?",
        "or": "ଠିକ୍ ଅଛି। କଣ ବଦଳାଇବେ: ଗାଁ, ବ୍ଲକ, ଜିଲ୍ଲା ନା ଦିନ?",
    },
    "final": {
        "en": "Your complaint is ready. Download or copy it below.",
        "hi": "आपकी शिकायत तैयार है। इसे नीचे से डाउनलोड या कॉपी करें।",
        "or": "ଆପଣଙ୍କ ଅଭିଯୋଗ ପ୍ରସ୍ତୁତ। ତଳୁ ଡାଉନଲୋଡ୍ କିମ୍ବା କପି କରନ୍ତୁ।",
    },
    "cancelled": {
        "en": "Okay, this complaint is cancelled. You can start again anytime.",
        "hi": "ठीक है, यह शिकायत रद्द कर दी गई। आप कभी भी फिर से शुरू कर सकते हैं।",
        "or": "ଠିକ୍ ଅଛି, ଏହି ଅଭିଯୋଗ ବାତିଲ ହେଲା। ଆପଣ ଯେକୌଣସି ସମୟରେ ପୁଣି ଆରମ୍ଭ କରିପାରିବେ।",
    },
    "no_speech": {
        "en": "I didn't hear anything, please speak again.",
        "hi": "मुझे कुछ सुनाई नहीं दिया, कृपया फिर से बोलिए।",
        "or": "ମୁଁ କିଛି ଶୁଣିପାରିଲି ନାହିଁ, ଦୟାକରି ପୁଣି କୁହନ୍ତୁ।",
    },
    "repeat_please": {
        "en": "Sorry, I did not understand. Please say it again.",
        "hi": "माफ़ कीजिए, मैं समझ नहीं पाया। कृपया फिर से बोलिए।",
        "or": "କ୍ଷମା କରନ୍ତୁ, ମୁଁ ବୁଝିପାରିଲି ନାହିଁ। ଦୟାକରି ପୁଣି କୁହନ୍ତୁ।",
    },
    "busy": {
        "en": "The service is busy. Please try again in a moment.",
        "hi": "सेवा अभी व्यस्त है। कृपया थोड़ी देर बाद फिर कोशिश करें।",
        "or": "ସେବା ଏବେ ବ୍ୟସ୍ତ ଅଛି। ଦୟାକରି କିଛି ସମୟ ପରେ ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।",
    },
    "typing_offer": {
        "en": "You can also type your answer in the box.",
        "hi": "आप डिब्बे में टाइप भी कर सकते हैं।",
        "or": "ଆପଣ ବାକ୍ସରେ ଟାଇପ୍ ମଧ୍ୟ କରିପାରିବେ।",
    },
    "stt_failed": {
        "en": "Voice is not working right now. Please type your answer in the box.",
        "hi": "आवाज़ अभी काम नहीं कर रही। कृपया डिब्बे में अपना जवाब टाइप करें।",
        "or": "ଭଏସ୍ ଏବେ କାମ କରୁନାହିଁ। ଦୟାକରି ବାକ୍ସରେ ଆପଣଙ୍କ ଉତ୍ତର ଟାଇପ୍ କରନ୍ତୁ।",
    },
}


def say(key: str, lang: str | None, **kw) -> str:
    return T[key][lang if lang in LANGS else "en"].format(**kw)


def cat_name(category: str, lang: str | None) -> str:
    return CAT.get(category, CAT["other"])[lang if lang in LANGS else "en"]


def fmt_duration(value: str, lang: str | None) -> str:
    """'5 days' -> '5 दिन' / '5 ଦିନ'. Anything that is not '<n> <unit>' is returned unchanged."""
    m = re.fullmatch(r"(\d+) (day|week|month)s?", value.strip())
    if not m:
        return value
    n, unit = int(m[1]), m[2]
    if lang in ("hi", "or"):
        return f"{n} {UNIT[unit][lang]}"
    return f"{n} {unit}{'' if n == 1 else 's'}"


def summary(lang: str | None, slots: dict) -> str:
    v = {k: s["value"] for k, s in slots.items()}
    return say(
        "summary", lang,
        category=cat_name(v.get("category", "other"), lang),
        village=v["village"], block=v["block"], district=v["district"],
        duration=fmt_duration(v["duration"], lang),
    )


# --------------------------------------------------------- complaint letters

_ISSUE_EN = {
    "water": "there is no proper supply of drinking water",
    "roads": "the road is damaged and in poor condition",
    "streetlights": "the streetlights are not working",
    "electricity": "there is a problem with the electricity supply",
    "drainage": "there is a drainage and sanitation problem",
    "other": "there is a civic problem",
}
_ISSUE_OR = {
    "water": "ପିଇବା ପାଣିର ଯୋଗାଣ ଠିକ୍ ଭାବେ ହେଉନାହିଁ",
    "roads": "ରାସ୍ତା ଖରାପ ଅବସ୍ଥାରେ ଅଛି",
    "streetlights": "ରାସ୍ତାର ବତି କାମ କରୁନାହିଁ",
    "electricity": "ବିଦ୍ୟୁତ୍ ଯୋଗାଣରେ ସମସ୍ୟା ଅଛି",
    "drainage": "ନାଳ ଓ ଜଳ ନିଷ୍କାସନ ବ୍ୟବସ୍ଥାରେ ସମସ୍ୟା ଅଛି",
    "other": "ଏକ ନାଗରିକ ସମସ୍ୟା ଅଛି",
}


def letter(lang: str, f: dict) -> str:
    """Formal complaint text from CONFIRMED slot values only. Never claims it was submitted anywhere."""
    from app.flow import places  # local import: places loads a JSON file

    cat = f.get("category", "other")
    dur = fmt_duration(f["duration"], lang)
    extra = []
    if lang == "or":
        head = (
            f"ପ୍ରତି,\nସମ୍ପୃକ୍ତ ଅଧିକାରୀ,\n{f['block']} ବ୍ଲକ, {places.district_or(f['district'])} ଜିଲ୍ଲା, ଓଡ଼ିଶା\n\n"
            f"ବିଷୟ: {f['village']}, {f['block']}, {places.district_or(f['district'])} ରେ "
            f"{cat_name(cat, 'or')} ସମ୍ବନ୍ଧୀୟ ଅଭିଯୋଗ\n\nମହାଶୟ/ମହାଶୟା,\n"
        )
        body = (
            f"ବିନୟପୂର୍ବକ ଜଣାଉଛି ଯେ {places.district_or(f['district'])} ଜିଲ୍ଲା, {f['block']} ବ୍ଲକ, "
            f"{f['village']} ଗାଁରେ {_ISSUE_OR[cat]}। ଏହି ସମସ୍ୟା {dur} ହେଲା ଚାଲିଛି।"
        )
        if f.get("landmark"):
            extra.append(f"ସ୍ଥାନ ଚିହ୍ନ: {f['landmark']}")
        if f.get("people_affected"):
            extra.append(f"ପ୍ରଭାବିତ ଲୋକ: {f['people_affected']}")
        ask = "ଆପଣଙ୍କୁ ଅନୁରୋଧ ଯେ ଏହି ବିଷୟରେ ଶୀଘ୍ର ଆବଶ୍ୟକୀୟ ପଦକ୍ଷେପ ନିଅନ୍ତୁ।"
        close, name, phone = "ଧନ୍ୟବାଦ।", "ନାମ", "ଫୋନ୍"
    else:
        head = (
            f"To,\nThe Concerned Authority,\n{f['block']} Block, {f['district']} District, Odisha\n\n"
            f"Subject: Complaint regarding {cat_name(cat, 'en').lower()} problem in "
            f"{f['village']}, {f['block']}, {f['district']}\n\nRespected Sir/Madam,\n"
        )
        body = (
            f"I wish to bring to your kind attention that in {f['village']} village, {f['block']} block, "
            f"{f['district']} district, {_ISSUE_EN[cat]}. The problem has been continuing for {dur}."
        )
        if f.get("landmark"):
            extra.append(f"Landmark: {f['landmark']}")
        if f.get("people_affected"):
            extra.append(f"People affected: {f['people_affected']}")
        ask = "I request you to kindly look into the matter and take the necessary action at the earliest."
        close, name, phone = "Thank you.", "Name", "Phone"
    sign = [f"{name}: {f['name']}"] if f.get("name") else []
    sign += [f"{phone}: {f['phone']}"] if f.get("phone") else []
    blocks = [head + body]
    if extra:
        blocks.append("\n".join(extra))
    blocks += [ask, close]
    if sign:
        blocks.append("\n".join(sign))
    return "\n\n".join(blocks)
