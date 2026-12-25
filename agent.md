# VAIDH — Agent Build Log (`agent.md`)

This file tracks the phase-by-phase construction, decisions, and state of the VAIDH system so context is preserved across sessions.

---

## Current Status
- **Active Phase:** Phase 5 — Agent Evaluation, Self-Improvement & Streamlit UI (**Completed**)
- **Product Name:** VakilMitra

---

## Phase 0: Dataset Inspection & Project Foundation (Completed)
**Goal:** Inspect all supplied resources, validate data integrity, and establish the modular project foundation without hardcoding credentials.

### What Was Done
1. **Dataset Validation:** Ran `python VAIDH_Agentic_AI_Data_230/verify_data.py` — **PASSED** (`230` court judgments, `8` NLP annotation units / `1,840` records, `3,262` chunks per RAG profile at `1024` dims, `6` story characters, `10` story documents, `12` common cases, `3` research questions).
2. **Documentation & Schema Review:** Inspected `README.md`, `DATA_FORMAT.md`, `units/manifest.json`, `story/characters.json`, `rag/README.md`, and `docs/BENCHMARK_GUIDE.md`.
3. **Project Structure & Base Models:**
   - Created `core/models.py` (`Actor`, `ClientDocument`, `CourtJudgment`, `UnitOutput`, `TraceEvent`, `VisibilityLevel`) and `core/exceptions.py`.
   - Created `security/permissions.py` (`PermissionService`) enforcing both matter-level and visibility-level access control (`public_research`, `matter_shared`, `team_internal`, `lawyer_private`) plus approval/execution checks.
   - Created `tools/dataset_adapter.py` (`DatasetAdapter`) for read-only access to actors, unit manifests, judgments, and NLP unit outputs.
   - Created `tests/test_phase0.py`, `requirements.txt`, `.env.example`, `.gitignore`.
4. **Documentation:** Created `docs/architecture.md`, `docs/data_inventory.md`, `README.md`, and `agent.md`.

### Key Decisions
- Kept `VAIDH_Agentic_AI_Data_230/` completely intact and read-only.
- Enforced permission checks in Python (`PermissionService`) before any data is passed to agents/LLMs.
- No external API keys or database credentials were needed or created in Phase 0.

---

## Phase 1: Agent Orchestration (Completed)
**Goal:** Build the central agent execution architecture, resource selection, and compare 4 orchestration modes on Matter A.

### What Was Done
1. **Configuration & LLM Provider:**
   - Created `config.py` and `core/llm_provider.py` (`GeminiProvider`) using `gemini-3.5-flash-lite` via `google-genai`, with token/latency tracking and automatic 429 rate-limit retry/backoff.
2. **Task Planning & Resource Selection:**
   - Created `core/planner.py` (`TaskPlanner`) for dependency-aware subtask decomposition (`depends_on`) and clarification detection.
   - Created `core/resource_selector.py` (`ResourceSelector`) to select relevant NLP units from `units/manifest.json` and emit `TraceEvent` logs.
3. **Orchestration Engine:**
   - Created `core/orchestrator.py` (`Orchestrator`) supporting `single_agent`, `sequential`, `parallel` (DAG with `ThreadPoolExecutor`), and `adaptive` (resource selection + clarification gate + DAG execution + verification synthesis).
4. **Experiment & Preliminary Brief:**
   - Ran `experiments/orchestration/run_phase1.py` on Matter A (actor: `nisha`).
   - Generated `results/matter_a_preliminary_brief.md` and `results/phase1_comparison.json`.

### Measured Results (`gemini-3.5-flash-lite`)
- `single_agent`: 1 call, 101+673 tokens, 58.752s (included 55s rate-limit backoff)
- `sequential`: 6 calls, 918+1015 tokens, 7.004s
- `parallel`: 6 calls, 912+931 tokens, 7.435s
- `adaptive`: 6 calls, 904+1064 tokens, 8.200s

---

## Phase 2: Persistent Memory and Context Engineering (Completed)
**Goal:** Build permission-aware persistent memory across sessions/restarts and compare 4 memory/context strategies plus 2 model configurations.

### What Was Done
1. **SQLite Persistence Layer:** Created `database/connection.py` with `memory_records` and `session_messages` tables (standard SQL, ready for future PostgreSQL migration if needed).
2. **Memory Models & Manager:**
   - Created `memory/memory_models.py` (`MemoryType`, `MemoryStatus`, `MemoryRecord`, `SessionMessage`).
   - Created `memory/memory_manager.py` (`MemoryManager`) with versioning (`update_memory` marks old record `superseded`), soft-delete (`delete_memory`), stale marking, and **pre-LLM permission filtering** (`PermissionService`).
3. **4 Context Strategies:** Created `memory/context_strategies.py` (`ContextBuilder`) implementing `recent_history`, `full_history`, `summarized`, and `hybrid_selective`.
4. **Tests:** Created `tests/test_memory.py` verifying persistence across restart, versioning, soft-delete, and Meera/Farah permission isolation. All 6 tests (`test_phase0.py` + `test_memory.py`) passed.
5. **Experiment:** Ran `experiments/memory/run_phase2.py` (with simulated restart), saved results to `results/phase2_comparison.json`.

### Measured Results (`gemini-3.5-flash-lite`)
- `recent_history`: 239 chars, 0 mems, 3 msgs, 116+87 tokens, 2.526s
- `full_history`: 1307 chars, 6 mems, 5 msgs, 414+117 tokens, 1.619s
- `summarized`: 335 chars, 1 mem, 2 msgs, 147+145 tokens, 2.735s
- `hybrid_selective`: 1065 chars, 6 mems, 2 msgs, 330+139 tokens, 1.294s
- Model configs (`hybrid_selective` fixed): `temp=0.0` (330+197 tokens, 1.047s) vs `temp=0.5` (330+135 tokens, 1.13s)
- Permissions: Meera (`meera_memories_returned=2`, `meera_leaked_private=False`), Farah (`farah_memories_returned=0`, `farah_leaked_matter_a=False`)

---

## Phase 3: Autonomous Legal Investigation and RAG (Completed)
**Goal:** Build evidence-grounded legal research over the 230 court judgments, integrate both RAG profiles (`plain` and `metadata`), follow citations, generate counterarguments, and compare 4 investigation strategies on `R01` and `R02`.

### What Was Done
1. **RAG & Citation Tools:** Created `tools/retrieval_tools.py` (`RAGRetriever`) supporting both `plain` and `metadata` profiles (3,262 chunks each), cosine-similarity vector search, fast lexical search, `annotations/citations.jsonl` lookup, and `documents/judgments.jsonl` existence verification.
2. **Legal Investigation Agent:** Created `agents/legal_research_agent.py` (`LegalResearchAgent`) supporting `single_pass_rag`, `iterative_rag`, `citation_exploration`, and `adaptive_investigation` (which combines both RAG profiles, citation exploration, counterargument generation, and citation verification).
3. **Tests:** Created `tests/test_retrieval.py` (2 passed in 2.42s).
4. **Experiment:** Ran `experiments/investigation/run_phase3.py` on `R01` and `R02` across all 4 strategies; saved `results/phase3_comparison.json` and `results/r01_r02_adaptive_reports.md`.

### Measured Results (`gemini-3.5-flash-lite`)
- `R01`: `single_pass_rag` (4 docs, 4 verified, 1 call, 622+774 tokens, 6.55s), `iterative_rag` (5 docs, 5 verified, 2 calls, 1211+966 tokens, 4.481s), `citation_exploration` (4 docs, 4 verified, 1 call, 881+658 tokens, 15.346s), `adaptive_investigation` (6 docs, 6 verified, 2 calls, 1487+906 tokens, 5.28s).
- `R02`: `single_pass_rag` (3 docs, 3 verified, 1 call, 711+459 tokens, 4.028s), `iterative_rag` (4 docs, 4 verified, 2 calls, 1295+750 tokens, 7.89s), `citation_exploration` (3 docs, 3 verified, 1 call, 931+483 tokens, 2.43s), `adaptive_investigation` (4 docs, 4 verified, 2 calls, 1586+860 tokens, 8.219s).

---

## Phase 4: Proactive Matter Monitoring and Workflows (Completed)
**Goal:** Monitor local observation windows, propose approval-gated follow-up tasks, execute idempotently, and verify failure recovery across `reactive`, `proactive`, and `adaptive` strategies.

### What Was Done
1. **Workflow Models & SQLite Tables:** Added `workflow_tasks` and `execution_log` tables to `database/connection.py` and created `workflows/workflow_models.py` (`TaskStatus`, `Priority`, `WorkflowTask`).
2. **EventMonitor, ApprovalManager & ExecutionEngine:** Created `workflows/workflow_engine.py` enforcing:
   - Idempotent task proposals (`idempotency_key`).
   - Approval gating (`PermissionService.can_approve_action`, only `Nisha` in Matter A).
   - Execution gating (`PermissionService.can_execute_action`, `Meera` blocked).
   - `commit_then_timeout_once` failure injection & idempotent recovery after worker restart.
3. **Tests:** Created `tests/test_workflows.py` (2 passed in 2.26s).
4. **Experiment:** Ran `experiments/workflows/run_phase4.py` across `E02`, `E05`, `E08` observation windows; saved `results/phase4_comparison.json`.

### Measured Results
- `reactive`: 0 proactive tasks, 0 model calls, recovery=`already_executed_idempotent`, logs=1.
- `proactive`: 3 proactive tasks, 0 model calls, recovery=`already_executed_idempotent`, logs=1.
- `adaptive`: 3 proactive tasks (LLM-verified material impact), 3 model calls, recovery=`already_executed_idempotent`, logs=1.

---

## Phase 5: Evaluation, Self-Improvement & Streamlit UI (Completed)
**Goal:** Build CLI benchmark adapters, 3 evaluators, prompt optimization with regression/rollback, and the **VakilMitra** Streamlit UI.

### What Was Done
1. **CLI Benchmark Adapters:** Created `baseline.py` and `agent.py` (compatible with `common/check.py`).
2. **Evaluators & Prompt Optimizer:** Created `evaluation/evaluators.py` (`final_outcome_only`, `trace_and_state`, `policy_and_evidence`) and `evaluation/prompt_optimizer.py` (static, manual, auto-optimized with regression check).
3. **Streamlit UI:** Created `app.py` branded as **VakilMitra** with 5 interactive tabs (Orchestration, Persistent Memory, Legal Investigation & RAG, Proactive Workflows & Approvals, Evaluation & Metrics).
4. **Verification:** Ran `python -m pytest -v` (**10 passed**) and `python -m experiments.evaluation.run_phase5` (12 common cases evaluated, saved `results/phase5_evaluation.json`).
