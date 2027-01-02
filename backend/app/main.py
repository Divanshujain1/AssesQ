"""Owner: P1 (merge owner) - Thin FastAPI assembler mounting P1, P2, and P3 routers."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.core.config import settings
from app.core.errors import install_exception_handlers
from app.core.logging import configure_logging
from app.core.router import router as core_router
from app.core.worker import configure_worker
from app.export.router import router as export_router
from app.workflow.router import router as workflow_router

configure_logging()
app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins) or ["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
install_exception_handlers(app)
app.include_router(core_router)
app.include_router(auth_router)
app.include_router(workflow_router)
app.include_router(export_router)


def _include_optional_routers() -> None:
    # P2 routers already declare /api/v1; P3 routers intentionally do not so
    # their owner can run them standalone in its own test suite.
    try:
        from app.solver.router import router as solver_router
        app.include_router(solver_router)
    except Exception:
        pass
    try:
        from app.marking.router import router as marking_router
        app.include_router(marking_router)
    except Exception:
        pass
    for module_name in ("app.ingest.router", "app.rag.router", "app.rewrite.router"):
        try:
            module = __import__(module_name, fromlist=["router"])
            if getattr(module, "router", None) is not None:
                app.include_router(module.router, prefix="/api/v1")
        except Exception:
            pass


_include_optional_routers()
configure_worker()


@app.get("/api/v1/llm/status", tags=["llm"])
def llm_status():
    try:
        from app.llm.client import get_default_client
        summary = get_default_client().health_summary()
        # Expose operational booleans only; provider names and secret values
        # are not useful to a browser and should not become an information leak.
        configured = summary.get("configured_keys", {})
        return {"mock_mode": bool(summary.get("mock_mode")), "configured_keys": {k: bool(v) for k, v in configured.items()},
                "healthy": bool(summary.get("mock_mode")) or any(bool(v) for v in configured.values())}
    except Exception:
        return {"mock_mode": True, "configured_keys": {}, "healthy": False}
