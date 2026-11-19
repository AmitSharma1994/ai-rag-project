# AWS example validation — 16 October 2026

## Console-first guide additions — 17 October 2026

- Added AWS-CONSOLE-FIRST.md, CONSOLE-WORKBOOK.md, four IAM/S3 policy JSON files and package_console.py.
- All four policy files parsed as JSON; their placeholders still require real account/resource values and IAM permission verification.
- Checked local Markdown links and balanced code fences.
- Tested the packaging helper with synthetic temporary files: root-level code layout and ZIP integrity passed; a Windows .pyd file was rejected.
- Did not perform a real Linux dependency build, create a deployable ZIP from actual dependencies, render Mermaid diagrams, or operate the AWS console.
- The guide distinguishes baseline-template parity from manual monitoring/alias extensions and does not claim those extensions are already automated.

## Completed locally

- Seven offline cloud-handler tests passed: S3-to-LangChain excerpts, input validation, error redaction, missing-evidence bypass, remaining-time check, mocked Bedrock response conversion and oversized-document rejection.
- All 19 existing baseline/API/agent tests passed after installing the cloud dependencies.
- cfn-lint 1.57.2 validated the SAM template for us-east-1 successfully, with exit code 0 and no findings. Validation caught an endpoint configuration schema error, which was corrected to an object with Type: REGIONAL.
- pip check found no broken requirements.
- prepare.py staged exactly app.py, lab.py and requirements.txt for packaging.
- Cloud runtime packages installed locally: langchain-aws 1.9.0, langchain-core 1.6.10 and boto3 1.43.114.
- Installing the AWS tooling selected pydantic 2.13.5 in the shared local environment; all existing tests still passed. The earlier agent environment snapshot remains a record of its prior tested environment.

## Not performed

- No AWS credentials or account resources were inspected.
- No CloudFormation stack, IAM role, bucket, Lambda function or API was created.
- No live S3 reads, signed API request or Bedrock inference was executed.
- SAM CLI was not installed at inspection time. A Linux container build and deployed package-size check were not performed.
- IAM behavior, model entitlement/availability, cold starts, end-to-end cloud latency and deployed rollback/cleanup still need verification by following README.md.
- Mermaid diagram rendering was not tested.

The offline tests mock AWS boundaries. Template validation checks structure and available resource rules; it does not prove the deployment role has sufficient permissions or that the selected model is accessible.
