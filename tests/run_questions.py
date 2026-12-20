"""Print the top results per question, with scores, to check citations by eye.

Run from the project root:  python -m tests.run_questions
"""
import sys

from src.retrieval.retriever import PolicyRetriever
from tests.questions import QUESTIONS

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
retriever = PolicyRetriever()
hits = total = 0
for qid, question, expected in QUESTIONS:
    results = retriever.search(question, k=3, min_score=None)
    found = any(r["chunk_id"].startswith(expected) for r in results) if expected else None
    if expected:
        total += 1
        hits += found
    label = "NOT IN DOCS" if found is None else ("PASS" if found else "FAIL")
    print(f"\n{qid} [{label}] {question}")
    for r in results:
        print(f"   {r['score']:.3f}  {r['source_file']}  p.{r['page']}  | {r['section']}  ({r['chunk_id']})")
print(f"\nExpected evidence in top 3: {hits}/{total}")
