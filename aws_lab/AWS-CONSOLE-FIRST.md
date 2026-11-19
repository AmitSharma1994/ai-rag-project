# AWS console first: build, operate, then reproduce with CloudFormation

Your learning order is: **create each resource manually → understand permissions and request flow → run real Bedrock inference → practise failures and recovery → recreate the baseline through CloudFormation**.

This guide uses the existing cloud application. It does not create resources on your behalf. You will work in the AWS console; local commands are needed only to package Python dependencies and sign an API test request. Building a ZIP with SAM is not an infrastructure deployment.

The AWS services are production services, and the exercises include production engineering practices. The application is still a small, single-corpus retrieval service. The final section identifies the changes required for production scale and multi-user use; creating resources alone does not make the application production-ready.

## 1. What you are building

```mermaid
flowchart LR
    User[Authorized caller] -->|Signed POST request| API[Regional REST API: POST /ask]
    API -->|AWS_IAM and Lambda permission| Function[Lambda: app.handler]
    Function -->|GetObject only| S3[(Private S3 bucket: documents)]
    S3 --> Retrieve[Lexical retrieval through lab.py]
    Retrieve --> Chain[LangChain chain in Lambda]
    Chain -->|Converse API| Model[Managed model in Amazon Bedrock]
    Model --> Answer[Answer and evidence IDs]
    Answer --> User
    Function -.-> Logs[CloudWatch function logs]
    API -.-> AccessLogs[Optional API access logs]
    Logs -.-> Monitor[Metrics and alarms]
```

**Lambda runs the Python application. Bedrock runs the model. S3 stores documents. LangChain connects the retrieval and generation steps.** The AWS application does not currently use a vector database, an agent tool loop or the LangGraph approval service.

Complete one phase and verify it before proceeding. Use [CONSOLE-WORKBOOK.md](CONSOLE-WORKBOOK.md) to record your identifiers and test results.

## 2. Resource plan and creation order

Use these names so the supplied policies and instructions align. A bucket name must be globally unique; substitute your own account/region/suffix.

| Order | Console service | Resource | Example name |
|---|---|---|---|
| 1 | Bedrock | Verify one directly invocable regional foundation model | Record the actual model ID |
| 2 | S3 | General purpose bucket with documents and artifacts prefixes | ai-interview-manual-ACCOUNT-REGION-SUFFIX |
| 3 | CloudWatch | Lambda log group | /aws/lambda/ai-interview-manual-ask |
| 4 | IAM | Lambda execution role | ai-interview-manual-lambda-role |
| 5 | Lambda | Python ZIP function | ai-interview-manual-ask |
| 6 | API Gateway | Regional REST API, /ask POST, lab stage | ai-interview-manual-api |
| 7 | IAM / Identity Center | Caller permission for the exact API route | Add to your approved caller identity |
| 8 | CloudWatch / API Gateway | Access logs and alarms | ai-interview-manual-* |

This guide assumes a standard commercial AWS partition (`arn:aws`). For GovCloud or China, use the correct partition and service availability. Choose one region for the bucket, Lambda, API and regional model. IAM roles are account-level resources rather than region-specific ones.

Before starting, verify the account and signed-in role in the console. Use your approved SSO/role credentials. The person creating resources needs deployment permissions, including the ability to pass the execution role to Lambda; the limited runtime policy below is not a deployment-administrator policy.

## 3. Verify the Bedrock model

1. Open **Amazon Bedrock** in your chosen region.
2. Open the **model catalog** and select a model that supports the **Converse API** and **direct regional on-demand inference**.
3. Review any account/provider access requirements and complete them through your authorized account identity.
4. Open the relevant text/chat playground and run a small question. Record the selected model ID, region and observed response in the workbook.
5. Verify the playground is not silently using an inference profile when you intend to use a direct regional model ID. Confirm the model's supported inference mode in its details/documentation.

The existing template and sample policy support a direct regional foundation-model ARN:

```text
arn:aws:bedrock:REGION::foundation-model/MODEL_ID
```

The empty account segment is intentional for a foundation model. If a selected model requires an inference profile, do not paste that profile ID into this policy and expect it to work. Profile-based invocation needs the profile and permitted underlying model resources authorized. For the first exercise, choose a compatible direct regional model; profile-based inference is a separate extension.

Access is not governed by one universal legacy “enable model” button. Some provider/account prerequisites still apply. Use the current [Bedrock model-access guidance](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) and [model availability/compatibility information](https://docs.aws.amazon.com/bedrock/latest/userguide/models.html).

**Checkpoint:** you know the exact region and directly invocable model ID. A successful playground request proves that identity's access, not automatically the Lambda role's access.

## 4. Create and populate S3 through the console

1. Open **S3 → Buckets → Create bucket**.
2. Choose a **general purpose** bucket in your selected region.
3. Enter a unique name and record it. Do not paste the illustrative ACCOUNT/REGION/SUFFIX text unchanged.
4. Keep **Object Ownership: Bucket owner enforced**, with ACLs disabled.
5. Keep **Block all public access** enabled.
6. Choose **SSE-S3** default encryption for parity with the existing template.
7. Leave versioning disabled for the baseline. You will practise versioning separately later; enabling it changes cleanup and retention behavior.
8. Create the bucket.

Inside the bucket, create a folder/prefix named `documents`. Open it and upload these five files from `D:\codexWS\ai-interview-lab\data`:

```text
documents/leave.txt
documents/travel.txt
documents/security.txt
documents/remote.txt
documents/learning.txt
```

Each must be UTF-8 and no larger than 128 KiB. The application loads exactly these names. Uploading a new filename alone does not add it to the application.

Open **Permissions → Bucket policy → Edit**. Copy [s3-tls.template.json](policies/s3-tls.template.json), replace both `REPLACE_BUCKET_NAME` values with the actual bucket name, and save. It denies non-TLS requests; it does not grant public access.

Later, create a separate `artifacts` prefix in this same dedicated learning bucket for the Lambda ZIP. The Lambda role will read only `documents/*`, not deployment artifacts.

**Checkpoint:** all five object keys exist, the bucket is private, and the TLS-deny policy is saved.

## 5. Create the log group before granting logging permissions

1. Open **CloudWatch → Logs → Log groups → Create log group**.
2. Name it exactly `/aws/lambda/ai-interview-manual-ask`.
3. Set retention to **7 days**.
4. Leave the default log class/encryption settings for this baseline and create it.

The execution role below can create streams and write events in this group but cannot create arbitrary log groups. Creating this group first makes that scope practical. If you choose another function name, change the log-group name and policy ARN together.

## 6. Create the Lambda execution role

1. Open **IAM → Roles → Create role**.
2. Trusted entity type: **AWS service**. Service/use case: **Lambda**.
3. Continue through the permissions screen without attaching AdministratorAccess or broad S3/Bedrock managed access. You will add a scoped inline policy next.
4. Name the role `ai-interview-manual-lambda-role` and create it.
5. Under **Trust relationships**, verify it matches [lambda-trust.json](policies/lambda-trust.json): the trusted principal is `lambda.amazonaws.com` and the action is `sts:AssumeRole`.
6. Under **Permissions → Add permissions → Create inline policy → JSON**, paste [lambda-runtime.template.json](policies/lambda-runtime.template.json).
7. Replace every placeholder: bucket, region, 12-digit account ID and verified model ID.
8. Review the policy and save it as `ai-interview-manual-runtime`.

The policy grants three capabilities:

| Capability | Scope |
|---|---|
| Read objects | Your bucket's documents prefix |
| Invoke model | One selected regional foundation model |
| Write logs | Streams in your one pre-created Lambda log group |

No S3 writes, Marketplace subscriptions or user-credential secrets are needed by this function. IAM role credentials are provided to the SDK by Lambda. Do not set `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` in the function environment.

**Checkpoint:** record the role ARN and confirm the placeholder strings are gone. The IAM console's policy validator can detect syntax problems; actual permission behavior still requires testing.

## 7. Build a deployable Python ZIP locally

The Lambda console editor cannot install LangChain and its native dependencies just by pasting `app.py`. You need an archive with the code and Linux-compatible dependencies at the ZIP root.

Install the AWS SAM CLI if unavailable and start Docker Desktop with Linux containers. See [SAM installation](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html). SAM is used only as a build tool in this phase; **do not run sam deploy**.

Run each command separately in PowerShell:

```powershell
cd D:\codexWS\ai-interview-lab\aws_lab
```

```powershell
..\.venv\Scripts\python.exe prepare.py
```

```powershell
sam build --use-container --template-file template.yaml
```

```powershell
..\.venv\Scripts\python.exe package_console.py
```

The generated file is:

```text
D:\codexWS\ai-interview-lab\aws_lab\build\manual-lambda.zip
```

The helper checks for required modules, rejects Windows `.pyd` dependencies, verifies the ZIP and reports its sizes. It does not prove every bundled library is Lambda-compatible; the Linux build and invocation tests are still essential. The source `.venv` is never zipped.

Upload the ZIP using **S3 → your bucket → artifacts → Upload**. Record its S3 URI, for example:

```text
s3://YOUR_ACTUAL_BUCKET/artifacts/manual-lambda.zip
```

Using S3 also handles archives too large for direct console upload. AWS documents the ZIP upload and uncompressed package constraints in [Python Lambda packaging](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html).

**Checkpoint:** your bucket has five policy documents and a separate deployment artifact. The build created no AWS infrastructure.

## 8. Create and configure Lambda manually

1. Open **Lambda → Functions → Create function**. Some console/documentation versions may label this an event function.
2. Choose **Author from scratch**.
3. Function name: `ai-interview-manual-ask`.
4. Runtime: **Python 3.12**.
5. Architecture: **x86_64**, matching the build.
6. Expand execution-role settings and select **Use an existing role → ai-interview-manual-lambda-role**.
7. Create the function.
8. In the Code section, choose **Upload from → Amazon S3 location** and paste the ZIP's S3 URI. Wait for the update to finish.
9. Under **Runtime settings → Edit**, set **Handler: app.handler**.
10. Under **Configuration → General configuration → Edit**, set memory **1024 MB**, timeout **28 seconds**. Keep default ephemeral storage for these small documents.
11. Under **Configuration → Environment variables**, add the following values.

| Variable | Initial value |
|---|---|
| DOCUMENT_BUCKET | Your exact bucket name, without s3:// or a path |
| MODE | demo |
| MODEL_ID | Your verified direct regional model ID |
| LANGSMITH_TRACING | false |
| LANGCHAIN_TRACING_V2 | false |

Keep Lambda outside a customer VPC for this first deployment. Selecting a public subnet does not automatically give a VPC-attached Lambda internet access. A private-network design requires the relevant VPC endpoints or egress configuration and is a separate exercise.

Use demo mode for the first wiring check, then switch to real Bedrock in Phase 11. This isolates infrastructure faults from model-access faults.

## 9. Test Lambda before introducing API Gateway

1. Open the Lambda **Test** tab and create a private test event named `annual-leave-demo`.
2. Copy the contents of [event.json](event.json). It is an API Gateway **REST proxy** event:

```json
{
  "httpMethod": "POST",
  "path": "/ask",
  "body": "{\"question\":\"How many annual leave days are available?\"}",
  "isBase64Encoded": false
}
```

3. Save and invoke it.
4. Inspect the returned **statusCode**, not only the console's invocation-success banner.
5. Expect statusCode 200, mode demo, answer text containing 24 days, and source leave.txt:1.
6. Open the function's monitoring/log link and locate the request ID in the pre-created log group.

The returned `body` is a JSON string, so it appears escaped in the Lambda test result. API Gateway later turns the wrapper into an HTTP response.

**Important:** the handler catches many failures and returns statusCode 503. Lambda can report a technically successful invocation because no unhandled exception escaped, while your application request failed. This distinction matters when configuring alarms.

If the test fails, check the exact S3 keys, handler name, environment variables, dependency package and execution role. Do not create the API until this direct test works.

## 10. Create the REST API and secure it

### Create API and Lambda integration

1. Open **API Gateway → Create API**.
2. Choose **REST API → Build**. Do not choose HTTP API, WebSocket API or REST private API for this guide.
3. Name it `ai-interview-manual-api`; endpoint type **Regional**.
4. Create the API and select its root resource `/`.
5. Choose **Create resource**, resource name/path `ask`, creating `/ask`.
6. Select `/ask`, then **Create method → POST**.
7. Integration type: **Lambda function**. Enable **Lambda proxy integration**.
8. Select your region and `ai-interview-manual-ask`.
9. Save and accept the console's request to grant API Gateway permission to invoke that specific Lambda function.

This grant belongs to Lambda's resource-based policy. It is different from the execution role. Under Lambda **Configuration → Permissions**, verify a statement trusts `apigateway.amazonaws.com` with an API source-ARN condition. Do not remove the source restriction or grant invocation to every principal.

### Require IAM authorization before deployment

1. On **POST /ask → Method request → Edit**, choose **Authorization: AWS_IAM** and save.
2. Leave API key required off. API keys/usage plans are not a replacement for caller authentication.
3. Confirm Lambda proxy integration is still enabled and no custom mapping template changes the event shape.
4. Choose **Deploy API → New stage**, name `lab`.
5. Record the stage invoke URL and append `/ask`.

Example shape:

```text
https://API_ID.execute-api.REGION.amazonaws.com/lab/ask
```

The event path delivered by this REST proxy route is `/ask`; the stage appears separately in the request context. The handler expects the REST proxy format, not HTTP API payload v2.

Open stage settings and set a lab throttle of **1 request/second, burst 2**. This matches the existing template and makes throttling observable. It is a teaching setting, not a production capacity recommendation. Redeploy method/integration changes to the `lab` stage; stage-setting changes are managed separately by the console.

### Grant the caller permission

Use [api-caller.template.json](policies/api-caller.template.json) with your actual region, account and API ID. The resulting resource must end in:

```text
API_ID/lab/POST/ask
```

Attach it to the actual calling identity through your authorized IAM process. For IAM Identity Center, update the relevant permission set and provision it to the account; do not directly edit generated AWSReservedSSO roles. For an assumed IAM role, update that role's appropriate policy.

Allow permission can still be limited by SCPs, permission boundaries and other applicable denies. Keep the caller permission separate from the Lambda runtime role.

## 11. Verify the deployed API, then turn on Bedrock

The API Gateway console's built-in method test is useful for integration debugging, but it does not prove a real caller's signed invoke permissions. Use the supplied signed client for the deployed test.

Ensure your AWS CLI profile is logged in, using your existing profile or:

```powershell
aws sso login --profile ai-lab
```

From the aws_lab directory, install client dependencies if not already present:

```powershell
..\.venv\Scripts\python.exe -m pip install -r src/requirements.txt
```

Enter your actual API URL and region in this command:

```powershell
..\.venv\Scripts\python.exe invoke.py --url "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/lab/ask" --region YOUR_REGION --profile ai-lab --question "How many annual leave days are available?"
```

Expected: HTTP 200 with mode demo. The client obtains credentials from the profile and signs with SigV4; it does not require hard-coded access keys. An unsigned POST should be rejected. Merely opening the URL in a browser also uses the wrong method, so that alone is not a precise authentication test.

Now go to Lambda **Configuration → Environment variables**, change **MODE** to **bedrock**, and save. Repeat the direct Lambda test, then the signed API request. Expect mode bedrock and a model-generated answer referencing the retrieved policy. A playground success does not replace this execution-role test.

If invocation fails only in Bedrock mode, check the exact model ID, regional compatibility, role permission, provider prerequisites, and whether the model actually requires an inference profile. The handler returns a generic 503 and logs only the exception type, not detailed provider errors or prompts. Use Bedrock model/account configuration and the request IDs to investigate; don't expose raw sensitive exception messages to callers.

**Checkpoint:** record both demo and Bedrock results separately. You have now exercised the full deployed LangChain service with a managed model.

## 12. Operate it: access logs and alarms

These console exercises go beyond the current baseline SAM template. Record them as additions that must be represented in infrastructure code before you call the two environments equivalent.

### API Gateway access logs

1. Create a CloudWatch log group such as `/aws/apigateway/ai-interview-manual-api`, retention 7 days.
2. Inspect API Gateway's regional account/settings CloudWatch logging role. **If an existing shared role is configured, preserve it.** Changing that setting can affect other REST APIs in the region.
3. If no role exists and you are authorized to configure it, create an IAM role with trusted service `apigateway.amazonaws.com`, attach `AmazonAPIGatewayPushToCloudWatchLogs`, and set its ARN in API Gateway's regional CloudWatch logging setting.
4. Open your API's **Stages → lab → Logs and tracing / Logging**, enable custom access logging, and supply the new log-group ARN.
5. Use an access-log format with metadata only, for example:

```json
{"requestId":"$context.requestId","extendedRequestId":"$context.extendedRequestId","status":"$context.status","method":"$context.httpMethod","resource":"$context.resourcePath","responseLength":"$context.responseLength"}
```

6. Keep request/response body data tracing disabled. If using execution logging, start at ERROR level.
7. Send a signed request and confirm the access event arrives.

Follow [REST API CloudWatch logging](https://docs.aws.amazon.com/apigateway/latest/developerguide/set-up-logging.html) for the current console layout and account-level prerequisites.

### Create operational alarms

Open **CloudWatch → Alarms → Create alarm → Select metric**. Use the correct API/stage or function dimensions. These are initial practice thresholds; tune them to measured traffic and service objectives.

| Alarm | Metric / statistic | Practice threshold | Why |
|---|---|---|---|
| API server errors | AWS/ApiGateway, 5XXError, Sum | At least 1 in 5 minutes | Includes handler-returned HTTP 503s |
| Lambda runtime failures | AWS/Lambda, Errors, Sum | At least 1 in 5 minutes | Unhandled failures and runtime timeouts |
| Lambda throttles | AWS/Lambda, Throttles, Sum | At least 1 in 5 minutes | Concurrency capacity is insufficient |
| Slow function | AWS/Lambda, Duration, p95 | Above 20000 ms in 5 minutes | Approaching synchronous request limits |

Choose one evaluation period for the exercise and treat missing data as not breaching. Low sample counts affect percentile usefulness; inspect sample counts and latency distributions rather than trusting p95 from one call. If you want notifications, configure a dedicated SNS topic and confirm the email subscription yourself; an alarm without a notification action is still visible in CloudWatch.

The application returns many errors as HTTP responses. Therefore, an API 5XX alarm is necessary alongside Lambda Errors. This is a useful interview demonstration of application health versus invocation health.

## 13. Practise failure, recovery and rollback

Use only your dedicated training environment for these exercises.

### A. Missing source document

Temporarily rename `documents/leave.txt` in the S3 console, call the API, and observe HTTP 503 plus the recorded error type. Restore the exact name and confirm recovery. The application fetches all five files per request, so a missing file can fail even a question about another document. Explain why a production ingestion/index pipeline should handle updates differently.

### B. Unsupported question

Ask about photosynthesis and then maternity leave. The first should find no evidence. The second can retrieve related leave text without containing the answer. In real-model mode, assess whether it abstains correctly. Record incorrect behavior as an evaluation failure; do not redefine it as success because the cloud call worked.

### C. Versioned Lambda release

1. After verifying a working real-model configuration, choose **Actions → Publish new version** with a description.
2. Create an alias named `live` pointing to that version.
3. For an alias-based deployment, update the API integration to the qualified Lambda alias ARN, accept/add the correctly scoped API Gateway invoke permission for the alias, and redeploy the API stage.
4. Change code/configuration on `$LATEST`, publish another version, test it directly, then move the alias.
5. Practise rollback by pointing `live` back to the previous version.

Changing an alias only affects traffic that targets that alias. If API Gateway still targets the unqualified function, moving `live` will not roll back its traffic. Published function versions capture code and configuration, but **do not snapshot S3 documents, IAM policies or Bedrock model behavior**. Production releases need a policy for those dependencies too.

The existing SAM template does not create an alias or deployment preference. Record this as a deliberate extension, not an already automated feature.

### D. Source versioning

Optionally enable S3 versioning and upload an edited policy. Observe that the current handler reads the latest version because it does not pass VersionId. Restoring a prior version requires making its content current again. A production immutable document/index release would store and use a specific version or manifest. If you enable versioning, cleanup must remove old versions and delete markers as well.

## 14. From manual resources to CloudFormation

SAM templates are CloudFormation templates with an `AWS::Serverless-2016-10-31` transform. CloudFormation expands the shorthand into the actual resources. You can use the **CloudFormation console** to create the stack from a packaged SAM template.

### First use a separate comparison stack

Do not expect CloudFormation to automatically adopt manually created resources. Deploy a fresh stack such as `ai-interview-cfn` and compare it with your manual system. The supplied template generates new names for its bucket/function, which avoids name collisions. Existing-resource import is a separate workflow with resource-type and template constraints, and is not needed for this learning sequence.

The baseline mapping is:

| Manual item | Existing template definition | Parity notes |
|---|---|---|
| Private document bucket | Documents | New generated name; bucket retained on stack deletion |
| TLS-deny bucket policy | DocumentsPolicy | Equivalent policy behavior |
| Lambda role | Generated from AskFunction Policies | SAM also supplies standard logging permissions; differs from the manually scoped log policy |
| Function | AskFunction | Python 3.12, x86_64, 1024 MB, 28-second timeout |
| Lambda log group | FunctionLogs | Seven-day retention |
| REST API, route, stage | Api and AskFunction.Events.Ask | IAM auth; rate 1/burst 2 |
| API-to-Lambda resource permission | Generated by SAM event | Verify source scope after deployment |
| Access-log group / API logging role | Not in baseline template | Add if retaining the manual hardening exercise |
| CloudWatch alarms / SNS | Not in baseline template | Add before claiming operational parity |
| Published version / live alias | Not in baseline template | Add alias and deployment settings if used |
| Caller identity permission | Outside stack | Update exact route ARN for the new API |
| S3 documents | Uploaded separately | Infrastructure creation does not upload corpus content |

### Package the template for the CloudFormation console

Local `CodeUri: build/app/` cannot be read by CloudFormation running in AWS. Packaging uploads the artifact and replaces that reference with an S3 location.

In PowerShell from the aws_lab directory, rebuild if files changed:

```powershell
..\.venv\Scripts\python.exe prepare.py
```

```powershell
sam build --use-container --template-file template.yaml
```

Set values to your actual deployment region and the existing dedicated manual bucket used for staging artifacts:

```powershell
$AwsRegion = "YOUR_REGION"
$ArtifactBucket = "YOUR_ACTUAL_MANUAL_BUCKET"
```

Authenticate your profile, then package the built template:

```powershell
sam package --template-file .aws-sam/build/template.yaml --s3-bucket $ArtifactBucket --s3-prefix cfn-artifacts --output-template-file packaged.yaml --region $AwsRegion --profile ai-lab
```

This command uploads a deployment artifact. It does not create the service stack. Keep that artifact bucket available while the comparison stack references it, particularly for future updates/rollbacks. For a longer-lived system, use a separate managed artifact bucket rather than coupling releases to the manual lab bucket.

Now use the AWS console:

1. Open **CloudFormation → Create stack → With new resources**.
2. Choose **Upload a template file** and select `aws_lab/packaged.yaml`.
3. Stack name: `ai-interview-cfn`.
4. Parameters: Mode `demo` for the infrastructure check, ModelId your verified direct regional model ID.
5. Add learning/environment tags if desired. Use an approved CloudFormation execution role if your account requires one; otherwise understand that deployment uses your authorized caller context.
6. Review the template/change preview. Acknowledge required IAM creation and transform/macro capability prompts shown by CloudFormation.
7. Submit and watch **Events** until CREATE_COMPLETE. Investigate the first failure if the stack rolls back.
8. Open **Outputs**. Record the new bucket, function, API URL and InvokeArn.
9. Upload the five documents into the **new stack bucket's** documents prefix using S3 console.
10. Grant your caller permission for the **new** InvokeArn and run invoke.py against the **new** URL.
11. Use **Update stack → Use existing template** and change Mode to bedrock; review the change set and execute it.
12. Test again. Compare request results, permissions, runtime settings and metrics with your manual environment.

For later code changes, rebuild, repackage and update the stack using the new packaged template. Do not edit CloudFormation-managed resource settings casually in the service console; put intended changes into the template. Drift detection is useful for supported properties but is not a complete audit of every source object, package or permission outside the stack.

## 15. What production-grade work remains?

The manual exercise gives you practical experience with real infrastructure and operating controls. Before serving real users, design and test these requirements explicitly:

| Area | Current lab | Production work |
|---|---|---|
| Identity | IAM-authorized learning caller | Application identity, tenant isolation and reviewer authorization where relevant |
| Documents | Five fixed text files, loaded per request | Ingestion pipeline, OCR if needed, versioned index, update/deletion reconciliation |
| Retrieval | In-memory lexical scan | Evaluated hybrid/vector retrieval with document permissions |
| Output | Prompted grounding, unverified citations | Representative evaluation, evidence validation and appropriate abstention |
| Latency | Short synchronous request | Measured SLOs, realistic load tests, capacity controls and async jobs when needed |
| Resilience | Bounded SDK calls, generic 503 | Failure classification, safe retries, circuit breaking where justified and recovery drills |
| Releases | Manually uploaded package | CI/CD, immutable artifacts, tested changes, staged release and rollback |
| Operations | Logs and exercise alarms | Dashboards, actionable alert routing, runbooks and ownership |
| Data protection | Private S3 and scoped role | Required encryption/key controls, retention, audit and sensitive-data policies |
| Agents | No cloud LangGraph state | Durable shared checkpointer, queued workers, approval API and idempotent effects |

For a production LangGraph approval flow, a human pause should persist state and return; it must not hold a Lambda invocation open. A worker later resumes the graph after an authenticated decision. The local SQLite file cannot simply be moved to Lambda `/tmp` and treated as shared durable state.

## 16. Cleanup once learning is complete

Use the workbook to identify resources you created. First remove the comparison CloudFormation stack when finished; its document bucket is retained and needs deliberate cleanup. Keep artifact storage until dependent deployments are no longer needed.

For the manually created environment:

1. Delete the dedicated REST API and stages.
2. Delete the dedicated function and its aliases/versions as required by the console.
3. Remove the dedicated runtime role and custom policies once nothing uses them.
4. Empty and delete the dedicated S3 bucket when no stack needs its artifacts. Include versions/delete markers if you enabled versioning.
5. Delete dedicated log groups, alarms and notification resources you created.
6. Remove caller permissions referencing the deleted API.
7. Preserve shared API Gateway account-level logging roles/settings unless you have verified no other API depends on them. If you created the account-level role solely for this exercise, clear the reference before removing the role.

## 17. Interview demonstration checklist

- [ ] Explain the request path without mixing Lambda hosting and model hosting.
- [ ] Show S3 documents, the runtime role and exact resource scopes.
- [ ] Explain the three authorization checks: caller → API, API → Lambda, Lambda → S3/Bedrock.
- [ ] Demonstrate a signed request and an application error with its request ID.
- [ ] Explain why HTTP 503 may not raise Lambda Errors.
- [ ] Demonstrate real-model behavior and one retrieval limitation.
- [ ] Explain the alias rollback and its limits.
- [ ] Compare manually created resources with the CloudFormation stack.
- [ ] Identify production gaps without claiming unimplemented capabilities.

## Official references

- [API Gateway REST console tutorial](https://docs.aws.amazon.com/apigateway/latest/developerguide/getting-started-rest-new-console.html)
- [Lambda and API Gateway integration](https://docs.aws.amazon.com/lambda/latest/dg/services-apigateway-tutorial.html)
- [IAM authorization for API invocation](https://docs.aws.amazon.com/apigateway/latest/developerguide/permissions.html)
- [Python Lambda packaging](https://docs.aws.amazon.com/lambda/latest/dg/python-package.html)
- [REST API logging setup](https://docs.aws.amazon.com/apigateway/latest/developerguide/set-up-logging.html)
- [Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html)
- [Bedrock model and region compatibility](https://docs.aws.amazon.com/bedrock/latest/userguide/models.html)

Console labels can vary. Follow the resource type and configuration values in this guide, and use the official reference if the navigation wording differs.
