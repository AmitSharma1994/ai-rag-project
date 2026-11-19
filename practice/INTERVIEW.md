# Interview rehearsal

## How to practise

Run python lab.py quiz. Answer aloud for 60–90 seconds before revealing the guide. Each guide names points to cover, not a script to memorize. For architecture answers, use: requirement → design → trade-off → failure handling → measurement.

## 60-minute mock

| Minutes | Task |
|---|---|
| 0–5 | Introduce your actual background and explain why this role fits |
| 5–15 | Demonstrate the prototype and explain the code path |
| 15–30 | Design an enterprise assistant for 1 million documents and 10,000 users |
| 30–40 | Solve stable deduplication and latest-request-per-team SQL |
| 40–50 | Diagnose poor retrieval, high latency and unsafe tool calls |
| 50–55 | Describe a real incident or stakeholder disagreement |
| 55–60 | Ask the interviewer about their system, constraints and success criteria |

Follow-up prompts: What did you implement personally? What result did you measure? Which assumption might be wrong? What would change with confidential data? How would you roll back? Why use an agent at all?

## Score each dimension from 0 to 3

- Fundamentals: 0 incorrect; 1 definitions only; 2 correct with examples; 3 correct with limitations.
- Implementation: 0 cannot trace it; 1 high-level only; 2 explains code path; 3 diagnoses a failure.
- Architecture: 0 lists products; 1 rough flow; 2 requirements and trade-offs; 3 scale, permissions and recovery.
- Evaluation: 0 no metrics; 1 generic accuracy; 2 separates retrieval/answer quality; 3 representative data and release gates.
- Communication: 0 unclear or overstated; 1 long/fragmented; 2 concise and honest; 3 adapts explanations and handles follow-ups.

Total out of 15 is a practice signal, not a hiring prediction. Repeat any dimension scored 0 or 1. A reasonable preparation target is at least 2 in each dimension.

## Prepare your introduction

Use four facts: your current role and actual years; strongest relevant engineering work; the AI prototype you built and tested; the area you are currently developing. Do not change your experience to match the JD.

## Prepare three true stories

For each, cover the situation, your responsibility, action, result and lesson. Explain alternatives and your own contribution. Good evidence includes real latency, availability, throughput, delivery time or operational effort; use qualitative outcomes if you do not have verified numbers.

## Useful questions for the interviewer

1. Which AI use cases are already in production, and what is the biggest current bottleneck?
2. How do you evaluate answer quality and permission correctness before release?
3. How much of the role is data engineering, application engineering and model work?
4. What would successful delivery in the first 90 days look like?
5. Which decisions does this role own, and what support exists from platform/security teams?

## Common mistakes to avoid

Calling keyword search semantic search; calling a fixed router an autonomous agent; claiming RAG eliminates hallucinations; equating JSON validity with factual accuracy; listing frameworks without explaining trade-offs; reporting the small synthetic evaluation as production accuracy; claiming optional features were tested when they were not.
