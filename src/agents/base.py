"""Shared pieces for all agents: constants, the Agent interface, text helpers.

Contract with the pipeline (System Integration):

    * Every agent is a callable object with ``run(state: dict) -> dict``.
    * ``run`` READS what it needs from ``state`` and RETURNS ONLY THE NEW KEYS it
      produces (a partial update).  The pipeline merges it:  ``state.update(agent(state))``.
      This also fits LangGraph-style nodes, if the team decides to use LangGraph.

State keys (see README "Agent layer" for the full table):

    input        : complaint, order_id (optional), customer_id (optional)
    analyzer     : analysis
    context      : context
    policy       : evidence
    resolution   : resolution
    validator    : validation
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parents[2]

# The synthetic dataset was generated as of this date (see customers_validation_report.md).
# Agents must reason "as of" this date, NOT the real current date, otherwise
# in-transit orders would look years overdue.
SNAPSHOT_DATE = date(2026, 12, 12)

# Values taken from the ZARA Egypt policy documents (also re-checked by the validator).
RETURN_WINDOW_DAYS = 30          # How To Return / How To Exchange
HOME_COLLECTION_FEE_EGP = 60     # How To Return -> HOME COLLECTION
COD_FEE_EGP = 49                 # Payment Methods -> PAYMENT ON DELIVERY

# Internal business rule (NOT a customer-facing policy): flag a case for a human
# when a delivery is this many days past its estimated date.
ESCALATE_OVERDUE_DAYS = 5

# (system_prompt, user_prompt) -> model text.  Optional everywhere.
LLM = Callable[[str, str], str]


class Agent:
    """Base class. Subclasses implement ``run``."""

    name = "agent"

    def run(self, state: dict) -> dict:  # pragma: no cover - interface
        raise NotImplementedError

    def __call__(self, state: dict) -> dict:
        return self.run(state)


# --------------------------------------------------------------------------- LLM
def make_llm_from_env() -> Optional[LLM]:
    """Return an LLM callable if configured, otherwise None (rule-based mode).

    Set  LLM_PROVIDER=anthropic|openai  and the provider's API key
    (ANTHROPIC_API_KEY / OPENAI_API_KEY).  Optional: LLM_MODEL.
    Never hard-code keys; put them in a .env file (already git-ignored).
    """
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if not provider:
        return None
    model = os.getenv("LLM_MODEL", "")
    if provider == "anthropic":
        import anthropic  # lazy import

        client = anthropic.Anthropic()

        def call(system: str, user: str) -> str:
            msg = client.messages.create(
                model=model or "claude-sonnet-4-5", max_tokens=800, temperature=0,
                system=system, messages=[{"role": "user", "content": user}])
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

        return call
    if provider == "openai":
        from openai import OpenAI  # lazy import

        client = OpenAI()

        def call(system: str, user: str) -> str:
            r = client.chat.completions.create(
                model=model or "gpt-4o-mini", temperature=0,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}])
            return r.choices[0].message.content or ""

        return call
    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")


def parse_json_object(text: str) -> Optional[dict]:
    """Extract the first JSON object from model text (handles ``` fences)."""
    if not text:
        return None
    text = re.sub(r"```(?:json)?", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        obj = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


# --------------------------------------------------------------------- text utils
_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")  # tashkeel, shadda, tatweel
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def detect_language(text: str) -> str:
    """'ar' if the text is mostly Arabic letters, otherwise 'en'."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return "en"
    arabic = sum(1 for ch in letters if _ARABIC_RE.match(ch))
    return "ar" if arabic / len(letters) >= 0.4 else "en"


def normalize(text: str) -> str:
    """Lower-case, strip Arabic diacritics, unify Arabic letter variants and digits."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = _DIACRITICS_RE.sub("", text)
    text = (text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
                .replace("ى", "ي").replace("ة", "ه").translate(_AR_DIGITS))
    text = text.replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", text).strip()


def numbers_in(text: str) -> set[str]:
    """All digit sequences in the text (Arabic digits converted). Used by the validator."""
    return set(re.findall(r"\d+", (text or "").translate(_AR_DIGITS)))


def short_source_title(source_file: str) -> str:
    """'How To Return _ Help _ ZARA Egypt.pdf' -> 'How To Return'."""
    name = re.sub(r"\.pdf$", "", source_file or "", flags=re.I)
    name = re.sub(r"\s*_\s*Help\s*_\s*ZARA Egypt\s*$", "", name)
    name = re.sub(r"\s*-\s*ZARA Egypt\s*$", "", name)
    return name.strip()
