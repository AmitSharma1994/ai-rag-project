"""Offline contract tests, not a substitute for a Glue/Athena integration run."""

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from aws_lab.agentic_rag.etl.glue_spend import publish_table, table_definition, validate_locations
from aws_lab.agentic_rag.etl.validate_spend import normalize_row, read_csv, summarize, validate_rows

BASE = Path(__file__).resolve().parents[1]


class SpendContractTests(unittest.TestCase):
    def setUp(self):
        self.row = {"expense_id": "E-1", "event_date": "2026-10-02", "department": "engineering", "amount_inr": "12.34"}

    def test_sample_reconciles_to_expected_answers(self):
        rows, duplicates = read_csv(BASE / "data" / "spend.csv")
        expected = json.loads((BASE / "data" / "expected_spend.json").read_text(encoding="utf-8"))
        expected.pop("description")
        self.assertEqual(summarize(rows, duplicates), expected)

    def test_exact_duplicates_normalize_but_conflicts_fail(self):
        variation = dict(self.row, department=" Engineering ", amount_inr="12.340")
        with self.assertRaises(ValueError):
            validate_rows([self.row, variation])
        variation["amount_inr"] = "12.34"
        self.assertEqual(validate_rows([self.row, variation])[1], 1)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            validate_rows([self.row, dict(self.row, amount_inr="99.00")])

    def test_bad_values_and_empty_batch_fail(self):
        for key, value in [("event_date", "2026-02-30"), ("event_date", "1999-01-01"),
                           ("amount_inr", "-1"), ("amount_inr", "NaN"), ("amount_inr", "1e2"),
                           ("amount_inr", "12345678901234567.00"), ("department", ""), ("expense_id", "../../x")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                normalize_row(dict(self.row, **{key: value}))
        with self.assertRaises(ValueError):
            validate_rows([])

    def test_decimal_arithmetic_and_padded_month(self):
        rows, dupes = validate_rows([dict(self.row, amount_inr="0.10", event_date="2026-09-01"),
                                    dict(self.row, expense_id="E-2", amount_inr="0.20", event_date="2026-09-01")])
        report = summarize(rows, dupes)
        self.assertEqual(report["total_inr"], "0.30")
        self.assertEqual(report["aggregates"][0]["month"], "09")

    def test_dataset_locations_do_not_overlap(self):
        self.assertEqual(validate_locations("s3://bucket/raw/spend", "s3://bucket/curated/spend")[1], "s3://bucket/curated/spend/")
        for source, target in [("s3://bucket/raw/", "s3://bucket/"),
                               ("s3://bucket/raw/", "s3://bucket/raw/spend/"),
                               ("s3://bucket/raw/", "file:///tmp/out"),
                               ("s3://bucket/raw/", "s3://bucket/curated/../raw")]:
            with self.subTest(target=target), self.assertRaises(ValueError):
                validate_locations(source, target)

    def test_catalog_points_only_at_completed_snapshot(self):
        definition = table_definition("spend", "s3://bucket/curated/spend/snapshots/run1/", 2026, 2026)
        self.assertEqual(definition["PartitionKeys"], [{"Name": "year", "Type": "string"}, {"Name": "month", "Type": "string"}])
        self.assertEqual(definition["Parameters"]["projection.month.digits"], "2")
        self.assertEqual(definition["Parameters"]["projection.year.range"], "2026,2026")
        self.assertTrue(definition["Parameters"]["storage.location.template"].endswith("run1/year=${year}/month=${month}/"))

    def test_publish_creates_or_versions_table(self):
        class NotFound(Exception):
            pass

        class GlueStub:
            class exceptions:
                EntityNotFoundException = NotFound

            def __init__(self, exists):
                self.exists = exists
                self.calls = []

            def get_table(self, **kwargs):
                if not self.exists:
                    raise NotFound()

            def create_table(self, **kwargs):
                self.calls.append(("create", kwargs))

            def update_table(self, **kwargs):
                self.calls.append(("update", kwargs))

        definition = table_definition("spend", "s3://bucket/snapshot/", 2026, 2026)
        new = GlueStub(False)
        publish_table(new, "interview_lab", definition)
        self.assertEqual(new.calls[0][0], "create")
        existing = GlueStub(True)
        publish_table(existing, "interview_lab", definition)
        self.assertEqual(existing.calls[0][0], "update")
        self.assertFalse(existing.calls[0][1]["SkipArchive"])


if __name__ == "__main__":
    unittest.main()
