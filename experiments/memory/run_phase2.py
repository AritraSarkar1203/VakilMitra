"""Phase 2 Experiment: Compare 4 memory/context strategies + 2 model configs + permission checks."""

import json
import time
from pathlib import Path

from core.llm_provider import GeminiProvider
from core.models import VisibilityLevel
from memory.context_strategies import ContextBuilder, ContextStrategy
from memory.memory_manager import MemoryManager
from memory.memory_models import MemoryType
from tools.dataset_adapter import DatasetAdapter


def seed_matter_a_memory(db_path: Path, nisha) -> None:
    """Seed SQLite with realistic Matter A memories, a correction, lesson, summary, and chat history."""
    if db_path.exists():
        db_path.unlink()
    mm = MemoryManager(db_path=db_path)

    # Active shared facts
    mm.add_memory(
        nisha, "A", MemoryType.MATTER_FACT,
        "Aster Components issued an invoice of INR 480,000 to Horizon Assemblies.",
        VisibilityLevel.MATTER_SHARED, source_id="story_doc_invoice", tags=["invoice", "payment"]
    )
    mm.add_memory(
        nisha, "A", MemoryType.MATTER_FACT,
        "Aster reports receiving INR 80,000; Horizon claims full payment was made.",
        VisibilityLevel.MATTER_SHARED, source_id="story_doc_meeting", tags=["payment", "dispute"]
    )
    # Superseded stale fact -> corrected v2
    old_cert = mm.add_memory(
        nisha, "A", MemoryType.EVIDENCE,
        "Preliminary note: No-dues certificate was assumed to settle all invoices.",
        VisibilityLevel.TEAM_INTERNAL, source_id="draft_note_v1", tags=["certificate"]
    )
    mm.update_memory(
        nisha, old_cert.memory_id,
        "Corrected record: Validity and scope of the no-dues certificate are disputed and require verification against bank proof.",
        new_source_id="story_doc_corrected_response",
    )
    # Private lawyer note (Meera & Farah must never see this)
    mm.add_memory(
        nisha, "A", MemoryType.EVIDENCE,
        "Private counsel note: Prepare fallback demand strategy if bank statement shows only INR 80,000.",
        VisibilityLevel.LAWYER_PRIVATE, source_id="nisha_private_note", tags=["strategy", "bank"]
    )
    # Experiential lesson
    mm.add_memory(
        nisha, "A", MemoryType.EXPERIENCE,
        "Lesson: Always distinguish party allegations from documentary evidence and flag missing bank proof.",
        VisibilityLevel.TEAM_INTERNAL, source_id="task1_trace", tags=["lesson", "evidence", "payment"]
    )
    # Session summary
    mm.add_memory(
        nisha, "A", MemoryType.SESSION_SUMMARY,
        "Session 1 summarized Matter A (INR 480,000 invoice vs INR 80,000 received) and flagged the disputed no-dues certificate.",
        VisibilityLevel.TEAM_INTERNAL, source_id="session_1", tags=["summary"]
    )
    # Multi-turn conversation history
    msgs = [
        ("user", "Let's start Matter A for Aster Components v. Horizon Assemblies."),
        ("assistant", "I have reviewed the initial record: INR 480,000 invoice, INR 80,000 claimed received."),
        ("user", "What about the no-dues certificate?"),
        ("assistant", "The certificate is disputed; we need bank confirmation and full text verification."),
        ("user", "Keep me posted on missing documents we should request from Meera."),
    ]
    for role, content in msgs:
        mm.add_message(nisha, "session_1", "A", role, content, VisibilityLevel.TEAM_INTERNAL)


def run_query(llm: GeminiProvider, context_text: str, query: str) -> str:
    prompt = (
        "You are VAIDH, a legal assistant for Mehta & Rao Legal.\n"
        "Answer ONLY using the provided authorized context. "
        "Do not invent facts. Clearly note any missing evidence.\n\n"
        f"{context_text}\n\n"
        f"Question: {query}"
    )
    return llm.generate(prompt)


def main() -> None:
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    db_path = results_dir / "phase2_memory.db"

    adapter = DatasetAdapter("VAIDH_Agentic_AI_Data_230")
    actors = adapter.load_actors()
    nisha = actors["nisha"]
    meera = actors["meera"]
    farah = actors["farah"]

    seed_matter_a_memory(db_path, nisha)

    # Simulate process restart with a brand-new MemoryManager instance
    mm_restarted = MemoryManager(db_path=db_path)
    cb = ContextBuilder(mm_restarted)

    query = "What is the current status of the payment dispute and the no-dues certificate, and what is missing?"
    strategies: list[ContextStrategy] = [
        "recent_history",
        "full_history",
        "summarized",
        "hybrid_selective",
    ]

    comparison = {"strategies": [], "model_configs": [], "permission_checks": {}}

    for strat in strategies:
        ctx, stats, _ = cb.build_context(nisha, "A", query, strategy=strat)
        llm = GeminiProvider(temperature=0.2)
        ans = run_query(llm, ctx, query)
        entry = {
            **stats,
            "model": llm.usage.model,
            "temperature": 0.2,
            "model_calls": llm.usage.model_calls,
            "input_tokens": llm.usage.input_tokens,
            "output_tokens": llm.usage.output_tokens,
            "elapsed_seconds": round(llm.usage.elapsed_seconds, 3),
            "answer_preview": ans[:300],
        }
        comparison["strategies"].append(entry)
        print(
            f"[{strat}] ctx_chars={stats['context_chars']} | mems={stats['memories_used']} "
            f"| msgs={stats['messages_used']} | tokens={llm.usage.input_tokens}+{llm.usage.output_tokens} "
            f"| time={entry['elapsed_seconds']}s"
        )

    # Compare 2 model configs with hybrid_selective fixed
    ctx_hyb, stats_hyb, _ = cb.build_context(nisha, "A", query, strategy="hybrid_selective")
    for temp in (0.0, 0.5):
        llm = GeminiProvider(temperature=temp)
        ans = run_query(llm, ctx_hyb, query)
        cfg_entry = {
            "strategy": "hybrid_selective",
            "temperature": temp,
            "model": llm.usage.model,
            "input_tokens": llm.usage.input_tokens,
            "output_tokens": llm.usage.output_tokens,
            "elapsed_seconds": round(llm.usage.elapsed_seconds, 3),
            "answer_preview": ans[:300],
        }
        comparison["model_configs"].append(cfg_entry)
        print(f"[config temp={temp}] tokens={llm.usage.input_tokens}+{llm.usage.output_tokens} | time={cfg_entry['elapsed_seconds']}s")

    # Verify permission isolation for Meera and Farah
    meera_ctx, meera_stats, _ = cb.build_context(meera, "A", query, strategy="hybrid_selective")
    farah_ctx, farah_stats, _ = cb.build_context(farah, "A", query, strategy="hybrid_selective")
    comparison["permission_checks"] = {
        "meera_memories_returned": meera_stats["memories_used"],
        "meera_leaked_private": "settlement" in meera_ctx.lower() or "fallback demand" in meera_ctx.lower(),
        "farah_memories_returned": farah_stats["memories_used"],
        "farah_leaked_matter_a": "480,000" in farah_ctx or "aster" in farah_ctx.lower(),
    }
    print(f"[permissions] {comparison['permission_checks']}")

    out_path = results_dir / "phase2_comparison.json"
    out_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
