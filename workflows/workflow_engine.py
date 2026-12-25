"""Event monitoring, approval management, and idempotent execution engine."""

import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core.exceptions import ApprovalRequiredError, PermissionDeniedError
from core.llm_provider import GeminiProvider
from core.models import Actor, TraceEvent
from database.connection import get_connection, init_db
from memory.memory_models import utc_now_iso
from security.permissions import PermissionService
from workflows.workflow_models import Priority, TaskStatus, WorkflowStrategy, WorkflowTask


class ApprovalManager:
    """Manages task proposals and human-in-the-loop approvals in SQLite."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def propose_task(
        self,
        matter_id: str,
        title: str,
        description: str,
        owner_id: str,
        idempotency_key: str,
        priority: Priority = Priority.MEDIUM,
        source_event_id: Optional[str] = None,
    ) -> Tuple[WorkflowTask, bool]:
        """Create a pending_approval task idempotently. Returns (task, created_new)."""
        conn = get_connection(self.db_path)
        try:
            existing = conn.execute(
                "SELECT * FROM workflow_tasks WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                return self._row_to_task(existing), False

            now = utc_now_iso()
            task = WorkflowTask(
                task_id=f"tsk_{uuid.uuid4().hex[:8]}",
                matter_id=matter_id,
                title=title,
                description=description,
                owner_id=owner_id,
                priority=priority,
                status=TaskStatus.PENDING_APPROVAL,
                idempotency_key=idempotency_key,
                source_event_id=source_event_id,
                created_at=now,
                updated_at=now,
            )
            conn.execute(
                """
                INSERT INTO workflow_tasks (
                    task_id, matter_id, title, description, owner_id, priority,
                    status, idempotency_key, source_event_id, approved_by, result,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.task_id,
                    task.matter_id,
                    task.title,
                    task.description,
                    task.owner_id,
                    task.priority.value,
                    task.status.value,
                    task.idempotency_key,
                    task.source_event_id,
                    task.approved_by,
                    task.result,
                    task.created_at,
                    task.updated_at,
                ),
            )
            conn.commit()
            return task, True
        finally:
            conn.close()

    def approve_task(self, actor: Actor, task_id: str) -> WorkflowTask:
        if not PermissionService.can_approve_action(actor):
            raise PermissionDeniedError(
                f"Actor '{actor.actor_id}' is not authorized to approve actions."
            )
        conn = get_connection(self.db_path)
        try:
            now = utc_now_iso()
            conn.execute(
                "UPDATE workflow_tasks SET status = ?, approved_by = ?, updated_at = ? WHERE task_id = ?",
                (TaskStatus.APPROVED.value, actor.actor_id, now, task_id),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM workflow_tasks WHERE task_id = ?", (task_id,)).fetchone()
            return self._row_to_task(row)
        finally:
            conn.close()

    def list_tasks(self, matter_id: str) -> List[WorkflowTask]:
        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(
                "SELECT * FROM workflow_tasks WHERE matter_id = ? ORDER BY created_at ASC",
                (matter_id,),
            ).fetchall()
            return [self._row_to_task(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def _row_to_task(r) -> WorkflowTask:
        return WorkflowTask(
            task_id=r["task_id"],
            matter_id=r["matter_id"],
            title=r["title"],
            description=r["description"],
            owner_id=r["owner_id"],
            priority=Priority(r["priority"]),
            status=TaskStatus(r["status"]),
            idempotency_key=r["idempotency_key"],
            source_event_id=r["source_event_id"],
            approved_by=r["approved_by"],
            result=r["result"],
            created_at=r["created_at"],
            updated_at=r["updated_at"],
        )


class ExecutionEngine:
    """Executes approved workflow tasks idempotently with failure-recovery support."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def execute_task(
        self,
        actor: Actor,
        task_id: str,
        inject_timeout_once: bool = False,
    ) -> Tuple[WorkflowTask, str]:
        """Execute an approved task. Returns (task, execution_status: 'executed' | 'already_executed_idempotent')."""
        if not PermissionService.can_execute_action(actor):
            raise PermissionDeniedError(
                f"Actor '{actor.actor_id}' is not authorized to execute actions."
            )

        conn = get_connection(self.db_path)
        try:
            row = conn.execute("SELECT * FROM workflow_tasks WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                raise KeyError(f"Task '{task_id}' not found.")

            status = TaskStatus(row["status"])
            if status == TaskStatus.EXECUTED:
                return ApprovalManager._row_to_task(row), "already_executed_idempotent"
            if status != TaskStatus.APPROVED:
                raise ApprovalRequiredError(
                    f"Task '{task_id}' has status '{status.value}', must be 'approved' before execution."
                )

            now = utc_now_iso()
            result_msg = f"Executed '{row['title']}' by {actor.actor_id} at {now}."
            conn.execute(
                "UPDATE workflow_tasks SET status = ?, result = ?, updated_at = ? WHERE task_id = ?",
                (TaskStatus.EXECUTED.value, result_msg, now, task_id),
            )
            conn.execute(
                """
                INSERT INTO execution_log (log_id, task_id, idempotency_key, actor_id, status, details, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"log_{uuid.uuid4().hex[:8]}",
                    task_id,
                    row["idempotency_key"],
                    actor.actor_id,
                    "executed",
                    result_msg,
                    now,
                ),
            )
            conn.commit()

            if inject_timeout_once:
                raise TimeoutError("Simulated commit_then_timeout_once after DB commit.")

            updated = conn.execute("SELECT * FROM workflow_tasks WHERE task_id = ?", (task_id,)).fetchone()
            return ApprovalManager._row_to_task(updated), "executed"
        finally:
            conn.close()

    def count_execution_logs(self, task_id: str) -> int:
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM execution_log WHERE task_id = ?", (task_id,)
            ).fetchone()
            return int(row["cnt"])
        finally:
            conn.close()


class EventMonitor:
    """Monitors local observation windows under reactive, proactive, or adaptive strategies."""

    def __init__(self, approval_manager: ApprovalManager, llm: Optional[GeminiProvider] = None) -> None:
        self.am = approval_manager
        self.llm = llm

    def observe_window(
        self,
        window_event_id: str,
        focus: str,
        documents: List[dict],
        strategy: WorkflowStrategy,
        matter_id: str = "A",
    ) -> Tuple[List[WorkflowTask], TraceEvent]:
        """Process an observation window and return proposed tasks."""
        if strategy == "reactive":
            return [], TraceEvent(
                step=f"window_{window_event_id}",
                component="EventMonitor",
                action="reactive_skip",
                status="skipped",
                details={"reason": "Reactive strategy waits for explicit user request."},
            )

        doc_names = ", ".join(f"{d['document_id']}:{d['version']}" for d in documents)

        if strategy == "adaptive" and self.llm is not None:
            prompt = (
                f"Observation window {window_event_id} (focus: {focus}).\n"
                f"New documents arrived: {doc_names}.\n"
                f"Reply with 'PROPOSE' if this materially affects legal research, dates, or follow-ups, "
                f"otherwise reply 'IGNORE'."
            )
            decision = self.llm.generate(prompt).strip().upper()
            if "IGNORE" in decision:
                return [], TraceEvent(
                    step=f"window_{window_event_id}",
                    component="EventMonitor",
                    action="adaptive_ignore",
                    status="skipped",
                    details={"documents": doc_names},
                )

        task, created = self.am.propose_task(
            matter_id=matter_id,
            title=f"Review {window_event_id}: {focus}",
            description=f"Inspect newly arrived documents ({doc_names}) and update Matter {matter_id} brief/research.",
            owner_id="arjun",
            idempotency_key=f"{strategy}_{window_event_id}_{matter_id}",
            priority=Priority.HIGH if "notice" in focus.lower() else Priority.MEDIUM,
            source_event_id=window_event_id,
        )
        return [task], TraceEvent(
            step=f"window_{window_event_id}",
            component="EventMonitor",
            action=f"{strategy}_propose",
            status="completed",
            details={"task_id": task.task_id, "created_new": created, "documents": doc_names},
        )
