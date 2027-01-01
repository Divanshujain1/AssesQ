"""Owner: P3 - Course-scoped hybrid RAG package (BGE-small + BM25 + RRF + FlashRank)."""

from app.rag.access import RagPrincipal
from app.rag.indexer import index_document
from app.rag.retriever import retrieve, retrieve_authorized

__all__ = ["RagPrincipal", "index_document", "retrieve", "retrieve_authorized"]
