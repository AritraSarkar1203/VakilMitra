"""Phase 4 unit tests for approval gating, permissions, and idempotent failure recovery."""

from pathlib import Path
import pytest

from core.exceptions import ApprovalRequiredError, PermissionDeniedError
from tools.dataset_adapter import DatasetAdapter
from workflows.workflow_engine import ApprovalManager, ExecutionEngine
from workflows.workflow_models import Priority, TaskStatus


@pytest.fixture
def actors():
    return DatasetAdapter("VAIDH_Agentic_AI_Data_230").load_actors()


def test_approval_and_permission_gates(tmp_path: Path, actors):
    db_file = tmp_path / "wf_perm.db"
    nisha = actors["nisha"]
    dev = actors["dev"]
    meera = actors["meera"]

    am = ApprovalManager(db_path=db_file)
    ee = ExecutionEngine(db_path=db_file)

    task, created = am.propose_task(
        matter_id="A",
        title="Verify bank receipt",
        description="Confirm INR 80,000 transfer.",
        owner_id="dev",
        idempotency_key="k1",
        priority=Priority.HIGH,
    )
    assert created is True
    assert task.status == TaskStatus.PENDING_APPROVAL

    # Cannot execute before approval
    with pytest.raises(ApprovalRequiredError):
        ee.execute_task(dev, task.task_id)

    # Dev cannot approve
    with pytest.raises(PermissionDeniedError):
        am.approve_task(dev, task.task_id)

    # Nisha approves
    approved = am.approve_task(nisha, task.task_id)
    assert approved.status == TaskStatus.APPROVED

    # Meera cannot execute
    with pytest.raises(PermissionDeniedError):
        ee.execute_task(meera, task.task_id)

    # Dev executes
    done, status = ee.execute_task(dev, task.task_id)
    assert done.status == TaskStatus.EXECUTED
    assert status == "executed"


def test_commit_then_timeout_recovery_no_duplicates(tmp_path: Path, actors):
    db_file = tmp_path / "wf_rec.db"
    nisha = actors["nisha"]
    dev = actors["dev"]

    am = ApprovalManager(db_path=db_file)
    ee1 = ExecutionEngine(db_path=db_file)

    task, _ = am.propose_task("A", "Send notice", "Send court notice update", "dev", "k_rec")
    am.approve_task(nisha, task.task_id)

    # Inject timeout right after DB commit
    with pytest.raises(TimeoutError):
        ee1.execute_task(dev, task.task_id, inject_timeout_once=True)

    # Simulate worker restart with a new ExecutionEngine
    ee2 = ExecutionEngine(db_path=db_file)
    recovered, status = ee2.execute_task(dev, task.task_id, inject_timeout_once=False)
    assert recovered.status == TaskStatus.EXECUTED
    assert status == "already_executed_idempotent"
    assert ee2.count_execution_logs(task.task_id) == 1
