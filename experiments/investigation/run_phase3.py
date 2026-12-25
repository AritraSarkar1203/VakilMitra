"""Phase 3 Experiment: Compare 4 investigation strategies on R01 and R02."""

import json
from pathlib import Path

from agents.legal_research_agent import InvestigationStrategy, LegalResearchAgent
from core.llm_provider import GeminiProvider
from tools.dataset_adapter import DatasetAdapter
from tools.retrieval_tools import RAGRetriever


def main() -> None:
    data_dir = Path("VAIDH_Agentic_AI_Data_230")
    adapter = DatasetAdapter(data_dir)
    actors = adapter.load_actors()
    retriever = RAGRetriever(data_dir)

    questions = []
    with (data_dir / "research" / "questions.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            q = json.loads(line)
            if q["question_id"] in ("R01", "R02"):
                questions.append(q)

    strategies: list[InvestigationStrategy] = [
        "single_pass_rag",
        "iterative_rag",
        "citation_exploration",
        "adaptive_investigation",
    ]

    all_results = []
    adaptive_md = []

    for q in questions:
        qid = q["question_id"]
        actor = actors[q["actor_id"]]
        for strat in strategies:
            llm = GeminiProvider(temperature=0.2)
            agent = LegalResearchAgent(llm, retriever)
            res = agent.investigate(
                question_id=qid,
                question=q["question"],
                actor=actor,
                matter_id=q["matter"],
                strategy=strat,
                seed_document_ids=q.get("seed_document_ids", []),
            )
            all_results.append(res.model_dump())
            print(
                f"[{qid} | {strat}] docs={len(res.evidence_ids)} | verified={len(res.verified_citations)} "
                f"| calls={res.usage['model_calls']} | tokens={res.usage['input_tokens']}+{res.usage['output_tokens']} "
                f"| time={res.usage['elapsed_seconds']}s"
            )
            if strat == "adaptive_investigation":
                adaptive_md.append(f"# {qid} — Adaptive Investigation Report\n\n{res.report}\n")

    Path("results").mkdir(exist_ok=True)
    Path("results/phase3_comparison.json").write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    Path("results/r01_r02_adaptive_reports.md").write_text("\n---\n\n".join(adaptive_md), encoding="utf-8")
    print("Saved results/phase3_comparison.json and results/r01_r02_adaptive_reports.md")


if __name__ == "__main__":
    main()
