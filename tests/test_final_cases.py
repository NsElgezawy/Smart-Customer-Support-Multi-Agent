import json

import pytest

from src.pipeline import process_complaint
from tests.questions import QUESTIONS
from tests.run_final_evaluation import META, judge


@pytest.fixture(scope="module")
def chunks():
    if not META.is_file() or not META.with_name("policy.faiss").is_file():
        pytest.skip("Build the local index with python -m src.retrieval.build_index")
    return {c["chunk_id"]: c for c in json.loads(META.read_text(encoding="utf-8"))["chunks"]}


@pytest.mark.parametrize("qid,text,expected", QUESTIONS, ids=[q[0] for q in QUESTIONS])
def test_final_case(qid, text, expected, chunks):
    state = process_complaint(text)
    assert state["requires_human_approval"] is True
    grade, reason = judge(qid, expected, state, chunks)
    assert grade == "Pass", reason
