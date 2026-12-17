"""Anonymous AXLE checks for reviewed, public, self-contained Lean files."""

import argparse
import http.client
import json
from pathlib import Path
import sys


ENVIRONMENT = "lean-4.36.0"
MAX_SOURCE = 256 * 1024
MAX_REPLY = 4 * 1024 * 1024
ENDPOINTS = {"check": "check", "verify": "verify_proof", "goals": "sorry2lemma"}


class Problem(Exception):
    """Message safe to show even when the file or response contains secrets."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Problem("Invalid arguments. Uploads require --public. See --help.")


def unique(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise Problem("AXLE response has duplicate keys.")
    return record


def request(endpoint, payload=None):
    """A direct TLS connection never follows redirects or reads API credentials."""
    if endpoint == "environments" and payload is None:
        method, body, headers = "GET", None, {}
    elif endpoint in ENDPOINTS.values() and isinstance(payload, dict):
        method = "POST"
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json"}
    else:
        raise Problem("Unknown AXLE operation.")
    headers.update({"User-Agent": "autoresearch/1.0", "Accept": "application/json"})
    conn = http.client.HTTPSConnection("axle.axiommath.ai", timeout=90)
    try:
        route = "/v1/" if method == "GET" else "/api/v1/"
        conn.request(method, route + endpoint, body=body, headers=headers)
        response = conn.getresponse()
        if response.status == 429:
            raise Problem("AXLE rate limited. Respect the provider delay before retrying.")
        if response.status != 200:
            raise Problem(f"AXLE HTTP {response.status}. No result accepted.")
        raw = response.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise Problem("AXLE response exceeds the size limit.")
        return json.loads(raw, object_pairs_hook=unique)
    finally:
        conn.close()


def source(path):
    if path.suffix != ".lean" or path.is_symlink() or not path.is_file():
        raise Problem("Select a regular .lean file without a symlink.")
    with path.open("rb") as stream:
        raw = stream.read(MAX_SOURCE + 1)
    if not raw.strip() or len(raw) > MAX_SOURCE or b"\x00" in raw:
        raise Problem("Expected nonempty Lean text up to 256 KiB per file.")
    return raw.decode("utf-8")


def environments():
    rows = request("environments")
    if not isinstance(rows, list) or not any(
        isinstance(row, dict) and row.get("name") == ENVIRONMENT
        and row.get("lean_toolchain") == "leanprover/lean4:v4.36.0"
        and row.get("imports") == "import Mathlib" for row in rows
    ):
        raise Problem("Required Lean 4.36.0 environment with Mathlib unavailable.")
    print(f"{ENVIRONMENT} with Mathlib available.")
    return 0


def inspect_result(action, result, output=None):
    if not isinstance(result, dict):
        raise Problem("Invalid AXLE reply.")
    errors = 0
    for name in ("lean_messages", "tool_messages"):
        messages = result.get(name)
        if not isinstance(messages, dict) or not isinstance(messages.get("errors"), list):
            raise Problem("Missing AXLE diagnostics.")
        errors += len(messages["errors"])
    if action == "goals":
        names = result.get("lemma_names")
        content = result.get("content")
        if (not isinstance(names, list) or not all(isinstance(n, str) and n for n in names)
                or not isinstance(content, str) or not content.strip()):
            raise Problem("Incomplete AXLE goal extraction.")
        if errors:
            print(f"Goal extraction returned {errors} errors.", file=sys.stderr)
            return 1
        if output is not None:
            with output.open("xb") as stream:
                stream.write(content.encode())
        print(f"Lemmas extracted: {len(names)}. Treat output as untrusted. No proof verified.")
        return 0

    failed = result.get("failed_declarations")
    if type(result.get("okay")) is not bool or not isinstance(failed, list):
        raise Problem("Missing AXLE proof status.")
    if not result["okay"] or errors or failed:
        print(f"AXLE rejected {action}. Errors {errors}, failed declarations {len(failed)}.",
              file=sys.stderr)
        return 1
    print(f"AXLE {action} passed. Confirm independently with the pinned project build.")
    return 0


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("environments", help="Check public Lean and Mathlib availability")
    for action in ENDPOINTS:
        command = commands.add_parser(action, allow_abbrev=False)
        if action == "verify":
            command.add_argument("statement", type=Path)
        command.add_argument("file", type=Path)
        command.add_argument("--public", action="store_true", required=True,
                             help="Send all reviewed public text including comments to AXLE")
        if action == "goals":
            command.add_argument("--output", type=Path, help="New file for untrusted Lean text")
    try:
        args = parser.parse_args(argv)
        if args.action == "environments":
            return environments()
        output = getattr(args, "output", None)
        if output is not None and (output.exists() or output.is_symlink()):
            raise Problem("Refusing to overwrite an existing output.")
        payload = dict(content=source(args.file), environment=ENVIRONMENT,
                       timeout_seconds=60, ignore_imports=False)
        if args.action == "verify":
            payload.update(formal_statement=source(args.statement), permitted_sorries=[],
                           allow_bv_decide=False, allow_statement_axioms=False)
        elif args.action == "check":
            payload["theorems_only"] = False
        result = request(ENDPOINTS[args.action], payload)
        return inspect_result(args.action, result, output)
    except Problem as error:
        print(error, file=sys.stderr)
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        print("File, network or JSON error. No result accepted.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
