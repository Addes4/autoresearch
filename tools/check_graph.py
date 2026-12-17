"""Recount edges and check Axplorer square-environment features for a four-cycle."""

import argparse
from itertools import combinations
import json
from pathlib import Path
import sys


MAX_ORDER = 1024


def check_graph(raw, vertices, claimed_edges=None):
    if not 2 <= vertices <= MAX_ORDER:
        raise ValueError(f"Expected between 2 and {MAX_ORDER} vertices.")
    pairs = vertices * (vertices - 1) // 2
    if claimed_edges is not None and not 0 <= claimed_edges <= pairs:
        raise ValueError("Impossible edge claim.")
    # One upper-triangle record, with at most one final LF or CRLF.
    row = raw.removesuffix(b"\r\n") if raw.endswith(b"\r\n") else raw.removesuffix(b"\n")
    bits = row[::2]
    edges = bits.count(b"1")
    if len(bits) != pairs or row[1::2] != b"," * (pairs - 1) or bits.count(b"0") + edges != pairs:
        raise ValueError("Expected one comma-separated binary upper triangle for this order.")

    neighbors = [[] for _ in range(vertices)]
    for bit, (u, v) in zip(bits, combinations(range(vertices), 2)):
        if bit == ord("1"):
            neighbors[u].append(v)
            neighbors[v].append(u)

    cycle = find_cycle(neighbors)
    return {
        "vertices": vertices, "edges": edges, "c4_free": cycle is None, "cycle": cycle,
        "edge_claim_matches": None if claimed_edges is None else claimed_edges == edges,
    }


def find_cycle(neighbors):
    # Two distinct length-two paths with identical endpoints give four distinct vertices.
    for start, adjacent in enumerate(neighbors):
        via = {}
        for middle in adjacent:
            for end in neighbors[middle]:
                if end <= start:
                    continue
                if end in via:
                    return [start, via[end], end, middle]
                via[end] = middle
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("features", type=Path)
    parser.add_argument("--vertices", required=True, type=int)
    parser.add_argument("--edges", type=int, help="Optional claimed number of edges")
    args = parser.parse_args()
    try:
        if args.features.is_symlink() or not args.features.is_file():
            raise ValueError("Select a regular file.")
        with args.features.open("rb") as stream:
            raw = stream.read(MAX_ORDER * (MAX_ORDER - 1) + 2)
        result = check_graph(raw, args.vertices, args.edges)
    except OSError:
        print("Cannot read the graph.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0 if result["c4_free"] and result["edge_claim_matches"] is not False else 1


if __name__ == "__main__":
    sys.exit(main())
