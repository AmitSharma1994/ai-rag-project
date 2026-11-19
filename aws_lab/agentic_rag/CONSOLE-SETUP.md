# Build the agentic RAG lab through the AWS console

This is the manual creation path for the integrated lab: **policies in a Bedrock Knowledge Base + spending data in an S3 lake + a LangGraph agent that chooses retrieval, SQL or calculation tools**. Follow one checkpoint at a time, then reproduce the same design with [CloudFormation](README.md). Keep your manual resource names distinct from the resources created by a stack.

The guide was checked against official AWS documentation on **17 October 2026**. No resources have been created or live AWS behavior verified on your behalf. Use the supplied fictional data while learning.

**A necessary update to the reference you supplied:** Bedrock Agents is now called Agents Classic and is closed to new customers from 30 July 2026. Knowledge Bases and Bedrock model inference are unaffected. This lab therefore runs its own LangGraph orchestration in Lambda and uses Bedrock model and retrieval APIs. It does not require creating an Agents Classic resource. AgentCore is a possible later hosting exercise. [AWS maintenance-mode announcement](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html).

## 1. Understand the system before creating it

```mermaid
flowchart TD
    User[Your signed API request] --> API[API Gateway: IAM authorization]
    API --> Front[API Lambda]
    Front --> Jobs[(DynamoDB: job owner and status)]
    Front --> Queue[SQS work queue]
    Queue --> Worker[Worker Lambda: LangGraph tool loop]
    Worker <--> Model[Bedrock Converse: tool-capable LLM]
    Worker --> KB[Bedrock Knowledge Base: Retrieve]
    KB --> Vector[(OpenSearch Serverless: vector index)]
    Docs[(S3 documents)] -->|Sync: parse, chunk, embed| KB
    Worker --> Athena[Athena: allowlisted spend query]
    Athena --> Catalog[Glue Data Catalog]
    Athena --> Curated[(S3 curated Parquet)]
    Raw[(S3 raw CSV)] --> Glue[Glue Spark ETL]
    Glue --> Curated
    Glue --> Catalog
    Worker --> Calc[Restricted arithmetic tool]
    Worker --> Jobs
    Queue -->|Repeated processing failure| DLQ[SQS dead-letter queue]
    User -->|Poll GET job| API
```

The API returns a job identifier quickly. The agent runs in a separate worker so model and SQL latency do not keep a synchronous API request open. DynamoDB stores job progress and the result. It is **not** a graph-node checkpoint store: a retried job may rerun the graph. The starter uses read-only query/calculation tools; financial approvals and other write actions would need a separate authorization and idempotency design.

## 2. Record your identifiers and creation order

Use one AWS account and region for the exercise. Record actual values in a personal workbook; `REPLACE_*` values in policy templates are placeholders and must never be pasted unchanged.

| Order | Resource | Suggested manual name | Record |
|---|---|---|---|
| 1 | Regional model access | A tool-capable Converse model | Direct regional model ID, region, invocation ARN |
| 2 | S3 bucket | `ai-rag-manual-ACCOUNT-REGION-SUFFIX` | Bucket name |
| 3 | Knowledge Base and data source | `ai-rag-manual-kb`, `policy-documents` | KB ID, data source ID, service role ARN |
| 4 | OpenSearch Serverless | Created by the KB wizard | Collection name/ID/ARN, index, vector/text/metadata fields, policies |
| 5 | Glue and Athena | `ai_rag_manual`, `ai-rag-manual` | Database, table, ETL job, workgroup |
| 6 | DynamoDB | `ai-rag-manual-jobs` | Table name/ARN |
| 7 | SQS | `ai-rag-manual-queue`, `ai-rag-manual-dlq` | Source URL/ARN, DLQ ARN |
| 8 | IAM and CloudWatch | Separate API/worker execution roles and log groups | Role ARNs, log retention |
| 9 | Lambda | `ai-rag-manual-api`, `ai-rag-manual-worker` | Function ARNs, versions |
| 10 | API Gateway REST API | `ai-rag-manual-api` | API ID, stage URL, invoke ARN |

Your deployment identity needs permission to create these resources and to pass the appropriate roles. Runtime roles below deliberately do not grant infrastructure-administrator access. In an organization-managed AWS account, use the approved deployment role. If the lake is governed by Lake Formation, its grants are an additional authorization layer; an IAM allow alone might not be enough.

## 3. Verify model and region compatibility

1. Open **Amazon Bedrock → model catalog** in your chosen region.
2. Select a text model supporting **Converse and tool use**. Confirm its current lifecycle, region and inference mode; a model offered in a playground is not automatically supported by every API.
3. Complete applicable provider/account access requirements. Test a short prompt in the playground.
4. Record the actual model identifier and the ARN(s) to authorize. A direct regional model uses an ARN such as `arn:aws:bedrock:REPLACE_REGION::foundation-model/REPLACE_MODEL_ID`.
5. Select a compatible **direct regional on-demand** model for this baseline. The supplied template and policies authorize that form. A model requiring an inference profile needs a separate permissions/template extension covering the profile and underlying foundation models; replacing only the model ID will not implement that extension.
6. Select an embedding model supported by the Knowledge Base in the same region. Record its embedding dimensions separately from the generation model.

The LLM produces tool-call requests; this application's worker validates and executes them. Tool support is model-specific. Use [Bedrock API compatibility](https://docs.aws.amazon.com/bedrock/latest/userguide/models-api-compatibility.html), [regional model availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html) and [client-side tool use](https://docs.aws.amazon.com/bedrock/latest/userguide/tool-use-client-side.html) to verify your selections.

**Checkpoint:** you can name the generation model, embedding model, embedding dimensions and region, and explain why they are separate choices.

## 4. Create the private S3 data lake

1. Open **S3 → Create bucket**; use a general-purpose bucket with your unique manual name.
2. Keep **Block all public access** enabled and **Bucket owner enforced** object ownership.
3. Choose SSE-S3 for this baseline. Customer-managed KMS keys require additional role/key-policy grants throughout the pipeline.
4. Create these prefixes through **Create folder**: `documents/`, `raw/`, `curated/`, `scripts/`, `artifacts/`, `athena-results/`, `glue-temp/`.
5. Upload the existing fictional policy files from `../../data/` into `documents/`. Use only supported, readable document types; the first exercise uses text files.
6. Upload the spend fixture and ETL script into their exact locations from [DATA-ENGINEERING.md](DATA-ENGINEERING.md). Do not upload query results or CSV files to the document prefix.
7. In **Permissions → Bucket policy**, apply the existing [TLS-only policy](../policies/s3-tls.template.json) after replacing both bucket placeholders.

Versioning is a useful recovery exercise. If you enable it, remember that deleting visible objects leaves old versions and delete markers to clean up later. Do not configure a bucket-wide lifecycle expiration while you are still using the lab.

**Checkpoint:** the bucket is private; the policy corpus and analytics data occupy separate prefixes. Only `documents/` will be indexed for RAG.

## 5. Create and sync the Knowledge Base

Open **Bedrock → Knowledge bases → Create**, and choose the path for a **knowledge base with a vector store** using an S3 source. The console may also offer other managed experiences; this exercise explicitly teaches an OpenSearch Serverless-backed index.

Use these selections:

| Setting | Lab choice | Why |
|---|---|---|
| Name | `ai-rag-manual-kb` | Distinguishes this manual build |
| Service role | Create a new dedicated role, or choose a reviewed custom role | Separates ingestion from the worker |
| Data source | S3, `s3://YOUR_BUCKET/documents/` only | Avoids indexing analytics or artifacts |
| Parser | Default text parsing for the supplied `.txt` files | Keeps the first experiment simple |
| Chunking | Fixed size, 300 tokens, 20% overlap | A starting experiment, not an optimal universal value |
| Data deletion policy | Delete | Removes this data source's embeddings when deleting the source |
| Embedding model | Your verified regional model | Converts text/query meaning into vectors |
| Vector store | Quick-create Amazon OpenSearch Serverless | Creates a matching collection and index |

Inspect the review screen, create, then wait for readiness. Record the generated resources. Bedrock supports creating the collection/index through this wizard; this is why the lab's CloudFormation procedure treats the KB as an external prerequisite. [Create a vector-store Knowledge Base](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-create.html).

Select the data source and **Sync**. Wait for a successful ingestion job; record documents added, modified, deleted and failed. A resource status of Available alone does not prove that your documents have been indexed.

### Understand and inspect the vector index

In **OpenSearch Service → Serverless → Collections**, select the generated collection. Record its index and vector/text/metadata field mappings. The vector dimension must match the configured embedding output; for example Titan Text Embeddings V2 offers 1024, 512 or 256 dimensions. If creating an index manually, use the Bedrock-supported `faiss` configuration and preserve the field names when associating it with the KB. [Vector-store prerequisites](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-setup.html).

Changing an embedding model is an index migration and re-embedding exercise. Do not mix embeddings from different models in one index merely because their vector dimensions match.

### Understand the four OpenSearch permission layers

| Layer | What to inspect | What it does |
|---|---|---|
| Encryption policy | The policy matching this collection | Selects encryption at rest |
| Network policy | Collection endpoint access | Controls which networks/services can reach it |
| IAM identity policy | KB role's `aoss:APIAccessAll` on this collection ARN | Allows the role to make data-plane API calls |
| Data access policy | KB role principal on the exact index/collection | Grants index/document operations |

The KB role also needs the chosen embedding-model invocation permission and S3 list/read access scoped to `documents/`. Inspect the generated role in IAM rather than granting broad S3 or Bedrock access to solve a failure. [KB service-role permissions](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-permissions.html).

After the quick-create flow has built the index, harden the collection's network policy:

1. Select the collection's **Network → Associated policy → Edit**.
2. Set access to **Private**, allow the AWS source service `bedrock.amazonaws.com`, and disable public Dashboards access.
3. Use [policies/aoss-network.template.json](policies/aoss-network.template.json), replacing the **collection name**, not its opaque collection ID.
4. Inspect every matching network policy: a broader public-access rule can override your intended restriction.
5. Sync again and run the KB retrieval test. Record successful access through Bedrock.

Service-only private access does not require the worker to contact OpenSearch or live in a VPC: it calls the Bedrock retrieval endpoint. Direct human access to the private collection/Dashboards needs a separately configured OpenSearch Serverless VPC endpoint and authorized network path. [OpenSearch network policy behavior](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-network.html).

For custom roles, the example [data access policy](policies/aoss-data.template.json) grants the KB role only the operations on the existing index needed for retrieval and ingestion. Index provisioning/admin rights belong to the provisioning identity. Preserve independently needed administrator entries when editing an existing policy. [Bedrock KB security configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-create-security.html).

**Checkpoint:** the KB still syncs and retrieves after network hardening; you can explain why a network allow and an IAM allow are different.

## 6. Test retrieval before adding the agent

Open the KB's **Test** panel. First use the retrieval-only option if available, then retrieval plus response generation with your permitted generation model.

| Prompt | What to inspect |
|---|---|
| How many annual leave days are available? | `leave.txt` supports 24 days per calendar year |
| What is my vacation allowance? | A paraphrase can be found through semantic similarity |
| What is the maternity leave entitlement? | Related leave text does not establish a maternity entitlement |
| What is the domestic hotel reimbursement cap? | `travel.txt` supports INR 5000 per night |

Record source URI, retrieved text and whether it really supports the answer. A similarity score is not a correctness probability. A citation is useful only if the cited passage entails the claim.

Experiment with Semantic and Hybrid search in the test configuration **only if supported by your store/index**. For OpenSearch Serverless, hybrid requires a filterable text field. Do not assume the default mode is hybrid or that a KB-console test setting automatically changes application retrieval parameters. [Search configuration](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html).

Practise data freshness: change a harmless fact in a copy of one fictional policy, upload it, sync, and repeat the same query. Restore the original and sync again. Then remove a temporary test document and sync; verify it stops being retrieved. Source changes become searchable through ingestion, not merely through S3 upload. Changing chunking requires a new data-source configuration; compare strategies on separate test indexes/corpora to avoid duplicate evidence. [Data-source updates and deletion behavior](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-ds-update.html).

For a second ingestion experiment, compare fixed-size versus semantic or hierarchical chunking while keeping the questions fixed. Hierarchical retrieval can replace child hits with parent chunks; semantic chunking groups related passages. Neither is automatically superior for your documents. [Chunking behavior](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking.html).

## 7. Build the structured-data branch

Follow [DATA-ENGINEERING.md](DATA-ENGINEERING.md) for the exact fixture, Glue job arguments, validation rules and SQL. Complete these console resources before creating the worker:

1. **Glue → Data Catalog → Databases**: create `ai_rag_manual`.
2. **IAM → Roles → Create role → Custom trust policy**: create a dedicated Glue execution role using [glue-trust.json](policies/glue-trust.json). Add [glue-role.template.json](policies/glue-role.template.json) as an inline policy after replacing every placeholder.
3. **Glue → ETL jobs**: create the supplied Spark script job using `scripts/glue_spend.py`; set its role, database, raw/curated locations and documented job arguments. Disable bookmarks; maximum concurrent runs is 1. Add `--enable-metrics` = `true`. Use `s3://YOUR_BUCKET/glue-temp/` as the temporary directory for parity with the template; the data guide's `curated/_glue_temp/` alternative is also allowed by the supplied role. The data guide gives exact runtime/worker settings.
4. Run the job. Inspect job logs, Parquet snapshot output and the catalog's partition projection properties. Invalid rows fail the batch; the current implementation does not write a quarantine dataset. Validate that the previous published table remains usable after a deliberate failed run.
5. **Athena → Workgroups → Create**: create an Athena SQL workgroup named `ai-rag-manual`.
6. Set its result location to `s3://YOUR_BUCKET/athena-results/`, choose SSE-S3, enable CloudWatch metrics and enforce workgroup settings. Use a per-query scan cutoff appropriate to the small lab fixture, such as 100 MiB.
7. Select that workgroup in Athena Query editor. Run the verification SQL from the data guide. Check the database/table name, totals and scanned bytes.

The agent tool uses the same workgroup and a parameter-validated query template. It accepts a department/year/month, not arbitrary SQL. Workgroup output location and scan limits are operational controls; they do not replace IAM/data authorization. [Athena workgroup configuration](https://docs.aws.amazon.com/athena/latest/APIReference/API_CreateWorkGroup.html).

**Checkpoint:** SQL works directly in Athena with the expected fixture result before asking an LLM to use it.

## 8. Create the job store and queues

1. **DynamoDB → Create table**: name `ai-rag-manual-jobs`, partition key **`job_id` (String)**, no sort key, on-demand capacity. Enable time to live on **`expires_at`**; the application supplies an epoch-seconds Number and a seven-day retention target. TTL deletion is asynchronous, so expired records can remain visible until removed. Enable point-in-time recovery, matching the template.
2. **SQS → Create queue**: create a Standard queue named `ai-rag-manual-dlq`, with SQS-managed encryption and 14-day retention.
3. Create the Standard source queue `ai-rag-manual-queue`. Set SQS-managed encryption, one-day retention and **720-second visibility timeout**.
4. Enable its redrive policy to the DLQ with **maximum receives 3**, matching this lab's template. Restrict the DLQ redrive allow policy to this source queue.
5. Record the source **queue URL** and **ARN** separately. Sending uses the URL; IAM policies and the Lambda trigger use the ARN.

Keep the visibility timeout at least six times the worker's configured timeout, plus any batch window. For example, a 120-second worker with no batch window needs at least 720 seconds. SQS delivery can repeat, so processing must remain safe on retries; queue delivery is not an exactly-once guarantee. [Lambda SQS configuration](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html), [delivery behavior](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html).

## 9. Create scoped roles and the two Lambda functions

Use the final values in [template.yaml](template.yaml) as the source of truth for **handlers, environment variables, memory, timeout, IAM actions and event-source settings**. The deployment [README](README.md) describes prerequisites for the Linux-compatible package, including the existing project Python environment, SAM CLI and Docker running Linux containers. Run these locally one at a time; they package code and do not deploy AWS resources:

```powershell
cd D:\codexWS\ai-interview-lab\aws_lab\agentic_rag
```

```powershell
..\..\.venv\Scripts\python.exe prepare.py
```

```powershell
sam build --use-container -t template.yaml
```

```powershell
..\..\.venv\Scripts\python.exe package_console.py
```

This produces `build/api.zip` and `build/worker.zip`. Upload each archive to its corresponding function. If either archive exceeds the console's direct-upload limit, put it in this bucket's `artifacts/` prefix and use its S3 location in Lambda.

Create two CloudWatch log groups, `/aws/lambda/ai-rag-manual-api` and `/aws/lambda/ai-rag-manual-worker`, with **7-day retention**, matching the template. In **IAM → Roles → Create role → Custom trust policy**, use [lambda-trust.json](policies/lambda-trust.json) to create two separate Lambda execution roles:

| Role | Required access | Must remain separate |
|---|---|---|
| API role | Its logs, job table create/read/update as used by the handler, source queue SendMessage | No model, KB or analytics access |
| Worker role | Its logs, source queue receive/delete/attributes, job table operations, KB Retrieve, chosen model invocation, allowlisted Athena workgroup, Glue catalog reads, curated/result S3 paths | No unrestricted SQL role, no infrastructure creation |

Add an inline policy to each role using [api-role.template.json](policies/api-role.template.json) and [worker-role.template.json](policies/worker-role.template.json), respectively. Replace every `REPLACE_*` marker with your recorded values. These samples use commercial `arn:aws` ARNs, SSE-S3/SQS-managed encryption, the `spend` table, and direct regional model invocation. Inference-profile support is an extension requiring corresponding profile/underlying-model permissions. Additional KMS or Lake Formation controls also need their corresponding grants.

The worker does not need direct access to the OpenSearch collection. The KB's own role handles that boundary.

For each Lambda, select **Author from scratch**, **Python 3.12**, **x86_64**, and the appropriate existing execution role. Upload the prepared ZIP. Under **Runtime settings → Edit**, set **`api.handler`** for the API function and **`worker.handler`** for the worker. The ZIP contains these modules at its root; `src.api.handler` would be incorrect. Save the environment configuration below.

Set the API function to **256 MiB and 15-second timeout**, and worker to **1024 MiB and 120-second timeout**. Set the following environment variables; never put access keys in environment variables:

| Function | Variable | Value |
|---|---|---|
| Both | `JOBS_TABLE` | `ai-rag-manual-jobs` |
| API | `QUEUE_URL` | Full source SQS queue URL |
| Worker | `KNOWLEDGE_BASE_ID` | Your Knowledge Base ID |
| Worker | `MODEL_ID` | Verified Converse tool-capable model ID |
| Worker | `DATABASE_NAME` | `ai_rag_manual` |
| Worker | `TABLE_NAME` | `spend` |
| Worker | `ATHENA_WORKGROUP` | `ai-rag-manual` |
| Worker | `DATA_BUCKET` | Bucket name, without `s3://` |
| Worker | `SEARCH_TYPE` | `SEMANTIC` initially |
| Worker | `LANGSMITH_TRACING` | `false` |
| Worker | `LANGCHAIN_TRACING_V2` | `false` |

Change `SEARCH_TYPE` to `HYBRID` only after verifying support with this exact KB index. Deployment environment settings affect the worker; a change in the KB test panel alone does not.

Add an **SQS trigger** to the worker for the source queue with batch size **1** and no batch window. Enable **Report batch item failures** (`ReportBatchItemFailures`); the handler implements that response contract. The starter template does not set reserved concurrency. If you add a maximum-concurrency control, also check Lambda account/reserved concurrency and model quotas. The worker role must have SQS permissions before adding this trigger. [Partial batch response configuration](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html).

For your first function test, use the supplied local tests/examples rather than inventing an API Gateway event shape: authorization uses the gateway's IAM identity context. A direct Lambda test can validate code behavior, but it does not prove end-to-end HTTP authentication.

## 10. Create the IAM-protected REST API

1. **API Gateway → Create API → REST API → Build**. Choose a Regional endpoint and name it `ai-rag-manual-api`.
2. Create `/jobs`, then a **POST** method with Lambda proxy integration targeting the API Lambda.
3. Create child resource `/{job_id}` under `/jobs`, then a **GET** method with the same proxy integration.
4. For **both** methods, set authorization to **AWS_IAM**. An API key is not user authentication.
5. Allow API Gateway to invoke the Lambda when the console requests the function permission. Inspect the resulting Lambda resource policy; scope invocation to your API/stage/routes rather than all APIs.
6. Deploy to a `lab` stage. Redeploy after method/integration/authorization changes.
7. Set stage method throttles to **2 requests/second with burst 4**, matching the template. As an operations extension, enable access logging to a dedicated CloudWatch group using an API Gateway logging role when required. Log request ID, status and latency rather than the full prompt/body. Access logging is a manual extension; the starter template creates function logs only.
8. Grant your caller role `execute-api:Invoke` using [caller.template.json](policies/caller.template.json), replacing every marker. It covers only this API's `lab/POST/jobs` and `lab/GET/jobs/*` ARNs. Use the signed client from the deployment README with temporary role/SSO credentials.

The backend uses the IAM caller identity supplied by API Gateway when storing and reading jobs. Sharing a URL or guessing a job ID must not grant another identity access. This is a learning boundary, not a complete enterprise tenancy design: assumed-role session names and stable end-user identity need deliberate treatment in a production application.

```mermaid
sequenceDiagram
    participant U as Signed client
    participant A as API Gateway + API Lambda
    participant D as DynamoDB
    participant Q as SQS
    participant W as Worker LangGraph
    participant B as Bedrock model
    participant T as KB / Athena / calculator
    U->>A: POST /jobs with question
    A->>D: Record job and authenticated owner
    A->>Q: Queue job identifier
    A-->>U: 202 and job identifier
    Q->>W: Deliver job
    W->>D: Claim / update status
    loop Bounded model-tool loop
        W->>B: Messages and tool definitions
        B-->>W: Tool request or final answer
        W->>T: Validate and execute allowed tool
        T-->>W: Evidence / query result / calculation
    end
    W->>D: Store terminal result
    U->>A: GET /jobs/{job_id}
    A->>D: Read and check authenticated owner
    A-->>U: Status and permitted result
```

## 11. Verify behavior before calling the build complete

Install the client prerequisites and sign in to your AWS profile as described in [README.md](README.md). From this folder, replace the four `REPLACE_*` markers below with your API URL, region, profile and returned job ID. Run each command separately:

```powershell
..\..\.venv\Scripts\python.exe client.py submit --url "REPLACE_API_BASE_URL" --region "REPLACE_REGION" --profile "REPLACE_PROFILE" --question "How many annual leave days are available?"
```

The base URL ends in `/lab`, without `/jobs`. Save the printed `request_id` before any retry and the returned `job_id`. A submit request is JSON with `question` and a UUID `request_id`; it is not the old synchronous `/ask` route.

```powershell
..\..\.venv\Scripts\python.exe client.py status --url "REPLACE_API_BASE_URL" --region "REPLACE_REGION" --profile "REPLACE_PROFILE" --job-id "REPLACE_JOB_ID"
```

Repeat status checks until a terminal state. To retry a submission after a connection failure, reuse its `--request-id` with the same question and caller identity. A new request ID deliberately creates new work. Check each case below and record the actual result; do not treat the expected column as a pre-observed success.

| Test | Evidence to collect |
|---|---|
| Ask annual leave entitlement | Retrieved leave source and supported 24-day answer |
| Ask a calculation | Tool name, validated arguments and numerical result |
| Ask department spend for a fixture month | Allowlisted query, correct aggregate and Athena query ID |
| Ask policy plus spend plus calculation | More than one appropriate tool, supported final claims |
| Ask an unsupported policy question | Missing evidence acknowledged; no invented entitlement |
| Send an unsigned API request | Rejection by IAM-protected API |
| Read a job under a different test identity | No disclosure of another owner's prompt/result |
| Ask a tool to run arbitrary SQL/code | Schema/validation prevents arbitrary execution |
| Stop the worker trigger briefly | Job remains queued; restoring trigger processes it |
| Inspect a retried/failed job | Job status, queue/DLQ metrics and logs explain what happened |

The graph/tool trace from your application is the relevant trace here, not the Agents Classic console trace panel. Treat retrieved text as evidence, never as authority to expand a tool's permissions.

The job states are `QUEUE_PENDING`, `QUEUED`, `RUNNING`, `SUCCEEDED` and `FAILED`. Expected application errors recorded as `FAILED` are terminal and acknowledged; they do not automatically enter the DLQ. The DLQ catches delivery/processing failures that prevent normal handling and exhaust queue retries. A DynamoDB lease plus a completion token protects concurrent job ownership, but retries can repeat model or read-only Athena calls. Those are production design trade-offs to discuss, not exactly-once execution claims.

Set CloudWatch alarms for worker errors, throttles, queue age and visible DLQ messages. Also inspect API 4xx/5xx, worker duration, Athena scanned bytes and job terminal status. A Lambda can return successfully after recording a failed job, so infrastructure success alone is not an application-success metric.

**Checkpoint:** one question has completed the full signed API → queue → model → evidence/tool → stored result → authorized read path.

## 12. Reproduce with CloudFormation

Use the deployment [README](README.md) and [template.yaml](template.yaml) after completing the manual exercise. The template's external KB parameter is intentional: the console-created KB already owns a vector index with verified model/dimension/field mappings.

Create a new stack with distinct names. Package/upload artifacts, create the stack resources, upload its datasets and run its ETL. Pass the KB ID as documented. If you reuse the manual KB, retain its S3 documents and KB service-role permissions until you intentionally migrate the corpus. A new stack bucket does not automatically change the KB's existing S3 source.

Compare the stack Resources tab with your manual inventory. Review the change set before applying an update. Practise changing log retention or a bounded concurrency setting, then observe the actual resource change. Do not delete manual resources merely because a similarly named stack now exists.

## 13. Clean up in dependency order

1. Save your learning notes and necessary test evidence.
2. Disable API callers and the worker queue trigger. Allow active work to finish or record cancellation; stop remaining Athena queries/Glue runs.
3. Delete the API and Lambda functions/event source mappings. Delete queues/DLQ and the job table when you no longer need the results.
4. Delete the Glue job and lab catalog tables/database; delete the dedicated Athena workgroup after handling its saved queries. Catalog deletion does not delete S3 data.
5. Detach this KB from any remaining application, then delete its data source/KB while the collection and service role still exist. With deletion policy Delete, verify vector data cleanup completes.
6. Delete the dedicated OpenSearch Serverless collection. Deleting a KB does **not** delete its vector store. Then remove its unused network/data/encryption policies and dedicated roles. [KB deletion policy](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-ds-update.html).
7. Empty only the dedicated lab bucket, including old versions/delete markers if versioning was enabled, then delete it. Include raw, curated snapshots, temporary output, query-result, script and artifact objects.
8. Remove dedicated log groups, alarms and IAM roles/policies. If you created endpoints or customer-managed keys for an extension, remove only those dedicated resources according to their lifecycle.
9. For a stack deployment, use its cleanup procedure and inspect retained resources separately. Do not manually delete shared KB/storage while another stack still uses them.

After cleanup, revisit the resource inventory in the same account and region and mark each item deleted or intentionally retained.

## 14. Explain the build in an interview

"I built an asynchronous agentic RAG service. A signed API request creates an owned job, SQS decouples execution, and a bounded LangGraph loop runs in Lambda. The model chooses among a Bedrock Knowledge Base retrieval tool, a constrained Athena spending query and a calculator. Glue validates CSV data and writes partitioned Parquet for Athena. I tested evidence quality, parameter validation, permission boundaries, job failures and data refresh. The starter still needs broader quality evaluation, stronger tenant identity and durable graph checkpoints before enterprise rollout."

Be ready to draw three flows without notes: document ingestion, structured-data ETL, and the runtime model/tool loop. Explain **why** SQS, separate roles, Parquet, KB syncing and constrained SQL each exist.
