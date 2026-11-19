# LangChain and LangGraph: hands-on agent lab

This extension adds **working examples of production engineering patterns** to the existing document assistant. You can run both frameworks without an API key using a scripted test model, then switch to a real local model. This is a local reference implementation, not a deployment-ready enterprise service.

## 1. Understand the relationship

LangChain's `create_agent` builds a standard model/tool loop on LangGraph. It is not limited to linear workflows. LangGraph lets you define the state, nodes and control flow explicitly, including custom business steps and durable pauses. You do not need to hand-build every graph just to use LangChain agents.

The statement that most mature applications use both is not a requirement or an assumption for this lab. Choose based on required behavior. Also, a weather function returning a constant is mock data, not a live weather integration. Here the offline mode is equally explicit: **scripted tool choices, no LLM inference**.

| Choice | LangChain example | LangGraph example |
|---|---|---|
| Entry point | `create_agent` | `StateGraph` |
| Model/tool loop | Framework builds it | Explicit agent → tools → agent edges |
| Tools | Policy retrieval and arithmetic | Same tools |
| Boundaries | Model/tool middleware limits | Counters, allowlist and graph recursion limit |
| State | Messages managed by agent | Typed state with message reducer, counters and business fields |
| Persistence in this example | None; new run each invocation | SQLite checkpoints keyed by thread ID |
| Approval in this example | None; tools only read/calculate | Interrupt before local ticket creation |
| Side effects | No business writes | Transactional local ticket, only after approval |

LangChain can also use persistence and human-in-the-loop middleware. They are demonstrated explicitly in the graph example to make their behavior visible.

## 2. Files

```text
agent_lab/
  __init__.py       Package marker
  shared.py         Typed tools, model factory, scripted test model
  chain_agent.py    LangChain create_agent example and CLI
  graph_agent.py    Explicit graph, state, persistence and lifecycle CLI
  store.py          SQLite ticket storage and idempotency handling
  README.md        This architecture and setup guide
  PRACTICE.md      Ten hands-on exercises and interview questions

requirements-agents.txt       Pinned direct framework dependencies
requirements-agents-lock.txt  Snapshot of the installed environment, including baseline API packages
tests/test_agents.py         Agent lifecycle and failure tests
.agent-data/                 Generated local state; excluded from Git
  checkpoints.sqlite         Graph messages, state and interrupts
  tickets.sqlite             Approved local training tickets; created on first write
```

Checkpoint files contain full messages and tool results. Do not treat them as sanitized logs or commit them. The graph's operational logs contain IDs, counts and timings, but the CLI deliberately prints message content for learning. The package does not enable cloud tracing; if you independently enabled framework tracing in your environment, its configuration still applies.

## 3. Setup and first run

Run each block separately in PowerShell:

```powershell
cd D:\codexWS\ai-interview-lab
```

The project environment has already been installed and tested on this machine. On a fresh copy, create `.venv` first with `python -m venv .venv`, then install:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-agents.txt
```

For the exact captured package versions instead, install `requirements-agents-lock.txt`. It is a version snapshot for this tested environment, not a hash-verified, cross-platform reproducible deployment artifact.

Run the LangChain agent:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.chain_agent "How many annual leave days are available?"
```

Expected sequence: human message → AI tool-call request → tool result → scripted final response. The policy evidence contains **24 days**. The real LangChain tool loop executes; the model that chooses the call is a test double.

Try arithmetic:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.chain_agent "calculate: (5000 + 800) * 3"
```

Expected result inside the tool output: **17400**.

Use `python -m agent_lab...` from the project folder. Running `python agent_lab/chain_agent.py` directly is not the documented entry point and may break imports.

## 4. Shared tools and model modes

`shared.py` wraps existing `lab.py` behavior with LangChain `@tool` functions:

- `search_policy`: accepts a question up to 2000 characters and returns JSON containing excerpts and evidence. It reuses lexical retrieval; it does not add embeddings or a vector database.
- `arithmetic`: accepts an expression up to 100 characters and delegates to the restricted AST calculator.

Pydantic argument models reject extra fields and enforce length constraints. The tool implementation performs further checks such as rejecting blank questions or executable calculator expressions. A well-formed tool request can still be semantically wrong; schema validation does not establish business correctness.

`ScriptedDemoModel` implements the LangChain chat-model interface. It chooses arithmetic only for `calculate:` inputs, otherwise policy search, and then echoes the tool result. It has no learned reasoning, does not summarize intelligently, and cannot establish whether a matching policy answers a hard negative question.

With `--model NAME`, `make_model` instead uses `ChatOllama`, temperature zero and a 60-second HTTP client timeout. The selected local model must support tool calling. A request timeout is not a complete workflow deadline; the examples do not enforce a global wall-clock/token budget.

## 5. LangChain architecture

```mermaid
flowchart TD
    User[Question] --> Validate[Validate input]
    Validate --> Agent[create_agent]
    Agent --> Model[Model call]
    Model --> Decision{Tool calls returned?}
    Decision -->|Yes| Limits[Middleware call limits]
    Limits --> Tools[Validated policy or arithmetic tool]
    Tools --> Model
    Decision -->|No| Answer[Final message]
```

`chain_agent.py` supplies the model, tools, system prompt and middleware. The limits are four model calls and three tool calls per run, with errors on exhaustion, plus a graph recursion limit of 16. The model-call limit applies before model execution; tool middleware bounds tool execution. These are different from an output-token budget.

This example has no checkpoint or persistent conversation. A fresh invocation starts a new run. Exceptions are printed with a nonzero exit code; the caller should not treat an error as a successful answer. There is no automatic retry policy in this example.

## 6. LangGraph architecture

```mermaid
flowchart TD
    Start([START]) --> Agent[agent: call bound model]
    Agent --> Choice{Model requested tools?}
    Choice -->|Yes| Tools[tools: check budget and allowlist, execute ToolNode]
    Tools --> Agent
    Choice -->|No| Prepare[prepare: choose business status]
    Prepare --> Ticket{Explicit ticket summary supplied?}
    Ticket -->|No| End([END])
    Ticket -->|Yes| Approval[approval: interrupt for human decision]
    Approval --> Decision{Approved?}
    Decision -->|No| Rejected[Record rejected status]
    Rejected --> End
    Decision -->|Yes| Write[write_ticket: idempotent local insert]
    Write --> End
    DB[(SQLite checkpoints)] -.-> Agent
    DB -.-> Approval
    Write --> Tickets[(SQLite tickets)]
```

The model controls whether to use the read/calculation tools. The business action is deliberately outside that tool list: **the CLI user requests the optional ticket via `--ticket`**, and a human decides whether to approve it. A model message cannot itself authorize that write. There is no connection to Jira, email or another external system.

### State

| Field | Role |
|---|---|
| `messages` | Message history, merged using `add_messages` |
| `model_calls`, `tool_calls` | Completed-call counters used to bound the loop |
| `request_id` | Stable local request identity, set to thread ID |
| `model_name` | Persisted model selection; empty means scripted demo |
| `ticket_summary` | Explicit user-supplied proposed action |
| `approved` | Strict boolean returned from approval |
| `status` | Running, awaiting approval, approved, rejected or completed |
| `ticket_id` | Result of a successful local write |

`add_messages` merges messages by message ID, appending new ones or replacing existing IDs. It is more suitable for message updates than blindly concatenating with `operator.add`. State scalar fields use replacement updates. A TypedDict documents state structure; it is not runtime validation for every possible state mutation.

### Nodes and limits

- `agent`: bind tools and call the selected model; reject a fifth model call.
- `tools`: reject unknown names or a batch that would exceed three tool calls before executing it. `ToolNode` applies tool validation and returns generic errors for recoverable tool failures.
- `prepare`: finish the answer-only path or route to approval.
- `approval`: call `interrupt` and require a boolean resume value.
- `write_ticket`: recheck approval and store the approved action idempotently.

The overall recursion limit is 24 graph steps per invocation. These counters bound the successful progression of the tool loop; failed node retries do not implement a durable global budget for all provider attempts. Manual retries can therefore incur additional model calls or costs. A production request budget needs independent accounting.

Graph logs record request ID, node, model latency and counts. There are no dashboards, distributed trace collection, token accounting or alerting integrations.

## 7. Durable approval: run, exit and resume

Start a run with a proposed local action:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent start --thread leave-001 --question "How many annual leave days are available?" --ticket "Review annual leave policy"
```

Expected: `status: awaiting_approval`, `next: [approval]`, no ticket ID, and the proposed summary in `pending_approval`.

The Python process ends here. You can close the terminal and reopen it. Return to the project directory and inspect saved state:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent status --thread leave-001
```

Approve the concrete action:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent resume --thread leave-001 --decision approve
```

Expected: `status: completed`, a `LAB-...` ticket ID and an empty `next` list. Running the same resume again returns the completed state without another write.

For a new experiment, choose a new thread ID. `start` rejects existing IDs to avoid mixing unrelated runs. A thread is a run/checkpoint identity here, not a web login, authorization token or tenant boundary. Do not run concurrent mutations against the same thread; this local CLI has no per-thread distributed lock.

```mermaid
sequenceDiagram
    actor User
    participant CLI
    participant Graph
    participant Checkpoint as Checkpoint database
    participant Tickets as Local ticket database
    User->>CLI: start with question and proposed ticket
    CLI->>Graph: invoke initial state with thread ID
    Graph->>Graph: Model and tool loop
    Graph->>Checkpoint: Save state and approval interrupt
    Graph-->>User: Awaiting approval; process exits
    User->>CLI: resume same thread with approve
    CLI->>Checkpoint: Load saved run
    CLI->>Graph: Command(resume=True)
    Graph->>Graph: Approval node restarts and validates decision
    Graph->>Tickets: Insert using stable request ID
    Tickets-->>Graph: Existing or new ticket ID
    Graph->>Checkpoint: Save completed state
    Graph-->>User: Completed ticket
```

The approval node restarts on resume, so it must not perform a side effect before `interrupt()`. The write is a separate node after approval. The CLI supports booleans through the explicit `approve`/`reject` choices and rejects malformed programmatic decisions such as the string `"false"`.

## 8. Crash recovery and idempotency

`store.py` stores tickets using `request_id` as the database primary key. Repeating the same key and payload returns the same ticket ID. Reusing the key with a different summary raises an error. SQL values are parameterized, and the transaction is committed before the connection is explicitly closed.

```mermaid
sequenceDiagram
    participant Node as write_ticket
    participant DB as Ticket database
    participant CP as Checkpoint database
    Node->>DB: Insert request ID and summary
    DB-->>Node: Commit successful
    Note over Node,CP: Simulated crash before graph completion checkpoint
    Node->>DB: Replay same request ID after retry
    DB-->>Node: Existing ticket ID; no second row
    Node->>CP: Record completed graph state
```

Checkpointing is not a distributed transaction across all side effects. This local uniqueness rule makes this one database write safe to replay; it does not guarantee exactly-once behavior for arbitrary external services. An external API needs its own idempotency support or a durable outbox/worker design.

Use `retry --thread ID` only for failed pending work after fixing its cause. It invokes the graph with `None`, continuing saved work. It does not bypass a pending approval, reset a budget or restart a completed graph. Status reports `failed` when a checkpoint task contains an error.

## 9. Switch to a real local model

Install Ollama and pull a model with documented tool support that fits your hardware. One example command is:

```powershell
ollama pull llama3.1:8b
```

Then:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.chain_agent "What is the annual leave allowance?" --model llama3.1:8b
```

Or the explicit graph:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent start --thread real-001 --question "What is the annual leave allowance?" --model llama3.1:8b
```

Actual model tool selection and answer quality vary. Inspect tool-call messages and citations, not just fluent output. The model could answer without using a tool; these examples do not enforce evidence use or validate the final answer. Real-model inference was not executed during the scripted-mode validation. Ollama model installation is optional and may need substantial disk/RAM.

The generation provider is local Ollama in this extension. It does not assume an OpenAI model name or configure a paid provider. To add another provider later, change the model factory and evaluate its tool-calling behavior, credentials, cost and error handling.

## 10. Production readiness boundaries

| Demonstrated and tested | Still required before deployment |
|---|---|
| Typed tool inputs and restricted arithmetic | Business-specific validation and threat testing |
| Bounded model/tool loops | End-to-end deadlines, token/cost accounting, cancellation |
| Persistent SQLite checkpoints | Managed persistence, backup/restore, migrations, retention |
| Human pause and resume | Authenticated reviewer identity, authorization, approval expiry |
| Replay-safe local ticket insert | External idempotency/outbox, durable action reconciliation |
| Request IDs and node logs | Metrics, dashboards, alerting, redaction and audit controls |
| Failure/recovery tests | Real-model evaluation, load, concurrency and adversarial tests |
| Local single-user execution | Tenant isolation, document ACLs, secrets, service deployment |

Do not expose the local checkpoint files or CLI as a multi-user approval service. Anyone with access to the local process/files can inspect or resume runs. SQLite persistence here demonstrates restart behavior, not high-availability infrastructure. No automatic tool retries are configured; only retry a real write when its semantics are safe.

## 11. Verification and practice

Run all lab checks:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Run only the new tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_agents.py -v
```

The new tests exercise actual LangChain and LangGraph execution with a deterministic model. They cover the tool loop, persisted approval, repeated resume, rejection, thread isolation, invalid decisions, duplicate starts, malformed tool inputs, call limits, unknown tools, conflicting idempotency payloads, and crash-after-write recovery. The test suite creates temporary databases so it does not alter your practice runs.

Continue with [PRACTICE.md](PRACTICE.md). The original [lab.py guide](../LAB-PY-EXPLAINED.md) still describes the dependency-free baseline; these modules are an additional stage.

## Official references

- [LangChain agents: create_agent and model/tool loops](https://docs.langchain.com/oss/python/langchain/agents)
- [LangChain middleware reference](https://reference.langchain.com/python/langchain/agents/middleware)
- [LangGraph interrupts and resume semantics](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [ChatOllama integration reference](https://reference.langchain.com/python/langchain-ollama/langchain_ollama/chat_models/ChatOllama)

The framework APIs were checked against these official references and then exercised with the installed versions listed in the requirements files.
