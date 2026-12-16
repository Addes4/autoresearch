# Does the proof establish the stated theorem?

Ask an independent reviewer to translate the paper’s claim into Lean before seeing the proposed proof. Freeze the definitions, hypotheses, conclusion and intended imports. Record the statement alongside the paper’s theorem number. A proof can compile even if its author added a stronger assumption.

## Try a positive and negative control

The [statement](../examples/lean/statement.lean) asks whether `1 + n = n + 1` for every natural number. Its `sorry` marks the slot for the proof. The [full proof](../examples/lean/proof.lean) uses commutativity. The [weaker version](../examples/lean/wrong.lean) adds the assumption `n = 0`. Both versions compile separately with Lean 4.36.0.

```sh
lean examples/lean/proof.lean
lean examples/lean/wrong.lean
```

## Optional public checks with AXLE

Axiom offers a [free hosted service](https://axiommath.ai/research/releasing-axle/) with [anonymous access](https://api.axle.axiommath.ai/v1/docs/setup/configuration/). The [client](../tools/axle.py) needs no account or API key. Use only its free anonymous mode. If access requires payment or credentials, continue locally.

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

Build the reviewed proof in an isolated checkout of its pinned project with `lake build`. Inspect the dependencies and `#print axioms` output for every claimed result. Reject unfinished proofs and unapproved assumptions. Axiom’s separate [repair tool](https://api.axle.axiommath.ai/v1/docs/tools/repair_proofs/) can insert `sorry`. Treat suggestions as drafts and check them again.

The local build and independent statement review govern publication. If the checks disagree, compare toolchains, dependency revisions, imports and theorem signatures. Keep the affected claim on its branch until the discrepancy is explained.

## Optional construction search

For an extremal problem, [Axplorer](https://github.com/AxiomMath/axplorer) can suggest constructions. Plan a [matched comparison](comparison.md) with a simple baseline using available local compute only. Verify each candidate’s constraints and objective independently. For the square problem, use the [offline graph checker](axplorer.md). A feasible construction can prove a bound. Optimality requires a separate argument.
