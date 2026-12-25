"""Pydantic models for VAIDH Phase 4 workflows."""

from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field

from memory.memory_models import utc_now_iso

WorkflowStrategy = Literal["reactive", "proactive", "adaptive"]


class TaskStatus(str, Enum):
    SUGGESTED = "suggested"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    FAILED = "failed"


class Priority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class WorkflowTask(BaseModel):
    task_id: str
    matter_id: str
    title: str
    description: str
    owner_id: str
    priority: Priority = Priority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING_APPROVAL
    idempotency_key: str
    source_event_id: Optional[str] = None
    approved_by: Optional[str] = None
    result: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
