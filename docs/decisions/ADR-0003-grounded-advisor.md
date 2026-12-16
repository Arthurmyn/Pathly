# ADR-0003: Grounded advisor: status-filtered retrieval, citation validation and refusal

Status: **Accepted as the PA2 design; not implemented at tag `pa2`.** Implementation: DIP-47 (retrieval, Week 3), DIP-48 and DIP-49 (answer generation, validation and refusal, Week 4), DIP-50 (endpoint, Week 5) in the plan of 16 Dec 2026; measured in evaluation direction D. The `knowledge_chunks` table with full-text index exists (PR #27). **Supervisor confirmation: pending** (PA2 design review).

## Context
A plain LLM answered only 41.4% of admission questions correctly in (Chen et al., 2024); admission data expire (FR-10, NFR-03, NFR-05).

## Decision
The retriever selects only Verified records inside their validity window with SQL and PostgreSQL full-text search (knowledge_chunks with a GIN index, consistent with ADR-0001). The prompt contains only retrieved records with IDs. Every factual sentence of the answer must cite a record ID; a validator checks that each cited ID was retrieved and that dates and values appear in that record. If nothing Verified is retrieved, or validation fails, the advisor refuses and links the official source.

## Alternatives considered
(a) LLM without retrieval (baseline B4); (b) retrieval without status filter and validation (baseline B5); (c) embeddings with pgvector.

## Rationale
Admission facts change and an unsupported deadline can make an applicant miss an application, so the advisor must only repeat what a Verified record says and must be checkable claim by claim. Filtering by status inside the SQL query means a non-Verified record can never reach the prompt; validating cited IDs, dates and values turns "grounded" into a test that can fail.

## Trade-offs (advantages and disadvantages)
Chosen: lowest risk of unsupported claims, testable; more refusals and weaker recall on paraphrased questions. (a)/(b) kept only as baselines. (c) Better semantic recall, but re-indexing on every status change; reconsidered if recall on the 50 answerable questions is low.

## Consequences
Answer quality depends on the coverage of Verified data; refusal accuracy and unsupported claim rate are measured (Section 7).

Related: [ADR-0001](ADR-0001-tech-stack.md), [../architecture.md](../architecture.md), [../evaluation.md](../evaluation.md) (direction D).
