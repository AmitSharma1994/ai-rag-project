# LangChain and LangGraph interview practice

Prerequisite: run the original leave question and read [the agent guide](README.md). Allow two focused sessions of 90–120 minutes. Use scripted mode first, so you can learn framework behavior without waiting for model downloads.

Change to the project directory before running commands:

```powershell
cd D:\codexWS\ai-interview-lab
```

Run each command separately. All agent commands use the environment's Python and `-m` module syntax.

## Exercise 1 — Trace a real LangChain tool loop

```powershell
.\.venv\Scripts\python.exe -m agent_lab.chain_agent "How many annual leave days are available?"
```

Find the human message, `search_policy` tool-call arguments, corresponding tool result, and final AI message. Expected policy fact: 24 days. Expected message types: human, ai, tool, ai.

Explain: the framework loop is real; the default model is scripted. Why would claiming this proves LLM reasoning be incorrect?

## Exercise 2 — Tool schemas and arithmetic

```powershell
.\.venv\Scripts\python.exe -m agent_lab.chain_agent "calculate: (5000 + 800) * 3"
```

Expected result: 17400. Read `ArithmeticArgs`, the tool decorator and `calculate()` in the original module. Explain why a tool description helps model selection but argument validation must still happen in code.

Try `calculate: 1 / 0`. Observe how an error propagates. The LangChain CLI reports unhandled tool errors with a nonzero exit code; the explicit graph's ToolNode turns tool execution errors into generic tool messages. Do not assume all frameworks or policies handle errors identically.

## Exercise 3 — Explicit graph without approval

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent start --thread practice-answer-001 --question "calculate: 10 / 2"
```

Expected: completed, model_calls 2, tool_calls 1, no ticket. Draw agent → tools → agent → prepare → END. Trace how `add_messages` merges outputs into state.

If you already used this ID, choose `practice-answer-002`. A new question should get a new ID in this teaching CLI.

## Exercise 4 — Pause and resume across processes

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent start --thread practice-approve-001 --question "How many annual leave days are available?" --ticket "Review annual leave clarification"
```

Expected: awaiting_approval, no ticket ID. Close your terminal if you want to demonstrate a full process restart. Reopen it, change to the project folder, then run:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent status --thread practice-approve-001
```

Verify the proposed summary is unchanged. Approve:

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent resume --thread practice-approve-001 --decision approve
```

Expected: completed with a `LAB-...` ID. Explain why `InMemorySaver` alone would not preserve state after the process exits, and why a thread ID is not authorization.

## Exercise 5 — Reject an action

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent start --thread practice-reject-001 --question "What is the learning budget?" --ticket "Review learning budget"
```

```powershell
.\.venv\Scripts\python.exe -m agent_lab.graph_agent resume --thread practice-reject-001 --decision reject
```

Expected: rejected with no ticket ID. Explain how a conditional edge avoids the write node. The ticket proposal is supplied by you; it is not an autonomous model decision.

## Exercise 6 — Repeat an approval safely

Repeat the approval command for `practice-approve-001`. Expected: the same completed result and ticket ID, with no new write. Then read `store.py` and explain the database's primary key and payload-conflict check.

Important distinction: repeated resume on a completed graph is handled by the CLI without invoking the write again. The crash-recovery test separately exercises replay of the write itself.

## Exercise 7 — Crash after side effect, before checkpoint

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_agents.py -v
```

Read `test_crash_after_commit_then_retry`. It commits a local ticket and raises a simulated error before the graph records completion. It reopens the workflow, invokes retry, and verifies that the ticket count remains one.

Explain: checkpoint storage and ticket storage are separate transactions. The stable request ID resolves replay in this local store. What would change for an external API that has no idempotency support?

## Exercise 8 — Runaway loop and hostile tool requests

Read the tests for model/tool limits and unknown tools. Their special scripted models intentionally keep issuing calls or request a nonexistent tool. The tests verify execution stops instead of looping indefinitely.

Explain the differences among model-call budget, tool-call budget, recursion limit, HTTP timeout and total workflow deadline. Identify which of these are implemented. Why does manual retry require additional cost accounting in a production system?

## Exercise 9 — Real-model comparison, optional

After the setup in README.md, run the same supported, paraphrased and unsupported questions with `--model` in both examples. Record results in the original NOTES.md:

| Question | Did a tool run? | Correct evidence? | Correct final answer? | Citation supported? | Observed latency |
|---|---|---|---|---|---|
| Annual leave days | | | | | |
| Vacation allowance | | | | | |
| Maternity leave entitlement | | | | | |
| Unrelated photosynthesis question | | | | | |

The retriever remains lexical. A stronger model does not automatically fix missing evidence. Report real-model results separately from deterministic framework tests.

## Exercise 10 — Extend the workflow

Add an approval-expiration policy as your own coding task:

1. Store a proposal creation timestamp and expiration timestamp in state.
2. Validate expiration after resume and before writing.
3. Reject expired approvals with a clear status.
4. Test fresh approval, expired approval and repeated resume.
5. Explain why you need a controlled clock in tests and a consistent time source in production.

This extension is not already implemented. Other optional tasks: add a read-only policy lookup tool with stricter source filtering, implement authenticated approval in a separate service, or move checkpoints to a managed database with migrations.

## Interview questions and answer points

| Question | Points to explain |
|---|---|
| LangChain or LangGraph? | create_agent gives a standard loop; explicit graphs expose custom control flow. LangChain agents already use LangGraph. |
| Why use add_messages? | Merge message updates by ID rather than blindly concatenate every update. |
| What does a checkpoint save? | Graph state and progress needed to continue; it does not undo external actions. |
| Why separate approval and writing? | Interrupted nodes restart; keeping writes after approval avoids executing a side effect before the pause. |
| Does resume continue at the next Python line? | The interrupted node restarts; interrupt returns the supplied resume value at the matching interrupt point. |
| Does persistence guarantee exactly once? | No. Effects need idempotency or transaction/outbox patterns. |
| Is thread_id a security boundary? | No. Authorize user access to runs and reviewer actions independently. |
| How are tool calls constrained? | Allowlisted tools, schemas, argument checks, limited permissions and budgets. |
| What did the offline tests prove? | Orchestration and lifecycle behavior with known outputs, not LLM answer quality. |
| What is missing for production? | Authentication, reviewer authorization, HA persistence, global budgets, concurrency control, observability and model evaluation. |

## Five-minute demonstration

Spend one minute on the LangChain messages, one minute on the graph diagram, one minute showing a saved approval and resume, one minute explaining the crash-recovery test, and one minute identifying production gaps. Describe only model modes you actually ran.
