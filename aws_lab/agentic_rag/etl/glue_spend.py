"""AWS Glue Spark: governed CSV snapshot -> Parquet snapshot -> Athena table.

Run as a Glue Spark job, not a local Python shell job. Bookmarks must be disabled
and MaxConcurrentRuns=1. The target is a dataset prefix, never a bucket root.
Each successful run publishes one immutable snapshot through a catalog update.
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse


def validate_locations(source: str, target: str) -> tuple[str, str]:
    paths = []
    for value in (source, target):
        parsed = urlparse(value)
        if (parsed.scheme != "s3" or not parsed.netloc or not parsed.path.strip("/")
                or parsed.query or parsed.fragment or ".." in parsed.path.split("/")):
            raise ValueError("Use explicit s3://bucket/dataset-prefix/ locations")
        paths.append(value.rstrip("/") + "/")
    if paths[0].startswith(paths[1]) or paths[1].startswith(paths[0]):
        raise ValueError("Raw and curated dataset paths must not overlap")
    return paths[0], paths[1]


def table_definition(table_name: str, snapshot: str, min_year: int, max_year: int) -> dict:
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", table_name):
        raise ValueError("Use a lowercase alphanumeric/underscore table name")
    return {
        "Name": table_name,
        "Description": "Fictional spend; complete validated snapshot, Athena partition projection",
        "TableType": "EXTERNAL_TABLE",
        "Parameters": {
            "classification": "parquet", "EXTERNAL": "TRUE",
            "projection.enabled": "true",
            "projection.year.type": "integer",
            "projection.year.range": f"{min_year},{max_year}",
            "projection.year.digits": "4",
            "projection.month.type": "integer",
            "projection.month.range": "1,12",
            "projection.month.digits": "2",
            "storage.location.template": snapshot + "year=${year}/month=${month}/",
        },
        "StorageDescriptor": {
            "Columns": [
                {"Name": "expense_id", "Type": "string"},
                {"Name": "event_date", "Type": "date"},
                {"Name": "department", "Type": "string"},
                {"Name": "amount_inr", "Type": "decimal(18,2)"},
            ],
            "Location": snapshot,
            "InputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat",
            "OutputFormat": "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat",
            "SerdeInfo": {"SerializationLibrary": "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"},
        },
        "PartitionKeys": [{"Name": "year", "Type": "string"}, {"Name": "month", "Type": "string"}],
    }


def publish_table(glue, database: str, definition: dict) -> None:
    try:
        glue.get_table(DatabaseName=database, Name=definition["Name"])
    except glue.exceptions.EntityNotFoundException:
        glue.create_table(DatabaseName=database, TableInput=definition)
    else:
        # Retain the prior table version for audit/recovery. No table/partition drop.
        glue.update_table(DatabaseName=database, TableInput=definition, SkipArchive=False)


def main() -> None:
    import boto3
    from awsglue.context import GlueContext
    from awsglue.job import Job
    from awsglue.utils import getResolvedOptions
    from pyspark.context import SparkContext
    from pyspark.sql import functions as F

    args = getResolvedOptions(sys.argv, ["JOB_NAME", "SOURCE_PATH", "TARGET_PATH", "DATABASE_NAME", "TABLE_NAME"])
    source, target = validate_locations(args["SOURCE_PATH"], args["TARGET_PATH"])
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", args["DATABASE_NAME"]):
        raise ValueError("Invalid DATABASE_NAME")
    context = GlueContext(SparkContext.getOrCreate())
    spark = context.spark_session
    # Explicit parsing behavior, independent of changing runtime defaults.
    spark.conf.set("spark.sql.ansi.enabled", "false")
    spark.conf.set("spark.sql.legacy.timeParserPolicy", "CORRECTED")
    spark.conf.set("spark.sql.shuffle.partitions", "8")
    job = Job(context)
    job.init(args["JOB_NAME"], args)

    raw = (spark.read.option("header", "true").option("mode", "FAILFAST")
           .option("enforceSchema", "false").option("inferSchema", "false").csv(source))
    required = ["expense_id", "event_date", "department", "amount_inr"]
    if raw.columns != required:
        raise ValueError(f"Expected CSV columns in order: {required}")
    normalized = raw.select(*(F.trim(F.col(name)).alias(name) for name in required))
    normalized = normalized.withColumn("department", F.lower("department"))
    parsed = (normalized.withColumn("parsed_date", F.to_date("event_date", "yyyy-MM-dd"))
              .withColumn("parsed_amount", F.col("amount_inr").cast("decimal(18,2)"))).cache()
    raw_count = parsed.count()
    if raw_count == 0:
        raise ValueError("Empty snapshots are rejected; current table remains published")
    valid = (
        F.col("expense_id").rlike(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
        & F.col("department").rlike(r"^[a-z][a-z0-9_-]{0,39}$")
        & F.col("event_date").rlike(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
        & F.col("parsed_date").isNotNull()
        & F.year("parsed_date").between(2000, 2100)
        & F.col("amount_inr").rlike(r"^(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,2})?$")
        & F.col("parsed_amount").isNotNull()
    )
    invalid_count = parsed.filter(~F.coalesce(valid, F.lit(False))).count()
    if invalid_count:
        raise ValueError(f"Rejected batch: {invalid_count} invalid rows; no snapshot published")

    clean = parsed.select("expense_id", F.col("parsed_date").alias("event_date"), "department",
                          F.col("parsed_amount").alias("amount_inr")).dropDuplicates().cache()
    conflicts = clean.groupBy("expense_id").count().filter(F.col("count") > 1).limit(1).count()
    if conflicts:
        raise ValueError("Conflicting expense_id values: cannot choose a latest record without update ordering")
    unique_count = clean.count()
    ready = clean.withColumn("year", F.date_format("event_date", "yyyy")).withColumn("month", F.date_format("event_date", "MM"))
    bounds = clean.agg(F.min(F.year("event_date")).alias("min_year"), F.max(F.year("event_date")).alias("max_year")).first()
    snapshot_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex
    snapshot = target + "snapshots/" + snapshot_id + "/"
    # Four shuffle buckets is a teaching choice, not a production file-size target.
    # Matching year/month rows go to one task; maxRecordsPerFile permits splitting.
    (ready.repartition(4, "year", "month").write.mode("errorifexists")
     .option("compression", "snappy").option("maxRecordsPerFile", "1000000")
     .partitionBy("year", "month").parquet(snapshot))
    if spark.read.parquet(snapshot).count() != unique_count:
        raise RuntimeError("Parquet read-back count differs; current table remains published")

    definition = table_definition(args["TABLE_NAME"], snapshot, bounds["min_year"], bounds["max_year"])
    publish_table(boto3.client("glue"), args["DATABASE_NAME"], definition)
    print(json.dumps({"event": "spend_snapshot_published", "snapshot": snapshot,
                      "database": args["DATABASE_NAME"], "table": args["TABLE_NAME"],
                      "raw_rows": raw_count, "unique_expenses": unique_count,
                      "duplicates_removed": raw_count - unique_count}))
    clean.unpersist()
    parsed.unpersist()
    job.commit()


if __name__ == "__main__":
    main()
