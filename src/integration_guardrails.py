"""Pipeline-level checks. The original agent guardrails remain unchanged."""
from .agents.guardrails import validate_input
from .state import AgentState

# The only top-level key that each agent is allowed to return.
STEPS = (
    ("complaint_analyzer", "analysis"),
    ("customer_context", "context"),
    ("policy_research", "evidence"),
    ("resolution", "resolution"),
    ("response_validator", "validation"),
)


def check_input(complaint, order_id=None, customer_id=None):
    """Validate types before calling the existing input-format guardrail."""
    if not isinstance(complaint, str):
        return False, "Please describe your complaint."
    if any(value is not None and not isinstance(value, str)
           for value in (order_id, customer_id)):
        return False, "Order ID and customer ID must be text."
    return validate_input(complaint, (order_id or "").strip() or None,
                          (customer_id or "").strip() or None)


def merge_output(state: AgentState, key: str, result: dict) -> None:
    """Check the hand-off contract before updating the shared dictionary."""
    if not isinstance(result, dict) or set(result) != {key}:
        raise ValueError(f"Expected only the '{key}' output")
    value = result[key]
    if not isinstance(value, dict):
        raise ValueError(f"Invalid '{key}' output")

    # Only check fields that the integration layer depends on.
    if key == "analysis":
        ok = value.get("language") in ("en", "ar") and bool(value.get("intent"))
    elif key == "context":
        ok = value.get("lookup_status") in (
            "found", "not_found", "ambiguous", "mismatch", "no_identifier")
    elif key == "evidence":
        ok = (value.get("status") in ("sufficient", "partial", "insufficient")
              and isinstance(value.get("passages"), list))
    elif key == "resolution":
        ok = (isinstance(value.get("escalate"), bool)
              and isinstance(value.get("draft"), str)
              and isinstance(value.get("decision"), str))
    else:
        ok = (value.get("action") in ("send", "send_and_handoff", "block_and_handoff")
              and isinstance(value.get("passed"), bool)
              and isinstance(value.get("verified"), bool)
              and isinstance(value.get("needs_human"), bool)
              and value.get("requires_human_approval") is True
              and isinstance(value.get("issues"), list)
              and isinstance(value.get("final_response"), str)
              and bool(value["final_response"].strip()))
    if not ok:
        raise ValueError(f"Invalid '{key}' schema")
    state.update(result)


def safe_reply(complaint: str, lang: str | None = None) -> str:
    if lang == "ar" or (lang is None and any("\u0600" <= ch <= "\u06ff" for ch in complaint)):
        return "نعتذر، لا يمكن تأكيد حل هذه الشكوى حاليًا. يرجى مراجعتها مع أحد موظفي خدمة العملاء."
    return "We cannot confirm a resolution at this time. Please have a customer support representative review your case."


def route_response(state: AgentState) -> None:
    """Route only the validator's output. Never send a draft automatically."""
    v = state["validation"]
    action = v["action"]
    reason = None

    # Keep the useful verified answer when the validator already requests handoff.
    if state["evidence"]["status"] != "sufficient" or not state["evidence"]["passages"]:
        reason = "Evidence is partial or insufficient"
    elif state["context"]["lookup_status"] in ("not_found", "ambiguous", "mismatch"):
        reason = "Customer or order details need verification"
    elif state["analysis"].get("injection_attempt") or state["analysis"].get("demands_guarantee"):
        reason = "Policy override or guarantee requested"
    elif state["resolution"]["escalate"] or v["needs_human"]:
        reason = "Human follow-up requested"

    # Inconsistent validator results must never be presented as verified.
    block = (not v["passed"] or not v["verified"]
             or any(isinstance(issue, dict) and issue.get("severity") == "block"
                    for issue in v["issues"]))
    if action == "block_and_handoff":
        # A proper blocked response is already the validator's safe fallback.
        # Replace it if the flags contradict the action or it exposes the rejected draft.
        if v["passed"] or v["verified"] or not v["needs_human"] or (
                v["final_response"] in (v.get("flagged_draft"), state["resolution"]["draft"])):
            block_with_fallback(state, "Inconsistent blocked validator response")
        else:
            state["status"] = "blocked"
            state["routing_reason"] = "Validator blocked the draft"
    elif block:
        block_with_fallback(state, "Validator did not approve the draft")
    elif action == "send_and_handoff" and v["needs_human"]:
        state["status"] = "handoff"
        state["routing_reason"] = reason or "Validator requested human follow-up"
    elif action == "send" and not v["needs_human"] and reason is None:
        state["status"] = "success"
        state["routing_reason"] = None
    else:
        # The agents overlooked a required handoff, or disagree about the route.
        block_with_fallback(state, reason or "Inconsistent validator routing")

    # Keep the old nested validation interface and the simple top-level UI fields aligned.
    state["action"] = v["action"]
    state["final_response"] = v["final_response"]
    state["needs_human"] = v["needs_human"]
    state["requires_human_approval"] = True


def block_with_fallback(state: AgentState, reason: str) -> None:
    v = state["validation"]
    v["flagged_draft"] = v.get("flagged_draft") or state["resolution"]["draft"]
    v["passed"] = v["verified"] = False
    v["action"] = "block_and_handoff"
    v["needs_human"] = True
    v["requires_human_approval"] = True
    v["issues"] = list(v["issues"]) + [
        {"code": "integration_guardrail", "severity": "block", "message": reason}
    ]
    v["final_response"] = safe_reply(state["complaint"], state["analysis"].get("language"))
    state["status"] = "blocked"
    state["routing_reason"] = reason
