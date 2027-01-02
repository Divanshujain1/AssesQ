"""Grading-vault isolation and read auditing tests."""

import pytest
from app.db.session import get_db, reset_db
from app.db.vault import get_answer_key, get_hidden_tests, put_grading_material


def setup_function():
    reset_db(); put_grading_material("q1", {"answer": "private"}, [{"input": 1}])


@pytest.mark.parametrize("role", ["student", "rag", "faculty", "anon", "authenticated"])
def test_untrusted_callers_are_rejected(role):
    with pytest.raises(PermissionError): get_answer_key("q1", caller_role=role)
    assert get_db().audit_log[-1]["action"] == "vault_denied"


def test_system_reads_return_material_and_are_audited():
    assert get_answer_key("q1", "system_grader")["answer"] == "private"
    assert get_hidden_tests("q1", "system_sandbox") == [{"input": 1}]
    reads = [e for e in get_db().audit_log if e["action"] == "vault_read"]
    assert len(reads) == 2
