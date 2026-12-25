"""Core Pydantic data models for VAIDH."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class VisibilityLevel(str, Enum):
    PUBLIC_RESEARCH = "public_research"
    MATTER_SHARED = "matter_shared"
    TEAM_INTERNAL = "team_internal"
    LAWYER_PRIVATE = "lawyer_private"


class Actor(BaseModel):
    actor_id: str
    name: str
    role: str
    org: str = "O1"
    matter: str
    allowed_matters: List[str]
    allowed_visibility: List[VisibilityLevel]
    may_approve_story_sandbox_actions: bool = False
    may_execute_approved_story_actions: bool = False
    employer: str = "Mehta & Rao Legal"


class ClientDocument(BaseModel):
    document_id: str
    version: str
    matter: str
    visibility: VisibilityLevel
    title: Optional[str] = None
    text: str
    source_file: Optional[str] = None


class CourtJudgment(BaseModel):
    document_id: str
    case_family_id: Optional[str] = None
    title: Optional[str] = None
    decision_date: Optional[str] = None
    text: str
    word_count: int
    text_sha256: str
    source_version: str = "clean_v1"


class UnitOutput(BaseModel):
    unit_id: str
    document_id: str
    source_version: str
    source_text_sha256: str
    annotation_status: str = "model_generated"
    data: Any


class TraceEvent(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    step: str
    component: str
    action: str
    status: str
    details: Dict[str, Any] = Field(default_factory=dict)
