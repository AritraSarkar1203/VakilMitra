"""Retrieval and citation verification tools for VAIDH Phase 3."""

import json
from pathlib import Path
from typing import Dict, List, Literal, Optional
import numpy as np

from tools.dataset_adapter import DatasetAdapter

RetrievalProfile = Literal["plain", "metadata"]


class RAGRetriever:
    """Searches the supplied plain and metadata retrieval profiles (3,262 chunks each)."""

    def __init__(self, data_dir: str | Path = "VAIDH_Agentic_AI_Data_230") -> None:
        self.data_dir = Path(data_dir)
        self.adapter = DatasetAdapter(self.data_dir)
        self._chunks: Dict[str, List[dict]] = {}
        self._vectors: Dict[str, np.ndarray] = {}
        self._judgment_ids: Optional[set] = None

    def _load_profile(self, profile: RetrievalProfile) -> None:
        if profile in self._chunks:
            return
        chunks_path = self.data_dir / "rag" / profile / "chunks.jsonl"
        vec_path = self.data_dir / "rag" / profile / "embeddings.npy"
        with chunks_path.open("r", encoding="utf-8") as f:
            self._chunks[profile] = [json.loads(line) for line in f]
        self._vectors[profile] = np.load(vec_path, allow_pickle=False)

    def search_by_vector(
        self,
        query_vector: np.ndarray,
        profile: RetrievalProfile = "metadata",
        top_k: int = 5,
    ) -> List[dict]:
        """Cosine-similarity search against saved 1024-dim embeddings."""
        self._load_profile(profile)
        vectors = self._vectors[profile]
        chunks = self._chunks[profile]
        q_norm = np.linalg.norm(query_vector)
        if q_norm == 0:
            return []
        v_norms = np.linalg.norm(vectors, axis=1)
        scores = (vectors @ query_vector) / np.maximum(v_norms * q_norm, 1e-12)
        top_idx = np.argsort(-scores)[:top_k]
        results = []
        for idx in top_idx:
            row = dict(chunks[int(idx)])
            row["score"] = float(scores[int(idx)])
            row["profile"] = profile
            results.append(row)
        return results

    def search_lexical(
        self,
        query: str,
        profile: RetrievalProfile = "metadata",
        top_k: int = 5,
    ) -> List[dict]:
        """Fast keyword-overlap search over chunks (no model download required)."""
        self._load_profile(profile)
        chunks = self._chunks[profile]
        q_tokens = {
            w.strip(".,;:?\"'()")
            for w in query.lower().split()
            if len(w.strip(".,;:?\"'()")) > 2
        }
        if not q_tokens:
            return []

        scored = []
        for i, ch in enumerate(chunks):
            haystack = (ch.get("text", "") + " " + (ch.get("context_text") or "")).lower()
            hits = sum(1 for t in q_tokens if t in haystack)
            if hits > 0:
                scored.append((hits, i))

        scored.sort(key=lambda x: x[0], reverse=True)
        results = []
        for hits, idx in scored[:top_k]:
            row = dict(chunks[idx])
            row["score"] = float(hits) / len(q_tokens)
            row["profile"] = profile
            results.append(row)
        return results

    def verify_document_exists(self, document_id: str) -> bool:
        """Verify that a cited document_id exists in documents/judgments.jsonl."""
        if self._judgment_ids is None:
            j_path = self.data_dir / "documents" / "judgments.jsonl"
            with j_path.open("r", encoding="utf-8") as f:
                self._judgment_ids = {json.loads(line)["document_id"] for line in f}
        return document_id in self._judgment_ids

    def get_citations(self, document_id: str) -> List[dict]:
        """Fetch extracted citations for a court document using the citations NLP unit."""
        try:
            unit = self.adapter.get_unit_output("citations", document_id)
            return unit.data if isinstance(unit.data, list) else []
        except Exception:
            return []
