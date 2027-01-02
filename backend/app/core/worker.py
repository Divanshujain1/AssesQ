"""Register cross-owner worker handlers at application startup."""

from __future__ import annotations

from app.core.queue import register_handler


def handle_job(job_type: str, payload: dict) -> object:
    """Run one registered handler synchronously, useful for CLI workers/tests."""
    from app.core.queue import _handlers
    handler = _handlers.get(job_type)
    if handler is None:
        raise KeyError(f"No handler registered for '{job_type}'.")
    return handler(payload)


def configure_worker() -> None:
    # Import lazily: this keeps health checks and local tooling usable even
    # when an optional P2/P3 dependency is not installed.
    try:
        from app.solver.service import get_solver_service
        register_handler("solver.stress_test", get_solver_service().handle_worker_job)
    except Exception:
        pass


def run_worker() -> None:
    configure_worker()
