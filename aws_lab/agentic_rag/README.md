# AWS Agentic RAG capstone — one connected interview project

This extends the existing lab into one end-to-end learning system: **S3 policies → managed knowledge retrieval → model-selected tools → Glue/Athena analytics → grounded answer with evidence**.

Your reference's concepts and exercises are mapped in [CONCEPTS-AND-PRACTICE.md](CONCEPTS-AND-PRACTICE.md). Use [CONSOLE-SETUP.md](CONSOLE-SETUP.md) for manual resources and [DATA-ENGINEERING.md](DATA-ENGINEERING.md) for the pipeline. This page provides the overall architecture, runnable starting point, and staged CloudFormation path.

## Important current AWS change

The reference describes creating a managed Bedrock Agent and action groups. AWS now documents that **Bedrock Agents Classic is not open to new customers**; existing customers can continue. This capstone therefore uses **LangGraph on a Lambda worker, Bedrock Converse for model inference, and Bedrock Knowledge Bases Retrieve for evidence**, without requiring Agents Classic. AgentCore is another hosting option, but is not implemented here. See [AWS's current notice](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-how.html).

Knowledge Bases and Bedrock models are separate from Agents Classic. Select a supported model, region and account access before deploying. No AWS resource or model invocation has been created by writing these files.

## The interview demonstration

Ask:

> What was engineering spend in October 2026, what is the domestic hotel reimbursement cap, and how many nights at that cap equal that spend?

Expected data: engineering spend **INR 125000 across 3 expenses**, nightly cap **INR 5000**, calculation **25 equivalent nights**. The last figure is arithmetic equivalence, not a remaining budget or travel approval.

The real model must choose policy search, spend aggregation and calculation. Tool calls and results are recorded for inspection. A model can still choose poorly or answer without enough evidence, so the evaluation exercises check behavior rather than assume the framework makes it correct.

## Architecture

```mermaid
flowchart TD
    User[Signed IAM caller] --> API[API Gateway: POST jobs / GET job status]
    API --> Submit[Jobs API Lambda]
    Submit --> Jobs[(DynamoDB jobs and caller ownership)]
    Submit --> Queue[SQS queue]
    Queue --> Worker[LangGraph worker Lambda]
    Worker --> Model[Bedrock Converse model]
    Model --> Choice{Choose tools or finish}
    Choice --> KB[search_knowledge]
    Choice --> SQL[query_spend / get_spend_result]
    Choice --> Calc[calculate]
    KB --> Retrieve[Bedrock Knowledge Base Retrieve]
    Docs[S3 policy documents] --> Sync[Knowledge Base sync: chunk and embed]
    Sync --> Vector[(OpenSearch Serverless vector index)]
    Retrieve --> Vector
    Raw[S3 raw spend CSV] --> Glue[Glue validation and deduplication]
    Glue --> Curated[S3 partitioned Parquet snapshot]
    Glue --> Catalog[Glue Data Catalog table]
    SQL --> Athena[Athena workgroup]
    Athena --> Catalog
    Athena --> Curated
    KB --> Observe[Tool observations]
    SQL --> Observe
    Calc --> Observe
    Observe --> Model
    Choice -->|Final answer| Result[Answer and tool evidence]
    Result --> Jobs
    Queue -.-> DLQ[Dead-letter queue for repeated delivery failures]
```

API Gateway returns a job ID quickly. The worker has its own bounded processing window, so a multi-call agent does not have to finish inside the synchronous API integration deadline.

## What is implemented versus proposed

| Capability | Status |
|---|---|
| Model/tool loop with explicit LangGraph nodes and edges | Implemented |
| Bedrock Converse and KB Retrieve integrations | Implemented; live AWS execution still to verify |
| Read-only SQL from validated fields, never arbitrary model SQL | Implemented |
| Calculator, source IDs, tool traces and bounded calls | Implemented |
| Async API, caller-owned job records, SQS worker and duplicate protection | Implemented |
| Glue CSV validation/deduplication, immutable Parquet snapshots and catalog publication | Implemented; requires Glue/Spark execution for cloud verification |
| KB + OpenSearch Serverless creation | Manual console prerequisite; not automatically provisioned by this template |
| Infrastructure for data bucket, Glue, Athena, jobs, SQS, API and workers | SAM/CloudFormation template included |
| True neural retrieval/generation in offline demo | Not performed; demo uses scripted fixtures |
| Hybrid retrieval | Configurable KB search type where supported; default is SEMANTIC |
| RRF, tool retrieval and RAGAS | Learning exercises; RRF experiment included, no claim of installed production reranking or automatic judge scores |
| Durable graph checkpoint or human approval | Not implemented in this cloud worker; durable job records are different |
| Multi-tenant document access | Not implemented; authorized callers share one fictional corpus |

## Files and learning order

```text
agentic_rag/
  README.md                     Overall project and CloudFormation path
  CONSOLE-SETUP.md               Manual AWS creation and verification
  CONCEPTS-AND-PRACTICE.md        Why, trade-offs, experiments, interview answers
  DATA-ENGINEERING.md            Glue/Athena pipeline and queries
  VALIDATION.md                  Actual checks and untested boundaries
  template.yaml                 Infrastructure scaffold + worker/API deployment
  prepare.py                    Stage only intended application files
  package_console.py            ZIP Linux builds for manual Lambda upload
  client.py                     Signed submit/status client
  demo.py                       Scripted offline multi-tool walkthrough
  src/api.py                    Async request validation, ownership, enqueue
  src/worker.py                 LangGraph loop, worker lease, results
  src/cloud_tools.py            KB, safe arithmetic and allowlisted Athena tools
  src/requirements.txt          Pinned direct runtime packages
  data/                         Fictional CSV and expected aggregates
  etl/                          Glue Spark job, local validator, SQL examples
  evaluation/                   Evaluation cases, review checklist and RRF exercise
  policies/                     Console policy templates
  tests/                        Offline runtime and data tests
```

Learn in this order: run offline → understand tool selection → validate spend fixture → create KB/retrieval → run Glue and Athena → deploy async agent → inspect real traces → evaluate failures → explain production trade-offs. This is the capstone of the existing baseline/agent/AWS labs, not an unrelated project to memorize.

## Start locally now

Run each command separately in PowerShell:

```powershell
cd D:\codexWS\ai-interview-lab\aws_lab\agentic_rag
```

The existing project environment already contains these runtime dependencies. On a fresh copy install them:

```powershell
..\..\.venv\Scripts\python.exe -m pip install -r src/requirements.txt
```

Run the walkthrough:

```powershell
..\..\.venv\Scripts\python.exe demo.py
```

It executes the actual LangGraph and tool code with fake AWS responses and a deterministic test model. You should see three model calls, three tool calls, policy evidence, spend data and the expected 25-night calculation. It does not measure real model reasoning or cloud retrieval.

Run runtime/data tests:

```powershell
..\..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Use the evaluation guide's commands for its separate checks. A successful offline test run is not a substitute for IAM, ingestion, model quality or end-to-end AWS testing.

## CloudFormation deployment in two stages

Start manually with CONSOLE-SETUP.md if you want to learn each AWS resource first. For the infrastructure path, this template creates a fresh environment alongside your previous lab. It does not adopt existing manual resources automatically.

### Stage A: create the scaffold

From this directory, with SAM CLI and Docker Linux containers ready:

```powershell
..\..\.venv\Scripts\python.exe prepare.py
```

```powershell
sam validate --lint --template-file template.yaml
```

```powershell
sam build --use-container --template-file template.yaml
```

Choose a supported region and log in to your approved AWS profile. Example region below is illustrative:

```powershell
$AwsRegion = "us-east-1"
$StackName = "ai-agentic-rag-lab"
```

```powershell
sam deploy --guided --stack-name $StackName --region $AwsRegion --profile ai-lab
```

Use KnowledgeBaseId and ModelId `NOT_CONFIGURED` initially. Choose an unused Glue database name (default ai_agentic_lab). Leave SearchType SEMANTIC. Review IAM creation and changes before confirming. The worker exists but is not usable until you complete its dependencies; do not submit jobs yet.

Read CloudFormation **Outputs** in the console, or:

```powershell
$Outputs = aws cloudformation describe-stacks --stack-name $StackName --region $AwsRegion --profile ai-lab --query "Stacks[0].Outputs" --output json | ConvertFrom-Json
```

```powershell
$DataBucket = ($Outputs | Where-Object OutputKey -eq "DataBucket").OutputValue
$ApiBaseUrl = ($Outputs | Where-Object OutputKey -eq "ApiBaseUrl").OutputValue
$GlueJobName = ($Outputs | Where-Object OutputKey -eq "GlueJobName").OutputValue
$DatabaseName = ($Outputs | Where-Object OutputKey -eq "DatabaseName").OutputValue
```

Upload policy files, CSV and ETL script:

```powershell
aws s3 cp ..\..\data "s3://$DataBucket/documents/" --recursive --exclude "*" --include "*.txt" --region $AwsRegion --profile ai-lab
```

```powershell
aws s3 cp data\spend.csv "s3://$DataBucket/raw/spend/spend.csv" --region $AwsRegion --profile ai-lab
```

```powershell
aws s3 cp etl\glue_spend.py "s3://$DataBucket/scripts/glue_spend.py" --region $AwsRegion --profile ai-lab
```

In Glue, open the generated job and run it after the script and CSV exist. The template uses Glue 5.0, two G.1X workers, one concurrent run and no job retry. Keep bookmarks disabled for the full-snapshot teaching job. Verify the expected engineering October aggregate in Athena's generated workgroup. Follow DATA-ENGINEERING.md for reconciliation, scan statistics and recovery.

### Stage B: create/sync KB, then enable the worker

Create the Knowledge Base from this bucket's **documents/** prefix only, using CONSOLE-SETUP.md. Do not ingest raw expense CSV, Athena result files or scripts as policy documents. Choose an embedding model and compatible OpenSearch vector dimensions; create/sync the data source and test retrieval separately.

This manual prerequisite avoids pretending CloudFormation creates the OpenSearch vector index automatically. Retain the KB role, collection, index and policy identifiers; they are separately owned resources that require separate cleanup.

Verify a tool-capable **direct regional Bedrock Converse model**. The template scopes InvokeModel to one regional foundation-model ARN; it does not provision or authorize cross-region inference profiles. For those, adapt identifiers and IAM deliberately.

Record the KB and model IDs:

```powershell
$KnowledgeBaseId = Read-Host "Synced Knowledge Base ID"
$ModelId = Read-Host "Verified regional model ID with Converse tool support"
```

Update the stack:

```powershell
sam deploy --stack-name $StackName --region $AwsRegion --profile ai-lab --parameter-overrides "KnowledgeBaseId=$KnowledgeBaseId" "ModelId=$ModelId" "DatabaseName=$DatabaseName" "SearchType=SEMANTIC" --confirm-changeset
```

Grant the calling identity execute-api:Invoke on the exact **CallerInvokeArn** output through your approved IAM process. The Lambda runtime role does not grant the caller API access. The REST API uses AWS_IAM; the API handler also checks the verified gateway `userArn` and never accepts an owner identity from the JSON body.

### Submit and poll

```powershell
..\..\.venv\Scripts\python.exe client.py submit --url $ApiBaseUrl --region $AwsRegion --profile ai-lab --question "What was engineering spend in October 2026, what is the domestic hotel reimbursement cap, and how many nights at that cap equal that spend?"
```

The client prints a `request_id` before sending and the response supplies a `job_id`. Save both. If submission fails with a transport error, retry the same question with `--request-id THE_SAME_ID`. For a distinct experiment use a new request ID.

```powershell
..\..\.venv\Scripts\python.exe client.py status --url $ApiBaseUrl --region $AwsRegion --profile ai-lab --job-id YOUR_JOB_ID
```

Poll after a few seconds. On SUCCEEDED inspect answer, tool_trace, model_calls and tool_calls. A successful job status means the workflow completed, not that the answer is necessarily correct. Use the evaluation cases and source evidence to judge quality.

Signed-in assumed-role session ARNs can change when credentials are renewed. This learning implementation keys ownership to the gateway userArn; a new ARN may not retrieve old jobs. Production identity should map to a stable authenticated subject/tenant instead of depending on role-session naming.

## State, failures and recovery

```mermaid
stateDiagram-v2
    [*] --> QUEUE_PENDING: Conditional job insert
    QUEUE_PENDING --> QUEUED: SQS accepted
    QUEUE_PENDING --> RUNNING: Worker starts before status update
    QUEUED --> RUNNING: Acquire lease
    RUNNING --> SUCCEEDED: Save answer and evidence
    RUNNING --> FAILED: Handled application failure
    RUNNING --> RUNNING: Lease expired and crash redelivered
```

- API writes and SQS sends are separate operations. If the send fails, the job stays QUEUE_PENDING and submitting with the same request ID retries enqueue. There is no automatic outbox sweeper; abandoned pending submissions need operator/client recovery.
- A conditional DynamoDB lease prevents simultaneous duplicate execution. Standard SQS can deliver more than once. Completed/failed jobs do not execute again on redelivery. Crashed workers can restart after lease expiry; their model/tool loop starts over, so model charges/read queries can repeat.
- A worker lease lasts 150 seconds; Lambda timeout is 120 seconds and queue visibility 720 seconds. These are teaching settings, not a universal SLO.
- Handled application failures record FAILED and acknowledge the message. Repeated delivery/platform failures can reach the DLQ after three receives. The DLQ does not contain every FAILED application job.
- Jobs expire after seven days; the API checks expiration immediately even though DynamoDB TTL physical deletion is asynchronous. Query ownership is bound to the job record. Athena result S3 objects have their own retention and are not deleted by job TTL.
- The loop allows four model calls and six tool calls per worker attempt. Bedrock calls have a read timeout, and worker remaining time is checked before expensive steps. This is not durable accounting of every model attempt across crashes, nor proof of hard cancellation of an in-flight Athena query.
- Athena tools use a constrained department/year/month query template with partition filters. Unknown departments, extra arguments and arbitrary SQL are rejected. Query-result access checks that the query ID was started by this job and uses the configured workgroup.
- Athena may still be pending after a tool call. The agent can check once more while its budget permits; it must report pending/incomplete instead of inventing a number. This capstone has no durable graph resume for a query that outlives the worker.

## Production boundaries and operations

This deployment shares one fictional corpus and analytics table among IAM-authorized callers. Caller-owned job status is implemented, but document-level/row-level tenant filtering is not. Do not load confidential multi-tenant data until those boundaries exist.

The template creates function log groups with seven-day retention and Athena metrics. It does not configure a full dashboard/alarms. Practise alarms for API 5XX, worker errors/throttles, SQS oldest message/DLQ depth and FAILED job rates. Lambda Errors alone misses handled application failures; job status and structured logs matter.

Stored job results include questions and tool observations. Keep the DynamoDB table, Athena result prefix and knowledge sources private. Do not publish traces or place model-provider secrets in environment variables. IAM roles supply AWS credentials.

Read-only tools reduce external side-effect risk but do not eliminate data disclosure, prompt injection, bad answers or repeated compute costs. Build representative evals, authorization rules, immutable deployments, bounded retries, release gates and failure recovery before describing this as production-ready.

## Cleanup

Stop submitting work and let active jobs finish or manage them explicitly. Delete the separately created KB/data source and its dedicated vector collection/index/policies in the order in CONSOLE-SETUP.md. Check ingestion deletion behavior and do not remove a collection shared by other KBs.

Delete the CloudFormation stack through the console or sam delete. The data bucket is retained, including raw/curated snapshots, Athena results and script objects; review and remove that dedicated bucket separately when no resource depends on it. Stack-managed jobs, queues and tables are removed by stack deletion; any console-created versions/roles/alarms must be accounted for separately. Do not delete shared account resources.

## Suggested practice sessions

Allow roughly 3–4 hours per session, with extra time for first-time AWS setup. Use one session per day if you have seven days; record incomplete work instead of rushing past verification.

| Session | Hands-on work | Explain aloud for your interview |
|---|---|---|
| 1. Trace the agent | Run demo.py; inspect state, nodes, edges and three tool observations | Fixed RAG versus model-selected retrieval; LangChain versus LangGraph |
| 2. Ingest policy knowledge | Create/sync KB and OpenSearch; test paraphrases and missing facts | Embeddings, chunking, semantic versus hybrid search, retrieval versus generation errors |
| 3. Build the data pipeline | Validate CSV, run Glue, reconcile 10 raw rows to 9 expenses and run Athena SQL | Deduplication, decimal types, Parquet, partition pruning, snapshot publication |
| 4. Connect the cloud agent | Create jobs/queue/functions/API; submit the combined policy-and-spend question | IAM caller versus runtime role, async API, tool schemas, source evidence |
| 5. Investigate failures | Test invalid arguments, duplicate requests, pending queries and wrong caller access | Idempotency limits, leases, retries, DLQ, timeouts, prompt injection |
| 6. Evaluate and compare | Review the 18 cases, run RRF exercise and compare chunk/search settings | Faithfulness, relevance, numerical correctness, latency and measured trade-offs |
| 7. Reproduce and present | Rebuild through SAM/CloudFormation, compare settings, rehearse a 10-minute demo, practise cleanup | Business problem, architecture, one observed failure, measurements and next improvements |

For every session, record the command/request, expected result, actual result, evidence and one design decision. Use the 12 detailed exercises in CONCEPTS-AND-PRACTICE.md and the data-pipeline exercises in DATA-ENGINEERING.md.

Use the official references in the linked guides and [VALIDATION.md](VALIDATION.md) to distinguish verified local behavior from cloud steps you still need to run.
