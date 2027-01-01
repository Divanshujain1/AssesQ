"""Owner: P3 - In-memory and Qdrant stores with mandatory course filters."""

from __future__ import annotations

import math
import uuid
from pathlib import Path
from typing import Any, Protocol

from app.rag.config import FORBIDDEN_DOC_KINDS, load_settings
from app.rag.embeddings import embedding_identity
from app.rag.index_stamp import assert_compatible_index, clear_stamp


class ChunkStore(Protocol):
    def reset(self) -> None: ...
    def upsert(self, chunks: list[dict[str, Any]], vectors: list[list[float]]) -> None: ...
    def delete_document(self, course_id: str, doc_id: str) -> None: ...
    def search_dense(
        self,
        course_id: str,
        vector: list[float],
        top_k: int,
        institution_id: str | None = None,
    ) -> list[dict[str, Any]]: ...
    def list_course_chunks(
        self,
        course_id: str,
        institution_id: str | None = None,
    ) -> list[dict[str, Any]]: ...


def _payload_from_chunk(chunk: dict[str, Any]) -> dict[str, Any]:
    metadata = dict(chunk.get("metadata") or {})
    identity = embedding_identity()
    return {
        "chunk_id": chunk["chunk_id"],
        "text": chunk["text"],
        "strategy": chunk.get("strategy"),
        "embedding_backend": identity["backend"],
        "embedding_model": identity["model"],
        **metadata,
    }


def _hit(chunk_id: str, score: float, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": payload.get("chunk_id") or chunk_id,
        "text": payload.get("text") or "",
        "source": payload.get("source") or "",
        "page": payload.get("page"),
        "course_id": payload.get("course_id"),
        "institution_id": payload.get("institution_id"),
        "score": float(score),
        "payload": payload,
    }


def _matches_scope(
    payload: dict[str, Any],
    course_id: str,
    institution_id: str | None,
) -> bool:
    if payload.get("course_id") != course_id:
        return False
    if payload.get("is_answer_key"):
        return False
    if str(payload.get("doc_kind") or "").lower() in FORBIDDEN_DOC_KINDS:
        return False
    if institution_id and payload.get("institution_id") != institution_id:
        return False
    return True


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b)) / (
        (math.sqrt(sum(x * x for x in a)) or 1.0)
        * (math.sqrt(sum(y * y for y in b)) or 1.0)
    )


class MemoryChunkStore:
    def __init__(self) -> None:
        self._rows: dict[str, dict[str, Any]] = {}

    def reset(self) -> None:
        self._rows.clear()
        clear_stamp()

    def upsert(self, chunks: list[dict[str, Any]], vectors: list[list[float]]) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")
        assert_compatible_index()
        for chunk, vector in zip(chunks, vectors):
            if len(vector) != load_settings().vector_size:
                raise RuntimeError("Refusing to index a vector with the wrong dimension")
            payload = _payload_from_chunk(chunk)
            self._rows[chunk["chunk_id"]] = {"vector": vector, "payload": payload}

    def delete_document(self, course_id: str, doc_id: str) -> None:
        stale = [
            chunk_id
            for chunk_id, row in self._rows.items()
            if row["payload"].get("course_id") == course_id
            and row["payload"].get("doc_id") == doc_id
        ]
        for chunk_id in stale:
            del self._rows[chunk_id]

    def search_dense(
        self,
        course_id: str,
        vector: list[float],
        top_k: int,
        institution_id: str | None = None,
    ) -> list[dict[str, Any]]:
        scored: list[dict[str, Any]] = []
        for chunk_id, row in self._rows.items():
            payload = row["payload"]
            if not _matches_scope(payload, course_id, institution_id):
                continue
            scored.append(_hit(chunk_id, cosine(vector, row["vector"]), payload))
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

    def list_course_chunks(
        self,
        course_id: str,
        institution_id: str | None = None,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for chunk_id, row in self._rows.items():
            payload = row["payload"]
            if _matches_scope(payload, course_id, institution_id):
                out.append(_hit(chunk_id, 0.0, payload))
        return out


class QdrantChunkStore:
    def __init__(self) -> None:
        self._client = None

    def _connect(self):
        if self._client is not None:
            return self._client
        try:
            from qdrant_client import QdrantClient
        except ImportError as exc:
            raise RuntimeError(
                "qdrant-client is required when RAG_STORE=qdrant. "
                "Install backend/requirements/requirements-p3.txt."
            ) from exc

        settings = load_settings()
        if settings.qdrant_url:
            self._client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key,
                timeout=30,
                check_compatibility=False,
            )
        elif settings.qdrant_path:
            Path(settings.qdrant_path).mkdir(parents=True, exist_ok=True)
            self._client = QdrantClient(path=settings.qdrant_path)
        else:
            raise RuntimeError("QDRANT_URL or QDRANT_PATH is required for Qdrant store")
        self._ensure_collection()
        return self._client

    def _ensure_collection(self) -> None:
        from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

        settings = load_settings()
        client = self._client
        existing = {c.name for c in client.get_collections().collections}
        if settings.collection_name not in existing:
            client.create_collection(
                collection_name=settings.collection_name,
                vectors_config=VectorParams(
                    size=settings.vector_size,
                    distance=Distance.COSINE,
                ),
            )
        if settings.qdrant_path:
            return
        for field in ("course_id", "institution_id", "strategy"):
            try:
                client.create_payload_index(
                    collection_name=settings.collection_name,
                    field_name=field,
                    field_schema=PayloadSchemaType.KEYWORD,
                )
            except Exception:
                pass

    def reset(self) -> None:
        settings = load_settings()
        client = self._connect()
        existing = {c.name for c in client.get_collections().collections}
        if settings.collection_name in existing:
            client.delete_collection(settings.collection_name)
        clear_stamp()
        self._ensure_collection()

    def upsert(self, chunks: list[dict[str, Any]], vectors: list[list[float]]) -> None:
        from qdrant_client.models import PointStruct

        settings = load_settings()
        client = self._connect()
        assert_compatible_index()
        points = []
        for chunk, vector in zip(chunks, vectors):
            if len(vector) != settings.vector_size:
                raise RuntimeError("Refusing to index a vector with the wrong dimension")
            payload = _payload_from_chunk(chunk)
            point_id = str(
                uuid.uuid5(uuid.NAMESPACE_URL, f"assessiq:{chunk['chunk_id']}")
            )
            points.append(PointStruct(id=point_id, vector=vector, payload=payload))
        if points:
            client.upsert(collection_name=settings.collection_name, points=points)

    def delete_document(self, course_id: str, doc_id: str) -> None:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        settings = load_settings()
        client = self._connect()
        client.delete(
            collection_name=settings.collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(key="course_id", match=MatchValue(value=course_id)),
                    FieldCondition(key="doc_id", match=MatchValue(value=doc_id)),
                ]
            ),
        )

    def _filter(self, course_id: str, institution_id: str | None):
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        must = [FieldCondition(key="course_id", match=MatchValue(value=course_id))]
        if institution_id:
            must.append(
                FieldCondition(key="institution_id", match=MatchValue(value=institution_id))
            )
        must_not = [
            FieldCondition(key="is_answer_key", match=MatchValue(value=True)),
        ]
        for kind in sorted(FORBIDDEN_DOC_KINDS):
            must_not.append(FieldCondition(key="doc_kind", match=MatchValue(value=kind)))
        return Filter(must=must, must_not=must_not)

    def search_dense(
        self,
        course_id: str,
        vector: list[float],
        top_k: int,
        institution_id: str | None = None,
    ) -> list[dict[str, Any]]:
        settings = load_settings()
        client = self._connect()
        query_filter = self._filter(course_id, institution_id)
        if hasattr(client, "query_points"):
            response = client.query_points(
                collection_name=settings.collection_name,
                query=vector,
                query_filter=query_filter,
                limit=top_k,
                with_payload=True,
            )
            results = response.points
        else:
            results = client.search(
                collection_name=settings.collection_name,
                query_vector=vector,
                query_filter=query_filter,
                limit=top_k,
                with_payload=True,
            )
        hits = []
        for item in results:
            payload = item.payload or {}
            hits.append(_hit(str(item.id), float(item.score), payload))
        return hits

    def list_course_chunks(
        self,
        course_id: str,
        institution_id: str | None = None,
    ) -> list[dict[str, Any]]:
        settings = load_settings()
        client = self._connect()
        hits: list[dict[str, Any]] = []
        offset = None
        while True:
            records, offset = client.scroll(
                collection_name=settings.collection_name,
                scroll_filter=self._filter(course_id, institution_id),
                limit=128,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for item in records:
                payload = item.payload or {}
                hits.append(_hit(str(item.id), 0.0, payload))
            if offset is None:
                break
        return hits


_STORE: ChunkStore | None = None


def get_store() -> ChunkStore:
    global _STORE
    if _STORE is not None:
        return _STORE
    settings = load_settings()
    if settings.store_backend == "qdrant":
        _STORE = QdrantChunkStore()
    else:
        _STORE = MemoryChunkStore()
    return _STORE


def disconnect_store() -> None:
    global _STORE
    _STORE = None


def reset_store() -> None:
    global _STORE
    store = _STORE if _STORE is not None else get_store()
    store.reset()
    _STORE = None
