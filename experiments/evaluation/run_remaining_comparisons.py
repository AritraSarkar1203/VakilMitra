"""Consolidated runner for remaining Task 1/2 2nd cases, ablation, and reduced-budget tests."""

import json
from pathlib import Path

from agents.legal_research_agent import LegalResearchAgent
from core.llm_provider import GeminiProvider
from core.orchestrator import OrchestrationMode, Orchestrator
from memory.context_strategies import ContextBuilder, ContextStrategy
from memory.memory_manager import MemoryManager
from tools.dataset_adapter import DatasetAdapter
from tools.retrieval_tools import RAGRetriever


def main() -> None:
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    adapter = DatasetAdapter("VAIDH_Agentic_AI_Data_230")
    actors = adapter.load_actors()
    nisha = actors["nisha"]

    out = {"task1_case2": [], "task2_case2": [], "ablation": [], "reduced_budget": []}

    # 1. Task 1 (2nd case: ambiguous request)
    ambig_goal = "Check the document and do the needful."
    for mode in ["single_agent", "sequential", "parallel", "adaptive"]:
        llm = GeminiProvider(temperature=0.2)
        orch = Orchestrator(llm)
        res = orch.run(ambig_goal, nisha, "A", "Matter A: Aster v Horizon.", mode=mode)  # type: ignore[arg-type]
        out["task1_case2"].append({"mode": mode, "outcome": res.outcome, "usage": res.usage})
        print(f"[T1-C2 | {mode}] outcome={res.outcome} calls={res.usage['model_calls']}")

    # 2. Task 2 (2nd case: R03 evolving context)
    mm = MemoryManager(db_path=results_dir / "phase2_memory.db")
    cb = ContextBuilder(mm)
    r03_q = "After the corrected response and meeting, what changed and what remains disputed?"
    for strat in ["recent_history", "full_history", "summarized", "hybrid_selective"]:
        ctx, stats, _ = cb.build_context(nisha, "A", r03_q, strategy=strat)  # type: ignore[arg-type]
        llm = GeminiProvider(temperature=0.2)
        llm.generate(f"{ctx}\n\nQuestion: {r03_q}")
        out["task2_case2"].append({**stats, "tokens": llm.usage.input_tokens + llm.usage.output_tokens, "time": round(llm.usage.elapsed_seconds, 3)})
        print(f"[T2-C2 | {strat}] ctx_chars={stats['context_chars']} tokens={llm.usage.input_tokens + llm.usage.output_tokens}")

    # 3. Component Ablation & 4. Reduced-Budget on R01 & R02
    retriever = RAGRetriever("VAIDH_Agentic_AI_Data_230")
    for qid, qtext in [("R01", "Does a no-dues certificate always end any payment claim?"), ("R02", "Does financial difficulty invalidate every settlement?")]:
        # Ablation: single_pass_rag (no iterative/citation/counterargument)
        llm_ab = GeminiProvider(temperature=0.2)
        rep_ab = LegalResearchAgent(llm_ab, retriever).investigate(qid, qtext, nisha, "A", strategy="single_pass_rag")
        out["ablation"].append({"question_id": qid, "variant": "no_iterative_no_citations", "verified": len(rep_ab.verified_citations), "tokens": rep_ab.usage["input_tokens"] + rep_ab.usage["output_tokens"]})

        # Reduced-budget: single_pass_rag with concise prompt
        llm_rb = GeminiProvider(temperature=0.0)
        hits = retriever.search_lexical(qtext, profile="metadata", top_k=2)
        llm_rb.generate(f"Summarize in 3 bullets using only: {[h['document_id'] for h in hits]}")
        out["reduced_budget"].append({"question_id": qid, "top_k": 2, "calls": llm_rb.usage.model_calls, "tokens": llm_rb.usage.input_tokens + llm_rb.usage.output_tokens, "time": round(llm_rb.usage.elapsed_seconds, 3)})
        print(f"[Ablation/Budget | {qid}] ab_tok={out['ablation'][-1]['tokens']} rb_tok={out['reduced_budget'][-1]['tokens']}")

    (results_dir / "additional_comparisons.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Saved results/additional_comparisons.json")


if __name__ == "__main__":
    main()
