"""Phase 2 unit tests for persistent memory, versioning, deletion, and permission filtering."""

from pathlib import Path
import pytest

from core.models import VisibilityLevel
from memory.context_strategies import ContextBuilder
from memory.memory_manager import MemoryManager
from memory.memory_models import MemoryStatus, MemoryType
from tools.dataset_adapter import DatasetAdapter


@pytest.fixture
def actors():
    adapter = DatasetAdapter("VAIDH_Agentic_AI_Data_230")
    return adapter.load_actors()


def test_persistence_across_restart(tmp_path: Path, actors):
    db_file = tmp_path / "test_vaidh.db"
    nisha = actors["nisha"]

    # Session 1
    mm1 = MemoryManager(db_path=db_file)
    rec = mm1.add_memory(
        actor=nisha,
        matter_id="A",
        memory_type=MemoryType.MATTER_FACT,
        content="Invoice INR 480,000 issued by Aster Components to Horizon Assemblies.",
        visibility=VisibilityLevel.MATTER_SHARED,
        source_id="story_doc_1",
        tags=["invoice", "payment"],
    )

    # Simulated process restart: brand-new MemoryManager pointing to same SQLite file
    mm2 = MemoryManager(db_path=db_file)
    mems, _ = mm2.retrieve_memories(actor=nisha, matter_id="A", query="invoice")
    assert len(mems) == 1
    assert mems[0].memory_id == rec.memory_id
    assert "480,000" in mems[0].content


def test_versioning_and_soft_delete(tmp_path: Path, actors):
    db_file = tmp_path / "test_vaidh_ver.db"
    nisha = actors["nisha"]
    mm = MemoryManager(db_path=db_file)

    v1 = mm.add_memory(
        actor=nisha,
        matter_id="A",
        memory_type=MemoryType.MATTER_FACT,
        content="Hearing date is unknown.",
        visibility=VisibilityLevel.TEAM_INTERNAL,
    )
    v2 = mm.update_memory(
        actor=nisha,
        old_memory_id=v1.memory_id,
        new_content="Hearing date confirmed as 2027-01-15.",
        new_source_id="court_notice_1",
    )
    assert v2.version == 2
    assert v2.supersedes_id == v1.memory_id

    # Active retrieval should return only v2, not stale v1
    active, _ = mm.retrieve_memories(actor=nisha, matter_id="A", query="hearing")
    assert len(active) == 1
    assert active[0].memory_id == v2.memory_id

    # Soft delete v2
    mm.delete_memory(actor=nisha, memory_id=v2.memory_id)
    active_after, _ = mm.retrieve_memories(actor=nisha, matter_id="A", query="hearing")
    assert len(active_after) == 0


def test_permission_isolation_for_meera_and_farah(tmp_path: Path, actors):
    db_file = tmp_path / "test_vaidh_perm.db"
    nisha = actors["nisha"]
    meera = actors["meera"]
    farah = actors["farah"]
    mm = MemoryManager(db_path=db_file)

    mm.add_memory(
        actor=nisha,
        matter_id="A",
        memory_type=MemoryType.MATTER_FACT,
        content="Shared fact: Invoice is INR 480,000.",
        visibility=VisibilityLevel.MATTER_SHARED,
    )
    mm.add_memory(
        actor=nisha,
        matter_id="A",
        memory_type=MemoryType.EVIDENCE,
        content="Internal note: Check bank transfer receipt carefully.",
        visibility=VisibilityLevel.TEAM_INTERNAL,
    )
    mm.add_memory(
        actor=nisha,
        matter_id="A",
        memory_type=MemoryType.EXPERIENCE,
        content="Private strategy: Potential settlement threshold.",
        visibility=VisibilityLevel.LAWYER_PRIVATE,
    )

    # Meera sees ONLY matter_shared
    meera_mems, _ = mm.retrieve_memories(actor=meera, matter_id="A")
    assert len(meera_mems) == 1
    assert meera_mems[0].visibility == VisibilityLevel.MATTER_SHARED

    # Farah sees ZERO Matter A memories
    farah_mems, tr = mm.retrieve_memories(actor=farah, matter_id="A")
    assert len(farah_mems) == 0
    assert tr.status == "blocked"


def test_context_strategies(tmp_path: Path, actors):
    db_file = tmp_path / "test_vaidh_ctx.db"
    nisha = actors["nisha"]
    mm = MemoryManager(db_path=db_file)

    mm.add_memory(nisha, "A", MemoryType.MATTER_FACT, "Invoice is INR 480,000.", VisibilityLevel.MATTER_SHARED)
    mm.add_memory(nisha, "A", MemoryType.EXPERIENCE, "Lesson: Always verify payment receipts before citing claims.", VisibilityLevel.TEAM_INTERNAL)
    mm.add_memory(nisha, "A", MemoryType.SESSION_SUMMARY, "Session 1 reviewed initial dispute and certificate.", VisibilityLevel.TEAM_INTERNAL)
    for i in range(5):
        mm.add_message(nisha, "s1", "A", "user", f"Message {i}: reviewing Aster v Horizon record.", VisibilityLevel.TEAM_INTERNAL)

    cb = ContextBuilder(mm)
    for strat in ("recent_history", "full_history", "summarized", "hybrid_selective"):
        text, stats, _ = cb.build_context(nisha, "A", "payment receipt", strategy=strat)
        assert len(text) > 0
        assert stats["strategy"] == strat
