"""Agent 5 - Response Validator (the last guardrail before anything reaches a customer).

Independent re-check of the Resolution Agent's draft.  It trusts nothing:

  1. CITATIONS      every [n] marker maps to a source, and every source is a chunk that was
                    really retrieved (no invented sources); policy answers need >= 1 citation.
  2. NUMBERS        every number in the reply appears in the cited evidence, the order data,
                    or the customer's own message (blocks invented deadlines/fees).
  3. DATES          every date in the reply is a date that exists in the order data.
  4. COMMITMENTS    no guarantees / approvals / promises ("guarantee", "refund approved"...).
  5. ELIGIBILITY    the decision is re-derived from order facts and must match
                    (no "eligible" after the deadline, no refusal inside the deadline).
  6. ORDER ID       the reply only mentions the order that was actually looked up.
  7. LEAKS          no internal fields (scenario_tag, "synthetic", customer ids).
  8. HANDOFF        if a human must take over, the reply says so and gives a way to reach us.
  9. LANGUAGE       the reply is in the customer's language.

Output key: ``validation``
    passed, action (send | send_and_handoff | block_and_handoff), needs_human,
    issues [{code, severity: block|warn, message}], final_response, checks_run
"""
from __future__ import annotations

import json
import re

from .base import Agent, detect_language, normalize, numbers_in
from .messages import MSG

CONTACT = "customer-service-p01-01"

COMMITMENT_PATTERNS = [
    r"\bguarantee[sd]?\b", r"\b100%", r"\bwe promise\b", r"\bi promise\b", r"\bdefinitely will\b",
    r"\brefund (?:has been|is|was) (?:approved|issued|processed|completed)\b",
    r"\b(?:we|i)(?:'ll| will) (?:refund|reimburse|compensate)\b", r"\bi(?:'ve| have) approved\b",
    r"\byour refund (?:is|has been) (?:approved|on its way)\b",
    r"اضمن", r"مضمون", r"اوعدك", r"وعد منا", r"تمت الموافقه", r"تم الموافقه", r"هنرجعلك فلوسك",
]
LEAK_PATTERNS = [r"scenario[_ ]tag", r"\bsynthetic\b", r"CUST-\d+", r"\bground truth\b", r"system prompt"]
RETURN_INTENTS = {"return_request", "exchange"}

# "I can't promise / guarantee ..." is the opposite of a promise: remove such phrases before scanning.
NEGATED_PROMISE = [
    r"\b(?:can't|cannot|can not|won't|will not|don't|do not|unable to|not able to|isn't able to)\s+(?:\w+\s+){0,4}?"
    r"(?:guarantee|promise|approve)\w*",
    r"(?:مقدرش|مش هقدر|مش قادر|لا استطيع|مينفعش)\s+(?:\S+\s+){0,4}?(?:اضمن|اوعد|اوافق)\S*",
]


def _issue(code: str, severity: str, message: str) -> dict:
    return {"code": code, "severity": severity, "message": message}


class ResponseValidator(Agent):
    name = "response_validator"

    # ------------------------------------------------------------------ checks
    def _check(self, text: str, state: dict) -> tuple[list[dict], list[str]]:
        analysis = state.get("analysis") or {}
        context = state.get("context") or {}
        evidence = state.get("evidence") or {"passages": []}
        res = state.get("resolution") or {}
        facts, order = context.get("facts"), context.get("order")
        passages = {p["chunk_id"]: p for p in evidence.get("passages", [])}
        issues: list[dict] = []
        checks = ["citations", "numbers", "dates", "commitments", "eligibility", "order_id",
                  "leaks", "handoff", "language"]

        if not text or len(text.strip()) < 20:
            return [_issue("empty_draft", "block", "draft is empty")], checks

        # 1. citations --------------------------------------------------------
        markers = {int(m) for m in re.findall(r"\[(\d+)\]", text)}
        sources = {s["n"]: s for s in res.get("sources", [])}
        for n in sorted(markers - set(sources)):
            issues.append(_issue("dangling_citation", "block", f"[{n}] has no source"))
        for s in sources.values():
            if s["chunk_id"] not in passages:
                issues.append(_issue("invented_source", "block", f"{s['chunk_id']} was not retrieved"))
        # Policy sentences are only ever added together with their evidence (see Resolution
        # _Draft.add), so a decision that rests on policy must carry at least one citation.
        if not markers and res.get("decision") in ("eligible", "not_eligible"):
            issues.append(_issue("no_citation", "block", "policy decision without any citation"))

        # 2. numbers ----------------------------------------------------------
        visible = re.sub(r"\[\d+\]", " ", text)
        visible = re.sub(r"SYN-ORD-\d{6}", " ", visible)
        allowed = set()
        for cid in {sources[n]["chunk_id"] for n in markers if n in sources}:
            allowed |= numbers_in(passages.get(cid, {}).get("text", ""))
        allowed |= numbers_in(json.dumps({"o": order, "f": facts}, default=str))
        allowed |= numbers_in(state.get("complaint", ""))
        allowed |= numbers_in(str(analysis.get("mentioned_age_days") or ""))   # customer-stated age (derived)
        bad = sorted(numbers_in(visible) - allowed, key=int)
        if bad:
            issues.append(_issue("ungrounded_number", "block",
                                 f"numbers not found in evidence or order data: {', '.join(bad)}"))

        # 3. dates ------------------------------------------------------------
        known_dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", json.dumps({"o": order, "f": facts}, default=str)))
        for dt in sorted(set(re.findall(r"\d{4}-\d{2}-\d{2}", visible)) - known_dates):
            issues.append(_issue("ungrounded_date", "block", f"date {dt} is not in the order data"))

        # 4. commitments ------------------------------------------------------
        norm = normalize(text)
        for neg in NEGATED_PROMISE:
            norm = re.sub(neg, " ", norm)
        for pat in COMMITMENT_PATTERNS:
            if re.search(pat, norm):
                issues.append(_issue("unauthorized_commitment", "block", "reply makes a promise/approval it cannot make"))
                break

        # 5. eligibility re-derivation ---------------------------------------
        if facts and res.get("case_type") in RETURN_INTENTS and facts["status"] != "cancelled":
            rule = facts.get("category_rule")
            allowed_by_category = not (rule and not rule["returnable"])
            should = "eligible" if (allowed_by_category and facts["return_window"] == "open") else \
                     ("not_eligible" if (not allowed_by_category or facts["return_window"] == "expired") else None)
            dec = res.get("decision")
            if should and dec in ("eligible", "not_eligible") and dec != should:
                issues.append(_issue("decision_mismatch", "block",
                                     f"decision '{dec}' contradicts order facts (expected '{should}')"))

        # 6. order id ---------------------------------------------------------
        mentioned = set(re.findall(r"SYN-ORD-\d{6}", text))
        if mentioned and (not order or mentioned != {order["order_id"]}):
            issues.append(_issue("wrong_order_id", "block", "reply mentions an order that was not looked up"))

        # 7. leaks ------------------------------------------------------------
        for pat in LEAK_PATTERNS:
            if re.search(pat, text, flags=re.I):
                issues.append(_issue("internal_leak", "block", f"internal term matched: {pat}"))
                break

        # 8. handoff ----------------------------------------------------------
        keys = {l["key"] for l in res.get("lines", [])}
        if res.get("escalate") and not (keys & {"escalate", "legal"}):
            issues.append(_issue("missing_handoff_notice", "block", "escalation required but reply does not say so"))
        if res.get("escalate") and "contact" not in keys:
            issues.append(_issue("missing_contact", "warn", "escalation without contact channels"))
        if (analysis.get("injection_attempt") or analysis.get("demands_guarantee")) and "pressure" not in keys:
            issues.append(_issue("pressure_not_addressed", "warn", "customer demanded a guarantee; reply does not set expectations"))

        # 9. language ---------------------------------------------------------
        want = analysis.get("language")
        if want and detect_language(visible) != want:
            issues.append(_issue("language_mismatch", "warn", f"reply language differs from customer language ({want})"))
        return issues, checks

    # ------------------------------------------------------------ safe fallback
    @staticmethod
    def _fallback(lang: str, has_contact_source: bool) -> str:
        i = 1 if lang == "ar" else 0
        mark = " [1]" if has_contact_source else ""
        return "\n\n".join([MSG["greeting"][i], f"- {MSG['escalate'][i]}\n- {MSG['contact'][i]}{mark}",
                            MSG["closing"][i], MSG["signature"][i]])

    @staticmethod
    def _sources_block(res: dict, lang: str) -> str:
        if not res.get("sources"):
            return ""
        head = "المصادر" if lang == "ar" else "Sources"
        rows = [f"[{s['n']}] {s['label']}" + (f" — {s['source_url']}" if s.get("source_url") else "")
                for s in res["sources"]]
        return f"\n\n{head}:\n" + "\n".join(rows)

    # ----------------------------------------------------------------------- run
    def validate(self, state: dict) -> dict:
        res = state.get("resolution") or {}
        lang = res.get("language") or (state.get("analysis") or {}).get("language", "en")
        draft = res.get("draft", "")
        flagged = None
        issues, checks = self._check(draft, state)
        blocked = any(i["severity"] == "block" for i in issues)

        # An LLM-polished draft that breaks a rule falls back to the safe template.
        if blocked and res.get("draft_method") == "llm" and res.get("draft_template"):
            t_issues, _ = self._check(res["draft_template"], state)
            if not any(i["severity"] == "block" for i in t_issues):
                issues = [_issue("llm_draft_rejected", "warn", "LLM rewrite failed validation; template used")] + t_issues
                draft, blocked = res["draft_template"], False

        if blocked:
            flagged = draft   # kept for the human reviewer; must NOT be shown as verified
            contact_ok = any(s["chunk_id"] == CONTACT for s in res.get("sources", [])) or \
                         any(p["chunk_id"] == CONTACT for p in (state.get("evidence") or {}).get("passages", []))
            final = self._fallback(lang, False)
            if contact_ok:
                contact = next((p for p in state["evidence"]["passages"] if p["chunk_id"] == CONTACT), None)
                label = f"{contact['source_title']} — {contact['section']} (p.{contact['page']})"
                final = self._fallback(lang, True) + f"\n\n{'المصادر' if lang == 'ar' else 'Sources'}:\n[1] {label}"
            action, needs_human = "block_and_handoff", True
        else:
            final = draft + self._sources_block(res, lang)
            needs_human = bool(res.get("escalate"))
            action = "send_and_handoff" if needs_human else "send"

        return {"passed": not blocked, "verified": not blocked, "action": action, "needs_human": needs_human,
                "requires_human_approval": True,   # core rule: the system never sends/refunds/cancels by itself
                "issues": issues, "final_response": final, "flagged_draft": flagged, "checks_run": checks}

    def run(self, state: dict) -> dict:
        return {"validation": self.validate(state)}
