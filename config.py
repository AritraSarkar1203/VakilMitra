"""Configuration loader for VAIDH."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present, otherwise fallback to .env.example if user placed key there
_env_path = Path(".env")
if _env_path.exists():
    load_dotenv(_env_path)
else:
    _example_path = Path(".env.example")
    if _example_path.exists():
        load_dotenv(_example_path)

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
VAIDH_DATA_DIR: Path = Path(os.getenv("VAIDH_DATA_DIR", "VAIDH_Agentic_AI_Data_230"))
VAIDH_DB_PATH: Path = Path(os.getenv("VAIDH_DB_PATH", "vaidh_state.db"))
