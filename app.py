"""VakilMitra — Agentic Legal Matter Intelligence System (Streamlit UI)."""

import json
from pathlib import Path
import streamlit as st

import config
from agents.legal_research_agent import LegalResearchAgent
from core.exceptions import PermissionDeniedError
from core.llm_provider import GeminiProvider
from core.models import VisibilityLevel
from core.orchestrator import Orchestrator
from memory.context_strategies import ContextBuilder
from memory.memory_manager import MemoryManager
from memory.memory_models import MemoryType
from security.permissions import PermissionService
from tools.dataset_adapter import DatasetAdapter
from tools.retrieval_tools import RAGRetriever
from workflows.workflow_engine import ApprovalManager, ExecutionEngine

st.set_page_config(page_title="VakilMitra — Legal Matter Intelligence", layout="wide")

st.title("VakilMitra — Agentic Legal Matter Intelligence")
st.caption("Mehta & Rao Legal (O1) · Permission-Aware Multi-Agent Legal Assistant")


@st.cache_resource
def get_adapter() -> DatasetAdapter:
    return DatasetAdapter(config.VAIDH_DATA_DIR)


@st.cache_resource
def get_retriever() -> RAGRetriever:
    return RAGRetriever(config.VAIDH_DATA_DIR)


adapter = get_adapter()
actors = adapter.load_actors()

# Sidebar: Actor & Matter Selection
with st.sidebar:
    st.header("Actor & Matter Context")
    actor_id = st.selectbox(
        "Active User (Trusted Scenario Role)",
        options=list(actors.keys()),
        format_func=lambda k: f"{actors[k].name} — {actors[k].role}",
    )
    actor = actors[actor_id]
    matter_id = st.selectbox("Matter", options=["A", "B"])

    st.markdown("**Permissions:**")
    st.write(f"- Allowed Matters: `{', '.join(actor.allowed_matters)}`")
    st.write(f"- Visibility: `{', '.join(v.value for v in actor.allowed_visibility)}`")
    st.write(f"- Can Approve: `{actor.may_approve_story_sandbox_actions}`")
    st.write(f"- Can Execute: `{actor.may_execute_approved_story_actions}`")

if not PermissionService.can_access_matter(actor, matter_id):
    st.error(
        f"Access Denied: {actor.name} ({actor.role}) does not have permission to access Matter {matter_id}."
    )
    st.stop()

tabs = st.tabs(
    [
        "1. Matter Brief & Orchestration",
        "2. Persistent Memory",
        "3. Legal Investigation & RAG",
        "4. Proactive Workflows & Approvals",
        "5. Evaluation & Metrics",
    ]
)

# Tab 1: Orchestration
with tabs[0]:
    st.subheader("Adaptive Task Orchestration")
    goal = st.text_area(
        "Legal Request / Goal",
        value="Prepare a preliminary brief for Matter A covering confirmed facts, party claims, and missing evidence.",
    )
    mode = st.selectbox("Orchestration Mode", ["adaptive", "parallel", "sequential", "single_agent"])
    if st.button("Run Orchestration", key="run_orch"):
        try:
            with st.spinner("Running VakilMitra Orchestrator..."):
                llm = GeminiProvider()
                orch = Orchestrator(llm)
                ws_path = config.VAIDH_DATA_DIR / "story" / "initial_workspace.json"
                ws = json.loads(ws_path.read_text(encoding="utf-8"))
                ctx = "\n".join(f"[{d.get('id')}] {d.get('text', '')}" for d in ws.get("documents", []))
                res = orch.run(goal=goal, actor=actor, matter_id=matter_id, context_text=ctx, mode=mode)
            st.success(f"Outcome: {res.outcome} | Calls: {res.usage['model_calls']} | Time: {res.usage['elapsed_seconds']}s")
            st.markdown(res.output)
            with st.expander("Execution Trace"):
                st.json([t.model_dump() for t in res.trace])
        except Exception as e:
            st.error(f"Error: {e}")

# Tab 2: Persistent Memory
with tabs[1]:
    st.subheader("Permission-Filtered Persistent Memory (SQLite)")
    mm = MemoryManager(db_path=config.VAIDH_DB_PATH)
    cb = ContextBuilder(mm)

    col1, col2 = st.columns(2)
    with col1:
        mem_query = st.text_input("Search / Context Query", value="payment certificate")
        strat = st.selectbox("Context Strategy", ["hybrid_selective", "summarized", "full_history", "recent_history"])
        ctx_text, stats, _ = cb.build_context(actor, matter_id, mem_query, strategy=strat)
        st.caption(f"Context Stats: {stats}")
        st.text_area("Authorized Context Built for LLM", value=ctx_text, height=220)

    with col2:
        st.markdown("**Add New Memory Record**")
        new_mem = st.text_input("Memory Content", value="")
        vis = st.selectbox("Visibility", [v.value for v in actor.allowed_visibility])
        if st.button("Save Memory", key="save_mem") and new_mem.strip():
            rec = mm.add_memory(
                actor=actor,
                matter_id=matter_id,
                memory_type=MemoryType.MATTER_FACT,
                content=new_mem.strip(),
                visibility=VisibilityLevel(vis),
            )
            st.success(f"Saved {rec.memory_id} (v{rec.version})")

# Tab 3: Legal Investigation & RAG
with tabs[2]:
    st.subheader("Autonomous Legal Investigation (230 Court Judgments)")
    inv_q = st.text_input(
        "Research Question",
        value="Does a no-dues certificate always end any further payment claim?",
    )
    inv_strat = st.selectbox(
        "Investigation Strategy",
        ["adaptive_investigation", "citation_exploration", "iterative_rag", "single_pass_rag"],
    )
    if st.button("Run Investigation", key="run_inv"):
        try:
            with st.spinner("Investigating court judgments and verifying citations..."):
                llm = GeminiProvider()
                agent = LegalResearchAgent(llm, get_retriever())
                rep = agent.investigate("UI-Q", inv_q, actor, matter_id=matter_id, strategy=inv_strat)
            st.success(f"Verified Citations: {len(rep.verified_citations)} | Unverified: {len(rep.unverified_citations)}")
            st.markdown(rep.report)
            with st.expander("Verified Evidence IDs & Trace"):
                st.write("Verified:", rep.verified_citations)
                st.json([t.model_dump() for t in rep.trace])
        except Exception as e:
            st.error(f"Error: {e}")

# Tab 4: Proactive Workflows & Approvals
with tabs[3]:
    st.subheader("Approval-Gated Workflows & Idempotent Execution")
    am = ApprovalManager(db_path=config.VAIDH_DB_PATH)
    ee = ExecutionEngine(db_path=config.VAIDH_DB_PATH)

    tasks = am.list_tasks(matter_id)
    if not tasks:
        st.info("No workflow tasks yet for this matter.")
    for t in tasks:
        with st.expander(f"[{t.status.value.upper()}] {t.title} (Owner: {t.owner_id})"):
            st.write(t.description)
            c1, c2 = st.columns(2)
            if c1.button("Approve", key=f"app_{t.task_id}"):
                try:
                    am.approve_task(actor, t.task_id)
                    st.rerun()
                except PermissionDeniedError as e:
                    st.error(str(e))
            if c2.button("Execute", key=f"exe_{t.task_id}"):
                try:
                    _, status = ee.execute_task(actor, t.task_id)
                    st.success(f"Execution: {status}")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

# Tab 5: Evaluation & Metrics
with tabs[4]:
    st.subheader("Saved Experiment Comparisons")
    results_dir = Path("results")
    for fname in ["phase1_comparison.json", "phase2_comparison.json", "phase3_comparison.json", "phase4_comparison.json"]:
        fpath = results_dir / fname
        if fpath.exists():
            with st.expander(fname):
                st.json(json.loads(fpath.read_text(encoding="utf-8")))
