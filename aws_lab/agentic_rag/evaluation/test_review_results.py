"""Offline checks for the review workbook and rank-fusion exercise."""

import copy
import unittest

from review_results import HERE, make_template, read_json, review
from rrf_experiment import reciprocal_rank_fusion


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.dataset = read_json(HERE / "cases.json")
        self.results = make_template(self.dataset)

    def complete_one(self):
        self.results["environment"] = {key: "test fixture" for key in self.results["environment"]}
        self.results["results"][0].update({
            "status": "completed", "run_id": "fixture-only", "observed_at": "2026-10-17T14:00:00+05:30",
            "answer": "Synthetic unit-test answer, not an AWS run.", "tools_observed": ["search_knowledge"],
            "evidence_observed": ["fixture evidence"], "latency_ms": 12, "reviewer": "test fixture",
            "verdict": "pass", "review_notes": "Synthetic validation fixture only.",
            "rubric": {key: 2 for key in self.dataset["rubric_dimensions"]},
        })

    def test_blank_is_valid_but_incomplete(self):
        report = review(self.dataset, self.results)
        self.assertEqual(report["validation_errors"], [])
        self.assertFalse(report["complete"])
        self.assertEqual(report["record_counts"]["not_run"], 18)
        self.assertEqual(report["human_verdict_counts"], {})

    def test_not_run_cannot_pass(self):
        self.results["results"][0]["verdict"] = "pass"
        self.assertTrue(review(self.dataset, self.results)["validation_errors"])

    def test_duplicate_id_rejected(self):
        self.results["results"].append(copy.deepcopy(self.results["results"][0]))
        self.assertTrue(review(self.dataset, self.results)["validation_errors"])

    def test_complete_one_stays_incomplete(self):
        self.complete_one()
        report = review(self.dataset, self.results)
        self.assertEqual(report["validation_errors"], [])
        self.assertFalse(report["complete"])

    def test_passing_without_required_tool_rejected(self):
        self.complete_one()
        self.results["results"][0]["tools_observed"] = []
        self.assertTrue(review(self.dataset, self.results)["validation_errors"])

    def test_bool_rubric_and_nan_latency_rejected(self):
        self.complete_one()
        self.results["results"][0]["rubric"]["grounding"] = True
        self.results["results"][0]["latency_ms"] = float("nan")
        report = review(self.dataset, self.results)
        self.assertGreaterEqual(len(report["validation_errors"]), 2)

    def test_error_not_complete(self):
        self.complete_one()
        self.results["results"][0].update(status="error", verdict="fail")
        self.assertFalse(review(self.dataset, self.results)["complete"])

    def test_passing_with_failed_required_rubric_rejected(self):
        self.complete_one()
        self.results["results"][0]["rubric"]["grounding"] = 0
        self.assertTrue(review(self.dataset, self.results)["validation_errors"])


class RankFusionTests(unittest.TestCase):
    def test_common_document_wins(self):
        results = reciprocal_rank_fusion([["a", "common"], ["b", "common"]])
        self.assertEqual(results[0]["document_id"], "common")

    def test_duplicate_is_not_a_second_vote(self):
        self.assertEqual(reciprocal_rank_fusion([["a", "a", "b"]]), reciprocal_rank_fusion([["a", "b"]]))

    def test_invalid_constant_rejected(self):
        with self.assertRaises(ValueError):
            reciprocal_rank_fusion([["a"]], 0)


if __name__ == "__main__":
    unittest.main()
