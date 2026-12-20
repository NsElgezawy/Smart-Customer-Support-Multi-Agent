import json

import pytest

from src.agents import build_agents
from src.agents.keyword_retriever import KeywordRetriever
from src.pipeline import process_complaint
from app.review import Review, history


@pytest.fixture(autouse=True)
def decision_log(tmp_path, monkeypatch):
    path = tmp_path / "decisions.jsonl"
    monkeypatch.setattr("app.review.LOG", path)
    return path


@pytest.fixture(scope="module")
def agents():
    return build_agents(retriever=KeywordRetriever())


@pytest.mark.parametrize("status", ["blocked", "error"])
def test_only_safe_fallback_reaches_ui(agents, status):
    state = process_complaint("Can I exchange a shirt?", agents=agents)
    state.update(status=status, final_response="Safe fallback.")
    state["validation"]["flagged_draft"] = "Rejected internal draft."
    review = Review(state)
    public = review.public()
    assert public["reply"] == "Safe fallback." and not public["sources"]
    assert "Rejected internal draft" not in json.dumps(public)
    assert state["resolution"]["draft"] not in public.values()
    assert review.update("approve") and not review.decision


def test_human_edits_rechecked_and_approval_is_final(agents):
    review = Review(process_complaint("How many days do I have to return an item?", agents=agents))
    original = review.public()
    body = original["body"]
    assert review.update("edit", body.replace("[1]", ""))
    assert review.update("edit", body + " I guarantee a full refund.")
    assert review.public() == original
    assert not review.update("edit", "Good morning! " + body)
    assert review.public()["reply"].startswith("Good morning!")
    assert review.public()["sources"] == original["sources"]
    assert not review.decision
    assert not review.update("approve")
    assert review.update("edit", body)
    assert review.update("reject")
    assert review.decision == "Approved"
    rows, skipped = history()
    assert not skipped and len(rows) == 1
    assert rows[0]["draft"] == original["reply"]
    assert rows[0]["final_text"].startswith("Good morning!")


def test_handoff_survives_review(agents):
    review = Review(process_complaint("Do you offer refunds for sale items?", agents=agents))
    item = review.public()
    assert item["status"] == "handoff"
    assert review.update("edit", item["body"].replace("I'm passing", "I'm not passing"))
    assert review.update("reject") and not review.decision
    assert not review.update("reject", "Needs a specialist")
    assert history()[0][0]["reason"] == "Needs a specialist"
    assert review.public()["status"] == "handoff"


def test_customer_exchange_letter_preserves_verified_evidence_through_edits(agents):
    review = Review(process_complaint("Can I exchange the wrong size?", "SYN-ORD-023946", agents=agents))
    item = review.public()
    message = item["message"]
    assert "Order Details" in message and "Women's Oversized Blazer" in message
    assert "Exchange deadline: December 26, 2026" in message
    assert "[1]" not in message and "Sources:" not in message
    assert len(item["sources"]) == 3
    assert review.edit_message(message.replace("December 26", "December 27"))
    assert review.edit_message(message.replace("30 days", "90 days"))
    assert review.edit_message(message.replace("• Exchange fee: Free", ""))
    assert review.public() == item
    edited = message.replace("Hello,", "Dear customer,").replace("Visit any", "Please visit any")
    assert not review.edit_message(edited)
    assert review.public()["message"] == edited
    assert review.public()["sources"] == item["sources"]
    assert "first. [3]" in review.state["final_response"]
    assert "2026-12-26" in review.state["validation"]["final_response"]


def test_customer_editor_keeps_arabic_handoff_and_contact(agents):
    review = Review(process_complaint("الأوردر مكتوب إنه وصل بس أنا مستلمتوش", agents=agents))
    item = review.public()
    message = item["message"]
    assert item["status"] == "handoff" and "شركة الشحن" in message
    assert "[1]" not in message and "المصادر:" not in message
    assert review.edit_message(message.replace("08:00", "10:00"))
    assert not review.edit_message(message.replace("أهلاً بحضرتك", "مرحباً"))
    assert review.public()["sources"] == item["sources"]


def test_log_error_does_not_approve(agents, decision_log):
    decision_log.mkdir()
    review = Review(process_complaint("How many days do I have to return an item?", agents=agents))
    assert review.update("approve") and not review.decision
