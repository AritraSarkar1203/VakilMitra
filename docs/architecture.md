# VAIDH — System Architecture

## Overview
VAIDH is a modular, stateful, multi-agent legal matter intelligence system built for **Mehta & Rao Legal** (organization `O1`). It separates user interaction, access control, orchestration, specialized agents, persistent memory, proactive workflow monitoring, and evaluation.

## Logical Architecture

```text
USER (Streamlit UI / CLI Benchmark Adapter)
  │
  ▼
APPLICATION & ACCESS-CONTROL LAYER (security/permissions.py)
  │  Validates Actor, Matter ID (A/B), and Visibility (public_research, matter_shared, team_internal, lawyer_private)
  ▼
MASTER AGENT / ORCHESTRATOR (core/)
  │  Task Classifier -> Planner -> Resource Selector
  ▼
AGENT EXECUTION LAYER (agents/)
  ├── Document Understanding Agent
  ├── Legal Research Agent (RAG + 8 NLP Units)
  ├── Matter Analysis Agent
  └── Verification & Counterargument Agent
  │
  ▼
PERSISTENT MEMORY & WORKFLOW ENGINE (memory/, workflows/, database/)
  │  SQLite persistence, approval-gated sandbox actions, execution traces
  ▼
EVALUATION & PROMPT OPTIMIZATION (evaluation/)
```

## Key Design Principles
1. **Permission-First**: Access control is enforced in `security/permissions.py` *before* any document, memory, or action reaches an LLM.
2. **Resource Reuse**: All 8 supplied NLP units and 2 RAG profiles (`plain`, `metadata`) are accessed via `tools/dataset_adapter.py` without regenerating embeddings or annotations.
3. **Isolated Model Interface**: LLM calls will be abstracted behind a provider interface (Phase 1) so model configurations can be swapped without rewriting orchestration.
4. **Traceability**: Every planning, resource-selection, memory, and tool step emits a `TraceEvent` (`core/models.py`).
