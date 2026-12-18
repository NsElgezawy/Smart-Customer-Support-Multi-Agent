"""Phase 4: one entry point that integrates the five existing support agents."""
from __future__ import annotations

import logging
from functools import lru_cache
from threading import Lock

from .agents import build_agents, make_llm_from_env
from .agents.guardrails import BudgetedLLM
from .agents.policy_research import default_retriever
from .integration_guardrails import (
    STEPS, check_input, merge_output, route_response, safe_reply,
)
from .state import AgentState

logger = logging.getLogger(__name__)
# The cached agents share an optional LLM budget. Avoid resetting it mid-request.
_run_lock = Lock()


@lru_cache(maxsize=1)
def _get_agents():
    """Production uses strict FAISS; no silent fallback and no repeated model loading."""
    llm = make_llm_from_env()
    budget = BudgetedLLM(llm, max_calls=4) if llm else None
    return build_agents(retriever=default_retriever(strict=True), llm=budget), budget


def _run_pipeline(state: AgentState, agents) -> AgentState:
    """Run in order, merging each agent's output into the shared state."""
    agents = list(agents)
    if len(agents) != len(STEPS):
        raise ValueError("The pipeline requires exactly five agents")

    for (name, key), agent in zip(STEPS, agents):
        if agent.name != name:
            raise ValueError(f"Expected agent: {name}")
        result = agent.run(state)
        merge_output(state, key, result)
        state["completed_agents"].append(name)

    # Resolution and validation handle difficult cases, including missing data.
    # They must still run so their cited draft/fallback is available to a reviewer.
    route_response(state)
    state["valid"] = True
    return state


def process_complaint(
    complaint: str,
    order_id: str | None = None,
    customer_id: str | None = None,
    *,
    agents=None,
) -> AgentState:
    """Return the full state for the UI. Never automatically send or approve anything.

    The original three input parameters are unchanged. The optional agents argument
    allows dependency injection in tests (e.g. use KeywordRetriever explicitly).
    """
    state: AgentState = {
        "valid": False,
        "status": "invalid_input",
        "action": None,
        "final_response": "",
        "needs_human": False,
        "requires_human_approval": True,
        "error": None,
        "routing_reason": None,
        "completed_agents": [],
    }
    ok, error = check_input(complaint, order_id, customer_id)
    if not ok:
        state["error"] = error
        return state

    state.update(complaint=complaint.strip(),
                 order_id=(order_id or "").strip() or None,
                 customer_id=(customer_id or "").strip() or None)
    try:
        if agents is not None:
            return _run_pipeline(state, agents)
        with _run_lock:
            built_agents, budget = _get_agents()
            if budget:
                budget.reset()
            return _run_pipeline(state, built_agents)
    except Exception as exc:
        # Do not expose internal exceptions, customer details or unvalidated drafts.
        logger.error("Support pipeline failed (%s); completed stages: %s",
                     type(exc).__name__, state["completed_agents"])
        # Discard any partially produced validation. The safe reply is the only output.
        state.pop("validation", None)
        state.update(valid=False, status="error", action="block_and_handoff",
                     error="The support system could not complete the request. "
                           "Check the index, model and local data, then try again.",
                     needs_human=True, routing_reason="Pipeline error",
                     final_response=safe_reply(state["complaint"]))
        return state
