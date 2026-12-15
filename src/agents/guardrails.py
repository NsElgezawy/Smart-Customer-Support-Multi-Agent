"""Guardrails that live around the agents (Workflow Step 08 + budget limits).

    from src.agents.guardrails import validate_input, BudgetedLLM
    ok, error = validate_input(complaint, order_id)       # call BEFORE the pipeline; on error don't run agents
    llm = BudgetedLLM(make_llm_from_env(), max_calls=4)   # limits LLM calls per complaint
"""
from __future__ import annotations

import re

from .base import LLM

MAX_COMPLAINT_CHARS = 1500
MIN_COMPLAINT_CHARS = 3
ORDER_ID_RE = re.compile(r"^SYN-ORD-\d{6}$", re.I)
CUSTOMER_ID_RE = re.compile(r"^CUST-\d{4,8}$", re.I)


def validate_input(complaint: str | None, order_id: str | None = None,
                   customer_id: str | None = None) -> tuple[bool, str | None]:
    """(True, None) if the request may enter the pipeline, else (False, message for the user)."""
    text = (complaint or "").strip()
    if len(text) < MIN_COMPLAINT_CHARS or not re.search(r"\w", text):
        return False, "Please describe your complaint."
    if len(text) > MAX_COMPLAINT_CHARS:
        return False, f"The complaint is too long (maximum {MAX_COMPLAINT_CHARS} characters)."
    if order_id and not ORDER_ID_RE.match(order_id.strip()):
        return False, "The order id format is invalid (expected SYN-ORD-xxxxxx)."
    if customer_id and not CUSTOMER_ID_RE.match(customer_id.strip()):
        return False, "The customer id format is invalid (expected CUST-xxxxxxx)."
    return True, None


class BudgetedLLM:
    """Wraps an LLM callable and refuses calls after ``max_calls`` (agents then use their rule-based path)."""

    def __init__(self, llm: LLM | None, max_calls: int = 4):
        self.llm, self.max_calls, self.calls = llm, max_calls, 0

    def __bool__(self) -> bool:
        return self.llm is not None

    def __call__(self, system: str, user: str) -> str:
        if self.llm is None or self.calls >= self.max_calls:
            raise RuntimeError("LLM budget exhausted")
        self.calls += 1
        return self.llm(system, user)

    def reset(self) -> None:
        self.calls = 0
