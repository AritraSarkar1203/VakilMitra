"""Phase 3 unit tests for RAG retrieval (plain & metadata) and citation verification."""

from tools.retrieval_tools import RAGRetriever


def test_rag_lexical_plain_and_metadata():
    retriever = RAGRetriever("VAIDH_Agentic_AI_Data_230")
    plain_hits = retriever.search_lexical("no dues certificate payment", profile="plain", top_k=3)
    meta_hits = retriever.search_lexical("no dues certificate payment", profile="metadata", top_k=3)

    assert len(plain_hits) > 0
    assert len(meta_hits) > 0
    assert plain_hits[0]["profile"] == "plain"
    assert meta_hits[0]["profile"] == "metadata"
    assert retriever.verify_document_exists(plain_hits[0]["document_id"]) is True


def test_citation_lookup_and_verification():
    retriever = RAGRetriever("VAIDH_Agentic_AI_Data_230")
    # Seed document from R01
    assert retriever.verify_document_exists("sc-efbf193a24e75f12") is True
    assert retriever.verify_document_exists("nonexistent-doc-id") is False
    cits = retriever.get_citations("sc-efbf193a24e75f12")
    assert isinstance(cits, list)
