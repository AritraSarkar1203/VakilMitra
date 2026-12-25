"""Phase 1 Experiment: Compare single_agent, sequential, parallel, and adaptive orchestration."""

import json
from pathlib import Path

from core.llm_provider import GeminiProvider
from core.orchestrator import Orchestrator, OrchestrationMode
from tools.dataset_adapter import DatasetAdapter


def load_matter_a_initial_context(data_dir: Path) -> str:
    """Load initial Matter A documents from story/initial_workspace.json."""
    ws_path = data_dir / "story" / "initial_workspace.json"
    ws = json.loads(ws_path.read_text(encoding="utf-8"))
    docs = ws.get("documents", [])
    parts = [f"[{d.get('id', 'doc')}] {d.get('text', '')}" for d in docs]
    return "\n\n".join(parts) if parts else "Matter A: Aster Components v. Horizon Assemblies (INR 480,000 invoice, INR 80,000 paid, disputed no-dues certificate)."


def main() -> None:
    adapter = DatasetAdapter("VAIDH_Agentic_AI_Data_230")
    actors = adapter.load_actors()
    nisha = actors["nisha"]
    context_text = load_matter_a_initial_context(adapter.data_dir)

    goal = (
        "Prepare a preliminary brief for Matter A (Aster Components v. Horizon Assemblies) "
        "covering confirmed facts, party claims, disputed no-dues certificate issues, and missing information."
    )

    modes: list[OrchestrationMode] = ["single_agent", "sequential", "parallel", "adaptive"]
    results = []

    for mode in modes:
        llm = GeminiProvider()
        orch = Orchestrator(llm)
        res = orch.run(goal=goal, actor=nisha, matter_id="A", context_text=context_text, mode=mode)
        results.append(res.model_dump())
        print(f"[{mode}] outcome={res.outcome} | calls={res.usage['model_calls']} | tokens={res.usage['input_tokens']}+{res.usage['output_tokens']} | time={res.usage['elapsed_seconds']}s")

        if mode == "adaptive":
            Path("results").mkdir(exist_ok=True)
            Path("results/matter_a_preliminary_brief.md").write_text(res.output, encoding="utf-8")

    Path("results").mkdir(exist_ok=True)
    Path("results/phase1_comparison.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Saved results/phase1_comparison.json and results/matter_a_preliminary_brief.md")


if __name__ == "__main__":
    main()
