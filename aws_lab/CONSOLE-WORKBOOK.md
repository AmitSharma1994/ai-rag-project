# My AWS console deployment record

Use fictional data for the learning exercises. Record identifiers and observed results, not secret keys or session tokens.

## Resource identifiers

| Setting | My value |
|---|---|
| AWS account ID | |
| AWS region | |
| Signed-in role / permission set | |
| Local CLI profile | |
| Direct regional Bedrock model ID | |
| Converse playground or API verification | |
| S3 document/artifact bucket | |
| Execution role ARN | |
| Lambda function name | ai-interview-manual-ask |
| Lambda handler | app.handler |
| API ID | |
| API invoke URL ending in /lab/ask | |
| Caller execute-api ARN | |
| Lambda log group | /aws/lambda/ai-interview-manual-ask |
| API access-log group | |
| Existing API Gateway logging role preserved? | |
| Deployed package version/date | |

## Verification evidence

| Test | Expected | Observed | Request ID |
|---|---|---|---|
| Lambda test, demo mode | 200, evidence includes 24 days | | |
| Signed API request, demo | 200, evidence | | |
| Unsigned API request | Rejected before handler | | |
| Blank question | HTTP 400 | | |
| Lambda test, Bedrock | 200, generated grounded answer | | |
| Signed API request, Bedrock | 200, mode bedrock | | |
| Unrelated question | Insufficient evidence | | |
| Maternity-leave hard negative | No invented entitlement | | |
| Temporarily renamed document | HTTP 503, logged error type | | |
| Restored document | HTTP 200 again | | |
| Published-version rollback | Previous version behaves as expected | | |

## Interview notes

- Why API caller permissions differ from the Lambda role:
- What S3 stores and what it does not do:
- Where LangChain runs and where the model runs:
- What a cold start adds to latency:
- Which failure produced an application 503 but not a Lambda Errors metric:
- Which resource changes must be added to infrastructure code:
- What I would change for a million documents:
- What I would change for a long-running agent needing approval:

## Cleanup inventory

- [ ] Manual API and stages
- [ ] Manual function, versions and aliases
- [ ] Dedicated Lambda role and custom policies
- [ ] Dedicated document/artifact bucket and any versions
- [ ] Dedicated log groups and alarms
- [ ] Dedicated notification resources, if created
- [ ] Caller permissions referencing deleted API
- [ ] CloudFormation comparison stack and retained resources
- [ ] Shared account-level logging configuration was preserved
