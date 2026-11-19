# Deploy the AI interview lab to AWS

**Next integrated project:** [AWS Agentic RAG capstone](agentic_rag/README.md) combines LangGraph tool selection, Bedrock Knowledge Bases/OpenSearch, Glue and Athena with an asynchronous API. Use its [console guide](agentic_rag/CONSOLE-SETUP.md) for your current agent + RAG + data-engineering learning goal. This page remains the simpler, synchronous deployment stage.

**Console-first learning:** start with [AWS-CONSOLE-FIRST.md](AWS-CONSOLE-FIRST.md) to create each resource manually, operate the service, and then reproduce the baseline through the CloudFormation console. Use [CONSOLE-WORKBOOK.md](CONSOLE-WORKBOOK.md) to record your work. The guide below is the command-driven SAM deployment path.

This guide explains how to deploy a small LangChain-powered document service using **AWS Lambda, Amazon S3 and Amazon API Gateway**, then enable **Amazon Bedrock** for generated answers. It includes infrastructure and application code you can inspect and deploy yourself.

**Status:** files are prepared locally. No AWS resources have been created and no Bedrock inference has been performed by this task. See VALIDATION.md in this folder for the precise local checks. Deployment creates billable resources; demo mode avoids model calls, but it is not a guarantee of zero AWS charges.

## 1. What you will build

```mermaid
flowchart LR
    Caller[Python client with AWS credentials] -->|SigV4 signed HTTPS POST| API[API Gateway REST API]
    API -->|IAM authorization then invocation| Lambda[Python Lambda handler]
    S3[(Private S3 policy bucket)] -->|Five text documents| Lambda
    Lambda --> Chain[LangChain retrieval chain]
    Chain --> Mode{Mode}
    Mode -->|demo| Excerpts[Return source excerpts]
    Mode -->|bedrock| Bedrock[Amazon Bedrock Converse]
    Bedrock --> Generated[Return generated answer and evidence IDs]
    Lambda -.-> Logs[CloudWatch logs]
```

All callers with permission to invoke this lab endpoint can query the same fictional corpus. IAM API access is not per-document or per-tenant authorization. No website, user login page or browser frontend is included.

### Why these AWS services?

| Service | Responsibility | What you learn |
|---|---|---|
| S3 | Stores the five source text files | Buckets, object keys, encryption, private access |
| Lambda | Runs Python when an API request arrives | Handler events, environment variables, timeout, IAM execution role |
| API Gateway REST API | Publishes POST /ask | Routing, Lambda proxy responses, IAM authentication, throttling |
| Bedrock | Hosts the generation model | Managed inference, model/region access, Converse API |
| IAM | Controls callers and Lambda permissions | Caller identity versus execution role, least privilege |
| CloudWatch Logs | Records request IDs, durations and error types | Operational diagnosis without logging document contents |
| SAM and CloudFormation | Build and provision the stack | Infrastructure as code, stack outputs, updates and removal |

Lambda hosts your application code, **not the LLM weights**. Bedrock runs the model. S3 is object storage, **not a vector database**. This example reuses the lab's small lexical retriever and reads the five S3 documents on each request.

## 2. How this relates to your local lab

| Local feature | Cloud version |
|---|---|
| Local data directory | Five objects under S3 documents/ |
| lab.py Search | Same implementation staged into the Lambda package |
| Terminal command | POST /ask with JSON |
| Local Ollama | Optional managed Bedrock model |
| Printed result | API JSON response |
| LangGraph SQLite approval workflow | Not deployed by this template |

The cloud service uses LangChain `RunnableLambda` composition for a bounded retrieval-and-answer chain. It does not run `create_agent` or an autonomous tool loop. A single model call keeps latency and behavior easier to study under API time limits. After understanding this deployment, the final section explains how to evolve toward durable cloud agents.

## 3. Files supplied

```text
aws_lab/
  README.md              This deployment and learning guide
  template.yaml          SAM infrastructure definition
  prepare.py             Stages only the intended application files
  invoke.py              Signs a test request using your AWS profile
  event.json             Sample Lambda proxy event
  test_app.py            Offline handler tests using mocked AWS calls
  VALIDATION.md          What was and was not verified
  src/
    app.py               Lambda handler and LangChain chain
    requirements.txt     Cloud runtime dependencies
  build/app/             Generated staging area; ignored by Git
  .aws-sam/              SAM build output; ignored by Git
```

`prepare.py` copies only app.py, requirements.txt and the existing lab.py into build/app. It does not upload your `.venv`, credentials, checkpoints or the whole workspace. The five policy files are uploaded separately to S3.

## 4. Prerequisites

Use an AWS learning/sandbox account or an approved account. You need:

1. AWS CLI v2, configured through IAM Identity Center/SSO or another approved credential method.
2. AWS SAM CLI. It was not available in this workspace when this guide was created.
3. Docker Desktop running Linux containers for `sam build --use-container`. Docker is installed here, but its daemon/build operation was not verified.
4. Python 3.12 and the project's `.venv`.
5. Permissions to deploy CloudFormation, Lambda, IAM roles, API Gateway, S3 and log groups. A deployment role needs `iam:PassRole` for the Lambda role as appropriate. Your organization's boundaries/SCPs may restrict deployment.

Use [AWS CLI installation](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), [SSO configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html), [SAM CLI installation](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html), and [SAM container builds](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-sam-cli-using-build.html) for platform-specific setup.

An IAM administrator can supply a scoped deployment role. The limited Lambda role in the template is a runtime role, not a sufficient deployment policy. Do not use root-account access keys for this exercise.

## 5. Authenticate and choose a region

Run each block separately in PowerShell. Configure a profile if you do not already have one:

```powershell
aws configure sso --profile ai-lab
```

Use the start URL/issuer and SSO region from your organization. Then log in:

```powershell
aws sso login --profile ai-lab
```

Choose the deployment region; `us-east-1` is an example. Keep all commands in the same region and select a Bedrock model available there later.

```powershell
$AwsRegion = "us-east-1"
$StackName = "ai-interview-lab"
```

Confirm the AWS identity before deployment:

```powershell
aws sts get-caller-identity --profile ai-lab
```

Verify the returned account ID is the intended account. Check tools:

```powershell
sam --version
```

```powershell
docker version
```

If you use an existing profile instead of ai-lab, replace the profile name consistently in every command. Never paste access keys into source files or this document.

## 6. Build the package locally

Change directory:

```powershell
cd D:\codexWS\ai-interview-lab\aws_lab
```

Stage application files:

Install the cloud SDK/integration packages for the local test client and offline checks. These are already installed in this workspace:

```powershell
..\.venv\Scripts\python.exe -m pip install -r src/requirements.txt
```

Then stage application files:

```powershell
..\.venv\Scripts\python.exe prepare.py
```

Validate the template:

```powershell
sam validate --lint --template-file template.yaml --region $AwsRegion
```

Build for the Lambda Linux runtime:

```powershell
sam build --use-container --template-file template.yaml
```

Using a Linux build container avoids packaging Windows-native dependencies for Lambda. The cloud package excludes Sentence Transformers, PyTorch and Ollama. Do not copy the entire local environment into the function ZIP. If package size becomes an issue, inspect dependency size and Lambda package limits; a container image is an alternative, but it still runs with Lambda's runtime constraints.

## 7. Deploy first in demo mode

```powershell
sam deploy --guided --stack-name $StackName --region $AwsRegion --profile ai-lab
```

In the guided prompts:

| Setting | Choose |
|---|---|
| Stack name | ai-interview-lab |
| Region | Your selected region |
| Parameter Mode | demo |
| Parameter ModelId | NOT_CONFIGURED |
| Confirm changes before deploy | Yes |
| Allow SAM CLI IAM role creation | Yes, after reviewing the template |
| Disable rollback | No |
| Save arguments to config file | Yes |

SAM requests IAM capability acknowledgement because the template creates the Lambda execution role. Review the CloudFormation change set before confirming. The endpoint should be configured with AWS_IAM; investigate any unexpected warning about an unauthenticated endpoint rather than assuming it is intended.

Wait for successful stack completion. If deployment rolls back, inspect CloudFormation Events for the first failure and fix it before retrying. Do not proceed to uploads using guessed bucket names.

The bucket name is generated by CloudFormation. The template blocks public access, uses bucket-owner enforced ownership, S3-managed encryption and a policy denying non-TLS access. It retains the document bucket when the stack is deleted to avoid accidentally discarding documents.

## 8. Read outputs and upload your policies

Read the deployed stack outputs:

```powershell
$StackOutputs = aws cloudformation describe-stacks --stack-name $StackName --region $AwsRegion --profile ai-lab --query "Stacks[0].Outputs" --output json | ConvertFrom-Json
```

```powershell
$ApiUrl = ($StackOutputs | Where-Object OutputKey -eq "ApiUrl").OutputValue
$DocumentBucket = ($StackOutputs | Where-Object OutputKey -eq "DocumentBucket").OutputValue
$FunctionName = ($StackOutputs | Where-Object OutputKey -eq "FunctionName").OutputValue
$InvokeArn = ($StackOutputs | Where-Object OutputKey -eq "InvokeArn").OutputValue
```

Inspect these values:

```powershell
$StackOutputs | Format-Table OutputKey, OutputValue
```

Upload the fictional training files:

```powershell
aws s3 cp ..\data "s3://$DocumentBucket/documents/" --recursive --exclude "*" --include "*.txt" --region $AwsRegion --profile ai-lab
```

Verify the exact keys:

```powershell
aws s3 ls "s3://$DocumentBucket/documents/" --region $AwsRegion --profile ai-lab
```

The handler expects leave.txt, travel.txt, security.txt, remote.txt and learning.txt. Each file must be UTF-8 and at most 128 KiB. Missing files cause a 503; upload all five before testing. Adding another S3 file does not automatically add it to retrieval: update the FILES tuple and redeploy for this teaching implementation.

## 9. Understand and test IAM authentication

There are two identities:

1. **Caller:** your signed request needs permission to invoke the specific API route.
2. **Lambda execution role:** Lambda reads documents and optionally invokes the selected model. The caller does not need S3/Bedrock runtime permissions merely to call the API.

The template grants Lambda `s3:GetObject` only under the stack bucket's documents prefix and `bedrock:InvokeModel` only for the configured regional foundation model. SAM also supplies standard Lambda logging permissions. It does not give Lambda S3 writes or Marketplace subscription permissions.

If your test identity lacks invoke access, ask your IAM administrator to add the following statement to that identity's appropriate policy/permission set, substituting the **exact InvokeArn stack output**:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": "execute-api:Invoke",
    "Resource": "PASTE_EXACT_InvokeArn_OUTPUT_HERE"
  }]
}
```

Installing a policy on the Lambda execution role will not grant your caller access. AWS IAM authorization is enforced at API Gateway; local handler tests do not emulate that boundary.

Use the supplied client, which signs with temporary credentials from your profile:

```powershell
..\.venv\Scripts\python.exe invoke.py --url $ApiUrl --region $AwsRegion --profile ai-lab --question "How many annual leave days are available?"
```

Expected: HTTP 200, mode demo, an excerpt containing 24 days and source leave.txt:1. This confirms the deployed API, IAM path, Lambda, S3 reads and LangChain composition. It does not yet test an AI model.

A plain browser navigation or unsigned curl request is not a valid authenticated test. Opening the POST route in a browser also sends the wrong HTTP method. No CORS/browser application is configured in this lab.

## 10. Enable Amazon Bedrock generation

First choose a model in the **same region** from the Bedrock catalog. Confirm it supports the Converse API and **direct regional on-demand inference**. Test it in the Bedrock playground with your authorized account identity before switching the Lambda mode; this test itself may incur inference charges.

This template intentionally supports a direct regional foundation-model ID, not an inference-profile ID or ARN. Some models require inference profiles or other deployment modes. If you select one, you must adapt the model identifier and IAM resources to include the profile and permitted underlying model resources; do not fix AccessDenied by granting all Bedrock resources blindly.

Inspect model options if useful:

```powershell
aws bedrock list-foundation-models --region $AwsRegion --profile ai-lab --query "modelSummaries[].{Id:modelId,Name:modelName,Inference:inferenceTypesSupported}" --output table
```

Catalog listing alone does not prove account access or Converse compatibility. Current access may involve automatic enablement, provider prerequisites or Marketplace entitlements. Have an authorized administrator handle first-time setup; the Lambda role should remain scoped to runtime invocation. Follow [model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) and [model availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models.html), rather than relying on older instructions about a universal “Enable model access” button.

Enter the supported direct regional model ID you verified:

```powershell
$ModelId = Read-Host "Enter the direct regional Bedrock model ID verified in your account"
```

Redeploy using explicit parameters, retaining the review step:

```powershell
sam deploy --stack-name $StackName --region $AwsRegion --profile ai-lab --parameter-overrides "Mode=bedrock" "ModelId=$ModelId" --confirm-changeset
```

The successful earlier guided deployment supplies the saved packaging/configuration settings. Read the change set and confirm. Retest with invoke.py. Expected: mode bedrock and a model-generated answer based on retrieved evidence. The exact wording is not fixed. Verify the cited source actually supports the answer; returned source IDs are retrieved evidence, not automatic verification of every generated claim.

To return to demo mode:

```powershell
sam deploy --stack-name $StackName --region $AwsRegion --profile ai-lab --parameter-overrides "Mode=demo" "ModelId=$ModelId" --confirm-changeset
```

For application code changes, rerun prepare.py and sam build before deploying. Editing source without rebuilding will deploy an older artifact.

## 11. Request sequence and time limits

```mermaid
sequenceDiagram
    actor User
    participant Client as invoke.py
    participant API as API Gateway
    participant Lambda
    participant S3
    participant Bedrock
    User->>Client: Question
    Client->>Client: Sign with AWS SigV4
    Client->>API: POST /lab/ask
    API->>API: Check caller IAM permission
    API->>Lambda: REST proxy event
    Lambda->>Lambda: Validate JSON and question
    Lambda->>S3: Read five fixed document keys
    S3-->>Lambda: Policy text
    Lambda->>Lambda: Chunk and retrieve top evidence
    alt Demo mode
        Lambda->>Lambda: Return source excerpts
    else Bedrock mode and evidence exists
        Lambda->>Bedrock: Converse via ChatBedrockConverse
        Bedrock-->>Lambda: Generated response
    else No evidence
        Lambda->>Lambda: Return insufficient evidence
    end
    Lambda-->>API: Status code, headers and JSON body
    API-->>Client: HTTP response
    Client-->>User: Display result
```

This is a Regional **REST API**, not an HTTP API. REST API integrations normally have a 29-second timeout; applicable quota increases are a separate configuration and are not used here. HTTP APIs have different limits. This function has a 28-second timeout, and Bedrock has a 10-second read timeout with no SDK retry. Before generation, the handler checks that at least 14 seconds remain in the Lambda invocation.

These controls reduce risk but do not guarantee every cold start or model response fits the API deadline. A timed-out API request may not imply the underlying work stopped immediately. Avoid blind retries of future write operations. Long jobs should return a job ID and run asynchronously rather than keep a synchronous API connection waiting. See [API Gateway quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/limits.html) and [HTTP API quotas](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html).

## 12. Observe, debug and test

Read recent Lambda logs:

```powershell
aws logs tail "/aws/lambda/$FunctionName" --since 10m --region $AwsRegion --profile ai-lab
```

The template retains function logs for seven days. Application logs contain request IDs, elapsed times and exception class names, not raw prompts or document content. A 503 intentionally does not expose upstream error details. Investigate configuration, IAM, model access and AWS metrics with the request ID. This example does not configure API access logs, alarms or distributed tracing.

| Symptom | Check |
|---|---|
| 403 or Missing Authentication Token | Correct URL/stage/POST route, SigV4 region, profile login and caller invoke policy |
| 503 in demo mode | Five S3 keys exist, correct UTF-8, file limits, Lambda role and bucket policy |
| 503 only in Bedrock mode | ModelId configured, same-region availability, Converse support, account entitlement and model ARN policy |
| AccessDenied despite a model policy | SCPs, permission boundaries, endpoint policies or first-time provider requirements |
| API timeout or Lambda timeout | Cold start, model latency, S3 latency and package/import time; use asynchronous design for slow jobs |
| Import/native library error | Rebuild in Linux container; do not upload Windows wheels |
| Throttling | Lab route is limited to approximately one request/sec with burst two; account/model quotas also apply |
| Different answers on repeated runs | Generation remains model-dependent even at temperature zero |
| Model source doesn't answer question | Retrieval relevance is not answer correctness; test hard negatives |
| Stack deletion leaves a bucket | Intentional retention; follow cleanup below |

Run offline tests from aws_lab:

```powershell
..\.venv\Scripts\python.exe -m unittest discover -s . -p test_app.py -v
```

They mock AWS calls and do not prove cloud IAM or deployment correctness. A local SAM invocation requires actual S3 access through credentials unless you replace that boundary; it is not an entirely offline demo.

## 13. Costs and cleanup

Charges can include API requests, Lambda duration, S3 storage/reads, logs, build artifact storage and Bedrock input/output tokens. Bedrock rates vary by model and usage mode; no fixed monthly estimate is assumed here. Check [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/), [Lambda pricing](https://aws.amazon.com/lambda/pricing/) and [API Gateway pricing](https://aws.amazon.com/api-gateway/pricing/) for your region and workload. AWS Budgets alerts help monitor spending but are not a guaranteed immediate spending cap. API throttling is also not a hard cost cap.

Before cleanup, save the exact DocumentBucket output and verify the account/region. Delete the stack using the confirmation prompts:

```powershell
sam delete --stack-name $StackName --region $AwsRegion --profile ai-lab
```

The document bucket is retained. If you want to remove the fictional files, first list the exact retained bucket:

```powershell
aws s3 ls "s3://$DocumentBucket/documents/" --region $AwsRegion --profile ai-lab
```

Preview the removal:

```powershell
aws s3 rm "s3://$DocumentBucket/documents/" --recursive --dryrun --region $AwsRegion --profile ai-lab
```

Only after confirming these are the disposable training files, execute:

```powershell
aws s3 rm "s3://$DocumentBucket/documents/" --recursive --region $AwsRegion --profile ai-lab
```

Remove the now-empty dedicated bucket:

```powershell
aws s3 rb "s3://$DocumentBucket" --region $AwsRegion --profile ai-lab
```

Do not add `--force` or delete a shared SAM artifact bucket wholesale. Check for remaining stack artifacts and any unrelated logging or Bedrock resources you created manually. This template does not provision paid model capacity or a persistent model endpoint.

## 14. Understand the wider AWS AI stack

| Service/concept | When you might use it next | Included here? |
|---|---|---|
| Bedrock foundation models | Managed text generation without hosting weights | Yes, optional generation |
| Bedrock Knowledge Bases | Managed retrieval/ingestion integration | No |
| Bedrock Guardrails | Additional configured content/safety controls | No |
| Bedrock Agents | AWS-managed agent orchestration | No; separate from LangChain/LangGraph |
| SageMaker AI | Custom ML training, tuning and model hosting workflows | No |
| Textract | Extract text/tables/forms from document images | No |
| Comprehend | Managed NLP tasks such as entity/sentiment analysis | No |
| SQS and workers | Queue long jobs and decouple HTTP request latency | No |
| Step Functions | Explicit AWS workflow orchestration | No |

Do not add every service merely to match a JD. Start with a requirement: scanned documents suggest OCR; millions of chunks suggest a persistent search/index solution; long-running work suggests asynchronous execution.

### How would you host the LangGraph approval example?

The local SQLite checkpoint in `.agent-data` cannot serve as shared durable state across Lambda instances. Lambda `/tmp` is temporary and instance-local. A production design needs a supported persistent checkpointer accessible to every worker, authenticated ownership of thread IDs, reviewer authorization, concurrency control and idempotent actions.

```mermaid
flowchart LR
    Client[Authenticated client] --> API[Submit or resume API]
    API --> Queue[Job queue]
    Queue --> Worker[LangGraph worker]
    Worker <--> Store[(Durable supported checkpoint database)]
    Worker --> Approval[Persist pending approval]
    Reviewer[Authorized reviewer] --> API
    Worker --> Effects[Idempotent business actions]
    Client --> Status[Status API]
    Status --> Store
```

This second architecture is a design exercise, not provisioned by the supplied template. Do not keep a Lambda invocation waiting for a human to approve. Save state, return a pending status, and resume a later worker run after an authorized decision.

## 15. Interview practice

1. Deploy demo mode and explain each service from a successful request.
2. Identify the caller's IAM permissions versus the Lambda role's permissions.
3. Upload an edited fictional leave policy and observe the next request. Explain why this version has no cache staleness but repeats S3 reads and indexing work.
4. Ask a question outside the documents. Confirm no evidence means no generation call.
5. Enable Bedrock and compare a supported question with the maternity-leave hard negative.
6. Explain how cold starts, token limits and API deadlines influence the design.
7. Describe the production gaps: document ACLs, corpus scaling, model evaluation, alarms, concurrency, release/rollback and per-user quotas.
8. Explain why moving the local SQLite file to `/tmp` would not provide durable shared agent state.
9. Review logs using a request ID without exposing prompts or secrets.
10. Delete the stack and explicitly account for retained resources.

Use this interview outline: “The API authenticates the caller, Lambda loads a small private S3 corpus and runs a LangChain retrieval chain, and Bedrock generates from the evidence. I tested demo and model modes separately. For scale I would separate ingestion from queries, add permission-aware persistent retrieval and evaluate answer quality. Long-running agents would use queued workers and durable checkpoints.” Only claim the stages you actually deployed and tested.

## References

- [AWS SAM IAM API example](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-controlling-access-to-apis-permissions.html)
- [Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)
- [Bedrock models and availability](https://docs.aws.amazon.com/bedrock/latest/userguide/models.html)
- [LangChain AWS integration source and examples](https://github.com/langchain-ai/langchain-aws)
- [Lambda deployment packages](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)

Service requirements and model availability change; verify the official references when deploying. The code and template are intended to make each boundary inspectable rather than hide infrastructure behind a one-click promise.
