import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


class CLITests(unittest.TestCase):
    def cli(self, fixture):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            path.write_text(json.dumps(fixture))
            return self.run_path(path)

    def run_path(self, path):
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), str(path)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    @staticmethod
    def row(request="a", revision="v1", cost=5, valid=True):
        return {"request_id": request, "revision": revision,
                "cost_microcents": cost, "valid": valid}

    def test_demo(self):
        code, report = self.run_path(ROOT / "demo.json")
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "HOLD")
        self.assertEqual(report["matched_requests"], 3)
        self.assertEqual(report["coverage"], {"numerator": 3, "denominator": 5})
        self.assertEqual(report["excluded"], [
            {"request_id": "title-04", "reasons": ["missing_routed"]},
            {"request_id": "title-05", "reasons": ["revision_mismatch"]},
        ])
        metrics = report["matched_only_metrics"]
        self.assertEqual(metrics["routed"]["mean_cost_per_request_microcents"]["numerator"], 6)
        self.assertEqual(metrics["routed"]["cost_per_valid_output_microcents"]["numerator"], 18)
        self.assertEqual(metrics["fixed"]["cost_per_valid_output_microcents"]["numerator"], 10)

    def test_comparable_exact_fraction(self):
        data = {"fixed": [self.row(cost=2), self.row("b", cost=3)],
                "routed": [self.row(cost=0), self.row("b", cost=1, valid=False)]}
        code, report = self.cli(data)
        self.assertEqual(code, 0)
        self.assertEqual(report["matched_only_metrics"]["fixed"]["mean_cost_per_request_microcents"],
                         {"numerator": 5, "denominator": 2})
        self.assertEqual(report["matched_only_metrics"]["routed"]["cost_per_valid_output_microcents"],
                         {"numerator": 1, "denominator": 1})

    def test_zero_valid_outputs(self):
        code, report = self.cli({"fixed": [self.row()], "routed": [self.row(valid=False)]})
        self.assertEqual(code, 1)
        self.assertEqual(report["hold_reasons"], ["zero_valid_outputs"])
        self.assertIsNone(report["matched_only_metrics"]["routed"]["cost_per_valid_output_microcents"])

    def test_empty(self):
        code, report = self.cli({"fixed": [], "routed": []})
        self.assertEqual(code, 1)
        self.assertEqual(report["hold_reasons"], ["no_matched_requests"])
        self.assertIsNone(report["coverage"])

    def test_duplicate_and_missing(self):
        code, report = self.cli({"fixed": [self.row(), self.row()], "routed": [self.row("b")]})
        self.assertEqual(code, 1)
        self.assertEqual(report["matched_requests"], 0)
        self.assertEqual(report["excluded"], [
            {"request_id": "a", "reasons": ["missing_routed", "duplicate_fixed"]},
            {"request_id": "b", "reasons": ["missing_fixed"]},
        ])

    def test_order_invariance(self):
        fixture = json.loads((ROOT / "demo.json").read_text())
        first = self.cli(fixture)
        for rows in fixture.values():
            rows.reverse()
        self.assertEqual(first, self.cli(fixture))

    def test_invalid_fields(self):
        for changes in [
            {"cost_microcents": True}, {"cost_microcents": 1.5}, {"cost_microcents": -1},
            {"valid": 1}, {"valid": "true"}, {"request_id": " "}, {"revision": None},
        ]:
            with self.subTest(changes=changes):
                row = self.row()
                row.update(changes)
                self.assertEqual(self.cli({"fixed": [row], "routed": []})[0], 2)

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"fixed":[],"fixed":[],"routed":[]}')
            self.assertEqual(self.run_path(path)[0], 2)

    def test_schema_and_bad_json(self):
        for fixture in ({"fixed": []}, {"fixed": {}, "routed": []}, {"fixed": [{}], "routed": []}):
            self.assertEqual(self.cli(fixture)[0], 2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{")
            self.assertEqual(self.run_path(path)[0], 2)
            self.assertEqual(self.run_path(path.with_name("missing.json"))[0], 2)


if __name__ == "__main__":
    unittest.main()
