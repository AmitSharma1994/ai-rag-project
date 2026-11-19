"""Validate fictional spend fixtures locally without Spark or AWS credentials.

This is a small-data reference for the same contract enforced by glue_spend.py.
It does not claim to execute or integration-test the Spark implementation.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Mapping

COLUMNS = ["expense_id", "event_date", "department", "amount_inr"]
ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
DEPARTMENT_PATTERN = r"[a-z][a-z0-9_-]{0,39}"
AMOUNT_PATTERN = r"(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,2})?"


def normalize_row(row: Mapping[str, str]) -> dict:
    if set(row) != set(COLUMNS):
        raise ValueError("CSV columns must be expense_id,event_date,department,amount_inr")
    cleaned = {key: str(row[key]).strip() if row[key] is not None else "" for key in COLUMNS}
    cleaned["department"] = cleaned["department"].lower()
    if not re.fullmatch(ID_PATTERN, cleaned["expense_id"]):
        raise ValueError("Invalid expense_id")
    if not re.fullmatch(DEPARTMENT_PATTERN, cleaned["department"]):
        raise ValueError("Invalid department")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", cleaned["event_date"]):
        raise ValueError("event_date must be YYYY-MM-DD")
    event_date = date.fromisoformat(cleaned["event_date"])
    if not 2000 <= event_date.year <= 2100:
        raise ValueError("event_date must be in the lab range 2000-2100")
    if not re.fullmatch(AMOUNT_PATTERN, cleaned["amount_inr"]):
        raise ValueError("amount_inr must be nonnegative DECIMAL(18,2) without exponents")
    return {
        "expense_id": cleaned["expense_id"],
        "event_date": event_date.isoformat(),
        "department": cleaned["department"],
        "amount_inr": str(Decimal(cleaned["amount_inr"]).quantize(Decimal("0.01"))),
        "year": f"{event_date.year:04d}",
        "month": f"{event_date.month:02d}",
    }


def validate_rows(rows: Iterable[Mapping[str, str]]) -> tuple[list[dict], int]:
    by_id: dict[str, dict] = {}
    duplicates = 0
    for row in rows:
        normalized = normalize_row(row)
        expense_id = normalized["expense_id"]
        if expense_id in by_id:
            if by_id[expense_id] != normalized:
                raise ValueError(f"Conflicting expense_id: {expense_id}; no latest timestamp exists")
            duplicates += 1
        else:
            by_id[expense_id] = normalized
    if not by_id:
        raise ValueError("Empty snapshots are rejected to protect the published table")
    return sorted(by_id.values(), key=lambda row: row["expense_id"]), duplicates


def summarize(rows: list[dict], duplicates: int = 0) -> dict:
    totals = defaultdict(lambda: {"total": Decimal("0.00"), "count": 0})
    for row in rows:
        key = (row["year"], row["month"], row["department"])
        totals[key]["total"] += Decimal(row["amount_inr"])
        totals[key]["count"] += 1
    return {
        "raw_rows": len(rows) + duplicates,
        "unique_expenses": len(rows),
        "exact_duplicates_removed": duplicates,
        "total_inr": f"{sum((Decimal(row['amount_inr']) for row in rows), Decimal('0.00')):.2f}",
        "aggregates": [
            {"year": key[0], "month": key[1], "department": key[2],
             "total_inr": f"{value['total']:.2f}", "expense_count": value["count"]}
            for key, value in sorted(totals.items())
        ],
    }


def read_csv(path: Path) -> tuple[list[dict], int]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise ValueError("CSV header does not match the required ordered columns")
        return validate_rows(reader)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", nargs="?", type=Path,
                        default=Path(__file__).resolve().parents[1] / "data" / "spend.csv")
    args = parser.parse_args()
    valid_rows, duplicate_count = read_csv(args.csv_path)
    print(json.dumps(summarize(valid_rows, duplicate_count), indent=2))
