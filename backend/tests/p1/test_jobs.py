"""Local queue status and failure tests."""

import time
from app.core.queue import enqueue, get_job, register_handler
from app.db.session import reset_db


def setup_function(): reset_db()


def _wait(job_id):
    for _ in range(50):
        record = get_job(job_id)
        if record and record["status"] in {"done", "failed"}: return record
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def test_enqueue_runs_and_polls_to_done():
    register_handler("test.ok", lambda payload: {"echo": payload["value"]})
    job = _wait(enqueue("test.ok", {"value": 7}, actor_id="u1"))
    assert job["status"] == "done" and job["result"] == {"echo": 7}


def test_failed_job_is_visible_without_leaking_traceback():
    register_handler("test.fail", lambda _payload: (_ for _ in ()).throw(RuntimeError("expected failure")))
    job = _wait(enqueue("test.fail", {}))
    assert job["status"] == "failed" and job["error"] == "expected failure"
