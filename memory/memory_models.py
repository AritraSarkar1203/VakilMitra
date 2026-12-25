"""Pydantic models for VAIDH Phase 2 persistent memory."""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field

from core.models import VisibilityLevel


class MemoryType(str, Enum):
    CONVERSATION = "conversation"
    MATTER_FACT = "matter_fact"
    EVIDENCE = "evidence"
    SESSION_SUMMARY = "session_summary"
    EXPERIENCE = "experience"


class MemoryStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DELETED = "deleted"
    STALE = "stale"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryRecord(BaseModel):
    memory_id: str
    matter_id: str
    memory_type: MemoryType
    visibility: VisibilityLevel = VisibilityLevel.TEAM_INTERNAL
    content: str
    source_id: Optional[str] = None
    source_version: Optional[str] = None
    version: int = 1
    status: MemoryStatus = MemoryStatus.ACTIVE
    supersedes_id: Optional[str] = None
    confidence: float = 1.0
    tags: List[str] = Field(default_factory=list)
    created_by: str
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class SessionMessage(BaseModel):
    id: Optional[int] = None
    session_id: str
    matter_id: str
    actor_id: str
    visibility: VisibilityLevel = VisibilityLevel.TEAM_INTERNAL
    role: str  # user, assistant, system
    content: str
    created_at: str = Field(default_factory=utc_now_iso)
