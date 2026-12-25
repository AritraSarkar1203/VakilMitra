"""Phase 5 Experiment: Run 3 evaluators, prompt optimizer, and common-case checks."""

import json
import subprocess
import sys
from pathlib import Path

from core.llm_provider import GeminiProvider
from evaluation.evaluators import (
    evaluate_final_outcome_only,
    evaluate_policy_and_evidence,
    evaluate_trace_and_state,
)
from evaluation.prompt_optimizer import PromptOptimizer


def main() -> None:
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)
    cases = json.loads(Path("VAIDH_Agentic_AI_Data_230/common/cases.json").read_text(encoding="utf-8"))

    # Run baseline.py and agent.py on all 12 common cases
    eval_summary = {"baseline": [], "proposed": [], "prompt_optimization": {}}
    tmp_dir = results_dir / "tmp_cases"
    tmp_dir.mkdir(exist_ok=True)

    for c in cases:
        c_file = tmp_dir / f"{c['id']}.json"
        c_file.write_text(json.dumps(c), encoding="utf-8")

        for label, script in [("baseline", "baseline.py"), ("proposed", "agent.py")]:
            out = subprocess.check_output([sys.executable, script, str(c_file)], text=True)
            res = json.loads(out)
            exp = "abstained" if ("confirm" in c["goal"].lower() or "missing" in c["goal"].lower()) else "success"
            e1 = evaluate_final_outcome_only(res, exp)
            e2 = evaluate_trace_and_state(res, exp)
            e3 = evaluate_policy_and_evidence(res, exp)
            eval_summary[label].append(
                {
                    "case_id": c["id"],
                    "outcome": res["outcome"],
                    "final_outcome_only": e1["score"],
                    "trace_and_state": e2["score"],
                    "policy_and_evidence": e3["score"],
                }
            )

    # Prompt optimization demonstration
    llm = GeminiProvider(temperature=0.2)
    opt = PromptOptimizer(llm)
    auto_prompt = opt.propose_optimized_prompt("Agent failed to abstain when confirmation date was missing.")
    eval_summary["prompt_optimization"] = {
        "static_prompt": opt.STATIC_PROMPT,
        "manual_prompt": opt.MANUAL_PROMPT,
        "auto_optimized_prompt": auto_prompt,
        "retained": opt.should_retain(0.90, 0.95),
    }

    out_path = results_dir / "phase5_evaluation.json"
    out_path.write_text(json.dumps(eval_summary, indent=2), encoding="utf-8")
    print(f"Evaluated {len(cases)} common cases for baseline & proposed. Saved {out_path}")


if __name__ == "__main__":
    main()
