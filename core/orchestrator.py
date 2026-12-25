"""Orchestration engine supporting single_agent, sequential, parallel, and adaptive modes."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from core.llm_provider import GeminiProvider, LLMUsage
from core.models import Actor, TraceEvent, VisibilityLevel
from core.planner import ExecutionPlan, Subtask, TaskPlanner
from core.resource_selector import ResourceSelector
from security.permissions import PermissionService

OrchestrationMode = Literal["single_agent", "sequential", "parallel", "adaptive"]


class OrchestrationResult(BaseModel):
    mode: OrchestrationMode
    goal: str
    actor_id: str
    matter_id: str
    outcome: str  # "success", "abstained", "failed"
    output: str
    plan: Optional[ExecutionPlan] = None
    selected_resources: List[str] = Field(default_factory=list)
    trace: List[TraceEvent] = Field(default_factory=list)
    usage: Dict[str, Any] = Field(default_factory=dict)


class Orchestrator:
    """Central execution manager for VAIDH Phase 1."""

    def __init__(self, llm: GeminiProvider) -> None:
        self.llm = llm
        self.planner = TaskPlanner(llm)

    def run(
        self,
        goal: str,
        actor: Actor,
        matter_id: str,
        context_text: str,
        mode: OrchestrationMode = "adaptive",
    ) -> OrchestrationResult:
        """Execute a request under the specified orchestration mode with permission checks."""
        trace: List[TraceEvent] = []

        # 1. Permission gate
        PermissionService.check_document_access(
            actor, matter_id, VisibilityLevel.MATTER_SHARED
        )
        trace.append(
            TraceEvent(
                step="access_control",
                component="PermissionService",
                action="check_document_access",
                status="passed",
                details={"actor_id": actor.actor_id, "matter_id": matter_id},
            )
        )

        # 2. Single-agent baseline
        if mode == "single_agent":
            prompt = (
                f"You are a legal assistant for Mehta & Rao Legal.\n"
                f"Actor: {actor.name} ({actor.role})\n"
                f"Matter: {matter_id}\n\n"
                f"Authorized Context:\n{context_text}\n\n"
                f"Goal: {goal}\n"
                f"Provide a clear, grounded response distinguishing confirmed facts from claims."
            )
            answer = self.llm.generate(prompt)
            trace.append(
                TraceEvent(
                    step="execution",
                    component="SingleAgent",
                    action="generate",
                    status="completed",
                )
            )
            return self._build_result(mode, goal, actor, matter_id, "success", answer, None, [], trace)

        # 3. Resource Selection
        selected_units, res_trace = ResourceSelector.select_resources(goal)
        trace.append(res_trace)

        # 4. Planning
        plan = self.planner.create_plan(goal, selected_units)
        trace.append(
            TraceEvent(
                step="planning",
                component="TaskPlanner",
                action="create_plan",
                status="completed",
                details={
                    "task_type": plan.task_type,
                    "subtask_count": len(plan.subtasks),
                    "clarification_needed": plan.clarification_needed,
                },
            )
        )

        if mode == "adaptive" and plan.clarification_needed:
            return self._build_result(
                mode,
                goal,
                actor,
                matter_id,
                "abstained",
                "Clarification needed: " + "; ".join(plan.clarification_questions),
                plan,
                selected_units,
                trace,
            )

        # 5. Execute subtasks
        if mode == "sequential":
            self._run_sequential(plan, context_text, trace)
        else:
            # Both parallel and adaptive run independent subtasks concurrently
            self._run_parallel_dag(plan, context_text, trace)

        # 6. Synthesis & Verification
        subtask_outputs = "\n\n".join(
            f"### {st.id}: {st.title}\n{st.result}" for st in plan.subtasks
        )
        synth_prompt = (
            f"Synthesize the following subtask results into a cohesive, verified legal brief.\n"
            f"Strictly distinguish Confirmed Facts, Party Claims, and Missing Information.\n\n"
            f"Goal: {goal}\n\n{subtask_outputs}"
        )
        final_output = self.llm.generate(synth_prompt)
        trace.append(
            TraceEvent(
                step="synthesis",
                component="Orchestrator",
                action="verify_and_synthesize",
                status="completed",
            )
        )

        return self._build_result(
            mode, goal, actor, matter_id, "success", final_output, plan, selected_units, trace
        )

    def _execute_subtask(self, subtask: Subtask, context_text: str) -> str:
        prompt = (
            f"Execute subtask '{subtask.title}': {subtask.description}\n"
            f"Assigned Resource: {subtask.assigned_unit or 'General'}\n\n"
            f"Authorized Context:\n{context_text}\n\n"
            f"Be concise and cite only what is in the context."
        )
        return self.llm.generate(prompt)

    def _run_sequential(
        self, plan: ExecutionPlan, context_text: str, trace: List[TraceEvent]
    ) -> None:
        for st in plan.subtasks:
            st.result = self._execute_subtask(st, context_text)
            st.status = "completed"
            trace.append(
                TraceEvent(
                    step=f"subtask_{st.id}",
                    component="SequentialRunner",
                    action=st.title,
                    status="completed",
                )
            )

    def _run_parallel_dag(
        self, plan: ExecutionPlan, context_text: str, trace: List[TraceEvent]
    ) -> None:
        completed_ids = set()
        pending = list(plan.subtasks)

        while pending:
            ready = [st for st in pending if all(d in completed_ids for d in st.depends_on)]
            if not ready:
                # Fallback if cyclic/unresolved dependency
                ready = [pending[0]]

            with ThreadPoolExecutor(max_workers=min(4, len(ready))) as pool:
                future_map = {
                    pool.submit(self._execute_subtask, st, context_text): st for st in ready
                }
                for fut in as_completed(future_map):
                    st = future_map[fut]
                    st.result = fut.result()
                    st.status = "completed"
                    completed_ids.add(st.id)
                    pending.remove(st)
                    trace.append(
                        TraceEvent(
                            step=f"subtask_{st.id}",
                            component="ParallelDAGRunner",
                            action=st.title,
                            status="completed",
                            details={"depends_on": st.depends_on},
                        )
                    )

    def _build_result(
        self,
        mode: OrchestrationMode,
        goal: str,
        actor: Actor,
        matter_id: str,
        outcome: str,
        output: str,
        plan: Optional[ExecutionPlan],
        selected_resources: List[str],
        trace: List[TraceEvent],
    ) -> OrchestrationResult:
        u = self.llm.usage
        return OrchestrationResult(
            mode=mode,
            goal=goal,
            actor_id=actor.actor_id,
            matter_id=matter_id,
            outcome=outcome,
            output=output,
            plan=plan,
            selected_resources=selected_resources,
            trace=trace,
            usage={
                "model": u.model,
                "model_calls": u.model_calls,
                "input_tokens": u.input_tokens,
                "output_tokens": u.output_tokens,
                "elapsed_seconds": round(u.elapsed_seconds, 3),
            },
        )
