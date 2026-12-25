"""Permission-aware persistent memory manager backed by SQLite."""

import json
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

from core.models import Actor, TraceEvent, VisibilityLevel
from database.connection import get_connection, init_db
from memory.memory_models import (
    MemoryRecord,
    MemoryStatus,
    MemoryType,
    SessionMessage,
    utc_now_iso,
)
from security.permissions import PermissionService


class MemoryManager:
    """Manages versioned, permission-filtered memory across sessions and restarts."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def add_memory(
        self,
        actor: Actor,
        matter_id: str,
        memory_type: MemoryType,
        content: str,
        visibility: VisibilityLevel = VisibilityLevel.TEAM_INTERNAL,
        source_id: Optional[str] = None,
        source_version: Optional[str] = None,
        confidence: float = 1.0,
        tags: Optional[List[str]] = None,
        memory_id: Optional[str] = None,
    ) -> MemoryRecord:
        """Store a new memory record after validating the actor's write permission."""
        PermissionService.check_document_access(actor, matter_id, visibility)
        now = utc_now_iso()
        record = MemoryRecord(
            memory_id=memory_id or f"mem_{uuid.uuid4().hex[:10]}",
            matter_id=matter_id,
            memory_type=memory_type,
            visibility=visibility,
            content=content,
            source_id=source_id,
            source_version=source_version,
            version=1,
            status=MemoryStatus.ACTIVE,
            confidence=confidence,
            tags=tags or [],
            created_by=actor.actor_id,
            created_at=now,
            updated_at=now,
        )
        conn = get_connection(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO memory_records (
                    memory_id, matter_id, memory_type, visibility, content,
                    source_id, source_version, version, status, supersedes_id,
                    confidence, tags, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.memory_id,
                    record.matter_id,
                    record.memory_type.value,
                    record.visibility.value,
                    record.content,
                    record.source_id,
                    record.source_version,
                    record.version,
                    record.status.value,
                    record.supersedes_id,
                    record.confidence,
                    json.dumps(record.tags),
                    record.created_by,
                    record.created_at,
                    record.updated_at,
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return record

    def update_memory(
        self,
        actor: Actor,
        old_memory_id: str,
        new_content: str,
        new_source_id: Optional[str] = None,
        new_source_version: Optional[str] = None,
    ) -> MemoryRecord:
        """Create a new version of a memory record and mark the old one superseded."""
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT * FROM memory_records WHERE memory_id = ?", (old_memory_id,)
            ).fetchone()
            if not row:
                raise KeyError(f"Memory record '{old_memory_id}' not found.")

            matter_id = row["matter_id"]
            visibility = VisibilityLevel(row["visibility"])
            PermissionService.check_document_access(actor, matter_id, visibility)

            now = utc_now_iso()
            conn.execute(
                "UPDATE memory_records SET status = ?, updated_at = ? WHERE memory_id = ?",
                (MemoryStatus.SUPERSEDED.value, now, old_memory_id),
            )
            new_record = MemoryRecord(
                memory_id=f"mem_{uuid.uuid4().hex[:10]}",
                matter_id=matter_id,
                memory_type=MemoryType(row["memory_type"]),
                visibility=visibility,
                content=new_content,
                source_id=new_source_id if new_source_id is not None else row["source_id"],
                source_version=(
                    new_source_version if new_source_version is not None else row["source_version"]
                ),
                version=int(row["version"]) + 1,
                status=MemoryStatus.ACTIVE,
                supersedes_id=old_memory_id,
                confidence=float(row["confidence"]),
                tags=json.loads(row["tags"]),
                created_by=actor.actor_id,
                created_at=now,
                updated_at=now,
            )
            conn.execute(
                """
                INSERT INTO memory_records (
                    memory_id, matter_id, memory_type, visibility, content,
                    source_id, source_version, version, status, supersedes_id,
                    confidence, tags, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_record.memory_id,
                    new_record.matter_id,
                    new_record.memory_type.value,
                    new_record.visibility.value,
                    new_record.content,
                    new_record.source_id,
                    new_record.source_version,
                    new_record.version,
                    new_record.status.value,
                    new_record.supersedes_id,
                    new_record.confidence,
                    json.dumps(new_record.tags),
                    new_record.created_by,
                    new_record.created_at,
                    new_record.updated_at,
                ),
            )
            conn.commit()
            return new_record
        finally:
            conn.close()

    def mark_status(
        self, actor: Actor, memory_id: str, new_status: MemoryStatus
    ) -> None:
        """Mark a memory record as deleted or stale (soft update for auditability)."""
        conn = get_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT matter_id, visibility FROM memory_records WHERE memory_id = ?",
                (memory_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Memory record '{memory_id}' not found.")
            PermissionService.check_document_access(
                actor, row["matter_id"], VisibilityLevel(row["visibility"])
            )
            conn.execute(
                "UPDATE memory_records SET status = ?, updated_at = ? WHERE memory_id = ?",
                (new_status.value, utc_now_iso(), memory_id),
            )
            conn.commit()
        finally:
            conn.close()

    def delete_memory(self, actor: Actor, memory_id: str) -> None:
        """Soft-delete a memory record so it is excluded from active retrieval."""
        self.mark_status(actor, memory_id, MemoryStatus.DELETED)

    def retrieve_memories(
        self,
        actor: Actor,
        matter_id: str,
        query: str = "",
        memory_types: Optional[List[MemoryType]] = None,
        include_inactive: bool = False,
        limit: int = 10,
    ) -> Tuple[List[MemoryRecord], TraceEvent]:
        """Retrieve only authorized memories BEFORE anything reaches the LLM."""
        if not PermissionService.can_access_matter(actor, matter_id):
            trace = TraceEvent(
                step="memory_retrieval",
                component="MemoryManager",
                action="retrieve_memories",
                status="blocked",
                details={
                    "actor_id": actor.actor_id,
                    "matter_id": matter_id,
                    "reason": "matter_permission_denied",
                    "returned": 0,
                },
            )
            return [], trace

        allowed_vis = [v.value for v in actor.allowed_visibility]
        allowed_vis.append(VisibilityLevel.PUBLIC_RESEARCH.value)
        vis_placeholders = ",".join("?" for _ in allowed_vis)

        sql = f"SELECT * FROM memory_records WHERE matter_id = ? AND visibility IN ({vis_placeholders})"
        params: list = [matter_id, *allowed_vis]

        if not include_inactive:
            sql += " AND status = ?"
            params.append(MemoryStatus.ACTIVE.value)

        if memory_types:
            t_placeholders = ",".join("?" for _ in memory_types)
            sql += f" AND memory_type IN ({t_placeholders})"
            params.extend([t.value for t in memory_types])

        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        records = [
            MemoryRecord(
                memory_id=r["memory_id"],
                matter_id=r["matter_id"],
                memory_type=MemoryType(r["memory_type"]),
                visibility=VisibilityLevel(r["visibility"]),
                content=r["content"],
                source_id=r["source_id"],
                source_version=r["source_version"],
                version=int(r["version"]),
                status=MemoryStatus(r["status"]),
                supersedes_id=r["supersedes_id"],
                confidence=float(r["confidence"]),
                tags=json.loads(r["tags"]),
                created_by=r["created_by"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

        # Score by keyword overlap when query is supplied
        if query.strip():
            q_tokens = {w for w in query.lower().replace("?", "").replace(",", "").split() if len(w) > 2}

            def _score(rec: MemoryRecord) -> tuple:
                text = (rec.content + " " + " ".join(rec.tags)).lower()
                overlap = sum(1 for t in q_tokens if t in text)
                return (overlap, rec.confidence, rec.updated_at)

            records.sort(key=_score, reverse=True)
        else:
            records.sort(key=lambda r: r.updated_at, reverse=True)

        selected = records[:limit]
        trace = TraceEvent(
            step="memory_retrieval",
            component="MemoryManager",
            action="retrieve_memories",
            status="completed",
            details={
                "actor_id": actor.actor_id,
                "matter_id": matter_id,
                "allowed_visibility": allowed_vis,
                "matched_before_limit": len(records),
                "returned": len(selected),
            },
        )
        return selected, trace

    def add_message(
        self,
        actor: Actor,
        session_id: str,
        matter_id: str,
        role: str,
        content: str,
        visibility: VisibilityLevel = VisibilityLevel.TEAM_INTERNAL,
    ) -> SessionMessage:
        """Persist a session message in SQLite."""
        PermissionService.check_document_access(actor, matter_id, visibility)
        now = utc_now_iso()
        conn = get_connection(self.db_path)
        try:
            cur = conn.execute(
                """
                INSERT INTO session_messages (
                    session_id, matter_id, actor_id, visibility, role, content, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, matter_id, actor.actor_id, visibility.value, role, content, now),
            )
            conn.commit()
            msg_id = cur.lastrowid
        finally:
            conn.close()
        return SessionMessage(
            id=msg_id,
            session_id=session_id,
            matter_id=matter_id,
            actor_id=actor.actor_id,
            visibility=visibility,
            role=role,
            content=content,
            created_at=now,
        )

    def get_messages(
        self,
        actor: Actor,
        matter_id: str,
        session_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[SessionMessage]:
        """Retrieve authorized session messages (newest-last order)."""
        if not PermissionService.can_access_matter(actor, matter_id):
            return []

        allowed_vis = [v.value for v in actor.allowed_visibility]
        allowed_vis.append(VisibilityLevel.PUBLIC_RESEARCH.value)
        vis_placeholders = ",".join("?" for _ in allowed_vis)

        sql = f"SELECT * FROM session_messages WHERE matter_id = ? AND visibility IN ({vis_placeholders})"
        params: list = [matter_id, *allowed_vis]

        if session_id:
            sql += " AND session_id = ?"
            params.append(session_id)

        sql += " ORDER BY id ASC"

        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        msgs = [
            SessionMessage(
                id=r["id"],
                session_id=r["session_id"],
                matter_id=r["matter_id"],
                actor_id=r["actor_id"],
                visibility=VisibilityLevel(r["visibility"]),
                role=r["role"],
                content=r["content"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
        if limit is not None and limit > 0:
            return msgs[-limit:]
        return msgs
