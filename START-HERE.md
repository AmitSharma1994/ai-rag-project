# Your 7-day AI Engineer interview lab

Start here. This project turns the JD into a practical learning path for someone new to AI. Budget 3–4 hours daily. The goal is an honest prototype demonstration and clear engineering reasoning, not a claim of senior production AI experience.

After the baseline, continue with the [LangChain and LangGraph extension](agent_lab/README.md) and its [hands-on exercises](agent_lab/PRACTICE.md). It uses the installed `.venv` and includes a no-LLM scripted mode for learning real framework behavior.

## Which lab should you use now?

These are progressive stages of one project:

| Stage | What you learn | Entry point |
|---|---|---|
| 1. Local basics | Retrieval, citations, calculator, Python and SQL | `lab.py` and this guide |
| 2. Agent frameworks | LangChain, LangGraph, tools and local approval checkpoints | [Agent lab](agent_lab/README.md) |
| 3. First AWS deployment | S3, Lambda, API Gateway and Bedrock | [Simple AWS service](aws_lab/README.md) |
| 4. Your current capstone | Agent-selected RAG and analytics, Glue, Athena, async jobs and evaluation | [AWS Agentic RAG](aws_lab/agentic_rag/README.md) |

For your latest reference, use **stage 4**. Run its offline demo, then follow its [console resource guide](aws_lab/agentic_rag/CONSOLE-SETUP.md). Its README includes a seven-session plan and CloudFormation steps; you do not need to deploy stages 3 and 4 together.

## Your first 20 minutes

Open a terminal in this folder and run:

```powershell
cd D:\codexWS\ai-interview-lab
python lab.py ask "How many annual leave days are available?"
python lab.py workflow "calculate: (5000 + 800) * 3"
python lab.py evaluate
python -m unittest discover -s tests -v
```

The first command should retrieve leave.txt and show the fictional allowance of 24 days. The calculator should return 17400. Evaluation writes evaluation-report.json. Read individual failures as well as the aggregate scores.

No install, API key, subscription or model download is required for these commands. Baseline answers are **source excerpts, not generated AI answers**. Search uses TF-IDF-style lexical vectors and cosine similarity, not neural embeddings. The tool router is a **fixed workflow, not an autonomous agent**. These distinctions are part of the interview lesson.

## Open these in order

1. [Seven-day plan](PLAN.md): each day's work, demonstration and completion criteria.
2. [Concept notes](CONCEPTS.md): plain explanations of the main interview topics.
3. [Hands-on exercises](practice/EXERCISES.md): retrieval experiments, coding, SQL and agent design.
4. [Interview practice](practice/INTERVIEW.md): mock interview schedule and scoring.
5. [Architecture](ARCHITECTURE.md): what exists and how you would productionize it.

For interactive practice:

```powershell
python lab.py quiz
python lab.py sql
```

Say the quiz answer aloud before revealing the guide. For SQL, change practice/answer.sql and rerun the SQL command. It uses a fresh in-memory database each time.

## Optional: run the API

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs. Expand POST /ask, choose Try it out, and submit:

```json
{"question":"How many annual leave days are available?"}
```

The API provides the baseline document workflow. Keep it on your own machine: it has no login or document authorization. Stop it with Ctrl+C. If port 8000 is occupied, use 8001.

## Optional: real semantic retrieval

This installs additional ML dependencies and downloads a model the first time. Allow disk space and download time; skip it until the baseline is clear.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-semantic.txt
.\.venv\Scripts\python.exe lab.py ask "What is my vacation allowance?" --semantic
.\.venv\Scripts\python.exe lab.py evaluate --semantic
```

This uses all-MiniLM-L6-v2 embeddings and an in-memory exact vector scan. It is not a vector database. Compare retrieval results against the lexical baseline. The default similarity cutoffs are teaching heuristics, not calibrated confidence estimates. The evaluation file is small and synthetic; create a separate held-out set before tuning.

## Optional: generated answers using a local LLM

Install Ollama from its official site, start it, and pull a model suitable for your machine. The following is an example; available memory affects model choice and speed:

```powershell
ollama pull llama3.2:3b
python lab.py ask "How many annual leave days are available?" --model llama3.2:3b
```

Combine --semantic and --model to run semantic retrieval plus generation. The installed model must match the supplied name. Requests go to the local Ollama endpoint only. Connection errors usually mean Ollama is not running; model errors usually mean the named model is not installed. The request timeout is 90 seconds.

Generated answers may still be incorrect or cite unsupported evidence. Inspect claims manually. The evaluation command measures retrieval only, even when you are experimenting with generation. The workflow command does not use --model; use ask for generation.

## What to say in your interview

Explain what you personally built, ran and measured. If you only ran the baseline, describe it as a lexical retrieval prototype. If you enabled the optional models, explain those results separately. Use actual observations from your run; do not present the fictional policies as employer data.

## Official references

- [FastAPI first steps](https://fastapi.tiangolo.com/tutorial/first-steps/)
- [Sentence Transformers API](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
- [Ollama API](https://docs.ollama.com/api)
- [RAG evaluation](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/rag-evaluators)
- [Agent and workflow patterns](https://www.anthropic.com/engineering/building-effective-agents)
- [Hugging Face PEFT](https://huggingface.co/docs/peft/index)

Dependencies use bounded ranges rather than a full deployment lockfile. See VALIDATION.md for what was actually tested on this machine.
