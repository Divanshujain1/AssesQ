"""Owner: P3 - Lexical BM25 index scoped per course."""

from __future__ import annotations

import math
import re
from collections import Counter

from app.rag.store import get_store

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _canonical(token: str) -> str:
    """Conservative singular form so index matches indexes. Not a full stemmer."""
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix):
            stem = token[: -len(suffix)]
            if len(stem) >= 4:
                return stem
    return token


def tokenize(text: str) -> list[str]:
    return [_canonical(token) for token in _TOKEN_RE.findall((text or "").lower())]


class BM25:
    """Tiny BM25 so retrieval works before rank-bm25 is installed."""

    def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.corpus = corpus
        self.doc_len = [len(doc) for doc in corpus]
        self.avgdl = (sum(self.doc_len) / len(self.doc_len)) if self.doc_len else 0.0
        self.doc_freq: Counter[str] = Counter()
        self.term_freqs = [Counter(doc) for doc in corpus]
        for freqs in self.term_freqs:
            self.doc_freq.update(freqs.keys())
        self.n_docs = len(corpus)

    def score(self, query_tokens: list[str], index: int) -> float:
        if not self.n_docs or not query_tokens:
            return 0.0
        score = 0.0
        freq = self.term_freqs[index]
        dl = self.doc_len[index] or 1
        for token in query_tokens:
            if token not in freq:
                continue
            df = self.doc_freq[token]
            idf = math.log(1 + (self.n_docs - df + 0.5) / (df + 0.5))
            tf = freq[token]
            denom = tf + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1.0))
            score += idf * (tf * (self.k1 + 1) / denom)
        return score


def search_bm25(
    course_id: str,
    query: str,
    top_k: int,
    institution_id: str | None = None,
) -> list[dict]:
    chunks = get_store().list_course_chunks(course_id, institution_id=institution_id)
    if not chunks:
        return []
    tokenized = [tokenize(chunk["text"]) for chunk in chunks]
    model = BM25(tokenized)
    query_tokens = tokenize(query)
    scored = []
    for idx, chunk in enumerate(chunks):
        scored.append({**chunk, "score": model.score(query_tokens, idx)})
    scored.sort(key=lambda item: item["score"], reverse=True)
    return [item for item in scored if item["score"] > 0][:top_k]
