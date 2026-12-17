"""Synthetic, offline integration tests for the weekly scout and the private ledger."""

from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import scout


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "scout"


class CostTest(unittest.TestCase):
    def setUp(self):
        self.ledger = scout.read_record(EXAMPLE / "ledger.json")

    def test_failed_and_shared_spending_stays_in_the_numerator(self):
        card = scout.scorecard(self.ledger)
        self.assertEqual(card["verified"], 1)
        self.assertEqual(card["model"], "$9.00")
        self.assertEqual(card["compute"], "$1.00")
        self.assertEqual(card["per_result"], "$10.00")
        self.ledger["questions"]["toy-a"]["status"] = "withdrawn"
        card = scout.scorecard(self.ledger)
        self.assertEqual(card["verified"], 0)
        self.assertIsNone(card["per_result"])
        self.assertEqual(card["known_total"], "$10.00")

    def test_two_writeups_of_one_finding_are_not_two_results(self):
        self.ledger["questions"]["toy-b"] = self.ledger["questions"]["toy-a"].copy()
        self.ledger["charges"]["audit-2"] = {
            "question": "toy-b", "stage": "review", "model_cents": 1, "compute_cents": 0,
        }
        self.assertEqual(scout.scorecard(self.ledger)["per_result"], "$10.01")
        self.ledger["questions"]["toy-b"]["finding_id"] = "synthetic-02"
        self.assertEqual(scout.scorecard(self.ledger)["per_result"], "$5.01")

    def test_unknown_is_not_free(self):
        self.ledger["charges"]["try-2"]["compute_cents"] = None
        card = scout.scorecard(self.ledger)
        self.assertEqual(card["known_total"], "$9.75")
        self.assertEqual(card["unknown_amounts"], 1)
        self.assertIsNone(card["per_result"])

    def test_incomplete_evidence_and_review_are_not_credited(self):
        for field in ("prior_work", "evidence", "review", "finding_id", "claim"):
            entry = self.ledger["questions"]["toy-a"]
            with patch.dict(entry, {field: " "}), self.assertRaises(ValueError):
                scout.scorecard(self.ledger)
        del self.ledger["charges"]["audit-1"]
        with self.assertRaisesRegex(ValueError, "review"):
            scout.scorecard(self.ledger)

    def test_no_orphan_negative_boolean_or_duplicate_charges(self):
        charge = self.ledger["charges"]["try-1"]
        for change in ({"question": "typo"}, {"model_cents": True}, {"compute_cents": -1}):
            with patch.dict(charge, change), self.assertRaises(ValueError):
                scout.scorecard(self.ledger)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            json.loads('{"run1": {}, "run1": {}}', object_pairs_hook=scout.unique_keys)


class ScoutTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.ledger = self.folder / "ledger.json"
        self.ledger.write_bytes((EXAMPLE / "ledger.json").read_bytes())
        self.report = self.folder / "shortlist.md"
        self.feed = scout.read_record(EXAMPLE / "catalogue.json")
        transport = patch("http.client.HTTPSConnection")
        self.transport = transport.start()
        self.addCleanup(transport.stop)

    def test_offline_selection_replays_across_year_boundary_without_repeats(self):
        scout.run(self.folder, date(2026, 12, 31), snapshot=EXAMPLE)
        original = self.report.read_text(encoding="utf-8")
        self.assertIn("Example.cubic", original)
        self.assertIn("Example.divisors", original)
        self.assertNotIn("Example.pending", original)
        self.assertIn("$10.00", original)
        scout.run(self.folder, date(2027, 1, 1), fetch=True)
        self.assertEqual(original, self.report.read_text(encoding="utf-8"))
        scout.run(self.folder, date(2027, 1, 4), snapshot=EXAMPLE)
        self.assertIn("No new leads", self.report.read_text(encoding="utf-8"))
        self.assertEqual(len(list((self.folder / "weeks").iterdir())), 2)
        self.transport.assert_not_called()

    def test_skip_pending_solved_and_previously_considered_sources(self):
        register = {"conjecture": [{"id": "9999", "status": "open", "substatus": None}]}
        eligible = scout.open_register_ids(register)
        row = self.feed["conjectures"][0]
        notes = self.feed["versoFragments"]["moduleDocs"]
        for change in ({"hasFormalProof": True}, {"category": "research solved"},
                       {"formalProofs": ["external"]}):
            with patch.dict(row, change):
                picks = scout.candidates_from(self.feed, eligible, {"fc:OEIS/Example"})
                self.assertEqual([item["theorem"] for item in picks], ["Example.pending"])
        notes["/Example/"] = "A proof was submitted but has not been reviewed."
        self.assertEqual(scout.candidates_from(self.feed, set(), {"fc:OEIS/Example"}), [])

    def test_offline_ledger_change_updates_cost_without_reopening_a_question(self):
        today = date(2026, 6, 1)
        scout.run(self.folder, today, snapshot=EXAMPLE)
        ledger = scout.read_record(self.ledger)
        ledger["questions"]["fc:Paper/Example"] = {"status": "known"}
        ledger["charges"]["screen-1"]["model_cents"] = None
        self.ledger.write_text(json.dumps(ledger), encoding="utf-8")
        card = scout.run(self.folder, today)
        self.assertIsNone(card["per_result"])
        self.assertNotIn("Example.cubic", self.report.read_text(encoding="utf-8"))
        self.assertIn("Example.cubic", next((self.folder / "weeks").iterdir()).read_text())
        self.transport.assert_not_called()

    def test_different_files_from_one_paper_compete_for_one_slot(self):
        first = self.feed["conjectures"][0]
        first["githubPath"] = "FormalConjectures/Arxiv/0000.12345/Test.lean"
        self.feed["conjectures"].append(dict(first, githubPath="FormalConjectures/Arxiv/0000.12345/Other.lean"))
        picks = scout.shortlist(scout.candidates_from(self.feed, set(), set()))
        self.assertEqual([item["id"] for item in picks], ["fc:Arxiv/0000.12345", "fc:OEIS/Example"])

    def test_failed_update_preserves_report_and_does_not_consume_the_week(self):
        scout.run(self.folder, date(2026, 6, 1), snapshot=EXAMPLE)
        previous = self.report.read_bytes()
        response = self.transport.return_value.getresponse.return_value
        response.status = 429
        with self.assertRaisesRegex(ValueError, "429"):
            scout.run(self.folder, date(2026, 6, 8), fetch=True)
        self.transport.assert_called_once_with("google-deepmind.github.io", timeout=25)
        self.assertEqual(self.report.read_bytes(), previous)
        self.assertEqual(len(list((self.folder / "weeks").iterdir())), 1)

    def test_no_remote_instructions_or_links_in_active_markdown(self):
        docs = self.feed["versoFragments"]["constLinks"]
        docs["Example.cubic"]["docHtml"] += "\n![external](https://example.org/pixel)"
        first = scout.candidates_from(self.feed, set(), set())[0]
        lines = "\n".join(scout.reading_lines(first)).splitlines()
        embedded = [line for line in lines if "![external]" in line]
        self.assertTrue(embedded)
        self.assertTrue(all(line.startswith("    ") for line in embedded))
