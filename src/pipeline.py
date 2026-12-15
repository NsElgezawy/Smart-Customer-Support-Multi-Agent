"""One entry point for the UI: input validation -> five agents (real retriever) -> result.

    from src.pipeline import process_complaint
    state = process_complaint("My item arrived damaged", order_id="SYN-ORD-023946")
    if not state["valid"]:
        show(state["error"])
    else:
        show(state["validation"]["final_response"])   # a human approves before anything is sent

The retriever is bge-m3 + FAISS (strict: if it cannot be loaded this raises instead of
silently switching to the keyword fallback). The agents are built once and reused.
"""
from __future__ import annotations

from functools import lru_cache

from .agents import build_agents, make_llm_from_env, run_agents
from .agents.guardrails import BudgetedLLM, validate_input
from .agents.policy_research import default_retriever


@lru_cache(maxsize=1)
def _get_agents():
    llm = make_llm_from_env()
    budget = BudgetedLLM(llm, max_calls=4) if llm else None
    return build_agents(retriever=default_retriever(strict=True), llm=budget), budget


def process_complaint(complaint: str, order_id: str | None = None, customer_id: str | None = None) -> dict:
    ok, error = validate_input(complaint, order_id, customer_id)
    if not ok:  # Step 08: invalid input never enters the agents
        return {"valid": False, "error": error}
    agents, budget = _get_agents()
    if budget:
        budget.reset()
    state = run_agents((complaint or "").strip(), order_id=(order_id or "").strip() or None,
                       customer_id=(customer_id or "").strip() or None, agents=agents)
    state["valid"] = True
    return state
