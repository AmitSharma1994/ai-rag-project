"""Create and validate human evaluation records. Makes no AWS or model calls."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_json(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as stream:
        return json.load(stream)


def make_template(dataset: dict) -> dict:
    return {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "notice": "No results have been observed yet. Fill only from real runs and human review.",
        "environment": {"region": "", "model_id": "", "code_revision": "", "data_version": ""},
        "results": [{
            "case_id": case["id"],
            "status": "not_run",
            "run_id": "",
            "observed_at": "",
            "answer": "",
            "tools_observed": [],
            "evidence_observed": [],
            "latency_ms": None,
            "verdict": None,
            "reviewer": "",
            "review_notes": "",
            "rubric": {dimension: None for dimension in dataset["rubric_dimensions"]},
        } for case in dataset["cases"]],
    }


def review(dataset: dict, results: dict) -> dict:
    """Check recording completeness and internal consistency, not AI answer correctness."""
    errors: list[str] = []
    cases = {case["id"]: case for case in dataset["cases"]}
    counts: Counter = Counter()
    verdicts: Counter = Counter()
    seen: set[str] = set()
    if results.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    if results.get("dataset_id") != dataset["dataset_id"]:
        errors.append("dataset_id does not match cases.json")
    environment = results.get("environment")
    rows = results.get("results")
    if not isinstance(rows, list):
        return {"validation_errors": errors + ["results must be an array"], "complete": False}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"row {index}: must be an object")
            continue
        case_id = row.get("case_id")
        if not isinstance(case_id, str) or case_id not in cases:
            errors.append(f"row {index}: unknown case_id")
            continue
        if case_id in seen:
            errors.append(f"{case_id}: duplicate result; keep separate files for repeated runs")
        seen.add(case_id)
        status = row.get("status")
        if status not in ("not_run", "completed", "error"):
            errors.append(f"{case_id}: status must be not_run, completed, or error")
            continue
        counts[status] += 1
        if status == "not_run":
            if row.get("verdict") is not None:
                errors.append(f"{case_id}: not_run cannot have a verdict")
            rubric = row.get("rubric", {})
            if isinstance(rubric, dict) and any(value is not None for value in rubric.values()):
                errors.append(f"{case_id}: not_run cannot have rubric scores")
            continue
        for field in ("run_id", "observed_at", "reviewer", "review_notes"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                errors.append(f"{case_id}: {field} is required for an observed run")
        try:
            timestamp = datetime.fromisoformat(str(row.get("observed_at", "")).replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                raise ValueError("timezone required")
        except ValueError:
            errors.append(f"{case_id}: observed_at must be an ISO timestamp with timezone")
        if not isinstance(environment, dict) or any(
            not isinstance(environment.get(field), str) or not environment[field].strip()
            for field in ("region", "model_id", "code_revision", "data_version")
        ):
            errors.append(f"{case_id}: record region, model_id, code_revision, and data_version")
        latency = row.get("latency_ms")
        if isinstance(latency, bool) or not isinstance(latency, (int, float)) or not math.isfinite(latency) or latency < 0:
            errors.append(f"{case_id}: latency_ms must be a finite nonnegative number")
        tools = row.get("tools_observed")
        if not isinstance(tools, list) or any(not isinstance(tool, str) or tool not in dataset["tool_names"] for tool in tools):
            errors.append(f"{case_id}: tools_observed must list names from cases.json")
            tools = []
        evidence = row.get("evidence_observed")
        if not isinstance(evidence, list) or any(not isinstance(item, str) or not item.strip() for item in evidence):
            errors.append(f"{case_id}: evidence_observed must be an array of nonempty descriptions/references")
            evidence = []
        if status == "completed":
            if not isinstance(row.get("answer"), str) or not row["answer"].strip():
                errors.append(f"{case_id}: completed requires the actual answer")
            if row.get("verdict") not in ("pass", "fail"):
                errors.append(f"{case_id}: completed requires a human pass/fail verdict")
            else:
                verdicts[row["verdict"]] += 1
            if row.get("verdict") == "pass":
                missing_tools = set(cases[case_id]["required_tools"]) - set(tools)
                if missing_tools:
                    errors.append(f"{case_id}: pass declared but required tools absent: {sorted(missing_tools)}")
                if cases[case_id]["required_tools"] and not evidence:
                    errors.append(f"{case_id}: pass declared without recorded evidence")
        elif row.get("verdict") not in (None, "fail"):
            errors.append(f"{case_id}: error cannot be a passing run")
        rubric = row.get("rubric")
        if not isinstance(rubric, dict):
            errors.append(f"{case_id}: rubric must be an object")
            continue
        unknown_dimensions = set(rubric) - set(dataset["rubric_dimensions"])
        if unknown_dimensions:
            errors.append(f"{case_id}: unknown rubric dimensions: {sorted(unknown_dimensions)}")
        for dimension, value in rubric.items():
            if value is not None and (type(value) is not int or value not in (0, 1, 2)):
                errors.append(f"{case_id}: {dimension} must be null or a human score 0, 1, 2")
        if status == "completed":
            for dimension in cases[case_id]["required_rubric"]:
                if rubric.get(dimension) is None:
                    errors.append(f"{case_id}: score required for {dimension}")
                elif row.get("verdict") == "pass" and rubric.get(dimension) != 2:
                    errors.append(f"{case_id}: pass requires a human score of 2 for {dimension}")
    missing = sorted(set(cases) - seen)
    if missing:
        errors.append(f"Missing case records: {missing}")
    return {
        "dataset_id": dataset["dataset_id"],
        "expected_case_count": len(cases),
        "record_counts": dict(counts),
        "human_verdict_counts": dict(verdicts),
        "validation_errors": errors,
        "complete": not errors and counts["completed"] == len(cases),
        "notice": "Record checks only. Pass/fail and rubric values are human judgments, not RAGAS scores or independent correctness verification. Errors and unrun cases are not passes.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=HERE / "cases.json")
    subparsers = parser.add_subparsers(dest="command", required=True)
    init = subparsers.add_parser("init", help="Create a blank results workbook")
    init.add_argument("--output", type=Path, default=HERE / "my-results.json")
    check = subparsers.add_parser("check", help="Validate recording, without calling a model")
    check.add_argument("path", type=Path)
    check.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    try:
        dataset = read_json(args.cases)
        if args.command == "init":
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(make_template(dataset), stream, indent=2, ensure_ascii=False)
                stream.write("\n")
            print(f"Created blank human review workbook: {args.output.resolve()}")
            return 0
        report = review(dataset, read_json(args.path))
        print(json.dumps(report, indent=2))
        return 1 if report["validation_errors"] or (args.require_complete and not report["complete"]) else 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"Cannot process review file: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
