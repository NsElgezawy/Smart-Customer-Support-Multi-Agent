"""Rank of the expected passage per question, for several embedding models.

Run from the project root:  python -m tests.compare_models
Nothing is saved; the index in data/index is not touched.
"""
import faiss

from src.retrieval.build_index import encode, load_chunks, load_model
from tests.questions import QUESTIONS

MODELS = [  # (name, query prefix, passage prefix)
    ("intfloat/multilingual-e5-small", "query: ", "passage: "),
    ("intfloat/multilingual-e5-base", "query: ", "passage: "),
    ("BAAI/bge-m3", "", ""),  # about 2.3 GB download
]

chunks = load_chunks()
answerable = [q for q in QUESTIONS if q[2]]

for name, q_prefix, p_prefix in MODELS:
    model = load_model(name)
    vectors = encode(model, [c["embed_text"] for c in chunks], p_prefix)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    ranks = []
    print(f"\n=== {name}")
    for qid, question, expected in answerable:
        _, rows = index.search(encode(model, [question], q_prefix), len(chunks))
        rank = next(i for i, row in enumerate(rows[0], 1)
                    if chunks[row]["chunk_id"].startswith(expected))
        ranks.append(rank)
        print(f"  {qid:4} rank {rank}")
    for k in (3, 5):
        print(f"  in top {k}: {sum(r <= k for r in ranks)}/{len(ranks)}")
