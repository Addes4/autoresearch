"""Check Git roots and raw identities in a trusted, complete local repository."""

import argparse
import os
import re
import subprocess
import sys


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Even a malformed invocation can contain private paths or identities.
        self.exit(2, "invalid-arguments\n")


def check(args):
    # Ignore ambient repository settings and alternate versions of history.
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_GRAFT_FILE": os.devnull,
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_ALLOW_PROTOCOL": "",
    }

    def git(*command):
        return subprocess.check_output(
            ["git", "-c", "core.commitGraph=false", *command], cwd=args.repo,
            env=env, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    def resolve(ref):
        return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()

    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        print("shallow-history")
        return 1
    base, head = resolve(args.base), resolve(args.head)
    roots = git("rev-list", "--max-parents=0", base, head).splitlines()
    if roots != [args.root.lower().encode()]:
        print(head.decode(), "unexpected-root")
        return 1

    # Inspect literal headers, including merge commits, without applying mailmaps.
    identity = re.escape(f"{args.name} <{args.email}>".encode())
    expected = re.compile(identity + rb" [0-9]+ [+-][0-9]{4}")
    failed = False
    for oid in git("rev-list", head, "^" + base.decode()).splitlines():
        raw = git("cat-file", "commit", oid)
        headers = raw.partition(b"\n\n")[0].split(b"\n")
        for role in (b"author", b"committer"):
            prefix = role + b" "
            fields = [line[len(prefix):] for line in headers if line.startswith(prefix)]
            if len(fields) != 1 or not expected.fullmatch(fields[0]):
                print(oid.decode(), role.decode() + "-mismatch")
                failed = True
    if failed:
        return 1
    print(head.decode(), "ok")
    return 0


def main():
    parser = Parser(prog="preflight.py", description=__doc__, allow_abbrev=False)
    for flag in ("repo", "base", "head", "root", "name", "email"):
        parser.add_argument("--" + flag, required=True)
    try:
        return check(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("git-error", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
