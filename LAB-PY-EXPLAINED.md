# Understanding lab.py

`lab.py` is the main Python program for this interview lab. It combines a command-line interface, document retrieval, optional LLM generation, a calculator workflow, evaluation, SQL practice and a quiz in one small file.

Read it as a collection of cooperating functions. Python does not run every function from top to bottom when you launch the file: it defines them, then calls `main()` at the bottom. `main()` selects which work to do.

## 1. Architecture at a glance

```mermaid
flowchart TD
    Start[Run python lab.py] --> Main[main: parse command and options]
    Main --> Choice{Which command?}
    Choice -->|sql| SQL[sql_lab]
    Choice -->|quiz| Quiz[Quiz loop inside main]
    Choice -->|ask, workflow, evaluate| Build[Construct Search instance]
    Build --> Init[Read files and prepare search data]
    Init --> Dispatch{Dispatch command}
    Dispatch -->|ask| Answer[Search.answer]
    Dispatch -->|workflow| Workflow[workflow]
    Dispatch -->|evaluate| Evaluate[evaluate]
    Workflow -->|calculate prefix| Calculate[calculate]
    Workflow -->|Other question| Answer
    Answer --> Retrieve[Search.retrieve]
    Evaluate --> Retrieve
    SQL --> JSON[Print JSON result]
    Answer --> JSON
    Workflow --> JSON
    Evaluate --> JSON
    Quiz --> Text[Print questions and guides interactively]
```

These are logical responsibilities inside one process, not independently deployed services. The only optional separate service called by this file is Ollama for generation. FastAPI is implemented in `api.py`, which imports and reuses the core logic.

## 2. Imports and shared configuration

| Import | Why it is used |
|---|---|
| `argparse` | Read your command, question and flags |
| `ast` | Parse calculator expressions into a syntax tree |
| `Counter` | Count occurrences of each normalized term |
| `hashlib` | Compute a short content fingerprint for each chunk |
| `json` | Read questions/evaluation labels and format results |
| `math` | Logarithms, vector lengths and numeric validation |
| `operator` | Arithmetic functions used by the calculator |
| `Path` | Find project files reliably |
| `re` | Extract words and digits with a regular expression |
| `sqlite3` | Run SQL exercises in a temporary database |
| `time` | Measure time spent answering a question |
| `urllib.request` | Send an HTTP request to local Ollama |

All these imports belong to Python's standard library. `sentence_transformers` is imported inside `Search.__init__()` only when semantic mode is requested.

`ROOT = Path(__file__).resolve().parent` identifies the folder containing `lab.py`. It makes data paths relative to the script rather than your terminal's current folder. However, `python lab.py` still requires your terminal to locate the script: change to the project folder or supply the full script path.

`STOP` is a small list of words removed during lexical text normalization, including “the”, “is”, “how” and “many”. It is a simple teaching choice, not a complete language-processing system.

## 3. tokens(text): prepare text for lexical search

Input: a string. Output: a list of normalized terms.

Steps:

1. Convert text to lowercase.
2. Find sequences matching `[a-z0-9]+`.
3. Remove terms in `STOP`.

For your question:

```text
Input:  How many annual leave days are available?
Output: ['annual', 'leave', 'days', 'available']
```

**Interview point:** this is word-like lexical normalization. It is not the tokenizer used by an LLM. It does not stem words, understand synonyms or properly support every language. “vacation” and “leave” remain different terms.

## 4. chunk_text(text, size=100, overlap=20): split documents

Input: document text and window settings. Output: a list of text chunks.

The function uses whitespace-separated words. The default window holds 100 words and moves forward by 80 words, giving adjacent full windows an overlap of 20 words. These are word counts, not model-token counts.

```text
Example: a b c d e f g
size=4, overlap=1

Chunk 1: a b c d
Chunk 2:       d e f g
```

The function rejects settings that do not satisfy `0 <= overlap < size`. It stops once the final word has been included. An empty input produces no chunks.

**Why it exists:** retrieval needs manageable units. Small chunks may lose useful context; large chunks may mix unrelated facts. Overlap preserves context near boundaries but adds repeated text.

The supplied policy files each fit in one chunk, so use a longer sample document to observe overlap in practice.

## 5. Search: the document retrieval component

A class groups related data and behavior. A `Search` instance holds the prepared corpus so its methods can answer multiple questions without re-reading files each time.

### 5.1 Search.__init__(): prepare the corpus

Creating `Search()` immediately runs its initializer:

```mermaid
flowchart LR
    Files[Sorted data text files] --> Read[Read UTF-8 text]
    Read --> Chunk[chunk_text]
    Chunk --> Metadata[Create chunk records]
    Metadata --> Counts[Count terms with tokens and Counter]
    Counts --> IDF[Compute IDF across chunks]
    IDF --> Mode{semantic flag?}
    Mode -->|False| Ready[Ready for lexical retrieval]
    Mode -->|True| Embed[Load embedding model and encode chunks]
    Embed --> Semantic[Ready for semantic retrieval]
```

It reads only `.txt` files directly within the selected folder. It does not handle PDFs, recursive folders or OCR.

| Instance attribute | Contents | Role |
|---|---|---|
| `self.chunks` | List of dictionaries | Original text and provenance |
| `self.counts` | One `Counter` per chunk | Lexical term frequencies |
| `self.idf` | Dictionary from term to weight | Weight rarer corpus terms |
| `self.model` | `None` or a SentenceTransformer object | Optional embedding model |
| `self.vectors` | Neural vectors, only created in semantic mode | Semantic comparison |

A chunk record looks like this; text and hash are abbreviated here:

```json
{
  "id": "leave.txt:1",
  "source": "leave.txt",
  "text": "FICTIONAL TRAINING POLICY ...",
  "hash": "c63065ab5fa0"
}
```

The ID combines filename and chunk position. The hash uses the first 12 hex characters of SHA-256 over chunk text. Neither implements deletion handling or persistent version management.

The IDF formula is:

```text
N = number of chunks
df(term) = number of chunks containing that term
idf(term) = ln((1 + N) / (1 + df(term))) + 1
```

Smoothing with `+1` avoids dividing by zero. A rarer term gets a larger weight. Even semantic mode first builds the lexical statistics; this is a simplification in the implementation.

### 5.2 Search.retrieve(): find matching evidence

Input: question, maximum result count `k` (default 3), and optional threshold. Output: chunk dictionaries with added `score` values, or an empty list.

First it rejects blank questions and `k < 1`. If the corpus has no chunks, it returns an empty list.

**Lexical path:**

1. Normalize and count query terms.
2. Multiply each count by its IDF weight.
3. Build the same kind of weighted vector for each chunk.
4. Compute cosine similarity between query and chunk.

```text
weight(term) = term count * idf(term)
cosine(query, chunk) = dot product / (query length * chunk length)
```

“Vector length” here means the square root of the sum of squared values. Unknown query terms contribute to the query length but cannot contribute to a matching dot product. This helps lower similarity for unrelated queries. A zero length is replaced by 1 to avoid division by zero.

**Semantic path:** encode the question with the same Sentence Transformer used for chunks. Both sets of vectors are normalized, so their dot product gives cosine similarity.

Finally, sort scores from highest to lowest, select the first `k`, remove candidates below the threshold, and attach rounded scores. Filtering uses the unrounded scores.

| Mode | Default threshold | Representation |
|---|---|---|
| Lexical | 0.12 | Weighted term counts |
| Semantic | 0.35 | Normalized neural embeddings |

Thresholds are illustrative defaults, not calibrated confidence levels. Retrieval scans all chunks in memory. It is not an approximate-nearest-neighbor index or a vector database.

### 5.3 Search.answer(): turn evidence into a response

```mermaid
flowchart TD
    Q[Question] --> Timer[Start answer timer]
    Timer --> Retrieve[Call retrieve]
    Retrieve --> Hits{Any evidence?}
    Hits -->|No| Abstain[Return insufficient evidence text]
    Hits -->|Yes| Model{Generation model name supplied?}
    Model -->|No| Excerpts[Join source IDs and full chunk text]
    Model -->|Yes| Prompt[Build question and labeled evidence prompt]
    Prompt --> Ollama[Call local Ollama endpoint]
    Ollama --> Generated[Read generated response]
    Abstain --> Package[Package answer, evidence, mode and elapsed time]
    Excerpts --> Package
    Generated --> Package
```

The default branch returns exact excerpts, which explains why your output contained the whole leave paragraph. The optional generation branch posts JSON to `http://127.0.0.1:11434/api/generate`, with a 90-second timeout, `stream: false` and temperature zero.

The system instructions ask for grounded answers, source citations and abstention. This does not guarantee those behaviors. The code does not validate generated citations or retry failed model requests.

**Two different meanings of “model”:** `self.model` is the optional embedding model used by retrieval. The `model` argument of `answer()` is an Ollama model-name string used for generation. They serve different purposes and can be enabled independently.

`latency_ms` measures retrieval and response construction, including the model request if made. It excludes the earlier creation of `Search`, document loading and embedding-model loading. `mode` records the requested generation mode; if no hits exist, even a request marked `ollama` returns without calling Ollama.

## 6. Your leave question: complete sequence

```mermaid
sequenceDiagram
    actor You
    participant Main as main
    participant Search as Search instance
    participant Files as data folder
    You->>Main: python lab.py ask annual-leave question
    Main->>Main: Parse command=ask and question
    Main->>Search: Search(semantic=False)
    Search->>Files: Read five policy files
    Files-->>Search: Policy text
    Search->>Search: Chunk, count terms and compute IDF
    Main->>Search: answer(question, model=None)
    Search->>Search: retrieve(question)
    Search->>Search: Normalize query and score chunks
    Search->>Search: Keep leave.txt evidence
    Search->>Search: Prefix excerpt with leave.txt:1
    Search-->>Main: Response dictionary
    Main-->>You: Pretty-printed JSON
```

For your observed run, the returned score was `0.5383` and the excerpt stated **24 annual leave days**. That score is similarity, not 53.83% accuracy. No LLM was involved. The code did not extract the number 24 as a structured answer; it returned text containing that number.

## 7. calculate(): execute a restricted arithmetic tool

The calculator parses a string into an abstract syntax tree (AST): a structured representation of its operators and operands.

For `2 + 3 * 4`, the tree represents adding 2 to the result of multiplying 3 and 4, so the result is 14.

The nested `visit()` function recursively evaluates allowed nodes:

- Numeric constants, excluding booleans.
- Binary addition, subtraction, multiplication and division.
- Unary plus and minus.

Limits include 100 input characters, 40 syntax-tree nodes and absolute numeric values no larger than `1e12`; non-finite values are rejected. Calls, variables, powers and other syntax are rejected. Division by zero raises an error.

Although `ast.parse(..., mode='eval')` uses the word “eval”, it only parses the expression. The implementation does not call Python's `eval()` to execute arbitrary input.

**Interview point:** a model or user may propose a tool argument, but application code must validate what actually executes.

## 8. workflow(): choose a fixed tool

```mermaid
flowchart LR
    Input[Question] --> Prefix{Starts with calculate colon?}
    Prefix -->|Yes| Calc[calculate expression]
    Prefix -->|No| Docs[search.answer question]
    Calc --> Trace[Return result plus route trace]
    Docs --> Trace
```

The prefix check is case-insensitive but does not trim leading whitespace before checking. A matching input is split at the first colon, and the remainder is sent to the calculator.

Example calculator trace: `['route', 'calculator', 'finish']`. The document route uses `['route', 'document_search', 'finish']`.

This is deterministic routing, not model-selected tool calling. It has no planning loop, memory or multi-agent coordination. The search branch calls `answer()` without a generation-model name, so workflow answers are always excerpts even if `--model` was supplied on the CLI.

Implementation detail: `main()` constructs `Search` before calling any workflow, including a calculator-only request. This means even arithmetic requests load the documents; avoiding this unnecessary initialization would be a useful refactoring exercise.

## 9. evaluate(): check retrieval behavior

The evaluator reads `evaluation.json` and calls `search.retrieve()` for each question.

| Label | Passing condition |
|---|---|
| A source filename | That source appears among returned results |
| `null` | No results are returned |

It calculates source hit rate at three and unanswerable-question abstention rate, writes `evaluation-report.json`, and returns the report for printing.

There are 17 source-labeled and 3 null-labeled cases in the supplied dataset. Both groups must remain nonempty because the current formulas divide by each group's size. The report is overwritten each run.

**What it does not measure:** generated answer quality, citation correctness, detailed passage relevance or production accuracy. It never calls `answer()` or Ollama. A wrong paragraph from the correct filename can still count as a hit.

## 10. sql_lab(): run SQL practice

1. Open a new in-memory SQLite connection.
2. Run `practice/setup.sql` to create and populate the table.
3. Read `practice/answer.sql`.
4. Execute one query and convert each row into a dictionary.
5. Return the rows for JSON printing.

Each invocation starts with fresh data. `setup.sql` uses `executescript()` for multiple setup statements; your answer uses `execute()` for a single statement. The database is not saved to a file.

## 11. main(): the command dispatcher

| Argument | Behavior |
|---|---|
| `command` | Required: ask, workflow, evaluate, sql or quiz |
| `question` | Optional positional string; defaults to the annual-leave question |
| `--semantic` | Enables embeddings when a Search instance is constructed |
| `--model` | Generation-model name, used only for ask |

SQL and quiz skip `Search` initialization. Quiz logic lives directly inside `main()` rather than in a separate function: it reads `practice/questions.json`, displays each question, waits for Enter, reveals the guide and asks whether to continue. It does not score, record or transcribe your answers.

Other commands construct `Search` and then dispatch to their corresponding function. Finally, results are printed with `json.dumps(..., indent=2)`. Its default Unicode escaping explains `\u2014` in your output.

At the bottom:

```python
if __name__ == '__main__':
    main()
```

This calls the CLI only when the file is run directly. When `api.py` imports `Search` and `workflow`, Python defines the functions without launching the CLI or quiz.

## 12. Boundaries and useful design improvements

| Current design | Useful next step | Why |
|---|---|---|
| Most logic in one file | Separate retrieval, tools, CLI and evaluation modules | Easier maintenance as complexity grows |
| Full rebuild for each CLI search run | Persistent/versioned index | Faster startup and controlled updates |
| Lexical vectors rebuilt during retrieval | Cache prepared vectors and norms | Reduce repeated per-query work |
| Search created before calculator routing | Initialize tools only when needed | Avoid unnecessary work |
| Network errors become CLI tracebacks | Clear error responses and bounded retry policy | Easier operation |
| Source-name retrieval checks | Passage and generated-answer evaluation | Measure actual task quality |
| Prompt instructions only for generation behavior | Independent authorization and tool boundaries | Prompts are not security enforcement |

These are proposed improvements. The current code does not implement them. Avoid describing this one-process teaching application as a production microservices platform.

## 13. Practice while reading

First change directories; run each command separately:

```powershell
cd D:\codexWS\ai-interview-lab
```

Inspect lexical terms:

```powershell
python -c "from lab import tokens; print(tokens('How many annual leave days are available?'))"
```

Inspect a small chunking example:

```powershell
python -c "from lab import chunk_text; print(chunk_text('a b c d e f g', size=4, overlap=1))"
```

Call retrieval directly, bypassing response formatting:

```powershell
python -c "from lab import Search; s=Search(); print([(h['id'], h['score']) for h in s.retrieve('How many annual leave days are available?')])"
```

Run the complete baseline:

```powershell
python lab.py ask "How many annual leave days are available?"
```

Run a tool route:

```powershell
python lab.py workflow "calculate: 2 + 3 * 4"
```

Expected calculator result: **14**.

### Interview questions to answer after reading

1. Which function runs first when executing the script, and why?
2. Why are token normalization and word chunking separate operations?
3. What information does a Search object hold in memory?
4. How does lexical scoring differ from neural semantic scoring?
5. Why are an embedding model and a generation model different?
6. Why does the baseline return a paragraph rather than only “24 days”?
7. What work is excluded from latency_ms?
8. Why is workflow a deterministic router rather than an autonomous agent?
9. What does evaluation prove, and what does it leave untested?
10. How can api.py reuse this code without launching its command line?

For each answer, point to the responsible function and give one limitation. Then continue with [the seven-day plan](PLAN.md), [hands-on exercises](practice/EXERCISES.md), and [the complete project guide](README.md).
