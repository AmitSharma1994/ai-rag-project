# Validation record

## AWS example — 16 October 2026

Added an AWS SAM template, Lambda handler, S3 retrieval, optional Bedrock generation, signed client and deployment guide. Seven offline cloud tests and all 19 existing tests passed. The infrastructure template passed cfn-lint and package dependencies passed pip check. No AWS deployment or model inference was performed. See [aws_lab/VALIDATION.md](aws_lab/VALIDATION.md) for details.

## Agent extension — 15 October 2026

- All 19 tests passed in the project environment: the original 10 plus 9 agent test methods.
- Actual LangChain create_agent and LangGraph StateGraph execution was tested with a scripted chat-model test double. No LLM inference is implied by those results.
- Verified persisted approval across closed/reopened checkpoint connections, rejection, thread isolation, repeated resume, invalid decisions, duplicate starts, invalid tool arguments, unknown tools, model/tool limits and idempotency conflicts.
- Simulated a crash after the ticket transaction committed but before the graph completed. Retrying from its checkpoint completed with exactly one ticket row.
- Manually started a graph in one Python process and resumed it in another using thread verify-approval. The local training ticket was created successfully; no external service was contacted for this action.
- Fixed explicit closure of ticket database connections after Windows testing exposed open file handles.
- Installed direct versions: LangChain 1.4.6, LangGraph 1.2.15, SQLite checkpointer 3.1.2 and LangChain Ollama 1.1.0. requirements-agents-lock.txt records the installed environment snapshot.
- Live Ollama tool calling, cloud deployment, multi-user concurrency, authentication and load tests were not performed.

## Original baseline — 14 October 2026

Checked on 14 October 2026 using Python 3.12 on this Windows machine.

- Ten automated checks passed: seven core checks and three API checks.
- Core checks cover source retrieval, unrelated-query abstention, empty corpus, chunk boundaries, blank input, arithmetic and rejection of executable expressions.
- API checks cover health, retrieved evidence, calculator results and invalid requests using the FastAPI test client.
- The 20 supplied synthetic retrieval cases passed: 17 expected-source matches within the top three and 3 unrelated-question abstentions. These are teaching checks, not a production accuracy claim.
- SQL runner returned the six seeded rows. Python reference exercises produced the documented example results.
- The 24 question cards loaded successfully.
- Optional API dependencies were installed in the project's .venv. Tested direct versions: FastAPI 0.143.0, Uvicorn 0.54.0 and httpx 0.28.1. The test client emitted a dependency deprecation warning but all checks passed.
- Neural embedding downloads and actual Ollama generation were not run. These optional modes need the documented installation/model setup and further validation on your machine.
- No cloud service was deployed and no API server was left running.

Run all checks again:

```powershell
cd D:\codexWS\ai-interview-lab
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
python lab.py evaluate
```
