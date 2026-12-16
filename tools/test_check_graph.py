"""Cross-check every five-vertex graph against a direct cycle search."""

from itertools import combinations, permutations, product
import json
from pathlib import Path
import subprocess
import sys
import unittest

from check_graph import check_graph


class GraphTest(unittest.TestCase):
    def test_all_graphs_on_five_vertices(self):
        pairs = list(combinations(range(5), 2))
        cycles = {frozenset(tuple(sorted(edge)) for edge in zip(p, p[1:] + p[:1]))
                  for p in permutations(range(5), 4)}
        for bits in product("01", repeat=len(pairs)):
            edges = {edge for bit, edge in zip(bits, pairs) if bit == "1"}
            result = check_graph(",".join(bits).encode(), 5)
            self.assertEqual(result["edges"], len(edges))
            self.assertEqual(result["c4_free"], not any(c <= edges for c in cycles))
            if not result["c4_free"]:
                path = result["cycle"]
                self.assertEqual(len(set(path)), 4)
                for edge in zip(path, path[1:] + path[:1]):
                    self.assertIn(tuple(sorted(edge)), edges)

    def test_shape_and_scores(self):
        self.assertTrue(check_graph(b"1,1,1\r\n", 3, 3)["c4_free"])
        self.assertIsNone(check_graph(b"0", 2)["edge_claim_matches"])
        for raw in [b"", b"0,1", b"0,1,2", b"0;1;0", b"1,1,1,", b"0,1,1\n\n", b"\x80\x04"]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                check_graph(raw, 3)
        for size, claim in [(1, 0), (1025, 0), (3, -1), (3, 4)]:
            with self.assertRaises(ValueError):
                check_graph(b"1,1,1", size, claim)

    def test_cli_recounts_example(self):
        tool = Path(__file__).with_name("check_graph.py").resolve()
        sample = tool.parents[1] / "examples/axplorer/cycle5.csv"
        for claim, code in [(5, 0), (6, 1)]:
            run = subprocess.run([sys.executable, "-I", str(tool), str(sample), "--vertices", "5",
                                  "--edges", str(claim)], capture_output=True)
            self.assertEqual(run.returncode, code)
            result = json.loads(run.stdout)
            self.assertEqual(result["edges"], 5)
            self.assertEqual(result["edge_claim_matches"], claim == 5)
            self.assertTrue(result["c4_free"])
            self.assertIsNone(result["cycle"])
