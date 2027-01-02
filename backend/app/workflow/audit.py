"""Append-only audit events for security-sensitive operations."""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from app.db.repositories.audit import AuditRepository


def record(actor_id: str, action: str, entity_type: str, entity_id: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    event = {"id": f"audit-{datetime.now(timezone.utc).timestamp()}-{entity_id}", "actor_id": actor_id,
             "action": action, "entity_type": entity_type, "entity_id": entity_id,
             "metadata": metadata or {}, "created_at": datetime.now(timezone.utc).isoformat()}
    return AuditRepository().append(event)


def list_events() -> list[dict[str, Any]]:
    return AuditRepository().list()
