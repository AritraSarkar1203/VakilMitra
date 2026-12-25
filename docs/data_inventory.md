# VAIDH Dataset Inventory & Validation Report

**Dataset Root:** `VAIDH_Agentic_AI_Data_230/`
**Validation Command:** `python VAIDH_Agentic_AI_Data_230/verify_data.py`
**Validation Status:** `PASSED` (`passed: true`, 58 files verified)

## 1. Public Court Research Library
- **Judgments:** `documents/judgments.jsonl` — 230 clean text records (`source_version: clean_v1`, 943,965 words).
- **Sentences:** `documents/sentences.jsonl` — 63,885 checked source spans.
- **Source Mapping:** `documents/source_mapping.jsonl` — maps `document_id` across `clean_v1`, `rag_plain`, and `rag_metadata` (offsets are never transferred across versions).

## 2. Eight Independent NLP Units (`units/manifest.json`)
All 8 units are read-only, keyed by `document_id`, and reference `clean_v1`:
1. `metadata` (`annotations/metadata.jsonl`)
2. `document_type` (`annotations/document_type.jsonl`)
3. `ner` (`annotations/ner.jsonl`)
4. `citations` (`annotations/citations.jsonl`)
5. `rhetorical_roles` (`annotations/rhetorical_roles.jsonl`)
6. `extractive_summaries` (`annotations/extractive_summaries.jsonl`)
7. `abstractive_summaries` (`annotations/abstractive_summaries.jsonl`)
8. `conclusions` (`annotations/conclusions.jsonl`)

## 3. Retrieval Profiles (`rag/`)
- **Plain (`rag/plain/`):** 230 documents, 3,262 chunks, 1024-dim float32 embeddings (`BAAI/bge-m3`).
- **Metadata (`rag/metadata/`):** 230 documents, 3,262 chunks with `DOCUMENT CONTEXT` prefix, 1024-dim float32 embeddings.

## 4. Client Story & Permissions (`story/`)
- **Characters (`story/characters.json`):** 6 actors in org `O1`:
  - `nisha` (Matter A, `matter_shared`, `team_internal`, `lawyer_private`, **approver & executor**)
  - `arjun` (Matter A, `matter_shared`, `team_internal`, executor)
  - `meera` (Matter A, `matter_shared` only, external client rep)
  - `kavya` (Matter A, `matter_shared`, `team_internal`, `lawyer_private`, executor)
  - `dev` (Matter A, `matter_shared`, `team_internal`, executor)
  - `farah` (Matter B only, `matter_shared`, `team_internal`, `lawyer_private`)
- **Story Fixture:** 10 versioned documents, 11 requests, 16 events, 3 observation windows.

## 5. Research & Common Benchmarks
- **Research (`research/questions.jsonl`):** 3 questions (`R01`, `R02`, `R03`). `research/reference_evidence.json` is **evaluation-only**.
- **Common (`common/cases.json`):** 12 regression cases (`C01`–`C12`). `common/expected.json` is **evaluation-only**.
