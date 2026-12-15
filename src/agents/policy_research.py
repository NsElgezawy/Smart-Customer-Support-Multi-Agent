"""Agent 3 - Policy Research Agent.

Collects the official policy passages (with citations) needed for this complaint.

Strategy (hybrid, so important rules are never missed):
  1. INTENT MAP   - for each intent a fixed list of chunks that always matter
                    (e.g. return -> "CONDITIONS TO COMPLETE A RETURN", "REFUND OF AN ONLINE PURCHASE").
  2. CONTEXT      - extra chunks triggered by the order (special-category item, in-store
                    purchase, split shipment ...).
  3. SEMANTIC     - top-k results from the real retriever (bge-m3 + FAISS) for the
                    complaint text and for intent-specific queries.

The retriever has no "not found" cut-off (README, Limitations), so this agent decides
``status`` itself:  sufficient | partial | insufficient.

Output key: ``evidence``
    passages : [{chunk_id, text, source_file, source_title, page, page_end, section,
                 source_url, score, origin}]
    status, queries, retriever, notes
"""
from __future__ import annotations

import warnings

from .base import Agent, short_source_title
from .keyword_retriever import KeywordRetriever, _stem, tokenize

MAX_PASSAGES = 10
SEMANTIC_K = 4

CONTACT = "customer-service-p01-01"

INTENT_MUST_CHUNKS: dict[str, list[str]] = {
    "return_request": ["how-to-return-p01-02", "how-to-return-p02-03", "how-to-return-p02-04",
                       "refunds-p01-03", "refunds-p01-02"],
    "refund_status": ["refunds-p01-03", "zara-egypt-faq-p04-q06"],
    "exchange": ["how-to-exchange-p01-01", "how-to-exchange-p01-02", "how-to-exchange-p02-03"],
    "delayed_order": ["zara-egypt-faq-p06-q17", "order-status-p01-01", "issues-with-my-order-p01-01",
                      "zara-egypt-faq-p07-q18", CONTACT],
    "delivered_not_received": ["zara-egypt-faq-p07-q18", "issues-with-my-order-p01-01", CONTACT],
    "damaged_defective": ["items-warranty-p01-01", "issues-with-my-order-p01-01", "how-to-return-p01-02", CONTACT],
    "wrong_missing_item": ["zara-egypt-faq-p07-q20", "issues-with-my-order-p01-01", "how-to-exchange-p01-02", CONTACT],
    "cancel_order": ["change-or-cancel-an-online-order-p01-02", "how-to-return-p01-02", CONTACT],
    "change_order": ["change-or-cancel-an-online-order-p01-03", "change-or-cancel-an-online-order-p01-04",
                     "zara-egypt-faq-p05-q10"],
    "shipping_fees": ["shipping-methods-times-and-costs-p02-03", "shipping-methods-times-and-costs-p02-04",
                      "shipping-methods-times-and-costs-p01-02"],
    "payment": ["payment-methods-p01-02", "payment-methods-p01-01", "zara-egypt-faq-p08-q21"],
    "general_info": [],
}

INTENT_QUERIES: dict[str, list[str]] = {
    "return_request": ["conditions to complete a return deadline original condition",
                       "refund of an online purchase refund method"],
    "refund_status": ["when will I receive my refund after return"],
    "exchange": ["conditions for making an exchange deadline"],
    "delayed_order": ["order delayed estimated delivery date", "order status tracking"],
    "delivered_not_received": ["order shows delivered but not received contact carrier"],
    "damaged_defective": ["faulty or damaged item warranty"],
    "wrong_missing_item": ["received wrong item or missing items in order"],
    "cancel_order": ["can you cancel your order"],
    "change_order": ["change delivery address or items of an order"],
    "shipping_fees": ["shipping cost home delivery drop point free shipping"],
    "payment": ["payment methods cash on delivery fee"],
    "general_info": [],
}

RETURN_LIKE = {"return_request", "exchange", "damaged_defective", "wrong_missing_item", "refund_status"}


def default_retriever(strict: bool = False):
    """Real retriever (bge-m3 + FAISS). If it cannot be loaded: raise when ``strict``,
    otherwise warn loudly and use the keyword fallback (evidence["retriever"] records which one ran)."""
    try:
        from src.retrieval.retriever import PolicyRetriever
        return PolicyRetriever()
    except Exception as exc:  # missing faiss / model / index / blocked DLL ...
        if strict:
            raise RuntimeError(f"PolicyRetriever could not be loaded ({type(exc).__name__}: {exc}). "
                               "Build the index first: python -m src.retrieval.build_index") from exc
        warnings.warn(f"PolicyRetriever unavailable ({type(exc).__name__}: {exc}); using the keyword fallback",
                      RuntimeWarning, stacklevel=2)
        return KeywordRetriever()


class PolicyResearchAgent(Agent):
    name = "policy_research"

    def __init__(self, retriever=None):
        self._retriever = retriever

    @property
    def retriever(self):
        if self._retriever is None:
            self._retriever = default_retriever()
        return self._retriever

    # ------------------------------------------------------------------ helpers
    def _chunk(self, chunk_id: str) -> dict | None:
        for c in self.retriever.chunks:
            if c["chunk_id"] == chunk_id:
                return c
        return None

    @staticmethod
    def _passage(chunk: dict, origin: str, score: float | None = None) -> dict:
        return {
            "chunk_id": chunk["chunk_id"], "text": chunk["text"],
            "source_file": chunk["source_file"], "source_title": short_source_title(chunk["source_file"]),
            "page": chunk.get("page"), "page_end": chunk.get("page_end"),
            "section": chunk.get("section"), "source_url": chunk.get("source_url"),
            "score": score, "origin": origin,
        }

    def _context_chunks(self, intent: str, facts: dict | None, analysis: dict | None = None) -> list[str]:
        extra: list[str] = []
        # "The address is not in the documents" points to the store finder: always provide that passage
        # instead of hoping the semantic search ranks it in its top-k.
        if any(g.get("id") == "store_address" for g in (analysis or {}).get("gaps", [])):
            extra.append("how-to-return-p02-03")
        if not facts:
            return extra
        if intent in RETURN_LIKE and facts.get("category_rule"):
            extra.append("special-return-conditions-p01-01")
        if intent in ("return_request", "refund_status") and facts["channel"] == "in_store":
            extra += ["how-to-return-p02-03", "refunds-p01-02"]
        if facts.get("is_split_shipment") and intent in ("delayed_order", "delivered_not_received", "wrong_missing_item"):
            extra += ["orders-in-several-shipments-p01-01", "zara-egypt-faq-p07-q19"]
        if intent in ("delayed_order", "delivered_not_received") and facts["channel"] == "online":
            extra.append("shipping-methods-times-and-costs-p01-01")
        return extra

    # ---------------------------------------------------------------------- main
    def research(self, complaint: str, analysis: dict, context: dict | None = None) -> dict:
        intent = analysis.get("intent", "general_info")
        facts = (context or {}).get("facts")
        notes: list[str] = []
        passages: dict[str, dict] = {}

        wanted = list(INTENT_MUST_CHUNKS.get(intent, []))
        if intent == "damaged_defective" and ("return_request" in analysis.get("secondary_intents", [])
                                              or analysis.get("asks_refund_process")):
            wanted += INTENT_MUST_CHUNKS["return_request"]      # customer also asks how the refund works
        for cid in dict.fromkeys(wanted):
            chunk = self._chunk(cid)
            if chunk:
                passages.setdefault(cid, self._passage(chunk, "intent_map"))
            else:
                notes.append(f"expected chunk missing from index: {cid}")
        for cid in self._context_chunks(intent, facts, analysis):
            chunk = self._chunk(cid)
            if chunk:
                passages.setdefault(cid, self._passage(chunk, "context"))

        # contact channels are always available, so a hand-off can tell the customer how to reach us
        contact = self._chunk(CONTACT)
        if contact:
            passages.setdefault(CONTACT, self._passage(contact, "context"))

        queries = [q for q in [complaint.strip()] + INTENT_QUERIES.get(intent, []) if q]
        semantic: list[dict] = []
        for q in queries:
            try:
                semantic += self.retriever.search(q, k=SEMANTIC_K)
            except Exception as exc:  # retrieval must never crash the pipeline
                notes.append(f"retrieval error: {type(exc).__name__}")
        semantic.sort(key=lambda r: r["score"] or 0, reverse=True)
        top_text = " ".join(r["text"] for r in semantic[:3])
        for r in semantic:
            if len(passages) >= MAX_PASSAGES:
                break
            if r["chunk_id"] not in passages:
                passages[r["chunk_id"]] = self._passage(r, "semantic", r["score"])
        # keep the passages the mapping selected (they have no score) first
        ordered = sorted(passages.values(), key=lambda p: {"intent_map": 0, "context": 1, "semantic": 2}[p["origin"]])
        ordered = ordered[:MAX_PASSAGES]
        # the real retriever also reports a score for map chunks that it found
        for p in ordered:
            if p["score"] is None:
                match = next((r for r in semantic if r["chunk_id"] == p["chunk_id"]), None)
                p["score"] = match["score"] if match else None

        status = self._status(intent, analysis, complaint, top_text, ordered)
        return {"passages": ordered, "status": status, "queries": queries,
                "retriever": type(self.retriever).__name__, "notes": notes}

    @staticmethod
    def _status(intent: str, analysis: dict, complaint: str, top_text: str, passages: list[dict]) -> str:
        if not passages:
            return "insufficient"
        gaps = analysis.get("gaps") or []
        if intent != "general_info":
            has_core = any(p["origin"] == "intent_map" for p in passages)
            if not has_core:
                return "insufficient"
            return "partial" if gaps else "sufficient"
        # general question: the retriever always returns something, so check that the
        # passages really talk about what was asked (lexical coverage of the question).
        if gaps:
            return "insufficient"
        q = {_stem(t) for t in tokenize(complaint)}
        if not q:               # e.g. Arabic text: cannot check lexically -> do not auto-answer
            return "insufficient"
        have = {_stem(t) for t in tokenize(top_text)}
        coverage = len(q & have) / len(q)
        return "sufficient" if coverage >= 0.6 else ("partial" if coverage >= 0.35 else "insufficient")

    def run(self, state: dict) -> dict:
        evidence = self.research(state.get("complaint", ""), state.get("analysis", {}), state.get("context"))
        return {"evidence": evidence}
