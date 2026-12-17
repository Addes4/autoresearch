"""Offline checks for the two-stage paired comparison."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare_runs import audit, freeze, read_json


TOOL = Path(__file__).with_name("compare_runs.py").resolve()
EXAMPLE = TOOL.parents[1] / "examples" / "comparison"


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((EXAMPLE / "plan.json").read_bytes())
        self.runs = json.loads((EXAMPLE / "runs.json").read_bytes())
        self.holdout = json.loads((EXAMPLE / "holdout.json").read_bytes())

    def select(self):
        plan, chosen, _ = freeze(json.dumps(self.plan).encode(), json.dumps(self.runs).encode())
        return plan, chosen

    def test_equal_budget_and_first_tie(self):
        plan, chosen = self.select()
        # a2 ties a1, and a3 beats both but arrived after the budget.
        self.assertEqual(chosen["search", 11], ("a1", 3, 4))
        result = audit(plan, chosen, self.holdout[::-1])
        self.assertEqual(result["mean_development_gain"], 2)
        self.assertEqual(result["mean_holdout_gain"], -0.5)
        self.assertTrue(result["development_gain_disappeared"])
        self.assertEqual([result["holdout_" + k] for k in ("wins", "ties", "losses")], [1, 0, 1])

    def test_exact_decimal_tie(self):
        first, second, _ = self.runs[1]["trials"]
        first["scores"] = {"dev-a": 0.1, "dev-b": 0.2}
        second["scores"] = {"dev-a": 0.3, "dev-b": 0}
        self.assertEqual(self.select()[1]["search", 11][0], "a1")

    def test_maximize(self):
        self.plan["direction"] = "maximize"
        plan, chosen = self.select()
        self.assertEqual(chosen["simple", 11][0], "s1")
        self.assertEqual(chosen["search", 22][0], "a5")
        for row in self.holdout:
            row["id"] = chosen[row["method"], row["seed"]][0]
        self.assertEqual(audit(plan, chosen, self.holdout)["mean_holdout_gain"], 0.5)

    def test_incomplete_pairs(self):
        self.runs.pop()
        with self.assertRaisesRegex(ValueError, "every planned seed"):
            self.select()
        self.runs.append(self.runs[0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.select()

    def test_interruption_and_order(self):
        self.runs[0]["spent"] = 9
        with self.assertRaisesRegex(ValueError, "common budget"):
            self.select()
        self.runs[0]["spent"] = 10
        self.runs[0]["trials"].reverse()
        with self.assertRaisesRegex(ValueError, "order"):
            self.select()

    def test_disjoint_cases(self):
        self.runs[0]["trials"][0]["scores"]["fresh-a"] = 4
        with self.assertRaisesRegex(ValueError, "cases"):
            self.select()
        self.plan["development"].append("fresh-a")
        with self.assertRaisesRegex(ValueError, "overlap"):
            self.select()

    def test_holdout_must_match_selection(self):
        plan, chosen = self.select()
        for change in ({"id": "s1"}, {"scores": {"fresh-a": 1}}, {"seed": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit(plan, chosen, [dict(self.holdout[0], **change)] + self.holdout[1:])

    def test_bad_json_values(self):
        for raw in ('{"x":1,"x":2}', 'NaN', 'Infinity', '-Infinity', '1e999999999',
                    '1e-999999999', '1' * 129):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                read_json(raw)

    def test_freeze_is_immutable_and_audit_checks_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            plan, runs, selection = (Path(work) / x for x in ("plan", "runs", "selection"))
            plan.write_bytes((EXAMPLE / "plan.json").read_bytes())
            runs.write_bytes((EXAMPLE / "runs.json").read_bytes())

            def cli(action, code):
                args = [sys.executable, "-I", str(TOOL), action, plan, runs, selection]
                if action == "audit":
                    args.append(EXAMPLE / "holdout.json")
                result = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertNotIn(work, result.stderr)
                return result.stdout

            cli("freeze", 0)
            cli("freeze", 2)
            self.assertEqual(json.loads(cli("audit", 0))["mean_holdout_gain"], -0.5)
            for path in (runs, plan, selection):
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                cli("audit", 2)
                path.write_bytes(raw)


if __name__ == "__main__":
    unittest.main()
