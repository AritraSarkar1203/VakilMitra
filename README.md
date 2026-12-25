# VAIDH — Agentic Legal Matter Intelligence System

**Project:** IIT Kanpur Exploration Lab — Agentic AI Developer Assignment
**Workspace:** Mehta & Rao Legal (`O1`)

## Overview
VAIDH is a modular, permission-aware multi-agent legal intelligence system designed to investigate legal matters, maintain persistent memory across sessions, monitor incoming developments, and coordinate approval-gated workflows.

## Project Structure
```text
d:\Explorelab_Project\
├── core/                   # Core Pydantic models and exceptions
├── security/               # Centralized matter & visibility access control
├── tools/                  # Read-only adapters for VAIDH_Agentic_AI_Data_230
├── tests/                  # Automated unit and integration tests
├── docs/                   # Architecture and dataset inventory documentation
├── VAIDH_Agentic_AI_Data_230/ # Supplied dataset (kept intact)
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── agent.md                # Living build log & phase tracker
└── README.md               # This file
```

## Setup & Validation
1. Validate the supplied dataset:
   ```bash
   python VAIDH_Agentic_AI_Data_230/verify_data.py
   ```
2. Install project dependencies (when ready for Phase 1+):
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` when prompted in Phase 1.

## Development Roadmap
- **Phase 0:** Dataset Inspection & Project Foundation *(Completed)*
- **Phase 1:** Agent Orchestration & Resource Selection *(Completed)*
- **Phase 2:** Persistent Memory & Context Engineering *(Completed)*
- **Phase 3:** Autonomous Legal Investigation & RAG *(Completed)*
- **Phase 4:** Proactive Matter Monitoring & Workflows *(Completed)*
- **Phase 5:** Evaluation, Self-Improvement & Streamlit UI *(Completed)*
- **Phase 3:** Autonomous Legal Investigation & RAG
- **Phase 4:** Proactive Matter Monitoring & Workflows
- **Phase 5:** Evaluation, Self-Improvement & UI Polish
