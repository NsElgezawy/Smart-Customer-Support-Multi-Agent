"""Search the policy index and return passages with their citations.

    from src.retrieval.retriever import PolicyRetriever
    results = PolicyRetriever().search("How many days do I have to return an item?")
"""
import json

import faiss

from .build_index import INDEX_PATH, META_PATH, encode, load_model

# e5 scores sit in a narrow high range, so calibrate this with
# tests/run_questions.py before using it. None = no cut-off.
MIN_SCORE: float | None = None

FIELDS = ("chunk_id", "text", "source_file", "page", "page_end", "section", "source_url")


class PolicyRetriever:
    def __init__(self, model=None):
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        self.chunks = meta["chunks"]
        self.index = faiss.read_index(str(INDEX_PATH))
        if self.index.ntotal != len(self.chunks):
            raise RuntimeError("Index and metadata differ; rebuild the index")
        self.model = model or load_model(meta["model"])

    def search(self, query: str, k: int = 6, min_score: float | None = MIN_SCORE) -> list[dict]:
        """Best k passages. An empty list means no evidence was found."""
        if not query or not query.strip() or k < 1:
            return []
        scores, rows = self.index.search(
            encode(self.model, [query.strip()], ""), k)
        results = []
        for score, row in zip(scores[0], rows[0]):
            if row < 0 or (min_score is not None and score < min_score):
                continue
            chunk = self.chunks[row]
            results.append({"score": round(float(score), 4),
                            **{f: chunk.get(f) for f in FIELDS}})
        return results
