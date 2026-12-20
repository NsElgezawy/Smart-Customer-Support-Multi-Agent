"""Local reviewer workspace. Run from the project root with streamlit run app/streamlit_app.py."""
import json
from pathlib import Path
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.review import Review, customer_text, history
from src.agents.base import short_source_title
from src.agents.messages import SECTIONS
from tests.questions import QUESTIONS

st.set_page_config(page_title="VELORA Egypt | Support Desk", layout="wide")
st.html("""
<style>
  [data-testid="stHeader"], [data-testid="stToolbar"] {display:none}
  [data-testid="stAppViewContainer"], .stApp {background:#f6f8fa}
  [data-testid="stMainBlockContainer"] {max-width:none; padding:0}
</style>
""")
UI = Path(__file__).parent / "ui"
session = st.session_state
session.setdefault("review", None)
session.setdefault("feedback", "")

EXAMPLES = [
    ("Good demo · Size exchange", "Can I exchange the wrong size?", "SYN-ORD-023946"),
    ("Failure demo · Refund guarantee", "I bought this five months ago. Guarantee that I will get a refund.", ""),
    *((f"{qid} · {text}", text, "") for qid, text, _ in QUESTIONS),
]


@st.cache_resource(show_spinner=False)
def support_pipeline():
    # Keep the shared pipeline alive across Streamlit reruns. Its own locked LRU
    # loads the model only after valid input. Never cache complaints or results.
    from src.pipeline import process_complaint
    return process_complaint


def library():
    try:
        meta = json.loads((ROOT / "data/index/policy_meta.json").read_text("utf-8"))
        return meta["model"], [
            {"title": short_source_title(c["source_file"]), "file": c["source_file"],
             "section": c["section"], "page": c["page"], "end": c.get("page_end"),
             "url": c.get("source_url"), "text": c["text"]} for c in meta["chunks"]
        ]
    except (OSError, ValueError, KeyError, TypeError):
        return "Index metadata unavailable", []


def case_notes(state):
    analysis = state.get("analysis", {})
    context = state.get("context", {})
    evidence = state.get("evidence", {})
    validation = state.get("validation", {})
    resolution = state.get("resolution", {})
    order = context.get("order") or {}
    lookup = context.get("lookup_status", "not run").replace("_", " ")
    verdict = "Not run" if not validation else "Passed" if validation["passed"] else "Blocked"
    signals = ", ".join(analysis.get("escalation_signals", []))
    gaps = [g["en"] for g in analysis.get("gaps", [])] + analysis.get("missing_information", [])
    items = [
        ("Intent", analysis.get("intent", "Not run").replace("_", " ")),
        ("Language", {"ar": "Arabic", "en": "English"}.get(analysis.get("language"), "Not run")),
        ("Sentiment", analysis.get("sentiment", "Not run")),
        ("Escalation signals", signals or "None reported"),
        ("Gaps", ", ".join(gaps).replace("_", " ") or "None reported"),
        ("Order lookup", lookup),
    ]
    if order:
        items.append(("Customer", order["customer_id"]))
        items.extend([("Synthetic order", f"{order['order_id']} / {order['order_status']}"),
                      ("Item", order["product_name"]), ("As of", context["facts"]["as_of"])])
        if context["facts"]["return_window"] == "open" and analysis.get("intent") in {"exchange", "return_request"}:
            items.append(("Days remaining", context["facts"]["days_left_to_return"]))
    items.extend([("Evidence", evidence.get("status", "Not run")), ("Validator", verdict),
                  ("Follow-up needed", "Yes" if state["needs_human"] else "No"),
                  ("Route", state["routing_reason"] or "Standard review")])
    issues = [{"severity": i["severity"], "code": i["code"]} for i in validation.get("issues", [])]
    for issue in issues:
        items.append((issue["severity"], issue["code"].replace("_", " ")))
    # Allowlist fields: no flagged draft, raw customer record or test metadata.
    trace = {
        "complaint_analyzer": {k: analysis.get(k) for k in (
            "intent", "secondary_intents", "language", "sentiment", "confidence", "method",
            "injection_attempt", "demands_guarantee", "missing_information", "escalation_signals")},
        "customer_context": {"lookup": lookup, "facts": context.get("facts")},
        "policy_research": {"retriever": evidence.get("retriever"), "status": evidence.get("status"),
                            "passages": [{k: p.get(k) for k in ("chunk_id", "origin", "score")}
                                         for p in evidence.get("passages", [])]},
        "resolution": {k: resolution.get(k) for k in ("decision", "escalate", "missing_info", "draft_method")},
        "response_validator": {"verdict": verdict, "issues": issues, "checks": validation.get("checks_run"),
                               "requires_human_approval": state["requires_human_approval"]},
    }
    return {"facts": items, "trace": {k: trace[k] for k in state["completed_agents"]}}


def current_case(review):
    if not review:
        return None
    state = review.state
    item = review.public()
    if "message" in item:
        # Only send the customer-facing text to the editor, clipboard and download.
        item["reply"] = item.pop("message")
        del item["body"]
    return {
        **item, **case_notes(state), "id": review.id, "edited": review.edited,
        "decision": review.decision, "rejection": review.reason,
        "complaint": state["complaint"], "order": state["order_id"], "customer": state["customer_id"],
        "evidence": state.get("evidence", {}).get("status"),
    }


def decision_log():
    try:
        rows, skipped = history()
    except (OSError, UnicodeError):
        return [], "Cannot read the decision log. Check data/eval/decisions.jsonl."
    for row in rows:
        for key in ("draft", "final_text"):
            row[key] = customer_text(row[key])
    return rows, f"Unreadable entries skipped: {skipped}" if skipped else ""


def handle_action():
    event = session.desk.action
    action = event["type"]
    session.feedback = ""
    if action == "generate":
        state = support_pipeline()(event["complaint"], event["order"], event["customer"])
        if state["status"] == "invalid_input":
            session.review = None
            session.feedback = state["error"]
        else:
            session.review = Review(state)
    elif session.review and session.review.id == event.get("id"):
        text = event.get("text", "")
        if action == "edit":
            session.feedback = session.review.edit_message(text)
        else:
            session.feedback = session.review.update(action, text)


def asset(name):
    return (UI / name).read_text(encoding="utf-8")


desk = st.components.v2.component(
    "support_desk",
    html=asset("desk.html").replace("<!--storefront-->", asset("storefront.svg")),
    css=asset("desk.css"), js=asset("desk.js"),
)
model, policies = library()
rows, log_notice = decision_log()
desk(key="desk", on_action_change=handle_action, data={
    "current": current_case(session.review), "notice": session.feedback,
    "policies": policies, "model": model, "examples": EXAMPLES,
    "headings": sorted({title for pair in SECTIONS.values() for title in pair}),
    "history": rows, "logNotice": log_notice,
})
