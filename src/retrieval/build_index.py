"""Embed policy chunks and store them in a FAISS index (cosine similarity).

Run from the project root:  python -m src.retrieval.build_index
"""
import json
from pathlib import Path

import faiss
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CHUNKS_PATH = ROOT / "data" / "processed" / "policy_chunks.jsonl"
INDEX_DIR = ROOT / "data" / "index"
INDEX_PATH = INDEX_DIR / "policy.faiss"
META_PATH = INDEX_DIR / "policy_meta.json"

MODEL_NAME = "BAAI/bge-m3"  # Arabic + English queries


def _is_app_control_block(exc: ImportError) -> bool:
    return "application control" in str(exc).lower()


def _install_sklearn_fallback() -> None:
    """Keep sentence-transformers importable when Windows Application Control
    blocks scikit-learn's compiled helper.

    sentence_transformers imports sklearn.metrics for its cosine helpers, and
    sklearn eagerly loads ``sklearn.metrics.cluster._expected_mutual_info_fast``.
    Smart App Control / WDAC on some machines refuses to load that unsigned
    ``.pyd``. This project never calls ``adjusted_mutual_info_score``, so a
    pure-Python placeholder is enough to let the rest of sklearn import.
    """
    import sys
    import types

    # A failed import can leave half-initialised packages behind; drop them so
    # the retry starts from a clean state.
    for mod in list(sys.modules):
        if mod == "sklearn" or mod.startswith("sklearn.") or \
           mod == "sentence_transformers" or mod.startswith("sentence_transformers."):
            del sys.modules[mod]

    name = "sklearn.metrics.cluster._expected_mutual_info_fast"
    stub = types.ModuleType(name)

    def expected_mutual_information(contingency, n_samples):
        raise NotImplementedError(
            "_expected_mutual_info_fast is blocked by Windows Application "
            "Control; adjusted_mutual_info_score is unavailable on this machine")

    stub.expected_mutual_information = expected_mutual_information
    sys.modules[name] = stub


def load_model(name: str = MODEL_NAME):
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        if not _is_app_control_block(exc):
            raise
        _install_sklearn_fallback()
        from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


def merge_contacts(chunks: list[dict]) -> list[dict]:
    """Join the tiny contact chunks (CHAT, FACEBOOK, X, ...) into one.

    On their own they are a few words each and crowd out real policy passages.
    """
    contacts = [c for c in chunks if c["chunk_id"].startswith("customer-service-")]
    if not contacts:
        return chunks
    text = "Contact channels\n\n" + "\n".join(c["text"].replace("\n\n", ": ") for c in contacts)
    merged = {**contacts[0], "section": "Contact channels", "text": text,
              "embed_text": "CUSTOMER SERVICE. " + text}
    others = [c for c in chunks if c not in contacts]
    return others + [merged]


def load_chunks(path: Path = CHUNKS_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        chunks = [json.loads(line) for line in fh if line.strip()]
    chunks = [c for c in chunks if c.get("indexable") is True]
    if not chunks:
        raise ValueError(f"No indexable chunks in {path}")
    ids = [c["chunk_id"] for c in chunks]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate chunk_id values")
    return merge_contacts(chunks)


def encode(model, texts: list[str], prefix: str) -> np.ndarray:
    """e5 models require a 'query: ' or 'passage: ' prefix."""
    vectors = model.encode([prefix + t for t in texts],
                           normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vectors, dtype="float32")


def warn_truncated(model, chunks: list[dict]) -> None:
    tokenizer = getattr(model, "tokenizer", None)
    if tokenizer is None:
        return
    for c in chunks:
        n = len(tokenizer(c["embed_text"])["input_ids"])
        if n > model.max_seq_length:
            print(f"WARNING: {c['chunk_id']} has {n} tokens "
                  f"(limit {model.max_seq_length}); the end is cut off")


def build(model=None) -> int:
    model = model or load_model()
    chunks = load_chunks()
    warn_truncated(model, chunks)

    vectors = encode(model, [c["embed_text"] for c in chunks], "")
    index = faiss.IndexFlatIP(vectors.shape[1])  # inner product on unit vectors = cosine
    index.add(vectors)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_PATH))
    # Same order as the vectors: row i of the index is chunks[i].
    META_PATH.write_text(
        json.dumps({"model": MODEL_NAME, "chunks": chunks}, ensure_ascii=False),
        encoding="utf-8")
    return index.ntotal


if __name__ == "__main__":
    print(f"Indexed {build()} chunks -> {INDEX_DIR}")
