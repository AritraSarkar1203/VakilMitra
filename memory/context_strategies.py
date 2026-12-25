"""Four memory & context engineering strategies for VAIDH Phase 2."""

from typing import Dict, List, Literal, Tuple

from core.models import Actor, TraceEvent
from memory.memory_manager import MemoryManager
from memory.memory_models import MemoryType

ContextStrategy = Literal[
    "recent_history",
    "full_history",
    "summarized",
    "hybrid_selective",
]


class ContextBuilder:
    """Constructs permission-filtered prompt context under one of four strategies."""

    def __init__(self, memory_manager: MemoryManager) -> None:
        self.mm = memory_manager

    def build_context(
        self,
        actor: Actor,
        matter_id: str,
        query: str,
        strategy: ContextStrategy = "hybrid_selective",
        recent_n: int = 3,
    ) -> Tuple[str, Dict, List[TraceEvent]]:
        """Return (context_text, stats_dict, traces)."""
        traces: List[TraceEvent] = []
        sections: List[str] = []
        memories_used = 0
        messages_used = 0

        if strategy == "recent_history":
            msgs = self.mm.get_messages(actor, matter_id, limit=recent_n)
            messages_used = len(msgs)
            if msgs:
                sections.append(
                    "## Recent Conversation\n"
                    + "\n".join(f"- [{m.role}] {m.content}" for m in msgs)
                )

        elif strategy == "full_history":
            mems, tr = self.mm.retrieve_memories(
                actor, matter_id, query="", include_inactive=False, limit=100
            )
            traces.append(tr)
            memories_used = len(mems)
            if mems:
                sections.append(
                    "## All Active Matter Memories\n"
                    + "\n".join(
                        f"- [{m.memory_type.value} v{m.version}] {m.content} (source={m.source_id})"
                        for m in mems
                    )
                )
            msgs = self.mm.get_messages(actor, matter_id, limit=None)
            messages_used = len(msgs)
            if msgs:
                sections.append(
                    "## Full Conversation History\n"
                    + "\n".join(f"- [{m.role}] {m.content}" for m in msgs)
                )

        elif strategy == "summarized":
            sums, tr = self.mm.retrieve_memories(
                actor,
                matter_id,
                query=query,
                memory_types=[MemoryType.SESSION_SUMMARY],
                limit=5,
            )
            traces.append(tr)
            memories_used = len(sums)
            if sums:
                sections.append(
                    "## Session Summaries\n"
                    + "\n".join(f"- {m.content}" for m in sums)
                )
            msgs = self.mm.get_messages(actor, matter_id, limit=2)
            messages_used = len(msgs)
            if msgs:
                sections.append(
                    "## Latest Messages\n"
                    + "\n".join(f"- [{m.role}] {m.content}" for m in msgs)
                )

        elif strategy == "hybrid_selective":
            # 1. Core active facts and evidence matching the query
            facts, tr1 = self.mm.retrieve_memories(
                actor,
                matter_id,
                query=query,
                memory_types=[MemoryType.MATTER_FACT, MemoryType.EVIDENCE],
                limit=6,
            )
            traces.append(tr1)
            # 2. Transferable lessons from past runs
            lessons, tr2 = self.mm.retrieve_memories(
                actor,
                matter_id,
                query=query,
                memory_types=[MemoryType.EXPERIENCE],
                limit=2,
            )
            traces.append(tr2)
            # 3. Latest session summary
            sums, tr3 = self.mm.retrieve_memories(
                actor,
                matter_id,
                query=query,
                memory_types=[MemoryType.SESSION_SUMMARY],
                limit=1,
            )
            traces.append(tr3)

            memories_used = len(facts) + len(lessons) + len(sums)
            if facts:
                sections.append(
                    "## Relevant Active Facts & Evidence\n"
                    + "\n".join(
                        f"- [{m.memory_type.value} v{m.version}] {m.content} (source={m.source_id})"
                        for m in facts
                    )
                )
            if lessons:
                sections.append(
                    "## Selected Execution Lessons\n"
                    + "\n".join(f"- {m.content}" for m in lessons)
                )
            if sums:
                sections.append(
                    "## Latest Session Summary\n"
                    + "\n".join(f"- {m.content}" for m in sums)
                )

            msgs = self.mm.get_messages(actor, matter_id, limit=2)
            messages_used = len(msgs)
            if msgs:
                sections.append(
                    "## Latest Messages\n"
                    + "\n".join(f"- [{m.role}] {m.content}" for m in msgs)
                )

        context_text = "\n\n".join(sections) if sections else "(No authorized context available.)"
        stats = {
            "strategy": strategy,
            "context_chars": len(context_text),
            "approx_tokens": max(1, len(context_text) // 4),
            "memories_used": memories_used,
            "messages_used": messages_used,
        }
        traces.append(
            TraceEvent(
                step="context_build",
                component="ContextBuilder",
                action=f"build_{strategy}",
                status="completed",
                details=stats,
            )
        )
        return context_text, stats, traces
