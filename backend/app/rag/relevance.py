"""Owner: P3 - Evidence sufficiency for retrieval.

Lexical overlap is supporting evidence. Catalogue and identifier probes still
need overlap. On the BGE path, a development-calibrated cosine floor may keep
zero-overlap natural-language hits. Raw cosine and FlashRank scores are not
treated as calibrated probabilities. Hash embeddings keep the lexical rule.
"""

from __future__ import annotations

import re
from typing import Any

TOKEN_RE = re.compile(r"[a-z0-9_]+")
PROBE_RE = re.compile(r"[A-Za-z0-9_]+")
STOPWORDS = {
    "a", "an", "the", "of", "to", "and", "or", "for", "in", "on", "at", "by", "with",
    "from", "how", "does", "do", "is", "are", "was", "were", "be", "this", "that",
    "these", "those", "what", "which", "who", "why", "when", "where", "while",
    "using", "into", "than", "then", "them", "they", "their", "its", "it", "as",
    "if", "not", "no", "can", "could", "should", "would", "may", "might", "must",
    "about", "over", "under", "after", "before", "between", "among", "per", "each",
    "any", "all", "some", "such", "only", "same", "other", "more", "most", "also",
    "just", "too", "very",
}
SUFFIXES = {"s", "es", "ed", "ing"}
MIN_OVERLAP = 1
# Experimental relevance threshold: midpoint of development natural-language
# unsupported max cosine 0.51599365 and development paraphrase min cosine
# 0.60640325. Not a probability. Evidence sufficiency remains unverified.
SEMANTIC_COSINE_MIN = 0.561


def content_tokens(text: str) -> set[str]:
    return {
        token
        for token in TOKEN_RE.findall((text or "").lower())
        if token not in STOPWORDS and len(token) > 2
    }


def tokens_match(left: str, right: str) -> bool:
    if left == right:
        return True
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    return len(shorter) >= 4 and longer.startswith(shorter) and longer[len(shorter) :] in SUFFIXES


def overlap_count(query: str, text: str) -> int:
    query_tokens = content_tokens(query)
    text_tokens = content_tokens(text)
    return sum(1 for token in query_tokens if any(tokens_match(token, other) for other in text_tokens))


def catalogue_probe(query: str) -> bool:
    raw = query or ""
    tokens = PROBE_RE.findall(raw)
    if any("_" in token for token in tokens):
        return True
    letters = [ch for ch in raw if ch.isalpha()]
    return bool(letters) and all(ch.isupper() for ch in letters) and len(tokens) >= 2


def _max_hit_cosine(query: str, hits: list[dict[str, Any]]) -> float | None:
    from app.rag.embeddings import embed_query, embed_texts

    texts = [str(hit.get("text") or "") for hit in hits]
    if not any(texts):
        return None
    query_vec = embed_query(query)
    vectors = embed_texts(texts)
    return max(sum(a * b for a, b in zip(query_vec, vector)) for vector in vectors)


def evidence_sufficient(query: str, hits: list[dict[str, Any]]) -> bool:
    if not hits:
        return False
    blob = " ".join(str(hit.get("text") or "") for hit in hits)
    if overlap_count(query, blob) >= MIN_OVERLAP:
        return True
    if catalogue_probe(query):
        return False
    from app.rag.embeddings import resolve_backend

    if resolve_backend() != "bge":
        return False
    cosine = _max_hit_cosine(query, hits)
    return cosine is not None and cosine >= SEMANTIC_COSINE_MIN


def apply_abstention(query: str, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if evidence_sufficient(query, hits):
        return hits
    return []
