import pytest

from src.retrieval.build_index import INDEX_PATH, load_chunks
from src.retrieval.retriever import PolicyRetriever
from tests.questions import QUESTIONS


@pytest.fixture(scope="module")
def retriever():
    if not INDEX_PATH.exists():
        pytest.skip("Run: python -m src.retrieval.build_index")
    return PolicyRetriever()


def test_index_matches_chunks(retriever):
    assert [c["chunk_id"] for c in retriever.chunks] == [c["chunk_id"] for c in load_chunks()]
    assert retriever.index.ntotal == len(retriever.chunks)


def test_empty_query(retriever):
    assert retriever.search("   ") == []


@pytest.mark.parametrize("qid,question,expected", [q for q in QUESTIONS if q[2]])
def test_expected_evidence_in_top3(retriever, qid, question, expected):
    results = retriever.search(question, k=3, min_score=None)
    assert any(r["chunk_id"].startswith(expected) for r in results)
    assert all(r["source_file"] and r["page"] >= 1 for r in results)
