# Concepts in plain language

## LLM fundamentals

- **Token:** a unit of text used by a model; it can be a word, word part or punctuation. Token limits are not word limits.
- **Transformer:** a neural architecture using attention to combine information across tokens. Causal language models predict the next token using prior context.
- **Training / inference:** learning parameters versus using learned parameters to produce an output.
- **Context window:** maximum supported input/output context under the model's constraints. A long context does not guarantee attention to every relevant fact.
- **Temperature:** a sampling control. Lower temperature usually reduces variation; it does not guarantee truth or exact reproducibility.
- **Hallucination:** output that is false or unsupported. Fluent wording does not establish correctness.
- **Structured output:** an output conforming to a schema. Valid JSON can still contain wrong facts; validate both structure and business meaning.

## Embeddings and retrieval

An embedding is a numerical representation. Neural text embeddings can place related meanings near each other; lexical vectors mainly reflect shared words. This lab starts with lexical vectors so you can inspect every step.

Cosine similarity is dot(a,b)/(norm(a)*norm(b)). With unit-normalized vectors, the dot product is cosine similarity. Neither is automatically a calibrated confidence score.

Keyword search is useful for exact IDs, names and terminology. Semantic search can help paraphrases. Hybrid retrieval combines signals; a reranker then scores query/document relevance on a smaller candidate set. Reranking adds latency and cost.

A vector database stores vectors and supports search, metadata filtering and operational capabilities. FAISS is a vector similarity library, not by itself a complete managed database. The lab's in-memory scan is intentionally small and exact; approximate nearest neighbor methods trade recall for speed at scale.

## RAG

Retrieval-augmented generation retrieves evidence and supplies it to an LLM to generate an answer. Retrieval without a generation model is a retrieval application, which is this lab's baseline. Enable --model for generation.

RAG can help with fresh or private knowledge and citations. It does not eliminate hallucinations. Fine-tuning is often more appropriate for adapting behavior or task patterns; it is not a reliable substitute for a changing factual knowledge store. They can be combined.

Chunking divides documents into searchable units. Smaller chunks can improve focus but lose context. Larger chunks preserve context but may dilute relevance. Overlap can preserve continuity but increases redundancy and index size. Choose using representative queries and evidence, not a universal magic size.

Evaluate retrieval independently: is the needed source in the top k? Evaluate answers separately: correct, grounded, complete, relevant, and correctly cited? Also measure latency, cost and abstention. Use labeled data, human review and appropriately validated model judges; a judge can be wrong.

## Agents

A workflow follows predefined control flow. An agent lets a model select actions or tools within constraints. A tool call is a structured request; application code must validate and authorize it before execution. Model output is not permission.

State records progress. Memory persists selected information across runs. A retry handles a transient failure; a repeated business action can cause duplicates, so use idempotency keys. A step budget, timeout and token budget bound resource use. Multi-agent designs can help independent roles, but introduce coordination overhead and more failure points.

LangChain provides application integrations and abstractions; LangGraph is commonly used for explicit stateful orchestration. Know the concepts before framework syntax. The code here uses neither library and does not implement model-driven planning.

## Fine-tuning and optimization

Full fine-tuning updates model parameters broadly. LoRA learns low-rank adapter updates while leaving the base weights frozen. QLoRA combines a quantized frozen base with adapter training to reduce memory use. Quantization reduces numerical precision; quality, hardware support and speed must be measured. Quantization does not inherently teach a model new facts.

Separate training, validation and test sets. Avoid overlapping documents or near-duplicate examples across splits. Compare the tuned model to the original on task quality, safety, latency and cost; keep a rollback path.

## NLP essentials

Classification assigns labels; sentiment is a classification use case. NER finds named entities and their spans. Information extraction creates structured facts. Topic modeling discovers themes. Summarization compresses content while preserving meaning. Document intelligence can also require OCR, layout, tables and page provenance.

Precision = TP/(TP+FP). Recall = TP/(TP+FN). F1 balances both. Use per-class results and macro/micro averaging deliberately when classes are imbalanced. For extraction, measure field-level correctness and evidence; a valid schema is not enough.

## Production essentials

An SLO expresses a service target, such as p95 latency below a requirement-defined threshold. p95 is the latency at or below which 95% of observed requests fall; an average can hide slow outliers.

Log request IDs, timing, model/prompt/index versions and error categories. Avoid logging sensitive prompts by default. Track cost per successful task, not just cost per call. Use evaluation gates, staged releases and rollback.

Authorization restricts which documents a user may retrieve. Content filtering alone cannot implement authorization. Prompt injection occurs when untrusted content tries to redirect the model; prompt instructions help but are not a security boundary. Restrict tool permissions and enforce business rules outside the model.
