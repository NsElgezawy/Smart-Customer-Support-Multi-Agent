"""Lightweight fallback retriever (BM25-style keyword search).

Used ONLY when the real ``PolicyRetriever`` (bge-m3 + FAISS) is unavailable, e.g. in
unit tests or on a machine without the 2.3 GB model.  It exposes the same
interface (``.chunks`` and ``.search(query, k)``) and the same result fields, so the
agents do not care which one they get.  English keywords only - Arabic queries are
handled by the intent->chunk map in the Policy Research Agent instead.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .base import ROOT

META_PATH = ROOT / "data" / "index" / "policy_meta.json"
CHUNKS_PATH = ROOT / "data" / "processed" / "policy_chunks.jsonl"
FIELDS = ("chunk_id", "text", "source_file", "page", "page_end", "section", "source_url")

STOPWORDS = set("""a an the and or of to in on for is are was were be been do does did can could should would
my me i you your we our it its this that these those with at by from as if so not no have has had what when
where how why which who whom there their they them about into than then also just any all some please""".split())


def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOPWORDS and len(w) > 1]


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def load_chunks() -> list[dict]:
    if META_PATH.exists():  # already merged + indexable-only
        return json.loads(META_PATH.read_text(encoding="utf-8"))["chunks"]
    with open(CHUNKS_PATH, encoding="utf-8") as fh:
        return [c for c in map(json.loads, filter(str.strip, fh)) if c.get("indexable") is True]


class KeywordRetriever:
    def __init__(self, chunks: list[dict] | None = None):
        self.chunks = chunks if chunks is not None else load_chunks()
        self._docs = [Counter(_stem(t) for t in tokenize(c.get("embed_text") or c["text"])) for c in self.chunks]
        self._lens = [sum(d.values()) for d in self._docs]
        self._avg = sum(self._lens) / max(1, len(self._lens))
        df = Counter(t for d in self._docs for t in d)
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 6, min_score: float | None = None) -> list[dict]:
        q = [_stem(t) for t in tokenize(query)]
        if not q or k < 1:
            return []
        scored = []
        for i, doc in enumerate(self._docs):
            s = 0.0
            for t in q:
                f = doc.get(t, 0)
                if f:
                    s += self._idf.get(t, 0) * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * self._lens[i] / self._avg))
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        out = []
        for s, i in scored[:k]:
            if min_score is not None and s < min_score:
                continue
            out.append({"score": round(s, 4), **{f: self.chunks[i].get(f) for f in FIELDS}})
        return out
