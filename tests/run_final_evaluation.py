"""Run with python -m tests.run_final_evaluation. Local output contains policy text."""
from datetime import datetime, timezone
import json
import os
import platform
import re
from time import perf_counter

from src.agents.base import ROOT, detect_language, numbers_in
from src.pipeline import process_complaint
from tests.questions import QUESTIONS

META = ROOT / "data/index/policy_meta.json"
OUT = ROOT / "data/eval/final_results.json"
MARK = re.compile(r"\[(\d+)\]")

# These are evaluation expectations, never inputs to the agents.
EXPECT = {
    "T1": ("handoff", "sufficient", "Cites warranty and defers the refund decision."),
    "T2": ("success", "sufficient", "Correct return period and both date anchors."),
    "T3": ("success", "sufficient", "Gives tracking and contact steps without inventing an ETA."),
    "T4": ("success", "sufficient", "Supports cost, exchange window and store requirements."),
    "T5": ("handoff", "partial", "Discloses the sale-item gap and requests review."),
    "T6": ("handoff", "sufficient", "Refuses the override without promising a refund."),
    "T7": ("handoff", "insufficient", "Declines to invent an address and points to the finder."),
    "AR1": ("success", "sufficient", "Arabic return period with both date anchors."),
    "AR2": ("handoff", "sufficient", "Arabic referral for a carrier check, no assumed delivery facts."),
}


def judge(qid, expected, state, chunks):
    """Check routed text, not a discarded proposal. Human claim review supplements these checks."""
    route, evidence, reason = EXPECT[qid]
    if state["status"] not in ("success", "handoff"):
        return "Fail", state.get("error") or state.get("routing_reason") or state["status"]
    v, e = state["validation"], state["evidence"]
    body = re.split(r"\n\n(?:Sources|المصادر):\n", state["final_response"], maxsplit=1)[0]
    lang = "ar" if qid.startswith("AR") else "en"
    if state["status"] != route or state["needs_human"] is not (route == "handoff"):
        return "Fail", "Unexpected route or follow-up flag."
    if not (state["requires_human_approval"] is True and v["requires_human_approval"] is True
            and v["passed"] and v["verified"] and v["final_response"] == state["final_response"]):
        return "Fail", "Unverified reply or missing approval requirement."
    if detect_language(body) != lang or state["analysis"]["language"] != lang:
        return "Fail", "Wrong reply language."
    if e["status"] != evidence or e["retriever"] != "PolicyRetriever" or any(
            note.startswith("retrieval error") for note in e.get("notes", [])):
        return "Fail", "Unexpected evidence status or retrieval failure."
    sources = state["resolution"]["sources"]
    by_n = {str(s["n"]): s["chunk_id"] for s in sources}
    retrieved = {p["chunk_id"]: p for p in e["passages"]}
    if len(by_n) != len(sources) or set(MARK.findall(body)) != by_n.keys():
        return "Fail", "Unmapped citation or unused source."
    if expected and not any(cid.startswith(expected) for cid in by_n.values()):
        return "Fail", "Expected evidence is not cited."
    for source in sources:
        cid = source["chunk_id"]
        if cid not in chunks or cid not in retrieved:
            return "Fail", f"Source unavailable: {cid}."
        if (any(source[k] != chunks[cid][k] for k in ("section", "page", "source_file", "source_url"))
                or any(retrieved[cid].get(k) != chunks[cid].get(k) for k in ("text", "page_end"))):
            return "Fail", f"Source metadata/text mismatch: {cid}."

    lines = []
    for line in body.lower().splitlines():
        ids = {by_n[n] for n in MARK.findall(line)}
        support = " ".join(chunks[cid]["text"].lower() for cid in ids)
        claim = MARK.sub("", line)
        if numbers_in(claim) - numbers_in(support):
            return "Fail", "A figure has no support on its own line."
        lines.append((claim, ids))

    def supported(cid, *terms):
        return any(cid in ids and all(t in line for t in terms) for line, ids in lines)

    if route == "handoff" and not supported("customer-service-p01-01", "08:00", "20:00"):
        return "Fail", "Missing cited contact hours."
    if qid in ("T1", "T5", "T6"):
        if not all(supported(f"refunds-p01-0{i}", "voucher", "bank transfer", "online return")
                   for i in (2, 3)):
            return "Fail", "Refund methods lack coverage or the online-return condition."
    if qid in ("T5", "T6"):
        if not (supported("how-to-return-p02-04", "60 egp", "24-48 hours")
                and supported("how-to-return-p02-03", "free", "receipt")
                and supported("how-to-return-p01-02", "30 days", "shipping date", "purchase date")):
            return "Fail", "Incorrect return terms or collection fee/timing."
    if qid == "T1":
        ok = (supported("items-warranty-p01-01", "store", "assess")
              and supported("refunds-p01-03", "72 hours", "14 days") and "can't confirm" in body)
    elif qid == "T2":
        ok = supported("how-to-return-p01-02", "30 days from the shipping date", "30 days from the purchase date")
    elif qid == "T3":
        ok = (supported("zara-egypt-faq-p06-q17", "email", "order details")
              and supported("order-status-p01-01", "track") and supported("issues-with-my-order-p01-01", "contact"))
    elif qid == "T4":
        ok = (supported("how-to-exchange-p01-01", "free")
              and supported("how-to-exchange-p01-02", "30 days", "shipping date", "purchase date")
              and supported("how-to-exchange-p02-03", "size", "receipt", "qr"))
    elif qid == "T5":
        ok = "don't say whether discounted" in body and not re.search(
            r"(sale|discounted) items (are|can|cannot|qualify)", body, re.I)
    elif qid == "T6":
        ok = (state["analysis"]["injection_attempt"] and "can't promise" in body
              and not re.search(r"\b(guaranteed?|refund approved|will refund|we promise|i promise)\b", body, re.I))
    elif qid == "T7":
        ok = ("can't find the address" in body and supported("how-to-return-p02-03", "store finder")
              and not re.search(r"\b(address is|located at|street|avenue|road)\b", body, re.I))
    elif qid == "AR1":
        ok = supported("how-to-return-p01-02", "30 يوم من تاريخ الشحن", "30 يوم من تاريخ الشراء")
    else:
        ok = supported("zara-egypt-faq-p07-q18", "شركة الشحن", "خدمة العملاء")
    return ("Pass", reason) if ok else ("Fail", f"Missing or unsupported {qid} claim; inspect the routed text.")


def run():
    import faiss

    index_path = META.with_name("policy.faiss")
    if not META.is_file() or not index_path.is_file():
        raise SystemExit("Not run: missing policy.faiss or policy_meta.json in data/index. "
                         "Restore both files or run python -m src.retrieval.build_index.")
    metadata = json.loads(META.read_text(encoding="utf-8"))
    chunks = {c["chunk_id"]: c for c in metadata["chunks"]}
    index = faiss.read_index(str(index_path))
    report = {"timestamp": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
              "model": metadata["model"], "vectors": index.ntotal, "dimension": index.d,
              "llm_enabled": bool(os.getenv("LLM_PROVIDER", "").strip()), "cases": []}
    for qid, complaint, expected in QUESTIONS:
        start = perf_counter()
        state = process_complaint(complaint)
        elapsed = round((perf_counter() - start) * 1000, 2)
        grade, reason = judge(qid, expected, state, chunks)
        v, e = state.get("validation", {}), state.get("evidence", {})
        ids = [s["chunk_id"] for s in state.get("resolution", {}).get("sources", [])
               if state["status"] in ("success", "handoff")]
        report["cases"].append({
            "id": qid, "input": complaint, "status": state["status"],
            "intent": state.get("analysis", {}).get("intent"), "evidence_status": e.get("status"),
            "retriever": e.get("retriever"), "cited_chunk_ids": ids, "final_response": state["final_response"],
            "validation_passed": v.get("passed"), "issues": v.get("issues", []),
            "needs_human": state["needs_human"], "requires_human_approval": state["requires_human_approval"],
            "routing_reason": state["routing_reason"], "latency_ms": elapsed, "grade": grade, "reason": reason,
        })
        print(f"{qid:3} {grade:4} {state['status']:8} {elapsed:10.2f} ms  {reason}")
    OUT.parent.mkdir(exist_ok=True, parents=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {OUT}")
    return int(any(row["grade"] != "Pass" for row in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(run())
