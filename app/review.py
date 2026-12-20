"""Review only routed replies; never store a blocked draft or raw agent state."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from difflib import SequenceMatcher
from threading import Lock
from uuid import uuid4

from src.agents.base import ROOT, detect_language
from src.agents.response_validator import ResponseValidator
from src.state import AgentState

LOG = ROOT / "data/eval/decisions.jsonl"
_log_lock = Lock()
_MARKER = re.compile(r"[ \t]*\[\d+\]")
_SOURCES = re.compile(r"\n\n(?:Sources|المصادر):\n")
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_MONTHS = ("January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December")
_LONG_DATE = re.compile(r"\b(" + "|".join(_MONTHS) + r") (\d{1,2}), (\d{4})\b")


def _display_date(match):
    try:
        value = date.fromisoformat(match[0])
    except ValueError:
        return match[0]
    return f"{_MONTHS[value.month - 1]} {value.day}, {value.year}"


def customer_text(response: str) -> str:
    """Format the routed reply for the customer, keeping evidence in the review record."""
    body = _MARKER.sub("", _SOURCES.split(response, maxsplit=1)[0])
    if detect_language(body) == "en":
        body = _ISO_DATE.sub(_display_date, body)
    return body


def _restore_references(body: str, edited: str) -> str:
    """Keep the original evidence with its line, even after inserting a greeting."""
    original = body.splitlines()
    before = [_MARKER.sub("", line) for line in original]
    after = edited.splitlines()
    for op, start, end, new_start, new_end in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if op == "equal":
            after[new_start:new_end] = original[start:end]
            continue
        for offset, line in enumerate(original[start:end]):
            markers = _MARKER.findall(line)
            if not markers:
                continue
            if end - start != new_end - new_start or not after[new_start + offset].strip():
                raise ValueError("Keep each policy statement on its own line so its source stays attached.")
            after[new_start + offset] += "".join(markers)
    return "\n".join(after)


def history():
    """Newest first. A damaged line must not hide the rest of the log."""
    rows, skipped = [], 0
    with _log_lock:
        if LOG.exists():
            with LOG.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        record = json.loads(line)
                        if not isinstance(record, dict) or not all(
                            isinstance(record.get(key), str) for key in
                            ("timestamp", "complaint", "draft", "decision", "reason", "final_text")
                        ):
                            raise ValueError
                        rows.append(record)
                    except ValueError:
                        skipped += 1
    return rows[::-1], skipped


@dataclass
class Review:
    state: AgentState
    id: str = field(default_factory=lambda: uuid4().hex)
    decision: str = ""
    edited: bool = False
    original: str = field(init=False)
    reason: str = ""

    def __post_init__(self):
        self.original = self.state["final_response"]

    @property
    def reviewable(self):
        return (self.state["status"] in ("success", "handoff") and not self.decision
                and self.state["requires_human_approval"] is True
                and self.state["validation"]["passed"] and self.state["validation"]["verified"])

    def edit_message(self, text: str) -> str:
        """Convert a clean editor submission back to the validator's cited format."""
        if not self.reviewable:
            return "This draft is closed. Generate a new draft to review it again."
        if not isinstance(text, str) or _MARKER.search(text):
            return "Enter only the customer message. Policy references are managed separately."
        body = _SOURCES.split(self.state["final_response"], maxsplit=1)[0]
        try:
            text = _LONG_DATE.sub(lambda m: date(int(m[3]), _MONTHS.index(m[1]) + 1, int(m[2])).isoformat(), text)
        except ValueError:
            return "Check the dates in your edit."
        try:
            cited = _restore_references(body, text.strip())
        except ValueError as exc:
            return str(exc)
        return self.update("edit", cited)

    def update(self, action: str, text: str = "") -> str:
        """Return a reviewer-facing error, or record the change without sending it."""
        if not self.reviewable:
            return "This draft is closed. Generate a new draft to review it again."
        if action in ("approve", "reject"):
            if action == "reject" and not text.strip():
                return "Enter a reason for rejecting this draft."
            decision = "Approved" if action == "approve" else "Rejected"
            record = {
                "timestamp": datetime.now(timezone.utc).isoformat(), "case_id": self.id,
                "complaint": self.state["complaint"], "order_id": self.state["analysis"]["order_id"],
                "customer_id": self.state["analysis"]["customer_id"], "draft": self.original,
                "final_text": self.state["final_response"], "edited": self.edited,
                "decision": decision, "reason": text.strip(), "status": self.state["status"],
                "needs_human": self.state["needs_human"], "requires_human_approval": True,
            }
            try:
                with _log_lock:
                    LOG.parent.mkdir(parents=True, exist_ok=True)
                    with LOG.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            except OSError:
                return "Decision not saved. Check write access to data/eval and try again."
            self.decision, self.reason = decision, text.strip()
            return ""
        if action != "edit" or not isinstance(text, str) or not 20 <= len(text.strip()) <= 12000:
            return "Enter a reply between 20 and 12,000 characters."

        # The bibliography is generated on the server. Never accept it from the editor.
        resolution = {**self.state["resolution"], "draft": text.strip(), "draft_method": "human"}
        markers = set(re.findall(r"\[(\d+)\]", text))
        if markers != {str(s["n"]) for s in resolution["sources"]}:
            return "Keep the original numbered citations in your reply."
        if re.search(r"^(Sources|المصادر):", text, re.MULTILINE):
            return "The source list is added automatically. Edit only the reply."
        if self.state["status"] == "handoff":
            for line in resolution["lines"]:
                if (line["key"] in {"escalate", "legal", "pressure", "contact"}
                        and line["text"] in self.state["final_response"] and line["text"] not in text):
                    return "Keep the follow-up, contact and policy safeguards in the reply."
        try:
            checked = ResponseValidator().validate({**self.state, "resolution": resolution})
        except ValueError:
            return "Check the numbers and citation markers in your edit."
        if not checked["passed"]:
            return "Check the order details, policy figures and promises in your edit."
        self.state.update(resolution=resolution, validation=checked,
                          final_response=checked["final_response"])
        self.edited = True
        return ""

    def public(self) -> dict:
        state = self.state
        status = state["status"]
        result = {
            "status": status,
            "reason": state["error"] or state["routing_reason"],
            "reply": state["final_response"], "sources": [],
        }
        if status not in ("success", "handoff"):
            return result
        # Use only the routed response, even if the validator replaced the original draft.
        result["body"] = _SOURCES.split(result["reply"], maxsplit=1)[0]
        result["message"] = customer_text(result["reply"])
        passages = {p["chunk_id"]: p for p in state["evidence"]["passages"]}
        for source in state["resolution"]["sources"]:
            passage = passages[source["chunk_id"]]
            result["sources"].append({
                "number": source["n"],
                "url": source["source_url"], "text": passage["text"],
                "file": source["source_file"], "section": source["section"],
                "page": passage["page"], "end": passage.get("page_end"),
            })
        return result
