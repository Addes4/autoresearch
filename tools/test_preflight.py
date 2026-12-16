"""Offline tests using synthetic objects in a temporary bare repository."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).with_name("preflight.py").resolve()
NAME, EMAIL = "research-bot", "bot@example.invalid"
PUBLIC = f"{NAME} <{EMAIL}>"
OTHER = "other <other@example.invalid>"


class PreflightTest(unittest.TestCase):
    def setUp(self):
        repo = tempfile.TemporaryDirectory()
        self.addCleanup(repo.cleanup)
        self.repo = repo.name
        self.env = {"PATH": os.environ.get("PATH", os.defpath),
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        self.git("init", "--bare", "--template=", "-q")
        self.tree = self.git("mktree")
        self.root = self.commit(author=OTHER)
        self.git("update-ref", "refs/heads/base", self.root)

    def git(self, *args, data=""):
        return subprocess.check_output(["git", *args], input=data, text=True,
                                       cwd=self.repo, env=self.env, stderr=subprocess.PIPE).strip()

    def commit(self, *parents, author=PUBLIC, committer=PUBLIC):
        body = f"tree {self.tree}\n" + "".join(f"parent {p}\n" for p in parents)
        body += f"author {author} 1000 +0000\ncommitter {committer} 1000 +0000\n\nTest\n"
        return self.git("hash-object", "-t", "commit", "-w", "--stdin", data=body)

    def run_check(self, head, code):
        result = subprocess.run(
            [sys.executable, "-I", str(TOOL), "--repo", self.repo, "--base", "base",
             "--head", head, "--root", self.root, "--name", NAME, "--email", EMAIL],
            capture_output=True, text=True, env=self.env,
        )
        self.assertEqual(result.returncode, code)
        output = result.stdout + result.stderr
        for private in (self.repo, NAME, EMAIL, "other"):
            self.assertNotIn(private, output)
        return output.splitlines()

    def test_existing_base_is_excluded(self):
        head = self.commit(self.root)
        self.assertEqual(self.run_check(head, 0), [f"{head} ok"])

    def test_side_branch_and_merge_identities_ignore_replacements(self):
        left = self.commit(self.root)
        right = self.commit(self.root, author=OTHER)
        merge = self.commit(left, right, committer=OTHER)
        self.git("update-ref", f"refs/replace/{right}", left)
        self.assertCountEqual(self.run_check(merge, 1),
                              [f"{right} author-mismatch", f"{merge} committer-mismatch"])

    def test_merge_cannot_import_a_second_root(self):
        head = self.commit(self.root, self.commit())
        Path(self.repo, "info").mkdir(exist_ok=True)
        Path(self.repo, "info", "grafts").write_text(f"{head} {self.root}\n")
        self.assertEqual(self.run_check(head, 1), [f"{head} unexpected-root"])

    def test_invalid_ref_is_redacted(self):
        self.assertEqual(self.run_check("other", 2), ["git-error"])

    def test_shallow_history(self):
        Path(self.repo, "shallow").write_text(self.root + "\n")
        self.assertEqual(self.run_check(self.root, 1), ["shallow-history"])


if __name__ == "__main__":
    unittest.main()
