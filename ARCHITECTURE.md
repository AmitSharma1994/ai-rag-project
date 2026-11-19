# Architecture and interview discussion

This file describes the original baseline. The [LangChain/LangGraph extension](agent_lab/README.md) separately adds real framework orchestration, persisted approval and a local idempotent action. Its guide identifies the remaining production gaps.

## Implemented

```text
Local fictional .txt files
  → word chunks + content hashes
  → lexical vectors OR optional neural embeddings
  → cosine top-k retrieval + heuristic threshold
  → cited source excerpts OR optional local Ollama generation
  → answer, evidence, similarity scores, elapsed time

Question → fixed router → document search OR restricted calculator → result
```

The CLI rebuilds its index on every run. FastAPI builds an index at process startup. No persistent vector store, incremental indexing, cloud deployment, neural reranker, LangGraph, multi-agent planner, authentication or tenant boundary is implemented. Content hashes demonstrate change identity but do not themselves implement incremental ingestion. Generated citations are not automatically verified.

## Production design exercise

Use this as a proposal, not a claim about implemented features:

```text
Sources → ingestion queue → parse/OCR → normalize/deduplicate
        → permission metadata + source versions → chunk/embed → versioned search index

Authenticated user → API gateway → authorization-aware retrieval
                   → hybrid candidates → reranker → bounded LLM request
                   → evidence/citation checks → answer or abstain

Metrics + traces + evaluation sets + feedback → release gates → rollback
```

For an Azure discussion, you could map ingestion to Data Factory, transformations to Databricks, storage to a data lake, retrieval to Azure AI Search and API hosting to an appropriate managed container service. Pick services after gathering requirements. Equivalent AWS/GCP designs are valid.

## Questions to ask before drawing boxes

Who uses it? Which documents can each person access? How often does content change? How much text is present? What are peak requests per second, latency objectives, data residency requirements and budget? Which actions can the application take? What is the acceptable failure behavior?

## Trade-offs to defend

| Decision | Baseline | Production consideration |
|---|---|---|
| Retrieval | In-memory exact scan | Indexed vector/hybrid search for scale and filtering |
| Updates | Rebuild on start | Incremental ingestion with safe deletions and versioning |
| Generator | None or local model | Compare providers/models on your workload and constraints |
| Tools | Two fixed routes | Bounded model planning only if task variability requires it |
| Evaluation | 20 synthetic retrieval cases | Representative held-out sets and human-reviewed answer quality |
| Deployment | Local process | Health checks, concurrency limits, timeouts, monitoring, staged rollout |
| Security | Fictional local data | Authentication, document-level permissions, secrets management, audit |

## Failure drill

1. Relevant document missing: inspect ingestion coverage, parse quality and metadata.
2. Document exists but retrieval misses: test paraphrases, embeddings, hybrid retrieval and chunk boundaries.
3. Retrieval correct but answer wrong: inspect prompt/context, truncation and generation; evaluate groundedness.
4. Unauthorized document retrieved: enforce authorization during retrieval and recheck before exposing evidence.
5. Provider times out: use request deadlines, bounded retries with backoff, concurrency limits and explicit fallback.
6. Tool duplicates an action: use idempotency keys and persisted action status.
7. Costs rise: inspect token counts, repeated calls, prompt growth, cache suitability and model routing.
8. Document contains hostile instructions: treat it as untrusted data and enforce tool boundaries outside the model.

## Demonstration script

Spend 30 seconds on the problem, 60 seconds on the data path, 90 seconds running a supported query and an unsupported query, 60 seconds on evaluation, and 60 seconds on limitations. Explain a real observation from your own run. Close by naming the next change you would test and the metric that would justify it.
