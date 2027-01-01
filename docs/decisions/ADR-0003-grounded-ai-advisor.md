# ADR-0003: Grounded AI advisor

Status: **Accepted. The backend code exists, but the advisor is not a finished feature: it needs a configured language model, and its answer quality has not been evaluated yet. To confirm with the supervisor (Altynbek Seitenov).**

## Context
Applicants need help to understand university requirements and the steps of an application. They ask in their own words, so the advisor uses a large language model (LLM). Pathly already stores requirements and deadlines with their source, status and validity date.

## Problem
An LLM on its own can give wrong information, invent a deadline or repeat a requirement that has since changed, and it sounds equally confident each time. One wrong date can cost the applicant a year.

## Alternatives considered
| Option | For | Against |
|---|---|---|
| LLM without RAG | Simplest to build; answers any question | Answers come from training data: no source, possibly outdated or invented |
| **RAG with verified sources** | Answers rest on Pathly's records and can be checked | Needs retrieval and validation; limited to what the database holds |
| Fully manual answers | A person is responsible for each answer | Slow, and two people cannot answer every applicant |

## Decision
The advisor uses Retrieval-Augmented Generation (RAG). Pathly finds the relevant records in its own database and gives the model only those records with the question. The model puts them into words; it is not a source of facts.

Retrieval uses SQL with PostgreSQL full-text search, without embeddings, as decided in [ADR-0001](ADR-0001-tech-stack.md).

### Rules
1. **Only Verified, current records.** Retrieval filters by status and validity date. Unverified, Missing, Conflict and Stale records never reach the model.
2. **Answers name their sources.** Each factual statement must carry the identifier of its passage, such as `[C12]`. The applicant sees the cited passages with their source and verification date.
3. **No reliable information means a refusal.** If nothing suitable is found, the advisor says so and points to the programme's official page when it is known. It does not guess.
4. **The Citation Validator checks every answer before it is shown.** It is ordinary code, not a model. It rejects an answer that cites nothing, cites a passage that was not retrieved, or states a number or date that is uncited or absent from the cited passage. The model gets one more attempt; after that the applicant sees a refusal, not the rejected text.

The advisor does not decide eligibility: that is the task of the rule-based engine in [ADR-0002](ADR-0002-eligibility-engine.md).

## Consequences
**Advantages**
- Answers can be traced to a source and its verification date.
- Lower risk of unsupported claims, above all invented dates and scores.

**Disadvantages**
- Answers are only as good as the database: a missing or expired record leads to a refusal.
- Retrieval and validation add complexity, and a second attempt adds time and cost.
- Full-text search can miss a question worded differently from the record.
- The validator checks citations, numbers and dates, not meaning: a cited sentence without figures can still misstate its source.

## Current state
| Part | State |
|---|---|
| Retrieval, prompt, Citation Validator, refusals, chat history | Code and automated tests exist |
| Language model on the deployed server | Not configured; the advisor is unavailable there |
| Answer quality (EQ5 in the [evaluation plan](../evaluation.md)) | Not measured |

## Related
- Code: [`services/advisor.py`](../../src/backend/app/services/advisor.py), [`services/knowledge.py`](../../src/backend/app/services/knowledge.py), [`domain/guardrails.py`](../../src/backend/app/domain/guardrails.py)
- Tests: [`test_advisor.py`](../../tests/backend/test_advisor.py), [`test_advisor_refusals.py`](../../tests/backend/test_advisor_refusals.py), [`test_guardrails.py`](../../tests/backend/test_guardrails.py)
- [Architecture description](../architecture.md)
