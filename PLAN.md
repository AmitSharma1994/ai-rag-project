# Seven days to interview readiness

For the new AWS agent + RAG + data-engineering project, follow the [capstone's seven practice sessions](aws_lab/agentic_rag/README.md#suggested-practice-sessions), alongside the fundamentals below. Use its [concepts and interview exercises](aws_lab/agentic_rag/CONCEPTS-AND-PRACTICE.md) to connect your reference topics to actual code and experiments.

Assumption: interview in seven days; 3–4 study hours per day. Use days rather than calendar dates so this stays reusable. Each day: 45 minutes concepts, 90 minutes practice, 45 minutes verbal answers, 20 minutes notes. Reserve extra time for difficult steps.

## Day 1 — Understand the building blocks

Read CONCEPTS.md through RAG. Run the first four commands in START-HERE.md. Read lab.py in this order: tokens, chunk_text, Search.retrieve, Search.answer. Trace one question by hand: query → query terms → matching text → score → evidence.

Exercise: ask the leave question, a travel question and an unrelated question. Save your observations in NOTES.md. Explain why extracting a paragraph is not LLM generation. Learn token versus word, embedding versus model, inference versus training.

Done when: you can describe the baseline in 90 seconds and identify which parts use no AI model. Answer quiz questions 1–5.

## Day 2 — Build and change the retrieval pipeline

Study cosine similarity, lexical versus semantic search, chunk size and overlap. Add a fictional benefits.txt with three facts. Run ask with a question about a new fact. Every new CLI process rebuilds the index; restart the API after changes.

Exercise: create a document longer than 200 words; inspect chunk_text results at sizes 50, 100 and 200 in Python. Observe repeated context with overlap. Do not claim that the shortest or longest chunk is universally best. If time and machine capacity permit, enable semantic search and compare paraphrased questions.

Done when: you can draw ingestion → chunks → vectors → retrieval → evidence and explain the trade-off between losing context and including irrelevant text.

## Day 3 — Evaluate before optimizing

Run evaluate and inspect every row of evaluation-report.json. Distinguish hit-rate-at-3 from precision, recall over multiple relevant chunks, and answer correctness. Build ten new held-out questions: five paraphrases, two cross-document questions, and three unanswerable questions that share vocabulary with the corpus.

Exercise: try “What is the maternity leave entitlement?” The current retriever may return the leave document despite its not containing the answer. Record this as a limitation. In LLM mode, check whether generation abstains. Compare one change at a time; record baseline and new metrics separately. Do not tune on your held-out set.

Done when: you can explain why a high retrieval score does not prove answerability, and why the included easy negative questions are insufficient for production evaluation.

## Day 4 — Tools and agents

New hands-on track: use [agent_lab/README.md](agent_lab/README.md) and complete exercises 1–8 in [agent_lab/PRACTICE.md](agent_lab/PRACTICE.md). Split across days 4 and 6 if needed. This extension implements LangChain and LangGraph; the original `lab.py` workflow discussed below remains deterministic.

Read workflow and calculate. Run a valid calculation, a division by zero and a document question. Trace the three workflow steps. Read the agent notes and official reference.

Exercise: design an agent with search and calculator tool schemas, a maximum of three model/tool iterations, validated arguments, and a clear stop condition. Write pseudocode in NOTES.md. No arbitrary code execution. Explain which actions need human approval and which can run automatically. Optional stretch: implement model-based routing after finishing the fixed workflow.

Done when: you can distinguish tool execution from model-selected tool calling, explain create_agent versus an explicit StateGraph, and demonstrate an approval checkpoint. LangGraph is implemented in the new agent_lab extension; a multi-agent system is still not implemented.

## Day 5 — Python, SQL and data engineering

Complete coding exercises 1–3 and SQL exercises 1–3 in practice/EXERCISES.md. Run the API if dependencies are installed. Use its interactive docs to send valid and invalid requests.

Design an ingestion pipeline for one million changing documents: source IDs, version/hash tracking, incremental reads, retries, dead-letter handling, deleted-document removal and index versioning. Review Spark shuffles, skew, broadcast joins, partition sizing and why collect() can exhaust driver memory. Explain bronze/silver/gold lakehouse layers and ETL versus ELT.

Done when: you can write a group-by and a window query and explain how a pipeline avoids duplicates when retried.

## Day 6 — Senior architecture and model choices

Read ARCHITECTURE.md. Draw the production version on paper. Explain document-level permissions during retrieval, secrets storage, safe logging, per-tenant limits, timeout/retry policies, rollback and evaluation gates. Explain RAG versus fine-tuning; LoRA versus quantization; precision/recall/F1 for NLP. Review NER, classification, sentiment and extraction use cases.

Exercise: design for 10,000 users and 1 million documents. Ask for peak request rate, acceptable latency, data sensitivity and update frequency before choosing infrastructure. Identify cost drivers: ingestion embeddings, prompt tokens, output tokens and repeated tool calls. Describe measured provider comparison rather than asserting one vendor is always best.

Done when: you can present the architecture for 8 minutes and answer “what fails first?” and “how would you detect it?”

## Day 7 — Rehearse the interview

Run the 60-minute mock in practice/INTERVIEW.md. Record your answers if convenient. Review the rubric and repeat the weakest three questions. Prepare a 2-minute introduction and three true career examples: a production incident, a design decision and stakeholder disagreement. Use your real non-AI work where appropriate.

Finish with a 5-minute prototype demonstration: supported query, unsupported query, calculator, evaluation report and one known limitation. Keep a written fallback if local generation is slow.

Done when: you can demonstrate the project without reading commands line by line and honestly separate completed work from planned improvements.

## If you have less time

At 1–2 hours daily, keep the baseline, evaluation, SQL and mock interview. Skip model downloads and framework experimentation. If the interview is within 48 hours, focus on the project walkthrough, RAG design, failure modes, Python/SQL and truthful career stories.
