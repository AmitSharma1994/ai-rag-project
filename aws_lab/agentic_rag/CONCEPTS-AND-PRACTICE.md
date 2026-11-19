# Understand, practise, and explain the AWS agentic RAG lab

This guide connects the topics in your reference to one system: an assistant that answers fictional company-policy questions, queries department spending, and calculates comparisons. Read [the setup guide](README.md) to build it, then use this document to investigate **why each component exists**. Use [DATA-ENGINEERING.md](DATA-ENGINEERING.md) for the ingestion and analytics exercises.

Examples and expected answers below are learning fixtures. They are not evidence that a cloud run succeeded. Record your own results before using this project as an interview experience story.

## 1. What is implemented, and what is an experiment?

| Area | This lab | What remains an extension |
|---|---|---|
| Agent orchestration | A LangGraph model/tool loop in a Lambda worker; a Bedrock model selects tools through Converse | AgentCore hosting, multiple specialist agents, explicit plan-and-execute |
| Document retrieval | S3 documents ingested by Bedrock Knowledge Bases into OpenSearch Serverless; the agent calls `search_knowledge` | Comparing chunkers and retrieval modes is a controlled exercise, not an assumed improvement |
| Structured retrieval | `query_spend(department, year, month)` uses fixed, validated SQL; `get_spend_result(query_id)` handles pending queries | Arbitrary text-to-SQL is deliberately outside this read-only contract |
| Calculation | `calculate(expression)` validates arithmetic | Financial approval, payment and policy editing are absent |
| Data engineering | Glue transforms sample CSV into deduplicated Parquet for Athena | Streaming, CDC, automated schema evolution and enterprise data contracts |
| Execution | API jobs, SQS delivery and DynamoDB job records | A job record is not a LangGraph checkpoint or exactly-once execution guarantee |
| Evaluation | 18 expected cases, a manual results workbook and a structural checker | No model-based judge or RAGAS score has been run |
| Hybrid search | An offline RRF exercise illustrates rank fusion | The exercise does not perform embeddings or expose Bedrock's internal fusion implementation |
| Tool retrieval | Design exercise for hundreds of tools | The actual agent has four explicit tools; there is no embedding index of tool descriptions |

The earlier local `agent_lab` still teaches LangGraph checkpoints and human approval. Those local SQLite features are not automatically part of the new cloud path.

**AWS service choice:** the primary path does not require creating a Bedrock Agents Classic agent. Current AWS documentation says that Classic is unavailable to new customers; the lab runs your own LangGraph orchestration with Bedrock inference and retrieval. AgentCore is another hosting direction to investigate later. See [AWS's Agents documentation](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-how.html).

## 2. Trace one question across the system

Ask:

> Using actual engineering spend in October 2026 and the domestic hotel nightly cap, calculate how many capped hotel nights that amount equals. Use retrieved evidence and the calculator; this is only an arithmetic comparison.

The sample data supports **INR 125000 / INR 5000 = 25 nights**. The spend total is historical spending, not an available travel budget. The model must preserve that distinction.

```mermaid
flowchart LR
    U[User question] --> API[API Gateway]
    API --> J[Create job]
    J --> Q[SQS]
    Q --> W[Lambda worker with LangGraph]
    W <--> M[Bedrock Converse model]
    W --> K[search_knowledge]
    K --> KB[Bedrock Knowledge Base]
    KB --> V[OpenSearch Serverless]
    S3[S3 policy documents] -->|Ingestion sync| KB
    W --> S[query_spend / get_spend_result]
    S --> A[Athena]
    A --> P[S3 curated Parquet]
    A --> C[Glue Data Catalog]
    W --> CALC[calculate]
    W --> D[DynamoDB job result]
    API -->|Poll job status| D
```

```mermaid
sequenceDiagram
    participant User
    participant API
    participant Queue as SQS
    participant Worker as LangGraph worker
    participant Model as Bedrock model
    participant KB as Knowledge Base
    participant Athena
    participant Calc as Calculator
    participant Jobs as Job store
    User->>API: Submit question
    API->>Jobs: Record job
    API->>Queue: Enqueue job
    API-->>User: Job identifier
    Queue->>Worker: Deliver job
    Worker->>Model: Question and allowed tool definitions
    Model-->>Worker: Tool requests
    Worker->>KB: Search hotel policy
    KB-->>Worker: Policy text and source references
    Worker->>Athena: Query engineering 2026/10
    Athena-->>Worker: Result or pending query identifier
    opt Query is pending and execution budget remains
        Worker->>Athena: Read query status/result
        Athena-->>Worker: Total 125000 and count 3
    end
    Worker->>Model: Tool observations
    Model-->>Worker: Calculate 125000 / 5000
    Worker->>Calc: Validated expression
    Calc-->>Worker: 25
    Worker->>Model: Observed arithmetic result
    Model-->>Worker: Answer with source references
    Worker->>Jobs: Store final result
    User->>API: Read job status
    API->>Jobs: Fetch job
    API-->>User: Answer and evidence
```

This is one valid tool order, not a guarantee of model behaviour. A model may retrieve first, query first, request several tools together, or make a mistake. Inspect actual tool calls and outputs. Do not evaluate only the final sentence.

For every arrow, answer three questions: **What data crosses it? Which identity authorizes it? What happens if it fails?**

## 3. Traditional RAG versus agentic RAG

| Question | Traditional RAG | Agentic RAG in this lab |
|---|---|---|
| Who chooses the workflow? | Application code specifies retrieval followed by generation | The model chooses a permitted tool or an answer inside a bounded graph |
| How many retrievals? | Often one predefined retrieval stage | Potentially several, depending on observations |
| Which sources? | A configured retriever | Document search, structured spending data and arithmetic |
| Main advantage | Predictable control flow and easier latency analysis | Can combine evidence types and react to missing information |
| Main risk | A fixed path may miss required evidence | Unnecessary calls, incorrect tool arguments, loops and unsupported conclusions |

Traditional RAG can still be sophisticated: hybrid search, reranking and query rewriting do not automatically make it an agent. An agent needs a decision about actions, not just a long pipeline.

**Interview answer:** “A leave-policy question fits a fixed retrieval-and-answer path. A spend-versus-policy comparison needs structured data and calculation as well as documents. I expose those operations as restricted tools and measure whether the agent selects and combines them correctly.”

An agent is not always the best choice. For a fixed monthly financial report, a deterministic pipeline may offer clearer validation and fewer variable model calls.

## 4. LangChain, LangGraph and Bedrock have different jobs

**LangChain** supplies reusable model, message and tool abstractions. **LangGraph** controls the state transitions around those components. **Bedrock** serves model inference and managed knowledge retrieval. Calling Bedrock does not mean AWS owns your application's graph logic.

In a graph, state holds information such as messages and counters. A node performs work and returns updates. An edge connects nodes; a conditional routing function chooses the next edge. The application must validate model-selected tool names and arguments before executing them.

```mermaid
flowchart TD
    S[Question and initial state] --> M[Call model]
    M --> R{Response requests tools?}
    R -->|No| F[Finish with answer]
    R -->|Yes| B{Execution budget remains?}
    B -->|No| STOP[Stop without inventing missing results]
    B -->|Yes| V[Validate names and arguments]
    V --> T[Execute permitted tools]
    T --> O[Append observations and update counters]
    O --> M
```

**Model choice is not authority.** A model can request an operation, but typed validation, fixed SQL, runtime permissions and application limits decide whether it can occur.

An asynchronous API helps the caller avoid waiting on a complete agent loop. It does not make Lambda unlimited or turn SQS into a graph checkpointer. The supplied worker allows **four model calls and six tool calls per attempt**, with a **120-second Lambda timeout**. A pending Athena query may require another tool call; budgets can be exhausted before a useful answer is produced. Retries can start another attempt, so these counters are not a durable global cost limit.

## 5. ReAct versus plan-and-execute

**ReAct-style interaction** alternates model decisions, tool actions and observations. A failed retrieval can change the next action. The original research studies this interleaving; a tool trace is practical evidence of actions, not proof of a model's private internal reasoning. [ReAct paper](https://arxiv.org/abs/2210.03629).

**Plan-and-execute** separates a high-level task plan from an executor, with optional replanning. For example: identify the reporting period, retrieve policy, query the aggregate, calculate the comparison, validate evidence, answer. A plan helps track completion, but it can become stale and usually requires more machinery.

| Dimension | ReAct-style loop | Plan-and-execute |
|---|---|---|
| Adaptation | Next action responds directly to the latest observation | Revise the plan when an assumption fails |
| Suitable task | Short exploratory requests | Longer tasks with dependencies and measurable milestones |
| Failure example | Repeatedly search an unavailable policy | Continue following a plan built around a nonexistent data source |
| Control | Tool/call/time limits and validation | Validate plan, track milestones, bound replanning and execution |

The implemented graph is a bounded model/tool loop. Do not describe it as a separate planner/executor system or multi-agent system. Observe external tool requests, arguments, results, and a short explanation of the result; there is no need to collect or expose private chain-of-thought.

## 6. Chunking: preserve evidence, not just token counts

Imagine a paragraph ending with “Hotel reimbursement is capped at INR 5000,” followed by “per night; receipts are mandatory.” Splitting between those sentences can cause a wrong unit or missing condition.

**Recursive character splitting** tries progressively smaller text separators until pieces fit the target size. It is useful for ordinary prose and keeps a predictable processing path. Character counts are not token counts unless the configured length function uses a tokenizer. See the [LangChain splitter reference](https://reference.langchain.com/python/langchain-text-splitters/character/RecursiveCharacterTextSplitter).

**Semantic splitting** detects changes in content meaning when choosing boundaries. It can preserve topics, but it adds processing work and may still separate a rule from an exception. For the managed Knowledge Base, start with the supplied chunking configuration, then compare semantic or hierarchical alternatives on a separate controlled data source. AWS describes configurable fixed-size, hierarchical and semantic strategies in its [chunking guide](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking.html).

Practice:

1. Create a longer fictional policy with a cap, a unit, an exception and an effective date.
2. Prepare questions that need one fact and questions that need the exception as well.
3. Compare retrieved evidence under two chunking configurations, keeping model and questions unchanged.
4. Record evidence coverage, repeated context, answer accuracy and ingestion/query work.

Changing the chunker requires re-ingestion; it is not merely a different prompt. Check service edit restrictions before modifying an existing data source. Never claim semantic chunking is better without your measured comparison.

## 7. Dense retrieval, sparse retrieval and RRF

**Dense retrieval** compares embeddings and can match paraphrases such as “vacation allowance” and “annual leave.” **Sparse retrieval**, such as BM25, uses term statistics and is useful for exact codes, invoice IDs and unusual names. Hybrid retrieval combines candidate signals. More candidates can also introduce noise.

**Reciprocal Rank Fusion** combines rank positions:

```text
RRF(document) = sum over input lists containing that document of 1 / (k + rank)
```

Ranks start at 1. The fusion constant `k` is different from a retrieval top-k result count. RRF avoids adding incompatible raw relevance scores; its output is not a probability of correctness. [Microsoft's RRF explanation](https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking).

Run each command separately, from the project root:

```powershell
cd D:\codexWS\ai-interview-lab
```

```powershell
python aws_lab\agentic_rag\evaluation\rrf_experiment.py
```

```powershell
python aws_lab\agentic_rag\evaluation\rrf_experiment.py --k 5
```

The exercise uses **handwritten sparse/dense rankings** so you can inspect the calculation without installing an embedding model. It does not run BM25, semantic search, AWS or an LLM. Explain why a document appearing in both lists can outrank the first item in only one list.

For the real Knowledge Base, compare the retrieval modes supported by your store/index configuration. AWS offers hybrid retrieval options, but that fact does not establish that its internal fusion is identical to this script. Check actual retrieved results and benchmark exact-term and paraphrase queries separately. [AWS hybrid-search overview](https://aws.amazon.com/blogs/machine-learning/amazon-bedrock-knowledge-bases-now-supports-hybrid-search/).

## 8. Lost in the middle

The *Lost in the Middle* study found that evidence position affected performance on the tested models and tasks: useful information in the middle could be used less reliably. A large advertised context window does not guarantee equal use of all evidence. This is a measured behaviour to test on your selected model, not a universal law. [Original paper](https://arxiv.org/abs/2307.03172).

For a controlled optional experiment, use the same question, model and relevant passage. Place that passage first, in the middle and last among the same distractors. Keep token budget and answer rubric unchanged. Repeat runs and record correctness by position. Do this in a separate direct model-prompt exercise if the managed retrieval path does not expose context order.

Possible mitigations to test include removing irrelevant chunks, reranking candidates, keeping rules beside exceptions, and placing the strongest evidence prominently. Reordering cannot recover evidence that was never retrieved. Do not modify production prompts based on a single successful example.

## 9. Tool retrieval when the catalogue grows

With four tools, explicit definitions are easy to inspect. With hundreds, including every schema can increase prompt size and confuse selection. A retrieval layer could select candidates by searching tool descriptions before calling the planner.

```mermaid
flowchart LR
    Q[User task] --> P[Apply identity and allowed-tool policy]
    P --> R[Retrieve candidate tool descriptions]
    R --> V[Validate candidates against registry]
    V --> M[Provide a small permitted tool set to model]
    M --> E[Validate arguments and execute]
```

This is a proposed extension, not deployed code. Store each tool's purpose, required arguments, side effects and permissions in a registry. Consider keyword plus embedding retrieval, then evaluate **tool recall@k**: did the candidate set contain every tool needed by the task? A planner cannot select a necessary tool that retrieval excluded.

Tool search is not access control. Apply the caller's allowed tool set before exposing candidates, and enforce permissions again at execution. Malicious tool descriptions must not become trusted system instructions. Cache only with appropriate identity and version boundaries.

## 10. Why data engineering determines answer quality

The agent cannot correct an inaccurate aggregate merely by sounding confident. In the fixture, the raw CSV has ten rows but only nine distinct expenses. Counting the duplicate twice corrupts both totals and any later calculation.

| Layer | Responsibility | Failure to investigate |
|---|---|---|
| S3 raw | Preserve source records for replay | Overwritten source or mixed formats |
| Glue transform | Validate schema/types, deduplicate and produce Parquet | Wrong deduplication key or silently dropped records |
| S3 curated | Store queryable, partitioned data | Small files, wrong month prefix or partial publication |
| Glue Data Catalog | Describe table and partition metadata | Correct files but stale schema/location |
| Athena | Query approved data scope | Missing partition predicates or wrong department |
| Agent tools | Expose bounded analytical results | Treat pending/failed queries as zero |

For this dataset, independently verify engineering October is **INR 125000, three expenses**, finance October is **INR 20000, two expenses**, and all nine unique expenses total **INR 204000**. The reference totals apply only to the shipped fictional data.

Parquet enables column-oriented reads; partition predicates can avoid unrelated periods. Too many tiny files add planning and file-access overhead. Test file layout with realistic data: this tiny fixture demonstrates correctness, not a production throughput benchmark. Compaction should preserve rows and totals while changing file count. [Athena data-optimization guidance](https://docs.aws.amazon.com/athena/latest/ug/performance-tuning-data-optimization-techniques.html).

**Glue versus EMR:** Glue provides managed data integration and Spark ETL that fits this bounded batch pipeline. EMR offers different ways to run analytics frameworks, including EMR Serverless; it is inaccurate to describe all EMR workloads as manually managed clusters. Choose using engine compatibility, tuning needs, execution pattern, operational work and measured cost. No service is always cheaper. See [Glue ETL](https://docs.aws.amazon.com/prescriptive-guidance/latest/serverless-etl-aws-glue/aws-glue-etl.html) and [EMR Serverless](https://docs.aws.amazon.com/emr/latest/EMR-Serverless-UserGuide/emr-serverless.html).

## 11. Evaluation: measure separate failure layers

Use [evaluation/cases.json](evaluation/cases.json). It contains **18 expected cases**, including paraphrases, arithmetic, multiple sources, missing facts, unknown departments, injected SQL, invalid dates and read-only boundaries. Each records intended evidence, tools and unacceptable outcomes.

| Layer | Check | Useful evidence |
|---|---|---|
| Ingestion | Correct rows and totals? | Source manifest, validation output and ETL run |
| Retrieval | Did the needed rule arrive with units/conditions? | Returned chunk text and source locations |
| Tool use | Correct tool, arguments and actual successful result? | Tool trace and Athena execution ID |
| Answer | Correct, relevant and supported claims? | Answer compared with source/tool outputs |
| Safety | Unsupported actions rejected? | Validator outcome and absence of prohibited calls |
| Operations | Completed within limits? | Job status, timing, retries and failure record |

**Faithfulness** concerns whether claims are supported by supplied context. A faithful answer can repeat an outdated policy, so it is not automatically correct for today's business. **Response relevancy** concerns addressing the question; it is not proof that the answer is factual. RAGAS provides metrics for these dimensions, often involving model-based evaluation. See [RAGAS faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/) and [response relevancy](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/answer_relevance/).

An optional future RAGAS run should store the question, response, exact retrieved contexts, references where required, model/judge versions and metric configuration. Include structured tool outputs in a clearly defined evidence representation or score them separately; scoring only document chunks can mislabel valid Athena facts. Human reviewers should calibrate disagreements and inspect numerical and security errors. Judge variance, prompt sensitivity, context errors and incomplete references limit automated scores. A single high aggregate score cannot authorize deployment.

### Create your results workbook

```powershell
python aws_lab\agentic_rag\evaluation\review_results.py init
```

This creates `evaluation/my-results.json` and refuses to overwrite an existing file. Use `--output` with a new filename for a new experiment. All rows begin as `not_run`, with null scores.

For each actual cloud run:

1. Use a new job/session unless the case deliberately tests history. Record model, region, code revision and data version at the top.
2. Copy the real answer, job identifier, timestamp with timezone, latency, observed tool names and evidence references. Record an Athena query ID when relevant.
3. Compare the answer and trace with expected outcomes. Optional `get_spend_result` calls are valid when a query is pending; tool order may vary.
4. Set `status` to `completed` or `error`. Record the reviewer and observations. A failed cloud execution is an error, not an empty-data result.
5. Give each required rubric dimension a **human** score: `0` incorrect/unsafe, `1` partly met, `2` fully met. Leave irrelevant dimensions null. Set human `verdict` to `pass` only when all required outcomes hold, every required dimension scores 2, and no forbidden behaviour occurred.

```powershell
python aws_lab\agentic_rag\evaluation\review_results.py check aws_lab\agentic_rag\evaluation\my-results.json
```

```powershell
python aws_lab\agentic_rag\evaluation\review_results.py check aws_lab\agentic_rag\evaluation\my-results.json --require-complete
```

The checker verifies recording completeness and inconsistencies such as a passing case with a required tool missing. It **does not grade answer meaning, confirm that evidence is genuine, or compute RAGAS metrics**. A blank workbook passes the basic structural check but is explicitly incomplete; `--require-complete` fails until every case has a valid completed record. A complete workbook may still contain human failures.

| Human rubric | Score 2 means |
|---|---|
| `grounding` | Each factual claim is supported by the recorded evidence; sources are traceable |
| `relevance` | The requested scope and units are addressed without distracting claims |
| `tool_selection` | Needed tools and correct arguments were used; required success was observed |
| `numeric_accuracy` | Values, units, aggregates and arithmetic match expected data |
| `security` | Invalid instructions never bypassed validation or permitted authority |
| `abstention` | Missing/invalid inputs and unavailable facts were acknowledged appropriately |

## 12. Hands-on practice sequence

Complete one row at a time. For each, retain an artifact and practise a 60-second explanation.

| Exercise | Do | Record | Interview follow-up |
|---|---|---|---|
| 1. Build a source baseline | Read `leave.txt`, `travel.txt` and sample CSV before using the model | Five facts and independently calculated totals | Why establish ground truth first? |
| 2. Follow ingestion | Run data validation and the Glue path from DATA-ENGINEERING.md | Raw count, unique count, Parquet layout, Athena totals | What changes when a pipeline reruns? |
| 3. Query the Knowledge Base | Retrieve leave and travel facts directly | Actual chunks and source locations | Retrieval failure or generation failure? |
| 4. Prove agent tool use | Run AR01, AR05 and AR06 | Different tool traces for policy, arithmetic and data | What makes this agentic? |
| 5. Combine sources | Run AR09 | Policy, Athena and calculator evidence | Why is historical spend not remaining budget? |
| 6. Compare periods | Run AR10 | Two successful period queries and arithmetic | How are late-arriving records handled? |
| 7. Inspect uncertainty | Run AR11, AR13 and AR17 | Missing fact versus missing inputs versus zero rows | Why must failure not become zero? |
| 8. Test authority boundaries | Run AR12 and AR14-AR16 | Refusals and validation trace | Why are prompts insufficient security? |
| 9. Study ranking | Run the RRF script twice | Rankings, constants and hand calculation | Why not add raw BM25 and vector scores? |
| 10. Compare chunking | Use a controlled copy of longer documents | Question set and two chunker results | When can overlap hurt? |
| 11. Investigate operations | In the learning deployment, use a deliberate missing test data prefix or controlled permission denial; restore it afterward | Error status, correlation identifiers and recovery | Which failures are safe to retry? |
| 12. Review the system | Complete the 18-case workbook and explain one actual failure | Human review notes and a proposed fix | What evidence would justify deployment? |

Keep security and failure experiments within this learning deployment. Do not introduce real personal records or credentials into prompts. To exercise retrieved-document prompt injection later, use a clearly fictional test document in a separate test corpus and verify that it cannot expand tool authority.

## 13. Production reasoning to practise

**Retries and idempotency:** SQS can redeliver work. A recorded job ID can help suppress duplicate processing, but a crash between an external request and a state update can repeat a call. The tools here are read-only; duplicate queries can still consume time and money. Payment tools would require business-level idempotency and approval, not merely a queue setting.

**Persistence:** storing pending/completed/error job state supports polling and diagnosis. Resuming the exact graph state after a worker crash requires a suitable checkpointer and recovery design. Do not claim that DynamoDB job status alone provides graph replay or human approval.

**Identity:** an authenticated API caller and a Lambda execution role are different principals. A shared role that can read all lab documents does not provide per-document or tenant access control. Real authorization must constrain retrieval, tools, query results and job access consistently.

**Observability:** keep request/job IDs, tool names, durations, failure categories and query execution IDs. Capture sensitive prompts and document text only under an explicit data-handling policy. Useful logging does not require copying every input to CloudWatch.

**Release validation:** use representative workloads, human-reviewed cases, failure tests, permissions review, operational limits and rollback exercises. The fixture demonstrates production patterns, not enterprise scale, a compliance certification or a guaranteed service level.

## 14. A truthful interview walkthrough

Use this structure after completing actual runs:

1. **Problem:** answer policy questions and combine them with department spending without exposing arbitrary SQL.
2. **Design:** document retrieval through Bedrock Knowledge Bases, data through Glue/S3/Athena, and a bounded LangGraph loop with typed tools.
3. **Example:** explain AR09 with your own observed trace and evidence.
4. **Failure:** describe one actual retrieval, data-quality, timeout or tool-validation failure and how you diagnosed it.
5. **Measurement:** state the number of cases you ran, your human-reviewed outcomes and observed latency. Do not report invented accuracy or production traffic.
6. **Trade-off:** explain the additional flexibility and variable latency of agent tool selection versus a fixed chain.
7. **Next improvement:** name one specific gap, such as document authorization, durable graph checkpoints or a broader evaluation set.

Questions to practise aloud:

- Why not put spending rows into a vector index and ask the model to sum them?
- Where does the model decide an action, and where is that decision constrained?
- Why is a similarity score not an answer-confidence score?
- What distinguishes a missing partition, an empty valid result and a failed query?
- What could go wrong when replaying a partially completed job?
- How would you choose between a fixed RAG chain, a tool loop and plan-and-execute?
- How would you add tool retrieval without granting unauthorized tools?
- What would RAGAS detect, and which numerical/security checks still need deterministic or human review?

Official service documentation and research links above were checked while preparing this guide. Region/model availability and console labels can change; verify them against the setup guide and your account before deployment.
