# Data engineering behind the AWS agentic RAG lab

This part of the project turns fictional expense CSV into a governed Athena table. The agent can use document search to answer policy questions and a bounded Athena query to answer spend questions. Embedding expense records would make exact totals difficult to verify; SQL performs the aggregation over typed records.

Start with the [agentic RAG guide](README.md) for the complete system. This guide explains the data path and manual console work in detail. Resource labels can move in the AWS console; the resource settings below are the contract. Documentation was checked on 17 October 2026. Nothing in this guide has been deployed or tested in your AWS account.

## 1. Understand the data path

```mermaid
flowchart LR
    CSV["Fictional spend.csv"] --> Raw["S3 raw/spend/"]
    Raw --> Glue["Glue Spark job"]
    Glue --> Validate["Validate and normalize"]
    Validate --> Dedup["Remove exact duplicates"]
    Dedup --> Conflict{"Conflicting expense ID?"}
    Conflict -->|Yes| Fail["Fail; keep existing table"]
    Conflict -->|No| Parquet["New immutable Parquet snapshot"]
    Parquet --> Catalog["Publish Glue table and projection"]
    Catalog --> Athena["Athena SQL"]
    Parquet --> Athena
    Athena --> Tool["Agent spend tool"]
    Tool --> Answer["Numeric evidence for answer"]
```

| Layer | What it contains | Why it exists |
|---|---|---|
| Raw / bronze | Original CSV, including its intentional duplicate | Reproduce and investigate source data |
| Curated / silver | Validated, typed, deduplicated Parquet snapshots | Reliable reusable records |
| Serving / gold | The tool's department/month aggregation, computed at query time | A small factual answer for the agent |
| Catalog | Schema, current snapshot path, partition projection rules | Athena knows how to interpret the data |

The lab uses a Parquet data lake with cataloged tables. It does not implement a transactional lakehouse table format. An Iceberg extension would add explicit snapshot transactions and row-level update capabilities; S3 folders alone do not provide those semantics.

## 2. Files and exact data contract

| File | Purpose |
|---|---|
| [data/spend.csv](data/spend.csv) | Ten fictional input rows; one exact repeat |
| [data/expected_spend.json](data/expected_spend.json) | Expected totals for local, Athena and agent checks |
| [etl/validate_spend.py](etl/validate_spend.py) | Small local reference validator, using only Python's standard library |
| [etl/glue_spend.py](etl/glue_spend.py) | Actual AWS Glue PySpark transformation and catalog publication |
| [etl/athena_queries.sql](etl/athena_queries.sql) | Queries to run individually in Athena |
| [tests/test_etl.py](tests/test_etl.py) | Offline fixture, decimal, validation and publication-contract checks |

| Column | Athena type | Meaning |
|---|---|---|
| `expense_id` | `string` | Stable business key, such as `EXP-001` |
| `event_date` | `date` | Expense date, supplied as `YYYY-MM-DD` |
| `department` | `string` | Lowercase department name |
| `amount_inr` | `decimal(18,2)` | Nonnegative rupee amount; no floating-point arithmetic |
| `year` | `string`, partition | Derived from the date; example `'2026'` |
| `month` | `string`, partition | Derived with two digits; example `'09'` |

Partition **column types** are strings. The projection **generator types** are integers with digit padding. These are different settings. Use quoted SQL values, such as `year='2026' AND month='10'`. AWS recommends string partition columns for filtering through Glue; numeric-looking folder names do not require integer columns. [Athena data optimization](https://docs.aws.amazon.com/athena/latest/ug/performance-tuning-data-optimization-techniques.html)

The pipeline normalizes whitespace and department case, validates IDs, dates, date range 2000–2100 and decimal representation, and rejects an empty input. Exact duplicates after normalization collapse to one expense. Two records with the same ID but different date, department or amount fail the batch. There is no update timestamp or source sequence, so choosing an arbitrary “last” row would silently invent the truth. Refunds are out of scope; negative values intentionally fail.

The input is a controlled CSV contract. Spark performs header and field validation; a production ingestion service should also govern encoding, quoting, unexpected field counts, file sizes and source delivery manifests, and quarantine rejected input with access controls. This lab fails the whole batch instead of silently dropping bad rows.

Run the local reference before creating AWS resources. Run each command separately from PowerShell:

```powershell
cd D:\codexWS\ai-interview-lab
```

```powershell
python aws_lab/agentic_rag/etl/validate_spend.py
```

Expected: **10 raw rows → 9 unique expenses → INR 204000.00**.

| Year/month | Department | Total INR | Expenses |
|---|---|---:|---:|
| 2026/09 | engineering | 30000.00 | 1 |
| 2026/09 | sales | 8000.00 | 1 |
| 2026/10 | engineering | 125000.00 | 3 |
| 2026/10 | finance | 20000.00 | 2 |
| 2026/10 | sales | 12000.00 | 1 |
| 2026/11 | engineering | 9000.00 | 1 |

## 3. Create the data resources manually in the AWS console

Use the same region and dedicated lab resources as the main guide. Record your bucket, database, role, job, workgroup and snapshot values in your deployment notes. Substitute your own values wherever you see `YOUR_BUCKET` or a sample resource name.

### A. Prepare S3

1. In **S3**, open the private bucket created for this lab. Keep public access blocked and default encryption enabled.
2. Create the prefix `raw/spend/` and upload **only** `data/spend.csv` there. Do not upload the JSON expected-results file into this prefix.
3. Upload `etl/glue_spend.py` to `scripts/glue_spend.py`.
4. Reserve `curated/spend/` for published snapshots, `curated/_glue_temp/` for temporary work, and `athena-results/` for query output. S3 does not need empty folder objects before a job writes data.
5. Keep policy documents under their separate Knowledge Base prefix. The Knowledge Base should ingest policy documents, not the expense CSV or query results.

### B. Create the catalog database

In **AWS Glue → Data Catalog → Databases**, create a database such as `agentic_rag_lab`. Use lowercase letters, digits and underscores. The script expects the database to exist; it creates or updates its table `spend` after a successful write. A crawler is unnecessary for this known schema.

### C. Create the Glue execution role

In **IAM → Roles**, create a role with the **Glue** service trust principal `glue.amazonaws.com`. Grant the permissions defined for the Glue role in the main deployment guide/template. The role needs these capabilities:

- List the lab bucket; read `raw/spend/*` and `scripts/*`.
- Read/write the dedicated curated and temporary prefixes, including the S3 object operations Spark needs to commit or clean failed output. Restrict object permissions to those prefixes.
- `glue:GetDatabase`, `glue:GetTable`, `glue:CreateTable`, `glue:UpdateTable` for the lab catalog/database/table hierarchy.
- Create and write the Glue job's CloudWatch log streams/groups.

The job does not need to invoke Bedrock or Athena. The agent's execution role separately needs Athena and curated-data access. If Lake Formation governs the database, grant the corresponding Lake Formation permissions as well; IAM alone may not be sufficient. For customer-managed KMS encryption, grant the required key usage permissions to each reader/writer. [AWS Glue identity and access management](https://docs.aws.amazon.com/glue/latest/dg/security-iam.html)

### D. Create the Glue Spark job

1. Open **AWS Glue → ETL jobs** and choose a **Spark script editor** job with Python. Use the uploaded S3 script, or paste the contents of `glue_spend.py` into the editor and save it at the script location.
2. Name the job `agentic-rag-spend-etl`, select your Glue role, and select **Glue 5.0** for a fixed teaching baseline. This script targets Spark 3.5 APIs; changing runtimes deserves a fresh cloud check.
3. Choose **G.1X**, **2 workers**, timeout **15 minutes**, retries **0**, and **maximum concurrent runs 1**. These settings suit this tiny learning dataset, not a sizing recommendation for an enterprise workload.
4. Disable job bookmarks. This job reads a **complete raw snapshot** on every run. Give it a temporary directory such as `s3://YOUR_BUCKET/curated/_glue_temp/`.
5. Add these job parameters exactly, with your resource values:

| Key | Value |
|---|---|
| `--SOURCE_PATH` | `s3://YOUR_BUCKET/raw/spend/` |
| `--TARGET_PATH` | `s3://YOUR_BUCKET/curated/spend/` |
| `--DATABASE_NAME` | `agentic_rag_lab` or your actual database |
| `--TABLE_NAME` | `spend` |
| `--job-bookmark-option` | `job-bookmark-disable` |

Glue supplies `JOB_NAME`; no model key or additional Python library is required. The code uses Glue's provided PySpark and boto3 and calls the catalog API directly. It does not need the optional Spark Hive-metastore integration switch. AWS documents the job runtime/worker settings in [Configuring Spark jobs](https://docs.aws.amazon.com/glue/latest/dg/add-job.html).

6. Save and **Run**. Wait until the run succeeds. Open its logs and locate `spend_snapshot_published`. Record `raw_rows=10`, `unique_expenses=9`, `duplicates_removed=1`, and the new snapshot URI.
7. In S3, open that snapshot. Expect partitions such as `year=2026/month=09/`, `month=10/` and `month=11/`, containing Snappy Parquet objects.
8. Open **Glue → Tables → spend**. Verify the schema, partition keys, current location and projection properties. If the job fails, inspect the logged exception before retrying.

### E. Run Athena and reconcile the results

1. Open **Athena → Workgroups**. Select the dedicated lab workgroup from the main guide, with results written to `s3://YOUR_BUCKET/athena-results/`. Enforce that results configuration on the workgroup.
2. In the query editor, select **AwsDataCatalog** and your actual database.
3. Run the statements in `etl/athena_queries.sql` one at a time. The agent's key query is:

```sql
SELECT department, SUM(amount_inr) AS total_inr, COUNT(*) AS expense_count
FROM spend
WHERE year = '2026' AND month = '10' AND department = 'engineering'
GROUP BY department;
```

Expected: `engineering | 125000.00 | 3`. Confirm this manually before asking the agent the same question. If the agent gives another total, compare its tool arguments, SQL result and final wording; do not treat fluent prose as evidence.

The workgroup's query-results location and encryption behavior can override caller settings when enforcement is enabled. [Athena query result locations](https://docs.aws.amazon.com/athena/latest/ug/query-results-specify-location-workgroup.html)

## 4. Why this job publishes snapshots

```mermaid
sequenceDiagram
    participant User as Learner
    participant Job as Glue job
    participant S3 as S3 snapshots
    participant Catalog as Glue table
    participant Athena as Athena reader
    User->>Job: Run full raw snapshot
    Job->>Job: Validate, deduplicate, reject conflicts
    Job->>S3: Write new run-specific Parquet location
    S3-->>Job: Write completes
    Job->>Catalog: Create/update one table definition
    Note over Catalog: Location and projection template point to the same run
    Athena->>Catalog: Read table metadata
    Catalog-->>Athena: Current complete snapshot location
    Athena->>S3: Read matching year/month paths
    S3-->>Athena: Parquet records
    Athena-->>User: Verified aggregate
```

Each run writes a fresh UUID-based location. It never appends into the currently published dataset, so retrying the same source does not double the totals. Invalid input fails before writing. A write failure leaves the old table visible and may leave an unreferenced new prefix for later cleanup. The job reads back the Parquet row count and updates the table only after it matches the unique input count.

This is **logical rerun safety**, not exactly-once execution: reruns create more stored snapshots, and a failure after publication can occur before the job reports success. Read the table location and verify totals before deciding whether publication happened. Max concurrency 1 avoids last-finisher-wins races between different full snapshots. Raw input must remain stable during a run; a production orchestrator would select a completed source manifest or immutable source delivery.

The job retains previous objects and asks Glue to archive prior table definitions. For a rollback drill, record the old table's `Location`, `storage.location.template`, and year-range properties before a second run. Restore these values together through a controlled table update, then query the known totals. Do not delete old snapshots while queries or rollback plans still reference them. This technique has no cross-table transaction or multiwriter isolation; use a transactional table format and managed commit protocol when those requirements matter.

### Projection and partition discovery

Instead of registering every month as a Glue partition object, the table stores rules for constructing paths. The current snapshot is embedded in `storage.location.template`, ending in `year=${year}/month=${month}/`. The month projection has `digits=2`; the year range is derived from valid data. Athena generates relevant paths from the query predicates. Do **not** run `MSCK REPAIR TABLE` or a crawler on the snapshot parent; it could discover previous runs and teach the wrong data layout. [Set up partition projection](https://docs.aws.amazon.com/athena/latest/ug/partition-projection-setting-up.html), [Projection types and digit padding](https://docs.aws.amazon.com/athena/latest/ug/partition-projection-supported-types.html)

Projection is Athena-specific metadata interpretation. A Spark reader cannot assume that `spark.table('...spend')` discovers these projected partitions. For this lab Spark reads/writes S3 paths directly; an interoperable catalog strategy would register partitions or use an appropriate table format. `SHOW PARTITIONS` may list nothing for a projection-only table; validate with queries and paths instead. [Partition projection considerations](https://docs.aws.amazon.com/athena/latest/ug/partition-projection.html)

The tiny fixture has only three of twelve months populated. Projection is used here to publish a snapshot by changing one table definition, not to claim faster queries. Sparse projected ranges can perform worse than registered partitions; evaluate regular partition metadata or a transactional table format for a sparse production dataset. A projected query outside the configured year range can return no rows without reporting an error. [Partition projection considerations](https://docs.aws.amazon.com/athena/latest/ug/partition-projection.html)

## 5. Hands-on experiments and interview explanations

| Exercise | What to change or inspect | What you should observe |
|---|---|---|
| Exact duplicate | Copy an existing CSV row, replace the raw object, rerun | Raw count rises; unique count and aggregate do not |
| Conflicting key | Give `EXP-001` a second, different amount | Job fails; the previously published total stays available |
| Invalid data | Try `2026-02-30`, a negative amount or a missing department | Rejected batch, not a silently incorrect total |
| New expense | Add `EXP-010,2026-10-12,engineering,1000.00` | Engineering October becomes 126000.00 and count 4 |
| Safe rerun | Run twice without changing the source | Two snapshot folders, same table totals |
| Latest snapshot | Query the Athena `"$path"` pseudo-column | All returned paths reference one published run |
| Recovery | Restore the prior table location and projection template | Old expected totals return without recomputing |
| Partition scan | Compare the `EXPLAIN` plan and Athena scanned bytes with/without month filters | Different planned paths; tiny fixture timings are not a benchmark |
| Small files | Inspect the number of objects per month; explain why 1000 tiny objects hurt planning/read overhead | File count is a separate concern from logical row count |
| Agent grounding | Ask “How much did engineering spend in October 2026?” | The tool result matches the SQL total and expense count |

Restore the original fixture after mutation exercises, rerun the job, and reconcile against `expected_spend.json` before further agent evaluation. Avoid mixing several historical CSV copies in the raw prefix: this pipeline interprets every file there as part of the current complete snapshot.

**Why Parquet?** Column-oriented, typed storage and compression can reduce unnecessary reads when queries select a subset of columns. Partition predicates reduce which folders are considered. They are complementary techniques, and adding `event_date` conditions alone is not a replacement for explicit partition filters in this Hive-style schema. [Athena timestamp and partition guidance](https://docs.aws.amazon.com/athena/latest/ug/data-types-timestamps.html)

**Why not one file for all data?** A global `coalesce(1)` bottlenecks output. This job shuffles by year/month with four lab task buckets and a record cap per output file. It reduces fragment creation for a tiny input; it does not optimize a large skewed month. For larger workloads, measure compressed bytes, shuffle behavior and query patterns, then choose enough tasks per large partition and compact small files. Records-per-file is not a byte-size guarantee. [AWS Spark performance tuning](https://docs.aws.amazon.com/prescriptive-guidance/latest/tuning-aws-glue-for-apache-spark/introduction.html)

**Why disable bookmarks?** A full replacement needs all source rows, including unchanged ones. A bookmark reading only new input followed by full-table publication would drop old data from the logical table. An incremental design requires a different contract: changed-file tracking, update ordering, deletes, idempotent merge and recovery. Bookmarks track source progress; resetting them does not clean target output. [Glue bookmark behavior](https://docs.aws.amazon.com/glue/latest/dg/monitor-continuations.html)

**Glue or EMR?** Choose based on workload and operational requirements. Glue fits managed integration and catalog-centered ETL. EMR offers a broader big-data runtime ecosystem and deployment choices, including EMR Serverless; it is not correct to claim every EMR workload needs a manually managed persistent cluster. Benchmark your jobs and consider customization, dependency control and operating effort. [AWS comparison of EMR and Glue](https://aws.amazon.com/compare/emr-and-glue/)

**Where are permissions enforced?** A bounded tool limits SQL shape, but permissions still come from the service identity and data platform. The shared fictional dataset does not implement per-employee spend visibility. A real service must bind the authenticated caller's entitlement to a trusted filter or enforce row-level policy in the data access layer; a model-supplied department is not an authorization decision.

## 6. CloudFormation and completion checks

After the manual path works, use the main guide's CloudFormation workflow to recreate the bucket, role, catalog database, workgroup and Glue job. Upload the script to the exact artifact key expected by that template. Resource creation does not run an ETL job or verify the data automatically: upload the CSV, run the job, confirm publication and execute the same Athena queries again.

Your completion evidence should include the job run ID/status, row-count log, snapshot URI, catalog schema, Athena query ID/results, bytes scanned, and the agent's corresponding tool result. Keep those facts separate from a claim of production readiness.

Offline checks exercised the reference validator, sample totals, catalog definition and publication branches. **The PySpark transformation, S3 write, Glue permissions and Athena projection still require the cloud integration run above.** This repository contains no claim that a live Glue job or Athena query has already succeeded.
