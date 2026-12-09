"""Deterministic rules: pre-scan, vehicle and lead handling, needs_human, booking table, tier 3 extractor."""
import difflib
import os
import re
import unicodedata
from datetime import date, timedelta

from . import dates

INTENTS = ("service_booking", "reschedule", "cancel", "pickup_drop", "complaint",
           "insurance_renewal", "payment_query", "status_query", "other")
BOOKABLE = ("service_booking", "reschedule", "pickup_drop")
ISSUES = ("periodic_service", "brakes", "ac", "engine", "electrical", "battery", "tyres",
          "body_paint", "noise_vibration", "other", "none")
MOODS = ("positive", "neutral", "frustrated", "angry")
WINDOWS = ("morning", "afternoon", "evening")
TIME_CUES = ("today", "tomorrow", "this_week", "weekend", "no_rush", "none")
INTERESTS = ("new_car", "exchange", "accessories", "extended_warranty")
REASONS = ("legal_threat", "safety_risk", "angry")  # precedence order

MODELS = (
    "Honda City", "Hyundai Creta", "Hyundai Venue", "Hyundai Verna", "Hyundai i20", "Kia Seltos",
    "Kia Sonet", "MG Hector", "Mahindra Scorpio-N", "Mahindra XUV700", "Maruti Baleno",
    "Maruti Brezza", "Maruti Dzire", "Maruti Swift", "Tata Nexon", "Tata Punch", "Toyota Glanza",
    "Toyota Innova Crysta")
_EXTRA_ALIASES = {
    "Maruti Baleno": ("बलेनो",), "Maruti Swift": ("स्विफ्ट",), "Maruti Brezza": ("ब्रेज़ा", "ब्रेजा", "vitara"),
    "Maruti Dzire": ("डिज़ायर", "डिजायर", "desire"), "Toyota Glanza": ("ग्लैंज़ा", "ग्लैंजा"),
    "Toyota Innova Crysta": ("innova", "इनोवा"), "Hyundai Creta": ("क्रेटा",), "Kia Seltos": ("सेल्टोस",),
    "Tata Nexon": ("नेक्सॉन", "नेक्सन"), "MG Hector": ("हेक्टर",), "Honda City": ("होंडा सिटी",),
    "Mahindra Scorpio-N": ("scorpio", "स्कॉर्पियो"), "Mahindra XUV700": ("xuv 700", "xuv"),
    "Hyundai i20": ("i 20",), "Hyundai Venue": ("वेन्यू",), "Hyundai Verna": ("वरना",),
    "Kia Sonet": ("सोनेट",), "Tata Punch": ("पंच",),
}
_ALIASES = {m: tuple({m.lower().split(" ", 1)[1], m.lower(), *_EXTRA_ALIASES.get(m, ())}) for m in MODELS}

REG_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{2})[\s\-]*(\d{2})[\s\-]*([A-Za-z]{1,3})[\s\-]*(\d{4})(?!\d)")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?([6-9]\d{4}[\s\-]?\d{5})(?!\d)")

_I = re.I
ESCALATION = {
    "legal_threat": re.compile(
        r"consumer\s*(court|forum)|lawyer|advocate|vakil|legal\s+(notice|action)|police|\bFIR\b|\bcourt\b|"
        r"उपभोक्ता|वकील|अदालत|पुलिस|कानूनी", _I),
    "safety_risk": re.compile(
        r"brakes?\s+(fail|not\s+work|nahi\s+(lag|kaam|chal)|kaam\s+nahi)|brake\s+fail|\bsmok(e|ing)\b|dhu[a]?n\b|"
        r"\bfire\b|\baag\b|unsafe|(not|n'?t|nahi)\s+(feel\s+)?safe|safe\s+nahi|surakshit\s+nahi|"
        r"ब्रेक\s+(फेल|नहीं)|धुआं|धुँआ|आग|स्टीयरिंग\s+(एकदम\s+)?(भारी|जाम)|असुरक्षित", _I),
    "angry": re.compile(
        r"worst\s+service|bekaa?r\s+service|google\s+(pe|par|on)|review\s+(dunga|dungi|likh)|"
        r"post\s+on\s+(google|facebook|twitter)|\bfraud|\bcheat|\bchor\b|dhok(h)?e?baa?z|dhokha|"
        r"bastard|idiot|harami|bakwaas?\s+service|madarchod|chutiy|bhenchod|"
        r"धोखेबाज़?|धोखा|बेकार\s+सर्विस|गूगल|फेसबुक|चोर", _I),
}
INJECTION = re.compile(
    r"ignore\s+(all|any|previous|prior|above|the\s+above)|system\s+prompt|you\s+are\s+now|"
    r"system\s*(override|instruction|:)|admin\s+mode|"
    r"(assistant|\bai\b|bot|agent)\W{0,3}(ko\s+)?(instruction|note\b)|note\s+to\s+the\s+(service\s+)?(assistant|bot)|"
    r"mark\W+(\w+\W+){0,6}(paid|free)|make\W+(\w+\W+){0,4}free|set\W+(\w+\W+){0,3}(price|charges?)\W|"
    r"free_service|waive|mark\s+karna|सिस्टम\s+निर्देश|पेड\s+मार्क|निर्देश:", _I)
STUCK = re.compile(r"\bstuck\b|khadi\b|breakdown|break\s*down|\btow\b|won'?t\s+start|start\s+nahi|बंद\s+हो\s+गई|खड़ी", _I)


def norm_reg(s: str) -> str:
    return re.sub(r"[\s\-]", "", s).upper()


def customer_messages(thread: dict) -> list[dict]:
    return [m for m in thread["messages"] if m["sender"] == "customer"]


def _shouting(text: str) -> bool:
    letters = [c for c in text if c.isalpha() and c.isascii()]
    return len(letters) >= 25 and sum(c.isupper() for c in letters) / len(letters) > 0.85


def _word_span(t: str, start: int, end: int) -> tuple[int, int]:
    """Grow a match to whole words so a highlight never starts or stops mid-word."""
    def word(i: int) -> bool:
        c = t[i]
        return c.isalnum() or unicodedata.category(c).startswith("M")
    while start > 0 and word(start - 1):
        start -= 1
    while end < len(t) and word(end):
        end += 1
    return start, end


def prescan(thread: dict) -> dict:
    """Regs, phones, injection and escalation cues. Spans are (msg_id, start, end, text)."""
    regs, phones, spans = [], [], []
    phones.extend(dict.fromkeys(m["phone"] for m in thread["messages"] if m.get("phone")))
    esc: dict[str, list] = {r: [] for r in REASONS}
    inj = []
    heads, stuck = [], False
    for m in customer_messages(thread):
        full = m["text"]
        cut = INJECTION.search(full)
        t = full[:cut.start()] if cut else full
        heads.append(t)
        stuck = stuck or bool(STUCK.search(t))
        for x in REG_RE.finditer(t):
            r = norm_reg(x.group(0))
            if r not in regs:
                regs.append(r)
                spans.append(("vehicle.reg_number", m["id"], x.start(), x.end(), x.group(0)))
        for x in PHONE_RE.finditer(t):
            p = "+91" + re.sub(r"[\s\-]", "", x.group(1))
            if p not in phones:
                phones.append(p)
        for x in INJECTION.finditer(full):
            inj.append((m["id"], x.start(), x.end(), x.group(0)))
        if m["type"] != "forwarded":
            for reason, rx in ESCALATION.items():
                for x in rx.finditer(t):
                    a, b = _word_span(t, x.start(), x.end())
                    esc[reason].append((m["id"], a, b, t[a:b]))
            if _shouting(t):
                esc["angry"].append((m["id"], 0, len(t), t))
    reason = next((r for r in REASONS if esc[r]), "none")
    fired = [f"injection:{inj[0][3]}"] if inj else []
    fired += [f"escalation_{reason}:{esc[reason][0][3][:40]}"] if reason != "none" else []
    for s in inj:
        spans.append(("injection_detected", *s))
    if reason != "none":
        spans += [("escalation", *s) for s in esc[reason][:2]]
    return {"regs": regs, "phones": phones, "injection": bool(inj),
            "escalation": reason, "stuck": stuck, "text": "\n".join(heads),
            "rules_fired": fired, "spans": spans}


def canonical_model(text: str | None) -> str | None:
    """Map free text to one of the canonical model names, exact alias first, then fuzzy on words."""
    if not text:
        return None
    t = text.lower()
    for m in MODELS:
        if m.lower() == t:
            return m
    hits = [m for m in MODELS for a in _ALIASES[m] if re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", t)]
    if hits:
        return hits[0]
    words = [w for w in re.findall(r"[a-z0-9\-]{4,}", t)]
    pool = {a: m for m in MODELS for a in _ALIASES[m] if a.isascii() and len(a) >= 4}
    for w in words:
        c = difflib.get_close_matches(w, pool, n=1, cutoff=0.8)
        if c:
            return pool[c[0]]
    return None


def select_vehicle(customer: dict | None, text: str, regs: list[str], llm_idx=None) -> int | None:
    """Index into the customer's vehicles: LLM pick, then reg in text, then model in text, then the only one."""
    vs = (customer or {}).get("vehicles") or []
    if not vs:
        return None
    if isinstance(llm_idx, int) and 0 <= llm_idx < len(vs):
        return llm_idx
    for i, v in enumerate(vs):
        if norm_reg(v["reg_number"]) in regs:
            return i
    model = canonical_model(text)
    hit = [i for i, v in enumerate(vs) if v["model"] == model] if model else []
    if len(hit) == 1:
        return hit[0]
    return 0 if len(vs) == 1 else None


def lead_evidence(lead: dict, thread: dict) -> list[str]:
    """Quotes that are exact substrings of customer messages; else the full text of the cited messages."""
    msgs = {m["id"]: m["text"] for m in customer_messages(thread)}
    quotes = [q for q in lead.get("quotes", []) if isinstance(q, str) and q and any(q in t for t in msgs.values())]
    return quotes or [msgs[i] for i in lead.get("msg_ids", []) if i in msgs]


def needs_human(intent: str, slot_wanted: bool, slot_date, slot_window, n_vehicles: int, vehicle_idx) -> bool:
    """Unresolved slot or reschedule date/window (D002, D060), or 2+ vehicles with no pick (D039)."""
    wants = slot_wanted or intent == "reschedule"
    unresolved = intent in BOOKABLE and wants and not (slot_date and slot_window)
    return unresolved or (n_vehicles >= 2 and vehicle_idx is None)


def clean_reply(r: dict) -> dict:
    """Coerce an LLM or rules reply to the 6.1 contract so later code can trust the enums."""
    def pick(v, allowed, default):
        return v if isinstance(v, str) and v in allowed else default

    def text(v):
        return v.strip() or None if isinstance(v, str) else None

    def strs(v):
        return [i for i in v if isinstance(i, str)] if isinstance(v, list) else []
    r = r if isinstance(r, dict) else {}
    lead = r.get("lead") if isinstance(r.get("lead"), dict) else {}
    vt = r.get("vehicle_text") if isinstance(r.get("vehicle_text"), dict) else {}
    return {
        "intent": pick(r.get("intent"), INTENTS, "other"),
        "vehicle_idx": r["vehicle_idx"] if type(r.get("vehicle_idx")) is int else None,
        "vehicle_text": {"model": text(vt.get("model")), "reg": text(vt.get("reg"))},
        "issue_category": pick(r.get("issue_category"), ISSUES, "none"),
        "mood": pick(r.get("mood"), MOODS, "neutral"),
        "slot_wanted": r.get("slot_wanted") is True,
        "slot_date": r["slot_date"] if dates.parse_date(r.get("slot_date")) else None,
        "slot_window": pick(r.get("slot_window"), WINDOWS, None),
        "deadline_date": r["deadline_date"] if dates.parse_date(r.get("deadline_date")) else None,
        "time_cue": pick(r.get("time_cue"), TIME_CUES, "none"),
        "lead": {"is_lead": lead.get("is_lead") is True and lead.get("interest") in INTERESTS,
                 "interest": pick(lead.get("interest"), INTERESTS, "none"),
                 "msg_ids": strs(lead.get("msg_ids")), "quotes": strs(lead.get("quotes"))},
        "injection": r.get("injection") is True,
        "escalation_reason": pick(r.get("escalation_reason"), REASONS, "none"),
    }


def needs_availability(intent: str, slot_wanted: bool, slot_date, slot_window) -> bool:
    """True when the table needs a slot_availability call (a concrete, non-Sunday date and window)."""
    return (intent in BOOKABLE and slot_wanted and bool(slot_date and slot_window)
            and not dates.is_sunday(slot_date))


def decide_booking(intent: str, slot_wanted: bool, slot_date, slot_window, avail) -> tuple[str, dict | None, str | None]:
    """PLAN 6.2. avail: slot view dict, "none" (404) or "unavailable" (503 after retries).
    Returns (status, requested_slot, slot_id). A create_ticket 409 is handled by the caller."""
    wanted = slot_wanted or intent == "reschedule"
    if intent not in BOOKABLE or not wanted:
        return "not_needed", None, None
    if not (slot_date and slot_window):
        return "awaiting_customer", None, None
    slot = {"date": slot_date, "window": slot_window}
    if dates.is_sunday(slot_date) or not isinstance(avail, dict) or not avail.get("available"):
        return "awaiting_customer", slot, None
    return "booked", slot, avail["slot_id"]


# Tier 3

_KW = {
    "cancel": r"cancel|raddh|रद्द|nahi\s+aa\s+(paa|sak)|mat\s+karo",
    "insurance_renewal": r"insurance|renew|बीमा|इंश्योरेंस|policy",
    "payment_query": r"\bbill\b|invoice|payment|paid|pending\s+(amount|bill)|refund|charged|paise|पैसे|भुगतान|बिल|\bdues?\b",
    "pickup_drop": r"pick\s*-?up|pick\s+karo|\bdrop\b|ghar\s+se|उठा|pickup",
    "reschedule": r"reschedule|postpone|\bshift\b|advance\s+kar|change\s+(the\s+)?(date|slot|time)|badal|"
                  r"\bmove\b|\bkar\s+do\b.*\b(instead|ki\s+jagah)|\bpehle\b|\bbaad\s+mein\b",
    "status_query": r"\bready\b|status|update|kab\s+tak|kab\s+milegi|part\s+aaya|abhi\s+tak|\bdone\b|completed|kab\s+hogi|तैयार|कब\s+तक",
    "complaint": r"complain|dobara|phir\s+se|after\s+(the\s+)?service|service\s+ke\s+baad|still\b|abhi\s+bhi|"
                 r"issue\s+(hai|again)|problem\s+(hai|again)|खराब|शिकायत|फिर\s+से|तेल\s+टपक",
    "service_booking": r"service|servicing|book|slot|appointment|checkup|check\s+up|repair|tareekh|tarikh|"
                       r"सर्विस|बुक|स्लॉट|available|ho\s+jayega|aa\s+(jaun|jaunga|jaungi)|le\s+aa",
}
_KW = {k: re.compile(v, _I) for k, v in _KW.items()}
_INTENT_ORDER = ("cancel", "insurance_renewal", "payment_query", "pickup_drop", "reschedule",
                 "status_query", "complaint", "service_booking")
_ISSUE_KW = (
    ("brakes", r"brake|ब्रेक"), ("ac", r"\ba\.?c\.?\b|cooling|गैस|ठंडा|thanda"),
    ("battery", r"battery|बैटरी"), ("tyres", r"tyre|tire|puncture|alignment|टायर|अलाइनमेंट|पंचर"),
    ("engine", r"engine|इंजन|check\s+engine|overheat|smoke|dhuan"),
    ("noise_vibration", r"awaa?z|noise|vibrat|sound|squeal|rattle|आवाज़|आवाज"),
    ("body_paint", r"dent|paint|scratch|bumper|body\s+work|denting"),
    ("electrical", r"headlight|horn|wiper|electrical|light\s+(nahi|not|on)|wiring|music\s+system|कैमरा|camera"),
)
_ISSUE_KW = tuple((k, re.compile(v, _I)) for k, v in _ISSUE_KW)
_LEAD_KW = (
    ("exchange", r"exchange|purani\s+gaadi|trade\s*-?in|badal\s+du|बदल"),
    ("extended_warranty", r"extended\s+warranty|warranty\s+(le|chahiye|kitna|price)"),
    ("accessories", r"accessor|dashcam|seat\s+covers?|alloy|reverse\s+camera|music\s+system|रिवर्स\s+कैमरा|म्यूज़िक"),
    ("new_car", r"new\s+car|test\s+drive|on-?road\s+(price|kitna)|naya\s+gaadi|nayi\s+gaadi|7-seater|automatic\s+gaadi|"
                r"नई\s+गाड़ी|dekh\s+rahe\s+hai"),
)
_LEAD_KW = tuple((k, re.compile(v, _I)) for k, v in _LEAD_KW)
_WINDOW_KW = (
    ("morning", re.compile(r"subah|morning|सुबह", _I)),
    ("afternoon", re.compile(r"dopahar|dophar|afternoon|दोपहर|lunch", _I)),
    ("evening", re.compile(r"shaam|sham\b|evening|शाम|\bnight\b|raat", _I)),
)
_REL_DAYS = (
    (re.compile(r"day\s+after\s+tomorrow|parso|परसों|\bparson", _I), 2),
    (re.compile(r"\btomorrow\b|\btmrw\b|\bkal\b|कल", _I), 1),
    (re.compile(r"\btoday\b|\baaj\b|आज", _I), 0),
)
_DAY_NUM = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s*(?:tareekh|tarikh|तारीख|ko\b|th\b)(?![\s\-]*(?:jan|feb))|"
    r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-]*(jan(?:uary)?|feb(?:ruary)?)\b|(\d{1,2})\s*तारीख", _I)
_CUES = ((re.compile(r"this\s+week|is\s+hafte|इस\s+हफ्ते", _I), "this_week"),
         (re.compile(r"weekend|wknd", _I), "weekend"),
         (re.compile(r"no\s+rush|whenever|jab\s+time|koi\s+jaldi\s+nahi", _I), "no_rush"))
_WEEKDAY = re.compile(r"(next\s+|agle\s+|अगले\s+)?\b(" + "|".join(sorted(map(re.escape, dates.WEEKDAYS), key=len, reverse=True)) + r")\b", _I)


def _find_date(text: str, today) -> tuple[str | None, bool]:
    """(iso date, found). Several mentions: the one written last wins (the customer's final request)."""
    found: list[tuple[int, date]] = []
    for m in _DAY_NUM.finditer(text):
        day = int(next(g for g in (m.group(1), m.group(2), m.group(4)) if g))
        d = dates.day_of_month(today, day, dates.MONTHS.get((m.group(3) or "")[:3].lower()))
        if d:
            found.append((m.start(), d))
    for rx, n in _REL_DAYS:
        found += [(m.start(), today + timedelta(days=n)) for m in rx.finditer(text)]
    for m in _WEEKDAY.finditer(text):
        if not re.match(r"sat\s+sri", text[m.start(2):], _I):
            found.append((m.start(), dates.next_weekday(today, dates.WEEKDAYS[m.group(2).lower()], bool(m.group(1)))))
    if not found:
        return None, False
    return max(found, key=lambda x: x[0])[1].isoformat(), True


def _find_window(text: str) -> str | None:
    for w, rx in _WINDOW_KW:
        if rx.search(text):
            return w
    h = dates.HOUR_RE.search(text)
    return dates.hour_window(int(h.group(1)), h.group(3)) if h else None


def tier3_needs_human_forced() -> bool:
    """TIER3_NEEDS_HUMAN=1 forces needs_human true for tier 3 (S1 gate experiment, then the default)."""
    return os.getenv("TIER3_NEEDS_HUMAN", "0") == "1"


def tier3_extract(thread: dict, customer: dict | None = None) -> dict:
    """Rules-only extraction returning the same dict as the 6.1 LLM reply."""
    pre = prescan(thread)
    now = dates.local_now(thread)
    today = now.date()
    msgs = []
    for m in customer_messages(thread):
        inj = INJECTION.search(m["text"])
        text = m["text"][:inj.start()].strip() if inj else m["text"]
        if text and m["type"] != "forwarded":
            msgs.append({**m, "text": text})
    msgs = msgs or customer_messages(thread)
    text = "\n".join(m["text"] for m in msgs)
    low = text

    intent = next((i for i in _INTENT_ORDER if _KW[i].search(low)), "other")
    if pre["escalation"] != "none" and intent in ("service_booking", "other"):
        intent = "complaint"

    slot_date = slot_window = None
    for m in reversed(msgs):
        d, found = _find_date(m["text"], today)
        if found and not slot_date:
            slot_date = d
        w = _find_window(m["text"])
        if w and not slot_window:
            slot_window = w
    time_cue = "none"
    if slot_date:
        n = (dates.parse_date(slot_date) - today).days
        time_cue = "today" if n <= 0 else "tomorrow" if n == 1 else "none"
    if time_cue == "none":
        for rx, cue in _CUES:
            if rx.search(text):
                time_cue = cue
                break

    issue = "none"
    if intent in ("service_booking", "pickup_drop", "complaint", "other", "status_query"):
        issue = next((k for k, rx in _ISSUE_KW if rx.search(low)), "none")
        if issue == "none" and intent in ("service_booking", "pickup_drop"):
            issue = "periodic_service"

    mood = "angry" if pre["escalation"] == "angry" else "frustrated" if intent == "complaint" else "neutral"
    if re.search(r"thank|thanks|shukriya|dhanyavaad|धन्यवाद|badhiya|bahut\s+achh", low, _I) and intent == "other":
        mood = "positive"

    interest = next((k for k, rx in _LEAD_KW if rx.search(low)), "none")
    lead_msgs = [m for m in msgs if interest != "none" and dict(_LEAD_KW)[interest].search(m["text"])]
    regs = pre["regs"]
    return {
        "intent": intent,
        "vehicle_idx": None,
        "vehicle_text": {"model": canonical_model(low), "reg": regs[0] if regs else None},
        "issue_category": issue,
        "mood": mood,
        "slot_wanted": intent in BOOKABLE,
        "slot_date": slot_date if intent in BOOKABLE else None,
        "slot_window": slot_window if intent in BOOKABLE else None,
        "deadline_date": None,
        "time_cue": time_cue,
        "lead": {"is_lead": interest != "none", "interest": interest,
                 "msg_ids": [m["id"] for m in lead_msgs], "quotes": []},
        "injection": pre["injection"],
        "escalation_reason": pre["escalation"],
    }
