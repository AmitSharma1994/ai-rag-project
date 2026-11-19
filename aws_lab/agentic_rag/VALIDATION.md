# Validation record — AWS Agentic RAG capstone

Checked locally on **17 October 2026** using the existing project's Windows Python environment. No AWS resources were created, no account permissions were tested, and no Bedrock model calls were made.

## Checks completed

| Check | Observed result |
|---|---|
| Capstone runtime and data tests | 15 passed: request idempotency/conflicts, enqueue recovery, caller/expiry checks, constrained SQL, query ownership, actual LangGraph execution and limits, worker outcomes, data validation and catalog-publication contracts |
| Evaluation workbook and RRF tests | 11 passed: incomplete records, required evidence/tool fields, invalid scores, duplicate case IDs and deterministic rank fusion |
| Existing local retrieval/API/agent regressions | 19 passed |
| Existing synchronous AWS handler regressions | 7 passed with mocked AWS services |
| Offline `demo.py` | Actual LangGraph/tool functions executed against a scripted model and simulated AWS responses; 3 model calls, 3 tools, expected 25-equivalent-night answer |
| Local CSV reference validator | 10 raw rows, 9 unique expenses, 1 duplicate removed, INR 204000 total; engineering October INR 125000 across 3 expenses |
| RRF exercise | Deterministic handwritten rankings fused; travel-policy ranks first for the default k=60 |
| `cfn-lint template.yaml` | Passed with no findings |
| File checks | 15 Python source files parse, all 8 policy JSON files parse, and the 5 capstone Markdown guides have balanced fences and resolvable local file links |
| Evaluation results template | Structurally valid, explicitly incomplete: all 18 cases remain `not_run` |
| Application staging | `prepare.py` completed; this stages source only and does not build Linux dependencies |

**52 automated tests passed** across the four suites. These are local functional/contract tests. Their passing result does not measure real-model accuracy, cloud availability, latency, IAM correctness or production scale.

Expected error-type log lines in failure tests are intentional; the unittest summaries report their pass/fail status.

## Reproduce the capstone checks

Run each command separately in PowerShell:

```powershell
cd D:\codexWS\ai-interview-lab\aws_lab\agentic_rag
```

```powershell
..\..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```powershell
..\..\.venv\Scripts\python.exe -m unittest discover -s evaluation -p "test_*.py" -v
```

```powershell
..\..\.venv\Scripts\python.exe demo.py
```

```powershell
..\..\.venv\Scripts\python.exe etl\validate_spend.py
```

```powershell
..\..\.venv\Scripts\python.exe evaluation\rrf_experiment.py
```

```powershell
..\..\.venv\Scripts\cfn-lint.exe template.yaml
```

`cfn-lint` is development tooling, not a Lambda runtime requirement. On another machine, install it into your development environment or use `sam validate --lint` with the required tooling installed.

## Still to verify in your AWS account

1. Build Linux Lambda packages with `sam build --use-container`; upload/package and inspect sizes. Windows imports are not proof of Lambda binary compatibility.
2. Confirm your chosen region/model supports Converse tool use and that the account can invoke it. The template supports a direct regional model ARN, not cross-region inference-profile permissions.
3. Create the Knowledge Base, vector index and the IAM, encryption, data-access and network policies. Sync the documents and confirm actual retrieved chunks and source locations.
4. Run the PySpark code on Glue, inspect Parquet types/partitions and reconcile the Athena aggregates. Offline publication tests use a fake catalog client; they do not execute Spark.
5. Deploy and test SigV4 authentication, the caller policy, Lambda execution roles, SQS delivery, DynamoDB conditional writes and job polling together.
6. Test real model choices, citations, unsupported questions, invalid arguments, partial query completion and time limits. Run the 18 evaluation cases and record observed results; the supplied results template intentionally contains no fabricated scores.
7. Exercise duplicate delivery, crash recovery, application FAILED status and DLQ handling. A durable job record is not a durable LangGraph checkpoint.
8. Verify operational metrics, access controls, retention and cleanup in the learning account before drawing production conclusions.

The included architecture and sequence diagrams are Mermaid source. Open them in a Mermaid-capable Markdown preview; no screenshot/render verification is claimed here.

## Service decision

The supplied reference uses Bedrock Agents Classic. Current [AWS documentation](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-how.html) says Classic is unavailable to new customers. This lab therefore uses LangGraph, Bedrock Converse and Knowledge Bases without requiring a Classic agent/action group. The source is also linked in the architecture and console guides.
