"""Job status repository."""

from app.db.session import Database, get_db


class JobRepository:
    def __init__(self, database: Database | None = None): self.db = database or get_db()
    def get(self, job_id: str): return self.db.jobs.get(job_id)
    def put(self, job_id: str, value: dict): self.db.jobs[job_id] = value; return value
