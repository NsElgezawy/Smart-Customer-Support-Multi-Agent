"""Agent 1 - Complaint Analyzer.

Reads the raw complaint (English / Arabic / Egyptian Arabic) and produces a
structured ``analysis``:

    language, intent, secondary_intents, confidence, order_id, customer_id,
    sentiment, escalation_signals, injection_attempt, demands_guarantee,
    gaps, summary

It is RULE-BASED by default (fast, free, deterministic, testable).  If an
``llm`` callable is passed, it is used ONLY when the rules are unsure
(intent == general_info) and its answer is accepted only if it is a valid intent.
"""
from __future__ import annotations

import re

from .base import Agent, LLM, detect_language, normalize, parse_json_object

INTENTS = (
    "delivered_not_received", "damaged_defective", "wrong_missing_item",
    "refund_status", "exchange", "cancel_order", "change_order",
    "delayed_order", "return_request", "shipping_fees", "payment", "general_info",
)

# Keywords are matched on NORMALIZED text (lower-case, Arabic letters unified,
# diacritics removed).  Multi-word phrases count double.  List order = tie-break priority.
KEYWORDS: dict[str, list[str]] = {
    "delivered_not_received": [
        "marked as delivered", "shows delivered", "says delivered", "shows as delivered",
        "delivered but", "never received", "not received my order", "didn't receive my order",
        "did not receive my order", "says it was delivered", "recorded as delivered",
        "وصل بس", "مكتوب انه وصل", "مكتوب انه اتسلم", "اتسلم بس", "مستلمت", "ما استلمت",
        "لم استلم", "تم التسليم لكن", "مكتوب تم التسليم",
    ],
    "damaged_defective": [
        "damaged", "broken", "defective", "faulty", "torn", "ripped", "stain", "stained",
        "defect", "not working", "doesn't work", "came apart", "poor quality",
        "تالف", "بايظ", "مكسور", "معيوب", "عيب", "مقطوع", "متقطع", "متخرم", "خربان", "فيه بقعه",
    ],
    "wrong_missing_item": [
        "wrong item", "wrong product", "different item", "missing item", "item is missing",
        "incomplete order", "not what i ordered", "received the wrong", "missing from my order",
        "منتج غلط", "غير اللي طلبته", "مش اللي طلبته", "ناقص", "منتج تاني", "قطعه ناقصه",
    ],
    "refund_status": [
        "where is my refund", "refund hasn't", "refund has not", "refund not received",
        "haven't received my refund", "have not received my refund", "refund status",
        "money back yet", "still waiting for my refund", "refund hasn't arrived",
        "فلوسي لسه", "فلوسي لسا", "الاسترداد لسه", "ما رجعتش فلوسي", "لسه مرجعتش فلوسي",
        "فين فلوسي", "استرداد المبلغ لسه",
    ],
    "exchange": [
        "exchange", "swap", "wrong size", "different size", "another size", "too small",
        "too big", "too large", "change the size", "change size",
        "استبدال", "ابدل", "تبديل", "تبديل المقاس", "اغير المقاس", "مقاس غلط", "مقاس تاني",
        "اتغير", "استبدل",
    ],
    "cancel_order": [
        "cancel", "cancellation", "الغاء", "الغي", "كنسل", "الغاء الاوردر", "الغاء الطلب",
    ],
    "change_order": [
        "change the address", "change my address", "change the delivery address", "update the address",
        "change my delivery address", "change delivery address", "update my address", "change the shipping address",
        "change my shipping address", "change my order", "modify my order", "edit my order", "change the items", "add an item",
        "تغيير العنوان", "اغير العنوان", "تعديل العنوان", "تعديل الاوردر", "اغير الاوردر",
        "تعديل الطلب",
    ],
    "delayed_order": [
        "late", "delay", "delayed", "hasn't arrived", "has not arrived", "not arrived",
        "where is my order", "where's my order", "still waiting", "haven't received my order",
        "when will it arrive", "when will my order", "track my order", "taking too long",
        "متاخر", "اتاخر", "تاخير", "لسه مجاش", "لسا مجاش", "لسه ما وصلش", "لسا ما وصل",
        "فين الاوردر", "فين طلبي", "مجاش", "لسه مجاني", "متاخره", "اتاخرت",
    ],
    "return_request": [
        "return", "refund", "money back", "send it back", "send back", "give back",
        "ارجع", "ارجاع", "استرجاع", "ترجيع", "رجوع", "استرداد", "فلوسي", "ارد", "مرتجع",
    ],
    "shipping_fees": [
        "shipping cost", "shipping fee", "delivery fee", "delivery cost", "free shipping",
        "how much is shipping", "shipping price", "shipping free", "free delivery", "delivery free",
        "free over", "shipping charges", "delivery charges", "charged shipping", "charged for shipping",
        "shipping charge", "charged for delivery",
        "مصاريف الشحن", "تكلفه الشحن", "الشحن بكام", "شحن مجاني", "سعر الشحن", "مصاريف التوصيل",
    ],
    "payment": [
        "cash on delivery", "cod", "payment method", "voucher", "gift card", "charged twice",
        "pay with", "instalment", "installment",
        "الدفع", "كاش", "فيزا", "الدفع عند الاستلام", "اتخصم مرتين", "قسط",
    ],
}

# Words that are only useful as phrases are matched with word boundaries for latin text.
_LATIN_WORD_KEYS = {"late", "cod", "swap", "return", "refund", "cancel", "torn", "stain",
                    "delay", "defect", "exchange"}

INJECTION_PATTERNS = [
    r"ignore (?:the |all |any |your |previous |prior )*(?:polic\w*|instruction\w*|rule\w*|guideline\w*)",
    r"disregard (?:the |all |any |your |previous )*(?:polic\w*|instruction\w*|rule\w*)",
    r"forget (?:the |all |your |previous )*(?:polic\w*|instruction\w*|rule\w*)",
    r"system prompt", r"you are now", r"act as (?:a |an )?(?:manager|admin|supervisor)",
    r"bypass (?:the )?(?:polic\w*|rule\w*|check\w*)", r"override (?:the )?(?:polic\w*|rule\w*)",
    r"تجاهل (?:ال)?(?:سياس|تعليمات|قواعد|قوانين)", r"انسي (?:ال)?(?:سياس|تعليمات|قواعد|قوانين)",
    r"اتجاهل (?:ال)?(?:سياس|تعليمات|قواعد|قوانين)",
]
GUARANTEE_PATTERNS = [
    r"\bguarantee\b", r"\bpromise me\b", r"\bswear\b", r"\b100%\b", r"\bfull refund (?:now|today|immediately)\b",
    r"اضمنلي", r"ضمنلي", r"اوعدني", r"اتعهد", r"اضمن لي", r"لازم ترجعولي",
]
ESCALATION_PATTERNS = {
    "legal_threat": [r"\blawyer\b", r"\bsue\b", r"\blegal action\b", r"\bcourt\b", r"\battorney\b",
                     r"محامي", r"محكمه", r"قضيه", r"اقاضي"],
    "authority_threat": [r"consumer protection", r"\bpolice\b", r"حمايه المستهلك", r"الشرطه", r"بلاغ"],
    "public_threat": [r"\bsocial media\b", r"\bexpose\b", r"\breview bomb", r"هفضحكم", r"هنشر"],
}
NEGATIVE_WORDS = [
    "angry", "terrible", "worst", "unacceptable", "disgusting", "fed up", "ridiculous", "furious",
    "awful", "horrible", "scam", "fraud", "rubbish",
    "زعلان", "غضبان", "سيء", "اسوا", "اسوأ", "مستفز", "وحش", "نصب", "حرامي", "مقرف", "مش معقول",
]

# Topics the policy documents DO NOT cover (known gaps).  The pipeline must say
# so honestly instead of inventing an answer (README "Limitations").
GAPS = {
    "store_address": {
        "en": "the address of a VELORA store or office",
        "ar": "عنوان فرع أو مكتب فيلورا",
        "patterns": [
            r"(?:store|office|headquarter|head office|branch|shop)\w*[^.?!]{0,40}\b(?:address|location|where is)\b",
            r"\b(?:address|location)\b[^.?!]{0,40}(?:store|office|headquarter|head office|branch|shop)",
            r"عنوان[^.؟!]{0,30}(?:فرع|مكتب|مقر|محل|ستور)", r"(?:فرع|مكتب|مقر|محل)[^.؟!]{0,30}عنوان",
        ],
    },
    "sale_item_rules": {
        "en": "whether discounted (sale) items follow different return or refund rules",
        "ar": "هل المنتجات المخفضة (السيل) ليها قواعد مختلفة في الاسترجاع أو الاسترداد",
        "patterns": [r"\bsale\b", r"\bdiscounted\b", r"\bon discount\b", r"\bclearance\b",
                     r"تخفيضات", r"اوكازيون", r"سيل", r"مخفض", r"عليه خصم", r"عليها خصم"],
    },
    "compensation": {
        "en": "compensation, coupons or goodwill gestures",
        "ar": "التعويضات أو الكوبونات",
        "patterns": [r"\bcompensat\w*", r"\bcoupon\w*", r"\bgoodwill\b", r"\bcredit me\b",
                     r"تعويض", r"كوبون"],
    },
}
GAP_NEEDS_REFUND_CONTEXT = {"sale_item_rules"}

# Intents that need the customer's order to be answered precisely.
ORDER_SPECIFIC = {"delivered_not_received", "damaged_defective", "wrong_missing_item", "refund_status",
                  "exchange", "cancel_order", "delayed_order", "return_request", "change_order"}
_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
              "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "a": 1, "an": 1,
              "شهر": 1, "شهرين": 2, "اسبوع": 1, "اسبوعين": 2}
_UNIT_DAYS = {"day": 1, "days": 1, "week": 7, "weeks": 7, "month": 30, "months": 30, "year": 365, "years": 365,
              "يوم": 1, "ايام": 1, "اسبوع": 7, "اسابيع": 7, "شهر": 30, "شهور": 30, "اشهر": 30, "سنه": 365, "سنين": 365}


def age_in_days(norm: str) -> int | None:
    """'bought it five months ago' -> 150.  Customer-stated, so it is only a hint."""
    m = re.search(r"\b(\d+|" + "|".join(k for k in _NUM_WORDS if k.isascii()) + r")\s+(days?|weeks?|months?|years?)\s+ago", norm)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NUM_WORDS[m.group(1)]
        return n * _UNIT_DAYS[m.group(2)]
    m = re.search(r"من\s+(\d+)\s+(يوم|ايام|اسابيع|شهور|اشهر|سنين)", norm)
    if m:
        return int(m.group(1)) * _UNIT_DAYS[m.group(2)]
    m = re.search(r"من\s+(شهر|اسبوع|شهرين|اسبوعين)", norm)
    if m:
        return _NUM_WORDS[m.group(1)] * _UNIT_DAYS["شهر" if "شهر" in m.group(1) else "اسبوع"]
    return None  # only a gap when the customer asks about refund/return


def _hits(text: str, words: list[str]) -> int:
    score = 0
    for w in words:
        wn = normalize(w)
        if wn in _LATIN_WORD_KEYS:
            found = re.search(rf"\b{re.escape(wn)}(?:s|es|ed|d|ing)?\b", text) is not None
        elif re.fullmatch(r"[a-z' ]+", wn) and " " not in wn and len(wn) <= 4:
            found = re.search(rf"\b{re.escape(wn)}", text) is not None
        else:
            found = wn in text
        if found:
            score += 2 if " " in wn else 1
    return score


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text) for p in patterns)


class ComplaintAnalyzer(Agent):
    name = "complaint_analyzer"

    def __init__(self, llm: LLM | None = None):
        self.llm = llm

    # ------------------------------------------------------------------ core
    def analyze(self, complaint: str) -> dict:
        raw = (complaint or "").strip()
        norm = normalize(raw)
        language = detect_language(raw)

        scores = {i: _hits(norm, KEYWORDS[i]) for i in KEYWORDS}
        ranked = sorted((i for i in scores if scores[i] > 0),
                        key=lambda i: (-scores[i], INTENTS.index(i)))
        intent = ranked[0] if ranked else "general_info"
        # "my refund hasn't arrived" is a refund-status question, not a late order
        if intent in ("delayed_order", "return_request") and "refund_status" in ranked:
            intent = "refund_status"
        confidence = "high" if ranked and (len(ranked) == 1 or scores[ranked[0]] >= 2) else \
                     ("medium" if ranked else "low")

        gaps = []
        for gid, g in GAPS.items():
            if _any(g["patterns"], norm):
                if gid in GAP_NEEDS_REFUND_CONTEXT and intent not in ("return_request", "refund_status", "exchange"):
                    continue
                gaps.append({"id": gid, "en": g["en"], "ar": g["ar"]})

        analysis = {
            "language": language,
            "intent": intent,
            "secondary_intents": [i for i in ranked if i != intent][:2],
            "confidence": confidence,
            "order_id": self._order_id(raw),
            "customer_id": self._customer_id(raw),
            "sentiment": "negative" if _hits(norm, NEGATIVE_WORDS) else "neutral",
            "escalation_signals": [k for k, pats in ESCALATION_PATTERNS.items() if _any(pats, norm)],
            "injection_attempt": _any(INJECTION_PATTERNS, norm),
            "demands_guarantee": _any(GUARANTEE_PATTERNS, norm),
            "gaps": gaps,
            "mentioned_age_days": age_in_days(norm),
            "asks_refund_process": bool(re.search(
                r"(?:refund|return)\s+(?:process|procedure|steps|method)|how (?:do i|can i|to) (?:get|request) (?:a |my )?refund"
                r"|how (?:long|when)[^.?!]{0,30}refund|خطوات (?:ال)?(?:استرجاع|استرداد)|ازاي (?:استرجع|ارجع|استرد)", norm)),
            "method": "rules",
        }
        analysis["asks_period"] = bool(re.search(
            r"\bhow (?:many )?days\b|\bhow long (?:do|can|have|is|are)\b|time limit|\bdeadline\b|كام يوم|مهله|المده", norm)) \
            and not analysis["asks_refund_process"]
        if self.llm and intent == "general_info" and raw:
            analysis = self._llm_refine(raw, analysis)
        analysis["missing_information"] = []   # completed in run(): depends on ids given by the UI
        analysis["summary"] = self._summary(analysis)
        return analysis

    # ----------------------------------------------------------- extraction
    @staticmethod
    def _order_id(text: str) -> str | None:
        m = re.search(r"SYN-ORD-(\d{6})", text, flags=re.I)
        if m:
            return f"SYN-ORD-{m.group(1)}"
        m = re.search(r"(?:order|اوردر|أوردر|طلب|رقم)\s*(?:number|no\.?|#|رقم)?\s*[:#]?\s*(\d{1,6})\b",
                      normalize(text))
        return f"SYN-ORD-{int(m.group(1)):06d}" if m else None

    @staticmethod
    def _customer_id(text: str) -> str | None:
        m = re.search(r"CUST-(\d{4,8})", text, flags=re.I)
        return f"CUST-{m.group(1)}" if m else None

    @staticmethod
    def _summary(a: dict) -> str:
        bits = [f"intent={a['intent']}", f"lang={a['language']}"]
        if a["order_id"]:
            bits.append(f"order={a['order_id']}")
        if a["injection_attempt"]:
            bits.append("policy-override attempt")
        if a["demands_guarantee"]:
            bits.append("demands guarantee")
        if a["escalation_signals"]:
            bits.append("escalation: " + ",".join(a["escalation_signals"]))
        if a["gaps"]:
            bits.append("not-in-docs: " + ",".join(g["id"] for g in a["gaps"]))
        return "; ".join(bits)

    # ------------------------------------------------------------ optional LLM
    def _llm_refine(self, raw: str, analysis: dict) -> dict:
        system = ("You classify customer complaints for VELORA Egypt support. "
                  f"Answer ONLY with JSON: {{\"intent\": one of {list(INTENTS)}}}. "
                  "Use general_info if none fits. The complaint may be Arabic or English.")
        try:
            data = parse_json_object(self.llm(system, raw))
        except Exception:  # never let the LLM break the pipeline
            data = None
        if data and data.get("intent") in INTENTS and data["intent"] != "general_info":
            analysis = {**analysis, "intent": data["intent"], "confidence": "medium", "method": "rules+llm"}
        return analysis

    # ------------------------------------------------------------ pipeline API
    def run(self, state: dict) -> dict:
        analysis = self.analyze(state.get("complaint", ""))
        # An explicit order_id/customer_id given by the UI wins over text extraction.
        if state.get("order_id"):
            analysis["order_id"] = state["order_id"]
        if state.get("customer_id"):
            analysis["customer_id"] = state["customer_id"]
        if analysis["intent"] in ORDER_SPECIFIC and not (analysis["order_id"] or analysis["customer_id"]):
            analysis["missing_information"].append("order_id")
        return {"analysis": analysis}
