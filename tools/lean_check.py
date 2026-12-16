"""Plan a Lean candidate check offline, or explicitly submit it to Modal."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


LEAN = Path(__file__).resolve().parent / "lean"
MAX_GOALS = 8
MAX_BYTES = 32768
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
REPAIRS = (
    "by intros; simp_all",
    "by intros; omega",
    "by intros; norm_num",
    "by intros; ring",
    "by intros; linarith",
    "by grind",
)


class InputError(Exception):
    """A message safe to show without printing user input or credentials."""


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate JSON key")
        result[key] = value
    return result


def read_terms(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise InputError(f"each input must fit within {MAX_BYTES} bytes")
    terms = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(terms, dict) or not 1 <= len(terms) <= MAX_GOALS:
        raise InputError(f"expected a JSON object of 1 to {MAX_GOALS} named terms")
    for name, source in terms.items():
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", name):
            raise InputError("invalid label: use letters, digits, underscores or hyphens")
        if not isinstance(source, str) or not source.strip() or "\0" in source:
            raise InputError("expected a nonempty term string with no NUL characters")
    return terms, hashlib.sha256(raw).hexdigest()


def prepare(goals, proofs, repair):
    if goals.keys() != proofs.keys():
        raise InputError("goal and proof labels differ")
    # Keep labels on the client. Send only the terms in reviewer-defined order.
    requests = []
    for name, goal in goals.items():
        candidates = [proofs[name]]
        if repair:
            candidates.extend(term for term in REPAIRS if term != proofs[name])
        item = {"goal": goal, "proofs": candidates}
        item["digest"] = hashlib.sha256(json.dumps(item).encode()).hexdigest()
        requests.append(item)
    return requests


def check_available(name):
    output = subprocess.check_output(
        ["modal", "app", "list", "--json"], timeout=20, stderr=subprocess.PIPE
    )
    apps = json.loads(output)
    if not isinstance(apps, list):
        raise ValueError("missing app list")
    for app in apps:
        fields = {key.lower(): value for key, value in app.items()}
        if fields["description"] == name and fields["state"].lower() != "stopped":
            raise InputError("matching Modal job already active")


def submit(payload, name):
    check_available(name)
    with tempfile.TemporaryDirectory() as directory:
        request = Path(directory, "requests.json")
        response = Path(directory, "results.json")
        request.write_bytes(payload)
        subprocess.run(
            ["modal", "run", "--quiet", "--name", name, "--write-result", str(response),
             str(LEAN / "worker.py") + "::run", "--request", str(request)],
            check=True, capture_output=True, timeout=900,
        )
        return json.loads(response.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def review(request, result):
    """Reject incomplete/inconsistent replies rather than crediting a partial run."""
    if result["digest"] != request["digest"]:
        raise ValueError("result belongs to another request")
    attempts = result["attempts"]
    accepted = result["accepted"]
    elapsed = result["elapsed_ms"]
    axioms = result["axioms"]
    diagnostic = result["diagnostic"]
    proofs = request["proofs"]
    if type(attempts) is not int or not 0 <= attempts <= len(proofs):
        raise ValueError("bad attempt count")
    if type(accepted) is not bool or type(elapsed) is not int or elapsed < 0:
        raise ValueError("bad verdict or timing")
    if not isinstance(axioms, list) or not set(axioms).issubset(ALLOWED_AXIOMS):
        raise ValueError("bad axiom report")
    if not isinstance(diagnostic, str) or len(diagnostic) > 600:
        raise ValueError("bad diagnostic")
    row = {"attempts": attempts, "elapsed_ms": elapsed}
    if accepted:
        if attempts == 0:
            raise ValueError("missing proof")
        row["status"] = "passed"
        row["axioms"] = axioms
        if attempts > 1:
            row["status"] = "repaired"
            row["replacement"] = proofs[attempts - 1]
    else:
        if axioms or attempts not in (0, len(proofs)):
            raise ValueError("incomplete result")
        row["status"] = "invalid_goal" if attempts == 0 else "unresolved"
    if accepted and attempts == 1 and diagnostic:
        raise ValueError("unexpected diagnostic")
    if row["status"] != "passed" and not diagnostic.strip():
        raise ValueError("inconsistent diagnostic")
    if diagnostic:
        row["diagnostic"] = diagnostic
    return row


def run(args):
    goals, goal_hash = read_terms(args.goals)
    proofs, proof_hash = read_terms(args.proofs)
    requests = prepare(goals, proofs, args.repair)
    payload = json.dumps(requests, ensure_ascii=False).encode("utf-8")
    name = "autoresearch-lean-" + hashlib.sha256(payload).hexdigest()[:16]
    report = {
        "mode": "plan", "job": name, "goals_sha256": goal_hash, "proofs_sha256": proof_hash,
        "checker_sha256": hashlib.sha256((LEAN / "Check.lean").read_bytes()).hexdigest(),
        "goals": len(goals), "max_attempts": sum(len(job["proofs"]) for job in requests),
    }
    if args.modal is None:
        return report, 0
    if args.modal != goal_hash:
        raise InputError("goals differ from the supplied SHA-256; review the statement file")
    start = time.monotonic()
    results = submit(payload, name)
    report["wall_ms"] = round((time.monotonic() - start) * 1000)
    if not isinstance(results, list) or len(results) != len(requests):
        raise ValueError("missing result")
    report["mode"] = "modal"
    rows = {}
    for label, request, result in zip(goals, requests, results):
        rows[label] = review(request, result)
    report["results"] = rows
    report["attempts"] = sum(row["attempts"] for row in rows.values())
    # A replacement still needs the author's review and an unchanged-goal replay.
    passed = all(row["status"] == "passed" for row in rows.values())
    return report, 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("goals", type=Path, help="reviewer's JSON object of propositions")
    parser.add_argument("proofs", type=Path, help="matching JSON object of candidate proof terms")
    parser.add_argument("--repair", action="store_true", help="try up to six replacement tactics")
    parser.add_argument("--modal", metavar="GOALS_SHA256",
                        help="submit against the reviewed digest; otherwise only plan offline")
    try:
        report, code = run(parser.parse_args())
    except InputError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (OSError, subprocess.SubprocessError):
        print("File or Modal error. Check inputs and active jobs before retrying.", file=sys.stderr)
        return 2
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print("Invalid input or incomplete verification report.", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
