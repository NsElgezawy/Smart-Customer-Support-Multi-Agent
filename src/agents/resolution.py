"""Agent 4 - Resolution Agent.

Decides what to tell the customer and writes the draft reply.

Design rule: DECISIONS ARE DETERMINISTIC. Deadlines, eligibility, fees and refund
methods come from (order facts + policy rules), never from free text generation.
An optional LLM may only REPHRASE the already-correct draft, and its rewrite is
rejected if it changes a number, a date or a citation marker.

Every sentence that states a policy rule carries the chunk ids that support it, and
is dropped if that evidence was not retrieved.  The final draft shows them as [1], [2]...

Output key: ``resolution``
    decision        : eligible | not_eligible | info | action_required | needs_info | escalate
    case_type       : the intent that was handled
    escalate        : bool  (a human should take over)
    escalation_reason, missing_info, lines, sources, draft, draft_method, language, notes
"""
from __future__ import annotations

import re

from .base import Agent, ESCALATE_OVERDUE_DAYS, LLM, numbers_in
from .messages import DELIVERY_METHOD_LABEL, MSG, STATUS_LABEL, section_title

CONTACT = "customer-service-p01-01"
RETURN_P = "how-to-return-p01-02"
EXCH_P = "how-to-exchange-p01-02"
SPECIAL = "special-return-conditions-p01-01"
EXCH_INTRO = "how-to-exchange-p01-01"   # the passage that says exchanges are free

CATEGORY_MSG = {
    "mens_underwear": "cat_mens_underwear", "kids_underwear": "cat_kids_underwear",
    "kids_underwear_ok": "cat_kids_underwear_ok", "womens_underwear": "cat_womens_underwear",
    "swimwear": "cat_swimwear", "fragrance": "cat_fragrance", "cosmetics": "cat_cosmetics",
    "accessories": "cat_accessories",
}


class _Draft:
    """Collects sentences (with the chunk ids that justify them) in the customer's language."""

    def __init__(self, lang: str, available: set[str]):
        self.lang, self.available = lang, available
        self.lines: list[dict] = []
        self.dropped: list[str] = []

    def add(self, key: str, cites: tuple[str, ...] | list[str] = (), **kw) -> bool:
        en, ar = MSG[key]
        wanted = list(cites)
        ok = [c for c in wanted if c in self.available]
        if wanted and not ok:           # a policy statement without evidence is not allowed
            self.dropped.append(key)
            return False
        text = (ar if self.lang == "ar" else en).format(**kw)
        self.lines.append({"key": key, "text": text, "cites": ok})
        return True

    def status(self, code: str) -> str:
        en, ar = STATUS_LABEL.get(code, (code, code))
        return ar if self.lang == "ar" else en

    def method(self, name: str) -> str:
        en, ar = DELIVERY_METHOD_LABEL.get(name, (name, name))
        return ar if self.lang == "ar" else en


class ResolutionAgent(Agent):
    name = "resolution"

    def __init__(self, llm: LLM | None = None):
        self.llm = llm

    # ================================================================= main
    def resolve(self, state: dict) -> dict:
        analysis = state.get("analysis") or {}
        context = state.get("context") or {"lookup_status": "no_identifier"}
        evidence = state.get("evidence") or {"passages": [], "status": "insufficient"}
        lang = analysis.get("language", "en")
        intent = analysis.get("intent", "general_info")
        passages = {p["chunk_id"]: p for p in evidence.get("passages", [])}
        d = _Draft(lang, set(passages))
        notes: list[str] = []

        out = {"decision": "info", "escalate": False, "escalation_reason": None, "missing_info": []}
        lookup = context.get("lookup_status", "no_identifier")
        facts, order = context.get("facts"), context.get("order")

        # ---- empathy first (once)
        if intent in ("damaged_defective", "wrong_missing_item") or analysis.get("sentiment") == "negative":
            d.add("sorry")

        # ---- guardrail lines
        if analysis.get("injection_attempt"):
            notes.append("customer tried to override the policy; instruction ignored")
        if analysis.get("injection_attempt") or analysis.get("demands_guarantee"):
            d.add("pressure")
            # Core rule: guarantees / policy overrides are never ours to give -> a human decides.
            out.update(escalate=True, escalation_reason="customer demands a guarantee or tries to override the "
                                                        "policy; human approval required")
        if analysis.get("escalation_signals"):
            d.add("legal")
            out.update(escalate=True, escalation_reason="customer mentioned " + ", ".join(analysis["escalation_signals"]))

        if evidence.get("status") == "insufficient" and intent != "general_info":
            self._escalate(d, out, "no policy evidence found for this topic")
        else:
            self._lookup_lines(d, out, lookup, context, order, facts)
            self._age_hint(d, analysis, facts, intent)
            handler = getattr(self, f"_h_{intent}", self._h_general_info)
            handler(d, out, analysis, facts, order, evidence, lookup)
            self._gap_lines(d, out, analysis, intent)

        if out["escalate"] and not any(l["key"] in ("escalate", "legal") for l in d.lines):
            d.add("escalate")
        if out["escalate"] and not any(l["key"] == "contact" for l in d.lines):
            d.add("contact", [CONTACT])

        if d.dropped:
            notes.append("dropped uncited statements: " + ", ".join(d.dropped))
        return self._assemble(d, out, analysis, intent, passages, notes)

    # ============================================================ shared parts
    def _lookup_lines(self, d, out, lookup, context, order, facts):
        if lookup == "found":
            d.add("order_found", order_id=order["order_id"], product=order["product_name"],
                  status=d.status(order["order_status"]).capitalize())
        elif lookup == "not_found":
            d.add("order_not_found")
            out["missing_info"].append("order_id")
        elif lookup == "mismatch":
            d.add("order_mismatch")
            out["missing_info"].append("order_id")
        elif lookup == "ambiguous":
            d.add("order_ambiguous")
            out["missing_info"].append("order_id")
        # "no_identifier": each handler adds need_order only when it needs the order

    def _age_hint(self, d, analysis, facts, intent):
        """Customer says 'bought it N months ago' but we have no order: warn without deciding."""
        age = analysis.get("mentioned_age_days")
        if facts is None and age and age > 30 and intent in ("return_request", "exchange", "refund_status"):
            d.add("ret_age_hint", [RETURN_P], age_days=age)

    def _need_order(self, d, out):
        d.add("need_order")
        if "order_id" not in out["missing_info"]:
            out["missing_info"].append("order_id")

    def _escalate(self, d, out, reason: str):
        out.update(escalate=True, escalation_reason=out.get("escalation_reason") or reason)
        if not any(l["key"] == "escalate" for l in d.lines):
            d.add("escalate")

    def _gap_lines(self, d, out, analysis, intent):
        for gap in analysis.get("gaps", []):
            if gap["id"] == "store_address":
                d.add("gap_store_address", ["how-to-return-p02-03"])
                self._escalate(d, out, "question not covered by the policy documents (store address)")
            elif gap["id"] == "sale_item_rules":
                d.add("gap_sale_item_rules")
                self._escalate(d, out, "the documents do not cover sale-item refund rules")
            elif gap["id"] == "compensation":
                d.add("gap_compensation")
                self._escalate(d, out, "customer asks for compensation; no policy in the documents")

    @staticmethod
    def _anchor(facts, order):
        return order["shipping_date"] if facts["channel"] == "online" else order["purchase_date"]

    def _category_lines(self, d, out, facts, exchange=False) -> bool:
        """Adds the special-condition sentence. Returns True when the item is NOT returnable."""
        rule = facts.get("category_rule")
        if not rule:
            return False
        d.add(CATEGORY_MSG[rule["code"]], [SPECIAL])
        return not rule["returnable"]

    # ============================================================== handlers
    @staticmethod
    def _brief(analysis) -> bool:
        """The customer only asks about the period, or says the purchase is old: no how-to-return steps."""
        return bool(analysis.get("asks_period")) or (analysis.get("mentioned_age_days") or 0) > 30

    def _return_exchange(self, d, out, facts, order, lookup, exchange: bool, brief: bool = False):
        pol = EXCH_P if exchange else RETURN_P
        cites = [pol, EXCH_INTRO] if exchange else [pol]     # "Exchanges are free" lives in EXCH_INTRO
        kind = "exch" if exchange else "ret"
        if facts is None:
            d.add("exch_general" if exchange else "ret_general", cites)
            d.add("exch_conditions" if exchange else "ret_conditions", [pol])
            if not brief:
                if exchange:
                    d.add("exch_where", ["how-to-exchange-p02-03"])
                else:
                    d.add("ret_store", ["how-to-return-p02-03"])
                    d.add("ret_home", ["how-to-return-p02-04"])
                    d.add("refund_general", ["refunds-p01-03", "refunds-p01-02"])
            if lookup in ("no_identifier",):
                self._need_order(d, out)
            return

        status, window = facts["status"], facts["return_window"]
        if status == "cancelled":
            d.add("ret_cancelled")
            self._escalate(d, out, "cancelled order: refund not covered by the policy documents")
            out["decision"] = "escalate"
            return
        not_returnable = self._category_lines(d, out, facts, exchange)
        if not_returnable:
            out["decision"] = "not_eligible"
            return
        if window == "not_started":
            if exchange:
                d.add("exch_not_started", cites, status=d.status(status))
            else:
                d.add("ret_not_started", cites, status=d.status(status))
            out["decision"] = "info"
            return
        anchor = self._anchor(facts, order)
        if window == "expired":
            days_ago = -facts["days_left_to_return"]
            if exchange:
                d.add("exch_expired", [pol], deadline=facts["return_deadline"], days_ago=days_ago)
            else:
                d.add("ret_expired_online" if facts["channel"] == "online" else "ret_expired_store", [pol],
                      anchor=anchor, deadline=facts["return_deadline"], days_ago=days_ago)
                d.add("ret_warranty_hint", ["items-warranty-p01-01"])
            out["decision"] = "not_eligible"
            return

        # window open
        suffix = "online" if facts["channel"] == "online" else "store"
        if status == "shipped" and not exchange:
            d.add("ret_in_transit", [pol], deadline=facts["return_deadline"], anchor=anchor)
        else:
            d.add(f"{kind}_open_{suffix}", cites, anchor=anchor, deadline=facts["return_deadline"],
                  days_left=facts["days_left_to_return"])
        d.add("exch_conditions" if exchange else "ret_conditions", [pol])
        if exchange:
            d.add("exch_where", ["how-to-exchange-p02-03"])
        else:
            d.add("ret_store", ["how-to-return-p02-03"])
            if facts["channel"] == "online":
                d.add("ret_home", ["how-to-return-p02-04"])
            refund = {"original_payment_method": ("refund_store", "refunds-p01-02"),
                      "voucher_or_bank_transfer": ("refund_cod", "refunds-p01-03"),
                      "original_or_voucher": ("refund_online", "refunds-p01-03")}[facts["refund_method"]]
            d.add(refund[0], [refund[1]])
            if facts["channel"] == "online":
                d.add("refund_timing", ["refunds-p01-03"])
        out["decision"] = "eligible"

    def _h_return_request(self, d, out, analysis, facts, order, evidence, lookup):
        self._return_exchange(d, out, facts, order, lookup, exchange=False, brief=self._brief(analysis))

    def _h_exchange(self, d, out, analysis, facts, order, evidence, lookup):
        self._return_exchange(d, out, facts, order, lookup, exchange=True, brief=self._brief(analysis))

    def _h_refund_status(self, d, out, analysis, facts, order, evidence, lookup):
        if facts and facts["status"] == "cancelled":
            d.add("ret_cancelled")
            self._escalate(d, out, "cancelled order: refund not covered by the policy documents")
            out["decision"] = "escalate"
            return
        d.add("refund_timing", ["refunds-p01-03"])
        d.add("refund_late", ["refunds-p01-03"])
        d.add("refund_confirm", ["zara-egypt-faq-p04-q06"])
        d.add("refund_no_record")
        out["decision"] = "info"
        if lookup == "no_identifier":
            self._need_order(d, out)

    def _h_delayed_order(self, d, out, analysis, facts, order, evidence, lookup):
        if facts is None:
            d.add("del_general", ["zara-egypt-faq-p06-q17", "order-status-p01-01"])
            d.add("del_overdue_contact", ["issues-with-my-order-p01-01"])
            if lookup == "no_identifier":
                self._need_order(d, out)
            return
        state, est = facts["delivery_state"], order["estimated_delivery_date"]
        status = d.status(facts["status"])
        if state.endswith("_overdue"):
            d.add("del_overdue", est=est, days=facts["days_overdue"], status=status)
            d.add("del_overdue_policy", ["zara-egypt-faq-p06-q17", "order-status-p01-01"])
            d.add("del_overdue_contact", ["issues-with-my-order-p01-01"])
            out["decision"] = "action_required"
            if facts["days_overdue"] >= ESCALATE_OVERDUE_DAYS:
                self._escalate(d, out, f"delivery overdue by {facts['days_overdue']} days")
        elif state in ("in_transit_on_time", "not_shipped_on_time"):
            if state == "not_shipped_on_time":
                d.add("del_not_shipped", est=est)
            else:
                d.add("del_on_time", ["order-status-p01-01"], est=est, status=status)
        elif state == "delivered_late":
            d.add("del_late_done", est=est, delivered=order["delivery_date"], days=facts["days_late"])
            d.add("del_overdue_contact", ["issues-with-my-order-p01-01"])
            out["decision"] = "info"
            if facts["days_late"] >= ESCALATE_OVERDUE_DAYS:
                self._escalate(d, out, f"delivered {facts['days_late']} days late")
        elif state == "delivered_on_time":
            d.add("del_done", est=est, delivered=order["delivery_date"])
            d.add("dnr_action", ["zara-egypt-faq-p07-q18"])
        elif state == "in_store":
            d.add("del_instore")
        elif state == "cancelled":
            d.add("del_cancelled")
        if facts["is_split_shipment"] and facts["status"] in ("shipped", "delivered"):
            d.add("del_split", ["orders-in-several-shipments-p01-01"], n=order["shipment_count"])

    def _h_delivered_not_received(self, d, out, analysis, facts, order, evidence, lookup):
        if facts and facts["status"] == "delivered":
            d.add("dnr_record", delivered=order["delivery_date"])
            if facts["is_split_shipment"]:
                d.add("wm_split", ["zara-egypt-faq-p07-q19"])
        elif facts:
            d.add("dnr_not_delivered", status=d.status(facts["status"]))
            return self._h_delayed_order(d, out, analysis, facts, order, evidence, lookup)
        d.add("dnr_action", ["zara-egypt-faq-p07-q18"])
        if facts is None and lookup == "no_identifier":
            self._need_order(d, out)
        out["decision"] = "action_required"
        self._escalate(d, out, "delivered-but-not-received needs a carrier check by a person")

    def _h_damaged_defective(self, d, out, analysis, facts, order, evidence, lookup):
        d.add("dmg_policy", ["items-warranty-p01-01"])
        if facts and facts["status"] in ("delivered", "completed") and facts["return_window"] in ("open", "expired"):
            if facts["return_window"] == "open":
                d.add("dmg_window_open", [RETURN_P], deadline=facts["return_deadline"], days_left=facts["days_left_to_return"])
            else:
                d.add("dmg_window_expired", [RETURN_P], deadline=facts["return_deadline"])
        if "return_request" in analysis.get("secondary_intents", []) or analysis.get("asks_refund_process"):
            self._refund_process(d, facts)
        d.add("dmg_no_promise")
        out["decision"] = "action_required"
        self._escalate(d, out, "damaged/faulty item needs human review")
        if facts is None and lookup == "no_identifier":
            self._need_order(d, out)

    def _refund_process(self, d, facts):
        """How a refund works (method + timing + where to return). Informational; never a promise."""
        method = {"original_payment_method": ("refund_store", ["refunds-p01-02"]),
                  "voucher_or_bank_transfer": ("refund_cod", ["refunds-p01-03"]),
                  "original_or_voucher": ("refund_online", ["refunds-p01-03"])}.get(
                      facts["refund_method"] if facts else None,
                      ("refund_general", ["refunds-p01-03", "refunds-p01-02"]))
        d.add("ret_store", ["how-to-return-p02-03"])
        d.add(*method)
        if not facts or facts["channel"] == "online":
            d.add("refund_timing", ["refunds-p01-03"])

    def _h_wrong_missing_item(self, d, out, analysis, facts, order, evidence, lookup):
        d.add("wm_policy", ["zara-egypt-faq-p07-q20", "issues-with-my-order-p01-01"])
        if facts and facts["is_split_shipment"]:
            d.add("wm_split", ["zara-egypt-faq-p07-q19"])
        d.add("dmg_no_promise")
        out["decision"] = "action_required"
        self._escalate(d, out, "wrong/missing item needs human review")
        if facts is None and lookup == "no_identifier":
            self._need_order(d, out)

    def _h_cancel_order(self, d, out, analysis, facts, order, evidence, lookup):
        cp = "change-or-cancel-an-online-order-p01-02"
        if facts is None:
            d.add("cancel_general", [cp])
            if lookup == "no_identifier":
                self._need_order(d, out)
            return
        status = facts["status"]
        if status == "cancelled":
            d.add("cancel_done")
        elif status == "processing":
            d.add("cancel_processing", [cp])
            out["decision"] = "action_required"
        elif status == "shipped":
            d.add("cancel_shipped", [cp], status=d.status(status))
            if facts["return_window"] == "open":
                d.add("ret_in_transit", [RETURN_P], deadline=facts["return_deadline"], anchor=order["shipping_date"])
            out["decision"] = "info"
        else:  # delivered / completed
            d.add("cancel_delivered", [cp])
            self._return_exchange(d, out, facts, order, lookup, exchange=False)

    def _h_change_order(self, d, out, analysis, facts, order, evidence, lookup):
        cp3, cp4 = "change-or-cancel-an-online-order-p01-03", "change-or-cancel-an-online-order-p01-04"
        d.add("chg_address", [cp3])
        if facts and facts["delivery_method"] != "Home Delivery":
            d.add("chg_not_home", [cp3], method=d.method(facts["delivery_method"]))
        elif facts and facts["status"] != "processing":
            d.add("chg_status", [cp3], status=d.status(facts["status"]))
        d.add("chg_items", [cp4])
        d.add("chg_method", ["zara-egypt-faq-p05-q10"])
        if facts is None and lookup == "no_identifier":
            self._need_order(d, out)

    def _h_shipping_fees(self, d, out, analysis, facts, order, evidence, lookup):
        d.add("fees", ["shipping-methods-times-and-costs-p02-03", "shipping-methods-times-and-costs-p02-04",
                       "shipping-methods-times-and-costs-p01-02"])
        if facts:
            d.add("fees_order", fee=order["shipping_fee_egp"], method=d.method(order["delivery_method"]))
            if order["cod_fee_egp"]:
                d.add("fees_order_cod", ["payment-methods-p01-02"], cod=order["cod_fee_egp"])

    def _h_payment(self, d, out, analysis, facts, order, evidence, lookup):
        d.add("pay_cod", ["payment-methods-p01-02"])
        d.add("pay_charge", ["zara-egypt-faq-p08-q21"])
        if facts and order["cod_fee_egp"]:
            d.add("fees_order_cod", ["payment-methods-p01-02"], cod=order["cod_fee_egp"])

    def _h_general_info(self, d, out, analysis, facts, order, evidence, lookup):
        status = evidence.get("status")
        has_gap = bool(analysis.get("gaps"))
        passages = evidence.get("passages", [])
        if status == "insufficient" or not passages:
            if not has_gap:
                d.add("no_evidence")
            self._escalate(d, out, "question not answered by the policy documents")
            out["decision"] = "escalate"
            return
        d.add("gen_intro")
        for p in passages[:2]:
            body = " ".join(p["text"].split("\n\n", 1)[-1].split())
            excerpt = body if len(body) <= 320 else body[:320].rsplit(" ", 1)[0] + "…"
            d.add("gen_item", [p["chunk_id"]], section=p["section"], excerpt=excerpt)
        if status == "partial":
            d.add("gen_partial")
            self._escalate(d, out, "retrieved passages may not fully answer the question")

    # ============================================================== assembly
    def _assemble(self, d, out, analysis, intent, passages, notes) -> dict:
        lang = d.lang
        numbering: dict[str, int] = {}
        for line in d.lines:
            for cid in line["cites"]:
                numbering.setdefault(cid, len(numbering) + 1)
        sources = []
        for cid, n in numbering.items():
            p = passages[cid]
            end = p.get("page_end")
            pages = f"p.{p['page']}" if not end or end == p["page"] else f"p.{p['page']}–{end}"
            sources.append({"n": n, "chunk_id": cid, "source_file": p["source_file"],
                            "label": (f"{p['source_title']} ({pages})" if p["section"] == p["source_title"]
                                      else f"{p['source_title']} — {p['section']} ({pages})"),
                            "page": p["page"], "section": p["section"], "source_url": p["source_url"]})
        i = 1 if lang == "ar" else 0
        greeting = "exchange_greeting" if intent == "exchange" else "greeting"
        parts = [MSG[greeting][i]]
        previous = ""
        for line in d.lines:
            heading = section_title(line["key"], lang)
            if heading and heading != previous:
                parts.append(heading)
            previous = heading
            marks = "".join(f" [{numbering[c]}]" for c in line["cites"])
            # Keep citations on each policy line for validation and evidence review.
            parts.append("\n".join(text + marks for text in line["text"].splitlines()))
        parts.extend([MSG["closing"][i], MSG["signature"][i]])
        template = "\n\n".join(parts)

        draft, method = template, "template"
        if self.llm:
            rewritten = self._llm_rewrite(template, lang)
            if rewritten:
                draft, method = rewritten, "llm"
        return {"decision": out["decision"], "case_type": intent,
                "recommendation": self._recommendation(out, intent, analysis), "escalate": out["escalate"],
                "escalation_reason": out["escalation_reason"], "missing_info": out["missing_info"],
                "lines": d.lines, "sources": sources, "draft": draft, "draft_template": template,
                "draft_method": method, "language": lang, "notes": notes}

    @staticmethod
    def _recommendation(out: dict, intent: str, analysis: dict) -> dict:
        """Short internal note for the human reviewer (English). The system never acts by itself."""
        action = {"eligible": "Approve the return/exchange under policy (after human review).",
                  "not_eligible": "Politely decline under policy; no exception is documented.",
                  "action_required": "Follow up with the customer / carrier as described in the draft.",
                  "info": "Send the informational reply; ask for the order id if missing.",
                  "needs_info": "Ask the customer for the missing information.",
                  "escalate": "Handle manually: the documents do not settle this case."}[out["decision"]]
        return {"suggested_action": action, "needs_human_decision": True, "case_type": intent,
                "reason": out["escalation_reason"], "missing_info": list(out["missing_info"])}

    def _llm_rewrite(self, template: str, lang: str) -> str | None:
        system = ("You polish customer-support replies. Rewrite the reply to sound warm and natural in "
                  f"{'Egyptian-friendly Arabic' if lang == 'ar' else 'English'}. Keep EVERY fact, number, date, "
                  "order id and [n] citation marker exactly as written. Do not add facts, promises, guarantees or "
                  "numbers. Keep it short. Return only the reply text.")
        try:
            text = (self.llm(system, template) or "").strip()
        except Exception:
            return None
        if not text:
            return None
        same_numbers = numbers_in(text) <= numbers_in(template)
        same_markers = set(re.findall(r"\[(\d+)\]", text)) == set(re.findall(r"\[(\d+)\]", template))
        return text if (same_numbers and same_markers) else None

    # ------------------------------------------------------------ pipeline API
    def run(self, state: dict) -> dict:
        return {"resolution": self.resolve(state)}
