"""Read-only adapter for VAIDH_Agentic_AI_Data_230."""

import json
from pathlib import Path
from typing import Dict, List, Optional

from core.exceptions import ResourceNotFoundError
from core.models import Actor, CourtJudgment, UnitOutput


class DatasetAdapter:
    """Provides structured, read-only access to the supplied VAIDH dataset."""

    def __init__(self, data_dir: str | Path = "VAIDH_Agentic_AI_Data_230") -> None:
        self.data_dir = Path(data_dir)
        if not self.data_dir.exists():
            raise ResourceNotFoundError(f"Dataset directory not found: {self.data_dir}")

    def load_actors(self) -> Dict[str, Actor]:
        """Load the 6 scenario actors from story/characters.json."""
        path = self.data_dir / "story" / "characters.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        return {c["actor_id"]: Actor(**c) for c in data["characters"]}

    def load_unit_manifest(self) -> List[Dict]:
        """Load the 8 independent NLP unit definitions."""
        path = self.data_dir / "units" / "manifest.json"
        return json.loads(path.read_text(encoding="utf-8"))["units"]

    def get_judgment(self, document_id: str) -> CourtJudgment:
        """Retrieve a single court judgment by document_id."""
        path = self.data_dir / "documents" / "judgments.jsonl"
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                if record["document_id"] == document_id:
                    return CourtJudgment(**record)
        raise ResourceNotFoundError(f"Judgment '{document_id}' not found.")

    def get_unit_output(self, unit_id: str, document_id: str) -> UnitOutput:
        """Retrieve one of the 8 independent NLP unit outputs for a document_id."""
        manifest = {u["unit_id"]: u for u in self.load_unit_manifest()}
        if unit_id not in manifest:
            raise ResourceNotFoundError(f"Unknown unit_id: '{unit_id}'")
        source_file = self.data_dir / manifest[unit_id]["source_file"]
        with source_file.open("r", encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                if record["document_id"] == document_id:
                    return UnitOutput(unit_id=unit_id, **record)
        raise ResourceNotFoundError(
            f"Unit '{unit_id}' output not found for document '{document_id}'."
        )
