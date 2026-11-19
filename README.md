# AI Engineer Interview Lab — Complete Guide

This is your guide to understanding the project, running experiments, and explaining the design in an AI Engineer interview. Start with the working baseline, understand its limitations, and then try the optional model integrations.

For a function-by-function walkthrough of the main program, read [Understanding lab.py](LAB-PY-EXPLAINED.md).

**Your next integrated project: [AWS Agentic RAG capstone](aws_lab/agentic_rag/README.md).** This connects LangGraph, Bedrock Knowledge Bases, OpenSearch Serverless, Glue/PySpark and Athena in one assistant. It includes an offline walkthrough, console-first instructions, a SAM/CloudFormation template, architecture/sequence diagrams, and interview exercises. Start with its [manual AWS setup](aws_lab/agentic_rag/CONSOLE-SETUP.md) after the local walkthrough.

The folders are stages of the same learning path: `lab.py` teaches retrieval basics, `agent_lab/` teaches framework behavior, `aws_lab/` teaches a simple cloud service, and `aws_lab/agentic_rag/` brings agents, RAG and data engineering together. The baseline capability table below describes `lab.py` only.

**New: [LangChain and LangGraph agent lab](agent_lab/README.md)** adds real framework execution, bounded tool loops, durable approval checkpoints, replay-safe local writes, and [ten hands-on exercises](agent_lab/PRACTICE.md). The baseline descriptions below refer to `lab.py`; the new extension has its own architecture and production-readiness guide.

**AWS deployment:** [Deploy with Lambda, S3, API Gateway and optional Bedrock](aws_lab/README.md). Includes a SAM template, cloud handler, signed test client, architecture diagrams, deployment steps and cleanup. No AWS resources are created until you run the deployment steps.

**Manual AWS practice:** [Create resources in the AWS console, then reproduce them through CloudFormation](aws_lab/AWS-CONSOLE-FIRST.md). Includes copyable IAM policy files, a packaging helper, operational exercises and a deployment workbook.

**Your first successful result:** the question “How many annual leave days are available?” retrieved `leave.txt`, which says **24 days per calendar year**. The program returned the source paragraph. It did not generate that answer using an LLM.

The policies are fictional training data. The project is a learning prototype, not a deployed enterprise AI platform.

## Contents

1. [What the lab implements](#1-what-the-lab-implements)
2. [Folders and files](#2-folders-and-files)
3. [Run your first commands](#3-run-your-first-commands)
4. [Architecture overview](#4-architecture-overview)
5. [Document ingestion and retrieval](#5-document-ingestion-and-retrieval)
6. [Question-answer sequence and output](#6-question-answer-sequence-and-output)
7. [Optional semantic search and LLM generation](#7-optional-semantic-search-and-llm-generation)
8. [Tool workflow and calculator](#8-tool-workflow-and-calculator)
9. [FastAPI request sequence](#9-fastapi-request-sequence)
10. [Evaluation flow](#10-evaluation-flow)
11. [SQL and Python practice](#11-sql-and-python-practice)
12. [Quiz and mock interview](#12-quiz-and-mock-interview)
13. [Seven-day practice path](#13-seven-day-practice-path)
14. [Production design exercise](#14-production-design-exercise)
15. [Troubleshooting and readiness](#15-troubleshooting-and-readiness)

Mermaid diagrams render in viewers that support Mermaid. If your editor displays their source, open its Markdown preview with Mermaid support. Each diagram also has a text explanation so you can follow the flow without rendering it.

## 1. What the lab implements

| Capability | Status | What it means here |
|---|---|---|
| Document loading and chunking | Implemented | Reads local `.txt` files and splits by words |
| Lexical retrieval | Implemented and tested | Matches weighted word counts using cosine similarity |
| Source excerpts and evidence IDs | Implemented and tested | Returns matching text with a source label |
| Semantic retrieval | Optional integration | Uses Sentence Transformers embeddings; requires installation/download |
| LLM generation | Optional integration | Sends retrieved evidence to a local Ollama model |
| Tool workflow | Implemented and tested | Fixed routing to document search or arithmetic |
| REST API | Implemented and tested | FastAPI health and question endpoints |
| Retrieval evaluation | Implemented and tested | Runs a small synthetic question set |
| SQL and interview quiz | Implemented | Local practice commands |
| Hybrid retrieval and reranking | Explanation/design only | No implemented hybrid search or reranker |
| Autonomous and multi-agent systems | Explanation/design only | No model-selected tools, LangGraph or CrewAI implementation |
| Fine-tuning, Spark, cloud deployment | Explanation/design only | No training job, Spark runtime or cloud resources |
| Persistent vector database | Not implemented | Search is an in-memory scan |

**Important distinction:** the baseline is a retrieval application. When you enable `--model`, it becomes retrieval plus LLM generation. `--semantic` changes the retrieval method; it does not by itself enable generation.

## 2. Folders and files

```text
ai-interview-lab/
|-- README.md                    Complete guide you are reading
|-- START-HERE.md                Short setup and first-run guide
|-- PLAN.md                      Detailed seven-day schedule
|-- CONCEPTS.md                  AI and engineering concept notes
|-- ARCHITECTURE.md              Design trade-offs and failure drills
|-- NOTES.md                     Your observations and readiness tracker
|-- VALIDATION.md                Record of previous verification
|-- lab.py                       Main command-line program and core logic
|-- api.py                       Optional FastAPI application
|-- requirements.txt             API and API-test dependencies
|-- requirements-semantic.txt    Optional embedding dependency
|-- requirements-agents.txt      LangChain and LangGraph dependencies
|-- requirements-agents-lock.txt Tested environment version snapshot
|-- evaluation.json              Questions and expected source labels
|-- evaluation-report.json       Generated evaluation results
|-- .gitignore                   Excludes environment/cache/local files
|-- data/
|   |-- leave.txt                Annual leave, sick leave, carry-forward
|   |-- travel.txt               Hotels, meals, expenses, travel approval
|   |-- security.txt             Incidents, access, secrets, customer data
|   |-- remote.txt               Remote days, equipment, hours, internet
|   `-- learning.txt             Learning budget and certification policy
|-- practice/
|   |-- EXERCISES.md             Retrieval, coding, SQL and design tasks
|   |-- INTERVIEW.md             Mock interview and scoring rubric
|   |-- questions.json           24 questions with answer guides
|   |-- setup.sql                Creates and seeds a sample requests table
|   |-- answer.sql               Put one SQL answer here to execute it
|   |-- solutions.sql            Reference answers for SQL exercises
|   `-- solutions.py             Reference answers for Python exercises
|-- tests/
|   |-- test_lab.py              Core retrieval and calculator checks
|   |-- test_api.py              Optional API checks
|   `-- test_agents.py           Framework, approval and replay checks
|-- agent_lab/                   LangChain/LangGraph examples and practice guides
|-- aws_lab/                     Initial synchronous AWS service and console guide
|   `-- agentic_rag/             Integrated AWS agent, RAG, Glue/Athena capstone
|-- .agent-data/                 Generated local checkpoint and ticket databases
|-- .venv/                       Installed local Python environment
`-- __pycache__/                 Generated Python cache; may also be nested
```

The environment and cache folders are generated; you do not need to read or edit their contents. `evaluation-report.json` is overwritten by each evaluation run, so save a copy if you want to compare experiments.

### Which files should you edit?

| Goal | File or folder |
|---|---|
| Add knowledge | Add a fictional `.txt` document under `data/` |
| Change retrieval/chunking behavior | `lab.py` |
| Add evaluation cases | `evaluation.json` |
| Practise SQL | `practice/answer.sql` |
| Add quiz questions | `practice/questions.json`, preserving its JSON structure |
| Record results and interview stories | `NOTES.md` |
| Change API validation or endpoints | `api.py` |

### Main code map

| Function/class | Responsibility | Interview concept |
|---|---|---|
| `tokens()` | Lowercases text, extracts letter/digit sequences, removes a small stopword list | Text normalization; this is not LLM tokenization |
| `chunk_text()` | Splits text into overlapping word windows | Chunk boundaries and context |
| `Search.__init__()` | Loads documents and builds in-memory representations | Ingestion and indexing |
| `Search.retrieve()` | Scores, ranks and filters candidate chunks | Similarity, top-k, thresholds |
| `Search.answer()` | Returns excerpts, abstains, or calls Ollama | Evidence and generation |
| `calculate()` | Evaluates a restricted arithmetic syntax tree | Validated tool execution |
| `workflow()` | Selects a fixed route from the question prefix | Deterministic orchestration |
| `evaluate()` | Compares retrieved source names with expected labels | Retrieval evaluation |
| `sql_lab()` | Creates an in-memory SQLite database and runs your query | SQL practice |
| `main()` | Parses commands and dispatches work | Application entry point |

## 3. Run your first commands

**Use PowerShell. Copy one command block at a time and press Enter.** Do not paste the prompt text such as `PS D:\...>` and do not join commands onto the same line.

First, change folders:

```powershell
cd D:\codexWS\ai-interview-lab
```

Then ask your working question:

```powershell
python lab.py ask "How many annual leave days are available?"
```

Expected: an excerpt from `leave.txt` containing **24 days**.

Next, try a different document:

```powershell
python lab.py ask "What is the domestic hotel reimbursement cap?"
```

Expected: `travel.txt`, containing **INR 5000 per night**.

Then try an unrelated question:

```powershell
python lab.py ask "Explain photosynthesis in plants"
```

Expected: **Insufficient evidence in the supplied documents.**

### Available commands

| Command | Purpose | Extra setup |
|---|---|---|
| `python lab.py ask "question"` | Retrieve documents and return excerpts | None |
| `python lab.py workflow "calculate: 10 / 2"` | Route to calculator; returns 5 | None |
| `python lab.py workflow "What is the learning budget?"` | Route to document search | None |
| `python lab.py evaluate` | Write and display retrieval evaluation | None |
| `python lab.py sql` | Run your SQL against fresh sample data | None |
| `python lab.py quiz` | Ask questions and reveal answer guides | None |
| `python lab.py ask "question" --semantic` | Use neural retrieval | Optional embedding dependencies |
| `python lab.py ask "question" --model MODEL_NAME` | Generate an answer using local Ollama | Running Ollama and installed model |

`--semantic` applies to CLI search construction for `ask`, `workflow`, and `evaluate`. `--model` is used only by `ask`. Neither option changes the API, which always uses the baseline workflow. SQL and quiz do not use either option.

## 4. Architecture overview

```mermaid
flowchart TD
    User[You in PowerShell] --> CLI[lab.py main]
    CLI --> Command{Command}
    Command -->|ask| Answer[Search.answer]
    Command -->|workflow| Route[Fixed tool router]
    Command -->|evaluate| Eval[Retrieval evaluation]
    Command -->|sql| SQL[SQLite practice]
    Command -->|quiz| Quiz[Interactive questions]
    Files[Local data text files] --> Index[Search initialization]
    Index --> Memory[In-memory chunk representations]
    Memory --> Retrieve[Search.retrieve]
    Answer --> Retrieve
    Eval --> Retrieve
    Route -->|Document question| Answer
    Route -->|calculate prefix| Calc[Restricted calculator]
    Answer --> Output[Source excerpts or optional LLM answer]
    Cards[questions.json] --> Quiz
    Scripts[setup.sql and answer.sql] --> SQL
```

There are three learning paths: document retrieval, tool routing, and interview/coding practice. The core CLI uses the Python standard library. Optional modes add external dependencies or a local model service.

## 5. Document ingestion and retrieval

### Ingestion flow

```mermaid
flowchart LR
    A[Read data/*.txt] --> B[Split by whitespace]
    B --> C[100-word chunks with 20-word overlap]
    C --> D[Attach source name, chunk ID and hash]
    D --> E[Count normalized terms and compute IDF]
    E --> F{Semantic enabled?}
    F -->|No| G[Use lexical representations]
    F -->|Yes| H[Load Sentence Transformer]
    H --> I[Encode normalized neural vectors]
    G --> J[Ready for queries]
    I --> J
```

The code builds lexical statistics even when semantic mode is enabled. It reads only `.txt` files directly under `data/`; it does not recursively ingest subfolders or parse PDFs. The supplied policies are short enough to fit into one chunk each.

A chunk ID such as `leave.txt:1` means the first chunk of that file. The hash is the first 12 hexadecimal characters of a SHA-256 content hash. It is a content marker, not a complete versioning or synchronization system.

Every new CLI search command reloads the documents. The API loads them at startup, so restart the API after changing documents. There is no persistent index or automatic background ingestion.

### Retrieval flow

```mermaid
flowchart TD
    Q[Question] --> V{Nonempty question?}
    V -->|No| Error[Validation error]
    V -->|Yes| Mode{Retrieval mode}
    Mode -->|Lexical| T[Normalize terms and apply IDF weights]
    T --> Cos[Cosine similarity against each chunk]
    Mode -->|Semantic| Emb[Encode and normalize question vector]
    Emb --> Dot[Dot product with normalized chunk vectors]
    Cos --> Rank[Sort scores descending]
    Dot --> Rank
    Rank --> Top[Take up to three candidates]
    Top --> Filter[Remove candidates below threshold]
    Filter --> Hits[Return evidence or empty list]
```

The default lexical threshold is **0.12**; the semantic threshold is **0.35**. These are teaching heuristics. `k` and threshold can be changed when calling `retrieve()` in Python; there are no CLI flags for them.

The lexical weight for a term is its count multiplied by an inverse-document-frequency weight. Here “document frequency” is measured across chunks. Terms common to many chunks receive less relative emphasis. Cosine similarity compares the direction of the weighted vectors.

**Practice:** compare “annual leave days” with “vacation allowance.” The second wording may fail in lexical mode because the words differ. Semantic retrieval can help, but must still be evaluated.

**Interview question:** Why does a relevant document not always contain the answer?

**Answer points:** matching terminology establishes similarity, not entailment. A leave policy may match a maternity-leave question without giving maternity benefits. Answerability needs additional checks or appropriate generation and evaluation.

## 6. Question-answer sequence and output

```mermaid
sequenceDiagram
    actor Learner
    participant CLI as lab.py main
    participant Search as Search instance
    participant Disk as Local data files
    Learner->>CLI: ask annual leave question
    CLI->>Search: Initialize Search
    Search->>Disk: Read text files
    Disk-->>Search: Fictional policy text
    Search->>Search: Chunk and build representations
    CLI->>Search: answer(question)
    Search->>Search: retrieve(question)
    alt No qualifying chunks
        Search-->>CLI: Insufficient evidence and empty evidence list
    else Qualifying chunks and no model selected
        Search->>Search: Join source labels and excerpts
        Search-->>CLI: Answer, evidence and elapsed time
    end
    CLI-->>Learner: Print JSON
```

### Understand your actual output

| Field | Meaning |
|---|---|
| `mode` | `source excerpts (no LLM)` confirms that no generation model was used |
| `answer` | Matching chunk text with a source ID; may include more information than requested |
| `evidence` | The returned chunks, their text, metadata and scores |
| `id` | File name plus one-based chunk number |
| `source` | Original source filename |
| `hash` | Short content fingerprint |
| `score` | Similarity between the question and chunk, rounded to four decimals |
| `latency_ms` | Time inside `answer()`, including retrieval and any model request; excludes Search initialization and model loading |
| `note` | Reminder that similarity is not correctness probability |

Your score of **0.5383 does not mean 53.83% accuracy**. Your `0.15` milliseconds is the observed answer-method timing for that run; it is not total application startup time or an LLM benchmark. Timings will vary.

The JSON text `\u2014` represents an em dash (—). It is normal Unicode escaping, not broken policy text.

## 7. Optional semantic search and LLM generation

### Four possible configurations

| Retrieval | Output | Command options |
|---|---|---|
| Lexical | Exact source excerpts | No options |
| Neural semantic | Exact source excerpts | `--semantic` |
| Lexical | LLM-generated answer using retrieved evidence | `--model MODEL_NAME` |
| Neural semantic | LLM-generated answer using retrieved evidence | Both options |

### Local generation sequence

```mermaid
sequenceDiagram
    actor Learner
    participant CLI as CLI
    participant Search as Search.answer
    participant Ollama as Local Ollama service
    Learner->>CLI: ask question with --model
    CLI->>Search: answer(question, model)
    Search->>Search: Retrieve evidence
    alt No qualifying evidence
        Search-->>CLI: Insufficient evidence; no model call
    else Evidence found
        Search->>Search: Build instructions and labeled evidence
        Search->>Ollama: POST /api/generate, stream false
        Ollama-->>Search: Generated response
        Search-->>CLI: Response plus retrieved evidence
    end
    CLI-->>Learner: Print JSON
```

The integration sends requests to `http://127.0.0.1:11434/api/generate` with a 90-second timeout and temperature zero. It asks the model to cite evidence and ignore instructions inside documents. Those instructions do not guarantee factual accuracy or security. Citations are not automatically checked. Network/model errors are not wrapped in a friendly CLI error handler.

### Setup: semantic retrieval

The project already has a `.venv` on this machine. If recreating the project elsewhere, first run `python -m venv .venv`.

Install the optional dependency:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-semantic.txt
```

Then run:

```powershell
.\.venv\Scripts\python.exe lab.py ask "What is my vacation allowance?" --semantic
```

The first run downloads `sentence-transformers/all-MiniLM-L6-v2`. It uses normalized vectors with an exact in-memory scan; there is no Chroma or other vector database.

### Setup: local generation

Install and start Ollama using its official instructions. Choose a model that fits your hardware. For example, after installing the service:

```powershell
ollama pull llama3.2:3b
```

Then run:

```powershell
python lab.py ask "How many annual leave days are available?" --model llama3.2:3b
```

To combine both optional modes:

```powershell
.\.venv\Scripts\python.exe lab.py ask "What is my vacation allowance?" --semantic --model llama3.2:3b
```

These optional integrations were not exercised in the original validation. Treat them as separate experiments and record your own outcomes.

## 8. Tool workflow and calculator

```mermaid
flowchart TD
    Input[workflow input] --> Prefix{Starts with calculate colon?}
    Prefix -->|Yes, case insensitive| Strip[Extract expression]
    Strip --> Parse[Parse arithmetic syntax tree]
    Parse --> Valid{Allowed syntax and limits?}
    Valid -->|Yes| Calc[Compute arithmetic result]
    Valid -->|No| Error[Raise error]
    Calc --> Result[Return answer and route trace]
    Prefix -->|No| Docs[Search.answer without a model]
    Docs --> DocResult[Return document response and route trace]
```

Run:

```powershell
python lab.py workflow "calculate: (5000 + 800) * 3"
```

Expected result: **17400**, with trace `route → calculator → finish`. This is arithmetic, not an automatic determination of reimbursement eligibility.

The calculator accepts numbers, parentheses, addition, subtraction, multiplication and division. It rejects function calls, powers and other unsupported expressions. It bounds expression length, syntax-tree size and numeric values. It does not execute arbitrary Python with `eval()`.

Try an error:

```powershell
python lab.py workflow "calculate: 1 / 0"
```

The CLI currently displays an exception traceback. The API converts this arithmetic failure into an HTTP 400 response.

**Interview lesson:** a hard-coded route is a workflow. An autonomous agent would let a model choose actions, validate those choices, execute tools, observe results, and repeat within a budget. That loop is not implemented here. Leading whitespace before `calculate:` also prevents the prefix match in the current implementation.

## 9. FastAPI request sequence

Install API dependencies if needed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Keep that terminal open. Open [interactive API documentation](http://127.0.0.1:8000/docs), select `POST /ask`, and use “Try it out” with:

```json
{"question":"How many annual leave days are available?"}
```

```mermaid
sequenceDiagram
    actor Client as Browser or API client
    participant API as FastAPI
    participant Schema as Question validation
    participant Flow as workflow
    participant Tool as Search or calculator
    Note over API,Tool: Search index is built at API startup
    Client->>API: POST /ask with question JSON
    API->>Schema: Validate required string and length
    alt Invalid schema
        Schema-->>Client: HTTP 422
    else Valid schema
        API->>Flow: workflow(question, search)
        Flow->>Tool: Execute selected route
        alt Successful execution
            Tool-->>Flow: Result
            Flow-->>API: Answer and trace
            API-->>Client: HTTP 200 JSON
        else Caught value, syntax or division error
            Tool-->>API: Exception
            API-->>Client: HTTP 400 JSON
        end
    end
```

`GET /health` reports status and chunk count. The question schema allows 1–2000 characters. Whitespace-only text passes the length check but fails retrieval validation, resulting in HTTP 400. An empty string fails schema validation with HTTP 422.

The API uses lexical search and the fixed workflow. It has no request option for a generation model or semantic mode. It also has no authentication or document authorization. Keep this learning service local. Stop it with **Ctrl+C**.

## 10. Evaluation flow

Run:

```powershell
python lab.py evaluate
```

```mermaid
flowchart TD
    Cases[evaluation.json] --> Load[Load labeled questions]
    Load --> Each[For each question call retrieve]
    Each --> Label{Expected source is present?}
    Label -->|Source filename label| Check[Pass if that source is in returned top three]
    Label -->|Null label| Empty[Pass if retrieval returns no chunks]
    Check --> Rows[Collect per-question results]
    Empty --> Rows
    Rows --> Metrics[Compute hit rate and abstention rate]
    Metrics --> Report[Overwrite evaluation-report.json]
    Report --> Print[Display report]
```

The included set contains **17 source-labeled questions and 3 unrelated questions**.

- `retrieval_hit_rate_at_3`: fraction of the 17 labeled questions where at least one returned chunk has the expected source filename.
- `unanswerable_abstention_rate`: fraction of the 3 null-labeled questions where no chunks are returned.

The evaluator does not call the generator. It does not verify that a specific claim is supported or that the right passage was found within a long source. Passing all 20 cases means passing this small teaching set, not achieving 100% production answer accuracy.

**Experiment:** add harder cases about maternity leave, outdated policies, paraphrases and conflicting documents. Keep both positive and null-labeled cases: the current metric implementation divides by the count of each group and expects both to be nonempty. For systematic tuning, reserve a separate held-out set.

## 11. SQL and Python practice

### SQL flow

```mermaid
sequenceDiagram
    actor Learner
    participant CLI as sql_lab
    participant Files as SQL files
    participant DB as In-memory SQLite
    Learner->>Files: Edit practice/answer.sql
    Learner->>CLI: python lab.py sql
    CLI->>DB: Create fresh connection
    CLI->>Files: Read setup.sql
    CLI->>DB: Create requests table and insert six rows
    CLI->>Files: Read answer.sql
    CLI->>DB: Execute one query
    DB-->>CLI: Result rows
    CLI-->>Learner: Print rows as JSON
    Note over CLI,DB: Database is temporary and is recreated next run
```

Complete these exercises in order:

| Exercise | Skill | Expected check |
|---|---|---|
| Requests, success rate, mean latency and cost per team | GROUP BY and aggregates | HR: 3 requests, 66.67%, 400 ms, 0.12 cost |
| Latest request per team | ROW_NUMBER and tie-breaking | HR ID 6; support ID 5 |
| Daily and running spend | Aggregate followed by window sum | Running spend ends at 0.18 |

Edit `practice/answer.sql`, then run:

```powershell
python lab.py sql
```

Put **one query** in `answer.sql`. Use `practice/solutions.sql` after attempting it. The runner uses `execute()`, not a multi-query script runner, for your answer.

### Python exercises

Implement these yourself in a separate practice file before opening the reference solutions:

1. Stable deduplication by `(source_id, version)` while preserving the first row.
2. Bounded retries for `TimeoutError`, with backoff and no sleep after final failure.
3. Batching an iterable into fixed-size lists without loading everything first.

Read the detailed inputs and expected outputs in [EXERCISES.md](practice/EXERCISES.md). Run reference examples with:

```powershell
python practice/solutions.py
```

Be prepared to explain memory use, invalid input, and why retries on writes require idempotency.

## 12. Quiz and mock interview

Run:

```powershell
python lab.py quiz
```

```mermaid
flowchart TD
    Load[Load 24 question cards] --> Show[Display next question]
    Show --> Speak[Answer aloud for 60 to 90 seconds]
    Speak --> Enter[Press Enter]
    Enter --> Guide[Read answer guide]
    Guide --> Reflect[Identify missing points and update notes]
    Reflect --> Continue{Continue?}
    Continue -->|Enter and more cards remain| Show
    Continue -->|q or end of cards| End[Finish practice]
```

The quiz does not listen to or score your spoken answer, randomize questions, or save progress. Use `NOTES.md` for self-assessment. Enter `q` at the continue prompt to exit.

Use this answer structure: **requirement → approach → trade-off → failure handling → measurement**.

| Mock interview section | Time |
|---|---|
| Your actual background | 5 minutes |
| Demonstrate and explain this project | 10 minutes |
| Enterprise architecture design | 15 minutes |
| Python and SQL | 10 minutes |
| Diagnose failures | 10 minutes |
| Real career example | 5 minutes |
| Your questions to interviewer | 5 minutes |

See [INTERVIEW.md](practice/INTERVIEW.md) for the full rubric. Score fundamentals, implementation, architecture, evaluation and communication from 0 to 3 each. This is practice feedback, not a hiring prediction.

## 13. Seven-day practice path

```mermaid
flowchart LR
    D1[Day 1: Trace baseline] --> D2[Day 2: Change retrieval]
    D2 --> D3[Day 3: Evaluate failures]
    D3 --> D4[Day 4: Tools and agents]
    D4 --> D5[Day 5: Python SQL API]
    D5 --> D6[Day 6: Production design]
    D6 --> D7[Day 7: Mock interview]
```

| Day | Files to study | Practice task | Completion test |
|---|---|---|---|
| 1 | README, CONCEPTS, lab.py | Supported, unrelated and paraphrased queries | Explain the data path in 90 seconds |
| 2 | data, chunk_text, Search | Add a policy and experiment with chunk sizes | Explain lexical versus semantic retrieval |
| 3 | evaluation.json, report | Add difficult unanswerable and paraphrased questions | Explain retrieval success versus answer correctness |
| 4 | workflow, calculate, ARCHITECTURE | Valid calculation, failed calculation, agent-loop design | Distinguish a fixed workflow from an agent |
| 5 | practice files, api.py | Three Python tasks, three SQL tasks, API requests | Solve a coding task and explain validation |
| 6 | CONCEPTS, ARCHITECTURE | Design for permissions, scale, freshness and recovery | Defend trade-offs without listing tools alone |
| 7 | INTERVIEW, NOTES | Full mock and five-minute project demonstration | Explain what you built and what remains unimplemented |

Use [PLAN.md](PLAN.md) for the detailed daily instructions. After each exercise record: question, expected result, actual result, likely cause, and next experiment.

### Your next practice after the successful leave question

Run the following separately:

```powershell
python lab.py ask "What is my vacation allowance?"
```

```powershell
python lab.py ask "What is the maternity leave entitlement?"
```

The first explores different wording. The second explores missing facts despite similar wording. Inspect the actual output rather than assuming either result. Explain what each teaches before moving to model installation.

## 14. Production design exercise

**The diagram below is a proposed future architecture, not the current implementation.**

```mermaid
flowchart TD
    Sources[Enterprise sources] --> Ingest[Durable incremental ingestion]
    Ingest --> Parse[Parsing and optional OCR]
    Parse --> Meta[Versioning, deduplication and permissions]
    Meta --> Embed[Chunk and embed]
    Embed --> Index[Persistent searchable index]
    User[Authenticated user] --> API[Authorized API request]
    API --> Retrieve[Permission-filtered retrieval]
    Index --> Retrieve
    Retrieve --> Rank[Optional hybrid fusion and reranking]
    Rank --> Model[Bounded model request]
    Model --> Checks[Answer and evidence checks]
    Checks --> Result[Answer or abstain]
    API -.-> Observe[Metrics, traces and audit]
    Model -.-> Observe
    Result -.-> Eval[Offline evaluation and reviewed feedback]
    Eval --> Release[Release gates and rollback]
```

Ask about peak load, latency objectives, data sensitivity, permissions, update frequency and budget before choosing services. Map these requirements to a cloud platform only after clarifying them.

For the interview, explain these gaps in the prototype:

- No document-level authorization or user identity.
- No persistent index, incremental ingestion, deletion reconciliation or source-version policy.
- No model-driven planning or multi-agent coordination.
- No production monitoring, rate limits, release pipeline or rollback implementation.
- No broad generated-answer evaluation or automatic citation verification.

Use your real observations from this lab, and describe future features as proposals. Seven days of practice does not substitute for years of production AI experience; connect the design to your actual engineering background.

## 15. Troubleshooting and readiness

| Symptom | Meaning and next step |
|---|---|
| Cannot open `C:\Users\Workspace\lab.py` | Change to the project folder before running Python |
| Set-Location error mentioning `python` | You joined commands on one line; execute each separately |
| PowerShell shows `>>` unexpectedly | A quote or expression may be unfinished; press Ctrl+C and re-enter one complete command |
| Full paragraph instead of a short answer | Expected in baseline excerpt mode |
| `\u2014` in JSON | Normal escaping of an em dash |
| Relevant file returned for an unsupported question | Similarity does not prove answerability; record it as a failure case |
| Changed file not reflected in API | Restart the API to rebuild its index |
| Missing `sentence_transformers` | Install optional requirements and run with the same environment's Python |
| Ollama connection/model error | Check that the local service is running and the named model is installed |
| Port 8000 already in use | Stop the other service or choose port 8001 and update the browser URL |

Run the automated checks with the installed environment:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The original verification passed **10 automated checks** and the **20 included retrieval cases**. Read [VALIDATION.md](VALIDATION.md) for scope and limitations. API tests are skipped if their optional dependencies are unavailable. A test-client deprecation warning was observed in the installed dependency combination; it did not fail the tests.

### Readiness checklist

- [ ] I can explain every step from text file to returned evidence.
- [ ] I know why lexical retrieval can miss paraphrases.
- [ ] I can explain why the maternity-leave question is a hard negative.
- [ ] I can distinguish semantic retrieval from LLM generation.
- [ ] I can explain the score and timing without calling them accuracy.
- [ ] I can demonstrate calculator routing and its failure handling.
- [ ] I can write the three SQL queries and explain the Python exercises.
- [ ] I can describe how authentication, permissions and ingestion would change in production.
- [ ] I can give a five-minute project demonstration and a truthful account of my contribution.

### Further reading

The short setup guide contains the official documentation links for [FastAPI, Sentence Transformers, Ollama, RAG evaluation, agent patterns and PEFT](START-HERE.md#official-references). Consult those when extending the optional integrations. The diagrams in this README describe the code in this project; proposed production features are explicitly separated above.
