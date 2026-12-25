"""Phase 4 Experiment: Compare reactive, proactive, and adaptive workflows + failure recovery."""

import json
from pathlib import Path

from core.llm_provider import GeminiProvider
from tools.dataset_adapter import DatasetAdapter
from workflows.workflow_engine import ApprovalManager, EventMonitor, ExecutionEngine
from workflows.workflow_models import WorkflowStrategy


def main() -> None:
    data_dir = Path("VAIDH_Agentic_AI_Data_230")
    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    actors = DatasetAdapter(data_dir).load_actors()
    nisha = actors["nisha"]
    dev = actors["dev"]

    windows = json.loads((data_dir / "story" / "evaluation_windows.json").read_text(encoding="utf-8"))["windows"]
    events_by_id = {}
    with (data_dir / "story" / "events.jsonl").open("r", encoding="utf-8") as f:
        for line in f:
            ev = json.loads(line)
            events_by_id[ev["event_id"]] = ev

    strategies: list[WorkflowStrategy] = ["reactive", "proactive", "adaptive"]
    summary = []

    for strat in strategies:
        db_path = results_dir / f"phase4_{strat}.db"
        if db_path.exists():
            db_path.unlink()

        llm = GeminiProvider(temperature=0.0) if strat == "adaptive" else None
        am = ApprovalManager(db_path=db_path)
        monitor = EventMonitor(am, llm=llm)

        proposed_tasks = []
        for w in windows:
            ev = events_by_id[w["event_id"]]
            tasks, tr = monitor.observe_window(
                window_event_id=w["event_id"],
                focus=w["focus"],
                documents=ev.get("documents", []),
                strategy=strat,
                matter_id="A",
            )
            proposed_tasks.extend(tasks)

        # Mandatory failure-recovery test: approve a task, inject timeout after commit, restart, verify 0 duplicates
        if not proposed_tasks:
            # For reactive, simulate an explicit user request creating a task
            t, _ = am.propose_task("A", "Explicit review request", "User-requested review", "dev", f"explicit_{strat}")
            proposed_tasks.append(t)

        target_task = proposed_tasks[0]
        am.approve_task(nisha, target_task.task_id)

        ee1 = ExecutionEngine(db_path=db_path)
        timeout_caught = False
        try:
            ee1.execute_task(dev, target_task.task_id, inject_timeout_once=True)
        except TimeoutError:
            timeout_caught = True

        # Restart worker
        ee2 = ExecutionEngine(db_path=db_path)
        _, rec_status = ee2.execute_task(dev, target_task.task_id, inject_timeout_once=False)
        log_count = ee2.count_execution_logs(target_task.task_id)

        entry = {
            "strategy": strat,
            "windows_observed": len(windows),
            "tasks_proposed_proactively": len(proposed_tasks) if strat != "reactive" else 0,
            "model_calls": llm.usage.model_calls if llm else 0,
            "timeout_caught": timeout_caught,
            "recovery_status": rec_status,
            "execution_log_count": log_count,
        }
        summary.append(entry)
        print(
            f"[{strat}] proactive_tasks={entry['tasks_proposed_proactively']} | calls={entry['model_calls']} "
            f"| recovery={rec_status} | logs={log_count}"
        )

    out_path = results_dir / "phase4_comparison.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
