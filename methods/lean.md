# Check a candidate proof against a fixed proposition

Ask an independent reviewer to translate the paper’s claim into Lean before seeing the proposed proof. Freeze the definitions, hypotheses, conclusion and intended imports. Record the statement alongside the paper’s theorem number. A proof can compile even if its author added a stronger assumption.

Use the [batch client](#run-the-example) for individual terms or the [optional AXLE client](#optional-public-checks-with-axle) for approved public files. Both are preliminary checks. The [release check](#release-checks) covers the full project.

Can Lean close a small goal before another model call is needed? The
[client](../tools/lean_check.py) pairs a reviewer's goals with an author's
proof terms by label. It can try a few complete replacements for a failed
proof. It never edits either input.

## Run the example

From the repository root with Python 3.9 or later:

```sh
python3 -IB tools/lean_check.py tools/lean/goals.json tools/lean/proofs.json --repair
```

This is an offline **plan**. It checks the JSON and reports input hashes and
an upper bound of 14 proof attempts for two goals. It neither runs Lean nor
contacts a service. Review the [goals](../tools/lean/goals.json) independently
of the [proofs](../tools/lean/proofs.json). Retain the `goals_sha256` of the
reviewed bytes; do not recalculate the approved digest from a new submission.

For a live check, use an authenticated [Modal CLI](https://modal.com/docs/guide)
and a trusted checkout of the checker. This step sends the terms to Modal and
**can incur compute charges**, including image preparation on a cold start.
The digest below belongs to the example goals.

```sh
python3 -IB tools/lean_check.py tools/lean/goals.json tools/lean/proofs.json \
  --repair --modal 92e3a580332cb4b4fb0f1c37b21c40ff12521563bbc2207792215c37a04e552f
```

The example deliberately gives the difference of squares an invalid `rfl`
proof. Expect `successor: passed`, `difference: repaired` and **exit 1**.
The replacement in the tested example was `by intros; ring`. Review it:
`intros` introduces the two integers and `ring` checks their polynomial
identity. Put the returned `replacement` in a private copy of the proofs
and rerun with that copy, the same goal digest and no `--repair`. Expect
both proofs to pass on the first attempt, **exit 0**.

## Supply your own inputs

Each file is a UTF-8 JSON object with the same 1–8 unique labels, up to
32 KiB per file. Start each label with an ASCII letter, followed by up to
63 ASCII letters, digits, underscores or hyphens. Use one **closed proposition**
per goal, such as `∀ n : ℕ, n < n + 1`. Write the proof as one term, such as
`fun n => Nat.lt_succ_self n` or `by intro n; omega`. Bind hypotheses in the
goal. Imports, theorem headers, entire files and project-specific environments
are outside this interface.

The [Lean checker](../tools/lean/Check.lean) resolves each goal as a `Prop`
before parsing a candidate. It keeps the imports in memory across the batch,
restoring Lean's command state between attempts and between goals. It rejects
unresolved variables, placeholders in the elaborated term, warnings and errors. It asks Lean's
kernel to check a theorem of the fixed type and inspects its transitive axioms.
Only `propext`, `Classical.choice` and `Quot.sound` are permitted.

With `--repair`, a failed term gets up to six alternatives in order:
`simp_all`, `omega`, `norm_num`, `ring`, `linarith` (each after `intros`),
then `grind`. The first success stops the search. An exact duplicate of the
submitted term is skipped. No agent, API-based prover or background service
is started.

| Result | Meaning |
| --- | --- |
| `passed` | The supplied term checked. `axioms` belongs to that proof. |
| `repaired` | A different term checked. `axioms` belongs to the suggested replacement. |
| `unresolved` | No attempted term checked. This does not disprove the goal. |
| `invalid_goal` | Lean could not resolve the proposition. No proof was attempted. |

Exit 0 means a valid offline plan or all submitted proofs passed in Modal
mode. Check `mode` before recording evidence. Exit 1 means at least one
original proof or goal failed. Exit 2 means an input, digest, job or
verification protocol error; there is no usable verdict. The first diagnostic
is limited to 600 characters and may quote private input. Keep live reports
in private notes.

## Runtime and trust limits

- The [worker](../tools/lean/worker.py) verifies the Lean 4.36.0 Linux archive
  digest and the [Mathlib revision](https://github.com/leanprover-community/mathlib4/tree/fc4f59e577feb1a4956671bc04ac18aaaf8cd842).
  The image caches only the dependencies of the imports in `Check.lean`.
- Each batch uses one disposable container, one Lean thread, up to two CPUs
  and 6 GiB of memory. The checker sets 200,000 heartbeats per elaboration.
  The Lean process has 90 seconds, the function has 120 seconds and the
  submission client waits up to 15 minutes including image setup. A timeout
  invalidates the batch. `elapsed_ms` measures a goal and its attempts;
  `wall_ms` includes submission and startup. Neither is a price estimate.
- Before launch the client checks for an active app with the same input-derived
  job name. This is a best-effort check, not a distributed lock. Assign one
  submitter. After interruption, check `modal app list` and saved results
  before any manual retry. There is no local Lean fallback.
- Only use reviewed terms. Lean tactics can run code. The function blocks
  network access, restricts Modal access and provides no project checkout or
  credentials to Lean. State restoration is not a sandbox for hostile inputs.
  Never execute a contributor's own checker to review their proof.
- This checks the proposition provided, not whether it matches a paper.
  For publication, [review the exact revision](review.md), replay the complete
  project in a clean pinned environment and audit its endpoint axioms.

## Testing

`python3 -B -m unittest discover -s tools` exercises the offline client with
synthetic inputs and simulated responses. It does not exercise the Lean
kernel or Modal. Use the opt-in example above for a live test. As a negative
control, try `fun n => Nat.le_succ n` for `successor` without repairs. It
proves the weaker `n ≤ n + 1` and must be rejected against `n < n + 1`.

## Optional public checks with AXLE

The [statement](../examples/lean/statement.lean) asks whether `1 + n = n + 1` for every natural number. Its `sorry` marks the slot for the proof. The [full proof](../examples/lean/proof.lean) uses commutativity. The [weaker version](../examples/lean/wrong.lean) adds the assumption `n = 0`. Both versions compile separately with Lean 4.36.0.

Axiom offers a [free hosted service](https://axiommath.ai/research/releasing-axle/) with [anonymous access](https://api.axle.axiommath.ai/v1/docs/setup/configuration/). The [client](../tools/axle.py) needs no account or API key. Use only its free anonymous mode. If access requires payment or credentials, skip the hosted check.

**Every file passed with `--public` is sent to Axiom, including comments.** Use only the synthetic examples below or material already public and explicitly approved for transmission. Never send drafts, private data, secrets, local paths or unreviewed code. Review inputs and returned code before use. Keep the network commands out of automated tests.

```sh
python3 -I tools/axle.py environments
python3 -I tools/axle.py check examples/lean/proof.lean --public
python3 -I tools/axle.py verify examples/lean/statement.lean examples/lean/proof.lean --public
python3 -I tools/axle.py goals examples/lean/statement.lean --public
```

The client targets Lean 4.36.0 with Mathlib. [Check](https://api.axle.axiommath.ai/v1/docs/tools/check/) detects Lean errors. [Verify](https://api.axle.axiommath.ai/v1/docs/tools/verify_proof/) compares a candidate with the frozen statement. [Goals](https://api.axle.axiommath.ai/v1/docs/tools/sorry2lemma/) isolates missing arguments for separate agents. It reports a count by default. To inspect the proposed lemmas, give `goals` an `--output` path to a new file outside the repository. Treat the output as untrusted. Successful extraction can leave open goals.

Run the negative control separately. Expect rejection with exit code 1. Exit code 2 indicates a usage, service or protocol problem and gives no verdict on the mathematics.

```sh
python3 -I tools/axle.py verify examples/lean/statement.lean examples/lean/wrong.lean --public
```

## Release checks

On an isolated Modal worker, run `lake build` from a clean checkout of the reviewed revision with its pinned toolchain and dependencies. Inspect the `#print axioms` output for every claimed result. Reject unfinished proofs and unapproved assumptions. Axiom’s separate [repair tool](https://api.axle.axiommath.ai/v1/docs/tools/repair_proofs/) can insert `sorry`. Treat suggestions as drafts and check them again.

The independent pinned build and statement review govern publication. If the checks disagree, compare toolchains, dependency revisions, imports and theorem signatures. Keep the affected claim on its branch until the discrepancy is explained.

## Optional construction search

For an extremal problem, [Axplorer](https://github.com/AxiomMath/axplorer) can suggest constructions. Plan a [matched comparison](comparison.md) with a simple baseline within the approved compute budget. Verify each candidate’s constraints and objective independently. For the square problem, use the [offline graph checker](axplorer.md). A feasible construction can prove a bound. Optimality requires a separate argument.
