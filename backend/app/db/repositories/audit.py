"""Append-only audit repository."""

from app.db.session import Database, get_db


class AuditRepository:
    def __init__(self, database: Database | None = None): self.db = database or get_db()
    def append(self, event: dict): self.db.audit_log.append(dict(event)); return event
    def list(self): return list(self.db.audit_log)
