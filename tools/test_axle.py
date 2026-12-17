"""Offline AXLE contract tests. Replace the HTTPS transport on every invocation."""

import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import axle


PROOF = "import Mathlib\ntheorem demo (n : Nat) : n + 0 = n := rfl\n"
STATEMENT = PROOF.replace("rfl", "by sorry")


def messages():
    return {"errors": [], "warnings": [], "infos": []}


def verified():
    return {"okay": True, "failed_declarations": [], "content": PROOF,
            "lean_messages": messages(), "tool_messages": messages(), "timings": {}}


class AxleTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.statement = self.root / "goal.lean"
        self.proof = self.root / "proof.lean"
        self.statement.write_text(STATEMENT)
        self.proof.write_text(PROOF)
        self.verify = ["verify", self.statement, self.proof, "--public"]
        transport = patch("http.client.HTTPSConnection")
        self.connect = transport.start()
        self.addCleanup(transport.stop)
        self.conn = self.connect.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def cli(self, *args, reply=None):
        if reply is not None:
            self.response.read.return_value = json.dumps(reply).encode()
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = axle.main([str(arg) for arg in args])
        self.assertNotIn(str(self.root), out.getvalue())
        self.assertNotIn("untrusted detail", out.getvalue())
        return code

    def test_strict_verification_is_anonymous(self):
        with patch.dict(os.environ, {"AXLE_API_KEY": "unused-key", "HTTPS_PROXY": "unused-proxy"}):
            self.assertEqual(self.cli(*self.verify, reply=verified()), 0)
        self.assertEqual(self.connect.call_args.args[0], "axle.axiommath.ai")
        self.conn.request.assert_called_once()
        call = self.conn.request.call_args
        self.assertEqual(call.args[:2], ("POST", "/api/v1/verify_proof"))
        self.assertNotIn("unused-key", str(call))
        self.assertNotIn("unused-proxy", str(self.connect.call_args))
        headers = {k.lower() for k in call.kwargs["headers"]}
        self.assertTrue(headers.isdisjoint({"authorization", "cookie", "x-api-key"}))
        payload = json.loads(call.kwargs["body"])
        self.assertEqual(payload["content"], PROOF)
        self.assertEqual(payload["formal_statement"], STATEMENT)
        self.assertEqual(payload["environment"], "lean-4.36.0")
        self.assertIs(payload["ignore_imports"], False)
        self.assertIs(payload["allow_statement_axioms"], False)
        self.assertIs(payload["allow_bv_decide"], False)
        self.assertEqual(payload["permitted_sorries"], [])
        self.assertNotIn(str(self.root), str(payload))
        self.conn.close.assert_called_once()

    def test_public_consent_required_before_upload(self):
        for command in (["check", self.proof], self.verify[:-1], ["goals", self.statement]):
            for flags in ([], ["--pub"]):
                with self.subTest(command=command[0], flags=flags):
                    self.assertEqual(self.cli(*command, *flags), 2)
        self.connect.assert_not_called()

    def test_no_upload_of_invalid_files(self):
        link = self.root / "alias.lean"
        link.symlink_to(self.proof)
        empty = self.root / "empty.lean"
        empty.touch()
        for path in (empty, link, self.root / "missing.lean", self.root):
            self.assertEqual(self.cli("check", path, "--public"), 2)
        self.connect.assert_not_called()

    def test_wrong_statement_is_rejected(self):
        result = verified()
        result["okay"] = False
        result["failed_declarations"] = ["demo"]
        result["tool_messages"]["errors"] = ["untrusted detail"]
        self.assertEqual(self.cli(*self.verify, reply=result), 1)

    def test_success_flag_cannot_hide_failures(self):
        for name in ("lean_messages", "tool_messages"):
            result = verified()
            result[name]["errors"] = ["untrusted detail"]
            self.assertNotEqual(self.cli(*self.verify, reply=result), 0)
        result = verified()
        result["failed_declarations"] = ["demo"]
        self.assertNotEqual(self.cli(*self.verify, reply=result), 0)
        # AXLE check can return okay=true for a proof with placeholders.
        self.assertNotEqual(self.cli("check", self.statement, "--public", reply=result), 0)
        call = self.conn.request.call_args
        self.assertEqual(call.args[:2], ("POST", "/api/v1/check"))
        self.assertIs(json.loads(call.kwargs["body"])["theorems_only"], False)

    def test_malformed_success_cannot_pass(self):
        for update in ({"okay": 1}, {"okay": "true"}, {"failed_declarations": None},
                       {"lean_messages": {}}, {"tool_messages": {"errors": ""}}):
            self.assertEqual(self.cli(*self.verify, reply={**verified(), **update}), 2)
        for reply in ([], {"okay": True}, {"error": "untrusted detail"}):
            self.assertEqual(self.cli(*self.verify, reply=reply), 2)

    def test_conflicting_flags_are_not_last_write_wins(self):
        body = json.dumps(verified()).encode()
        self.response.read.return_value = b'{"okay": false, ' + body[1:]
        self.assertEqual(self.cli(*self.verify), 2)

    def test_transport_failure_cannot_pass(self):
        for status in (307, 429, 503):
            self.response.status = status
            self.assertEqual(self.cli(*self.verify, reply=verified()), 2)
        self.assertEqual(self.conn.request.call_count, 3)
        self.response.status = 200
        self.response.read.return_value = b"untrusted detail"
        self.assertEqual(self.cli(*self.verify), 2)
        self.conn.getresponse.side_effect = TimeoutError("untrusted detail")
        self.assertEqual(self.cli(*self.verify), 2)

    def test_environments_requires_pinned_toolchain(self):
        env = {"name": "lean-4.36.0", "lean_toolchain": "leanprover/lean4:v4.36.0",
               "imports": "import Mathlib"}
        self.assertEqual(self.cli("environments", reply=[env]), 0)
        self.assertEqual(self.conn.request.call_args.args[:2], ("GET", "/v1/environments"))
        self.assertNotEqual(self.cli("environments", reply=[dict(env, imports="")]), 0)
        self.assertNotEqual(self.cli("environments", reply=[]), 0)

    def test_goal_extraction_cannot_replace_input(self):
        reply = {"lemma_names": ["demo.sorried"], "content": STATEMENT,
                 "lean_messages": messages(), "tool_messages": messages(), "timings": {}}
        output = self.root / "draft.lean"
        self.assertEqual(self.cli("goals", self.statement, "--public", "--output", output,
                                  reply=reply), 0)
        self.assertEqual(self.conn.request.call_args.args[:2], ("POST", "/api/v1/sorry2lemma"))
        self.assertEqual(output.read_text(), STATEMENT)
        self.assertEqual(self.cli("goals", self.statement, "--public", "--output", self.proof,
                                  reply=reply), 2)
        self.assertEqual(self.proof.read_text(), PROOF)
        self.conn.request.assert_called_once()
