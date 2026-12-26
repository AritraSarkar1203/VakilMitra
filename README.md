# VakilMitra — Agentic Legal Matter Intelligence System

**Project:** IIT Kanpur Exploration Lab — Agentic AI Developer Assignment  
**Workspace:** Mehta & Rao Legal (`O1`)

## Overview
**VakilMitra** is a modular, permission-aware multi-agent legal intelligence system designed to investigate legal matters, maintain persistent memory across sessions, monitor incoming developments, and coordinate approval-gated workflows.

---

## Run Locally from Scratch

### 1. Clone the Repository
```bash
git clone https://github.com/AritraSarkar1203/VakilMitra.git
cd VakilMitra
```

### 2. Create a Virtual Environment & Install Dependencies
**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and add your Gemini API key:
```bash
cp .env.example .env
```
Open `.env` and set:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
VAIDH_DATA_DIR=VAIDH_Agentic_AI_Data_230
VAIDH_DB_PATH=vaidh_state.db
```

### 4. Validate the Supplied Dataset
```bash
python VAIDH_Agentic_AI_Data_230/verify_data.py
```
Expected output: `"passed": true` (230 court judgments, 8 NLP units, 2 RAG profiles).

### 5. Run Automated Unit Tests
```bash
python -m pytest -v
```
Expected output: `10 passed`.

### 6. Launch the VakilMitra Streamlit UI
```bash
streamlit run app.py
```
Open the local URL shown in your terminal (default: `http://localhost:8501`).

### 7. (Optional) Run Phase Experiments & Benchmarks
```bash
python -m experiments.orchestration.run_phase1
python -m experiments.memory.run_phase2
python -m experiments.investigation.run_phase3
python -m experiments.workflows.run_phase4
python -m experiments.evaluation.run_phase5
```
All experiment outputs and reports are saved in `results/`.

---

## Project Structure
```text
├── app.py                  # VakilMitra Streamlit UI
├── baseline.py             # Single-agent CLI benchmark adapter
├── agent.py                # Proposed VakilMitra CLI benchmark adapter
├── config.py               # Environment & model configuration
├── core/                   # Orchestrator, planner, resource selector, LLM provider
├── security/               # Centralized matter & visibility access control
├── memory/                 # SQLite persistent memory & 4 context strategies
├── agents/                 # LegalResearchAgent (4 RAG/citation strategies)
├── workflows/              # EventMonitor, ApprovalManager, ExecutionEngine
├── evaluation/             # 3 evaluators & prompt optimizer
├── tools/                  # Read-only dataset & RAG retrieval adapters
├── database/               # SQLite schema & connection manager
├── tests/                  # Automated pytest suite
├── experiments/            # Phase 1–5 experiment runners
├── docs/                   # Architecture & dataset inventory
├── VAIDH_Agentic_AI_Data_230/ # Supplied dataset (kept intact)
├── agent.md                # Living build log & phase tracker
└── README.md               # This file
```

## Development Roadmap
- **Phase 0:** Dataset Inspection & Project Foundation *(Completed)*
- **Phase 1:** Agent Orchestration & Resource Selection *(Completed)*
- **Phase 2:** Persistent Memory & Context Engineering *(Completed)*
- **Phase 3:** Autonomous Legal Investigation & RAG *(Completed)*
- **Phase 4:** Proactive Matter Monitoring & Workflows *(Completed)*
- **Phase 5:** Evaluation, Self-Improvement & Streamlit UI *(Completed)*
