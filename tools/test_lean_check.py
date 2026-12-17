"""Offline protocol tests. No Lean, Modal, account or network is needed."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import lean_check


def verdict(accepted=True, attempts=1, diagnostic="", axioms=None):
    return {
        "accepted": accepted, "attempts": attempts, "diagnostic": diagnostic,
        "axioms": [] if axioms is None else axioms, "elapsed_ms": 4,
    }


class LeanCheckTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.goals = Path(folder.name, "goals.json")
        self.proofs = Path(folder.name, "proofs.json")
        self.goals.write_text('{"first":"True","second":"1 = 1"}', encoding="utf-8")
        self.proofs.write_text('{"second":"rfl","first":"True.intro"}', encoding="utf-8")
        self.digest = hashlib.sha256(self.goals.read_bytes()).hexdigest()

    def plan(self):
        return subprocess.run(
            [sys.executable, "-IB", lean_check.__file__, str(self.goals), str(self.proofs)],
            capture_output=True, text=True, env={"PATH": ""},
        )

    def test_default_is_offline_not_a_proof(self):
        result = self.plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["mode"], "plan")
        self.assertEqual(report["max_attempts"], 2)
        self.assertEqual(report["goals_sha256"], self.digest)
        self.assertNotIn("results", report)
        self.assertNotIn("True.intro", result.stdout)

    def test_bad_inputs_are_not_sent_or_echoed(self):
        for bad in [
            '{"first":"private","first":"other","second":"rfl"}',
            '{"first":"private"}', '{"first":"private","second":false}',
            '{"first":"private","second":"  "}', '[]', 'invalid',
            '{"first":"private","second":"\\u0000"}',
            json.dumps({f"goal{i}": "rfl" for i in range(9)}),
            json.dumps({"first": "x" * lean_check.MAX_BYTES, "second": "rfl"}),
        ]:
            with self.subTest(example=bad[:30]):
                self.proofs.write_text(bad, encoding="utf-8")
                result = self.plan()
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("private", result.stderr)
                self.assertNotIn(str(self.proofs), result.stderr)
                self.assertFalse(result.stdout)

    def test_repair_ceiling_and_duplicate_elimination(self):
        goals = {f"goal{i}": "True" for i in range(8)}
        proofs = dict.fromkeys(goals, "by trivial")
        proofs["goal1"] = "by grind"
        jobs = lean_check.prepare(goals, proofs, repair=True)
        for job in jobs:
            terms = job["proofs"]
            self.assertLessEqual(len(terms), 7)
            self.assertEqual(len(set(terms)), len(terms))
        self.assertEqual(jobs[1]["proofs"][0], "by grind")

    def test_changed_goals_stop_before_modal(self):
        self.goals.write_text('{"first":"True","second":"True"}', encoding="utf-8")
        with patch.object(lean_check, "submit") as send:
            with self.assertRaisesRegex(lean_check.InputError, "SHA-256"):
                lean_check.run(self.args())
            send.assert_not_called()

    def args(self, repair=False):
        return SimpleNamespace(
            goals=self.goals, proofs=self.proofs, modal=self.digest, repair=repair
        )

    def simulate(self, *results):
        def send(payload, name):
            for request, result in zip(json.loads(payload), results):
                result.setdefault("digest", request["digest"])
            return list(results)

        return patch.object(lean_check, "submit", side_effect=send)

    def test_out_of_order_proofs_and_clean_pass(self):
        with self.simulate(
            verdict(), verdict(axioms=["propext", "Quot.sound", "Classical.choice"])
        ) as send:
            report, code = lean_check.run(self.args())
        self.assertEqual(code, 0)
        self.assertEqual(report["attempts"], 2)
        requests = json.loads(send.call_args.args[0])
        for request in requests:
            request.pop("digest")
        self.assertEqual(requests, [
            {"goal": "True", "proofs": ["True.intro"]},
            {"goal": "1 = 1", "proofs": ["rfl"]},
        ])

    def test_replacement_is_reported_separately_and_does_not_pass(self):
        self.proofs.write_text('{"first":"True.intro","second":"by contradiction"}', encoding="utf-8")
        original = self.proofs.read_bytes()
        with self.simulate(
            verdict(), verdict(attempts=2, diagnostic="did not close the goal")
        ) as send:
            report, code = lean_check.run(self.args(repair=True))
        self.assertEqual(code, 1)
        self.assertEqual(self.proofs.read_bytes(), original)
        self.assertEqual(report["attempts"], 3)
        row = report["results"]["second"]
        self.assertEqual(row["status"], "repaired")
        self.assertEqual(row["replacement"], json.loads(send.call_args.args[0])[1]["proofs"][1])
        self.assertNotEqual(row["replacement"], "by contradiction")

    def test_failures_distinguish_statement_and_proof(self):
        with self.simulate(
            verdict(False, 0, "not a proposition"), verdict(False, 1, "type mismatch")
        ):
            report, code = lean_check.run(self.args())
        self.assertEqual(code, 1)
        self.assertEqual(report["results"]["first"]["status"], "invalid_goal")
        self.assertEqual(report["results"]["second"]["status"], "unresolved")

    def test_reject_missing_or_inconsistent_evidence(self):
        for results in [
            [verdict()], [verdict(), verdict(), verdict()],
            [verdict(), dict(verdict(), digest="wrong-request")],
            [verdict(), verdict(axioms=["sorryAx"])],
            [verdict(), verdict(axioms=["extra"])],
            [verdict(), verdict(attempts=0)], [verdict(), verdict(attempts=2)],
            [verdict(), verdict(accepted="false")],
            [verdict(), verdict(diagnostic="error")],
            [verdict(), verdict(accepted=False)],
        ]:
            with self.subTest(response=results):
                with self.simulate(*results):
                    with self.assertRaises(ValueError):
                        lean_check.run(self.args())

    def test_matching_active_job_blocks_resubmission(self):
        apps = [{"description": "autoresearch-lean-123", "state": "ephemeral"}]
        with patch.object(subprocess, "check_output", return_value=json.dumps(apps)):
            with patch.object(subprocess, "run") as launch:
                with self.assertRaisesRegex(lean_check.InputError, "already active"):
                    lean_check.submit(b"[]", "autoresearch-lean-123")
                launch.assert_not_called()

    def test_provider_failure_does_not_retry_or_leak_arguments(self):
        error = subprocess.CalledProcessError(1, "private", stderr=b"private provider output")
        args = ["lean_check.py", str(self.goals), str(self.proofs), "--modal", self.digest]
        with patch.object(sys, "argv", args), patch("builtins.print") as output:
            with patch.object(subprocess, "check_output", return_value="[]"):
                with patch.object(subprocess, "run", side_effect=error) as launch:
                    self.assertEqual(lean_check.main(), 2)
        launch.assert_called_once()
        self.assertEqual(launch.call_args.args[0][:2], ["modal", "run"])
        self.assertNotIn("private", str(output.call_args))


if __name__ == "__main__":
    unittest.main()
