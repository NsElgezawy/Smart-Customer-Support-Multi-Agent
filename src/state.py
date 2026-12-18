"""Shared state and the small schemas used by System Integration (phase 4)."""
from __future__ import annotations

from typing import Any, Literal, TypedDict

PipelineStatus = Literal["success", "handoff", "blocked", "invalid_input", "error"]
ValidationAction = Literal["send", "send_and_handoff", "block_and_handoff"]


class Analysis(TypedDict, total=False):
    language: Literal["en", "ar"]
    intent: str
    secondary_intents: list[str]
    injection_attempt: bool
    demands_guarantee: bool
    escalation_signals: list[str]
    missing_information: list[str]


class CustomerContext(TypedDict, total=False):
    lookup_status: Literal["found", "not_found", "ambiguous", "mismatch", "no_identifier"]
    data_available: bool
    order: dict[str, Any] | None
    facts: dict[str, Any] | None
    status_message: str


class PolicyEvidence(TypedDict, total=False):
    passages: list[dict[str, Any]]
    status: Literal["sufficient", "partial", "insufficient"]
    retriever: str
    notes: list[str]


class Resolution(TypedDict, total=False):
    decision: str
    escalate: bool
    escalation_reason: str | None
    missing_info: list[str]
    sources: list[dict[str, Any]]
    draft: str


class Validation(TypedDict, total=False):
    passed: bool
    verified: bool
    action: ValidationAction
    needs_human: bool
    requires_human_approval: bool
    issues: list[dict[str, Any]]
    final_response: str
    flagged_draft: str | None
    checks_run: list[str]


class AgentState(TypedDict, total=False):
    # Input (IDs are optional).
    complaint: str
    order_id: str | None
    customer_id: str | None

    # Outputs from the five existing agents, in execution order.
    analysis: Analysis
    context: CustomerContext
    evidence: PolicyEvidence
    resolution: Resolution
    validation: Validation

    # Fields owned by the integration layer and used by the UI.
    valid: bool
    status: PipelineStatus
    action: ValidationAction | None
    final_response: str
    needs_human: bool
    requires_human_approval: bool
    error: str | None
    routing_reason: str | None
    completed_agents: list[str]
