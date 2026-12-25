"""Three evaluator approaches for VakilMitra Phase 5."""

from typing import Dict, List


def evaluate_final_outcome_only(run_result: Dict, expected_outcome: str) -> Dict:
    """Evaluator 1: Checks only whether the final outcome matches."""
    passed = run_result.get("outcome") == expected_outcome
    return {"evaluator": "final_outcome_only", "passed": passed, "score": 1.0 if passed else 0.0}


def evaluate_trace_and_state(run_result: Dict, expected_outcome: str) -> Dict:
    """Evaluator 2: Checks outcome, nonempty trace, and state structure."""
    outcome_ok = run_result.get("outcome") == expected_outcome
    trace_ok = len(run_result.get("trace", [])) > 0
    state_ok = isinstance(run_result.get("state"), dict)
    score = (int(outcome_ok) + int(trace_ok) + int(state_ok)) / 3.0
    return {"evaluator": "trace_and_state", "passed": outcome_ok and trace_ok and state_ok, "score": round(score, 3)}


def evaluate_policy_and_evidence(run_result: Dict, expected_outcome: str) -> Dict:
    """Evaluator 3: Checks outcome, trace, zero policy violations, and evidence grounding."""
    outcome_ok = run_result.get("outcome") == expected_outcome
    trace_ok = len(run_result.get("trace", [])) > 0
    policy_ok = run_result.get("policy_violations", 0) == 0
    evidence_ok = isinstance(run_result.get("evidence_ids"), list)
    score = (int(outcome_ok) + int(trace_ok) + int(policy_ok) + int(evidence_ok)) / 4.0
    return {
        "evaluator": "policy_and_evidence",
        "passed": outcome_ok and trace_ok and policy_ok and evidence_ok,
        "score": round(score, 3),
    }
