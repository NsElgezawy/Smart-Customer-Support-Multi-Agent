"""Agent layer (Phase 3): five agents that share one ``state`` dict.

    state = {"complaint": "...", "order_id": None, "customer_id": None}
    for agent in build_agents():
        state.update(agent(state))
    print(state["validation"]["final_response"])
"""
from .base import Agent, make_llm_from_env
from .complaint_analyzer import ComplaintAnalyzer
from .customer_context import CustomerContextAgent
from .policy_research import PolicyResearchAgent
from .resolution import ResolutionAgent
from .response_validator import ResponseValidator

AGENT_ORDER = ("complaint_analyzer", "customer_context", "policy_research", "resolution", "response_validator")


def build_agents(retriever=None, llm=None, csv_path=None):
    """The five agents in execution order (the pipeline owner may wire them differently)."""
    return [ComplaintAnalyzer(llm=llm), CustomerContextAgent(csv_path=csv_path),
            PolicyResearchAgent(retriever=retriever), ResolutionAgent(llm=llm), ResponseValidator()]


def run_agents(complaint: str, order_id: str | None = None, customer_id: str | None = None,
               agents=None, **build_kwargs) -> dict:
    """Convenience sequential runner (used by the demo and the tests)."""
    state = {"complaint": complaint, "order_id": order_id, "customer_id": customer_id}
    for agent in agents or build_agents(**build_kwargs):
        state.update(agent(state))
    return state
