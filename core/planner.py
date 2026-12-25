"""Adaptive task classifier and dependency-aware planner for VAIDH."""

import json
import re
from typing import List, Optional
from pydantic import BaseModel, Field

from core.llm_provider import GeminiProvider


class Subtask(BaseModel):
    id: str
    title: str
    description: str
    depends_on: List[str] = Field(default_factory=list)
    assigned_unit: Optional[str] = None
    status: str = "pending"
    result: Optional[str] = None


class ExecutionPlan(BaseModel):
    goal: str
    task_type: str
    subtasks: List[Subtask] = Field(default_factory=list)
    clarification_needed: bool = False
    clarification_questions: List[str] = Field(default_factory=list)


class TaskPlanner:
    """Decomposes legal requests into dependency-aware subtasks."""

    def __init__(self, llm: GeminiProvider) -> None:
        self.llm = llm

    def create_plan(self, goal: str, available_resources: List[str]) -> ExecutionPlan:
        """Use the LLM to classify the request and build an ExecutionPlan."""
        prompt = f"""You are the VAIDH Legal Task Planner.
Given the user goal and available resources, classify the task and decompose it into 2 to 5 concrete subtasks.
Identify dependencies between subtasks (use `depends_on` with subtask IDs like "t1"). Independent subtasks should have empty `depends_on` so they can run in parallel.
If the request is too ambiguous or missing critical information to proceed, set `clarification_needed` to true and list `clarification_questions`.

Available resources: {json.dumps(available_resources)}
User Goal: {goal}

Respond ONLY with valid JSON matching this schema:
{{
  "goal": "...",
  "task_type": "matter_brief | legal_research | document_review | clarification_needed",
  "clarification_needed": false,
  "clarification_questions": [],
  "subtasks": [
    {{
      "id": "t1",
      "title": "Short title",
      "description": "What to do",
      "depends_on": [],
      "assigned_unit": "optional_resource_name_or_null"
    }}
  ]
}}"""
        raw = self.llm.generate(prompt)
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            return ExecutionPlan(
                goal=goal,
                task_type="matter_brief",
                subtasks=[
                    Subtask(
                        id="t1",
                        title="Direct Analysis",
                        description=goal,
                        depends_on=[],
                    )
                ],
            )
        data = json.loads(match.group(0))
        return ExecutionPlan(**data)
