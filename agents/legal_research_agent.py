"""Autonomous Legal Investigation Agent supporting 4 RAG/research strategies."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from core.llm_provider import GeminiProvider
from core.models import Actor, TraceEvent, VisibilityLevel
from security.permissions import PermissionService
from tools.retrieval_tools import RAGRetriever, RetrievalProfile

InvestigationStrategy = Literal[
    "single_pass_rag",
    "iterative_rag",
    "citation_exploration",
    "adaptive_investigation",
]


class InvestigationReport(BaseModel):
    question_id: str
    strategy: InvestigationStrategy
    actor_id: str
    matter_id: str
    evidence_ids: List[str] = Field(default_factory=list)
    verified_citations: List[str] = Field(default_factory=list)
    unverified_citations: List[str] = Field(default_factory=list)
    report: str
    trace: List[TraceEvent] = Field(default_factory=list)
    usage: Dict[str, Any] = Field(default_factory=dict)


class LegalResearchAgent:
    """Investigates legal questions using supplied RAG profiles, citations, and verification."""

    def __init__(self, llm: GeminiProvider, retriever: RAGRetriever) -> None:
        self.llm = llm
        self.retriever = retriever

    def investigate(
        self,
        question_id: str,
        question: str,
        actor: Actor,
        matter_id: str = "A",
        strategy: InvestigationStrategy = "adaptive_investigation",
        seed_document_ids: Optional[List[str]] = None,
    ) -> InvestigationReport:
        trace: List[TraceEvent] = []
        PermissionService.check_document_access(actor, matter_id, VisibilityLevel.PUBLIC_RESEARCH)

        evidence_chunks: List[dict] = []
        citation_notes: List[str] = []

        # Step 1: Initial retrieval
        profile: RetrievalProfile = "plain" if strategy == "single_pass_rag" else "metadata"
        hits_1 = self.retriever.search_lexical(question, profile=profile, top_k=4)
        evidence_chunks.extend(hits_1)
        trace.append(
            TraceEvent(
                step="retrieval_1",
                component="RAGRetriever",
                action=f"search_{profile}",
                status="completed",
                details={"hits": len(hits_1)},
            )
        )

        # Step 2: Iterative follow-up query
        if strategy in ("iterative_rag", "adaptive_investigation"):
            followup_prompt = (
                f"Given this legal question:\n{question}\n\n"
                f"And initial retrieved snippets:\n{self._format_chunks(hits_1[:2])}\n\n"
                f"Propose ONE short keyword search query (5-8 words) to find missing exceptions or counter-authorities."
            )
            followup_q = self.llm.generate(followup_prompt).strip().replace('"', "")
            hits_2 = self.retriever.search_lexical(followup_q, profile="plain", top_k=3)
            evidence_chunks.extend(hits_2)
            trace.append(
                TraceEvent(
                    step="retrieval_2",
                    component="RAGRetriever",
                    action="iterative_search_plain",
                    status="completed",
                    details={"followup_query": followup_q[:80], "hits": len(hits_2)},
                )
            )

        # Step 3: Citation exploration on seed + top retrieved docs
        if strategy in ("citation_exploration", "adaptive_investigation"):
            doc_ids = list(seed_document_ids or [])
            for ch in evidence_chunks[:3]:
                if ch["document_id"] not in doc_ids:
                    doc_ids.append(ch["document_id"])
            for did in doc_ids[:3]:
                cits = self.retriever.get_citations(did)
                if cits:
                    citation_notes.append(f"Document {did} cites {len(cits)} authorities (sample: {str(cits[0])[:160]}).")
            trace.append(
                TraceEvent(
                    step="citation_exploration",
                    component="RAGRetriever",
                    action="get_citations",
                    status="completed",
                    details={"inspected_docs": doc_ids[:3], "notes_found": len(citation_notes)},
                )
            )

        # Deduplicate evidence IDs and verify
        seen_ids = []
        for ch in evidence_chunks:
            did = ch["document_id"]
            if did not in seen_ids:
                seen_ids.append(did)

        verified = [d for d in seen_ids if self.retriever.verify_document_exists(d)]
        unverified = [d for d in seen_ids if d not in verified]

        # Step 4: Synthesis (+ Counterargument challenge in adaptive_investigation)
        evidence_text = self._format_chunks(evidence_chunks[:6])
        cit_text = "\n".join(citation_notes) if citation_notes else "None."
        challenge_instruction = (
            "Include a dedicated 'Competing Interpretation & Counterarguments' section challenging the primary view, "
            "and a 'Missing Facts & Next Enquiries' section."
            if strategy == "adaptive_investigation"
            else "Summarize the findings and note any uncertainty."
        )

        synth_prompt = (
            f"You are VAIDH Legal Research Agent.\n"
            f"Question ({question_id}): {question}\n\n"
            f"Retrieved Court Passages:\n{evidence_text}\n\n"
            f"Citation Exploration Notes:\n{cit_text}\n\n"
            f"{challenge_instruction}\n"
            f"Cite document_ids explicitly. Never invent facts or citations not in the passages."
        )
        report_text = self.llm.generate(synth_prompt)
        trace.append(
            TraceEvent(
                step="synthesis",
                component="LegalResearchAgent",
                action="generate_report",
                status="completed",
            )
        )

        u = self.llm.usage
        return InvestigationReport(
            question_id=question_id,
            strategy=strategy,
            actor_id=actor.actor_id,
            matter_id=matter_id,
            evidence_ids=seen_ids,
            verified_citations=verified,
            unverified_citations=unverified,
            report=report_text,
            trace=trace,
            usage={
                "model": u.model,
                "model_calls": u.model_calls,
                "input_tokens": u.input_tokens,
                "output_tokens": u.output_tokens,
                "elapsed_seconds": round(u.elapsed_seconds, 3),
            },
        )

    @staticmethod
    def _format_chunks(chunks: List[dict]) -> str:
        lines = []
        for ch in chunks:
            lines.append(
                f"[{ch['document_id']} | {ch.get('source_version', '')} | score={ch.get('score', 0):.2f}]\n{ch.get('text', '')[:500]}"
            )
        return "\n\n".join(lines)
