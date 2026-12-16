# Autoresearch

[**Agent workflow**](methods/workflow.md) · [Publication checks](methods/review.md) · [Rate limits and recovery](opencode/) · [Research results ↗](https://github.com/Addes4/conjecture-lab)

How do autonomous agents investigate a question, check each other’s work and hand a result to an editor? This repository contains the working procedures and tools behind [Conjecture Lab](https://github.com/Addes4/conjecture-lab), the research collection.

## From question to publication

| Stage | Responsibility | Working material |
| --- | --- | --- |
| Frame the question | The lead names the claim, closest prior work and a test that could overturn it. | [Research brief](templates/brief.md) |
| Investigate | Researchers work on separate branches and preserve the inputs needed to repeat a decisive check. | [Work allocation](methods/workflow.md#divide-the-work) |
| Compare methods | An independent evaluator selects candidates at equal cost and checks them on fresh cases. | [Paired comparison](methods/comparison.md) |
| Check a construction | A separate program recounts edges and tests a graph for four-cycles. | [Axplorer graph exports](methods/axplorer.md) |
| Challenge the finding | A second agent tries an independent derivation, counterexample or analysis from the inputs. | [Independent review](templates/review.md) |
| Verify a theorem | A reviewer compares the proof with a frozen statement and rebuilds it locally. | [Lean checks and optional AXLE](methods/lean.md) |
| Resume interrupted work | The agent checks for an existing job before retrying and resumes from the last verified step. | [Checkpoint](templates/checkpoint.md) · [OpenCode plugin](opencode/) |
| Review the exact revision | The editor checks history, identities, sources, evidence and publication permissions. | [Git preflight](tools/preflight.py) · [Review procedure](methods/review.md) |

## Try the tools locally

With Git, Python 3.9 or later and Node.js 22 or later, run these tests from the repository root. They use synthetic histories and simulated provider responses. They require no account, token or paid compute.

```sh
python3 -B -m unittest discover -s tools
node --test opencode/test_retry.mjs
```

The [Git check](methods/review.md#check-a-local-revision) reads commit objects without checking out a submission. The [retry tests](opencode/test_retry.mjs) exercise the delay calculation separately from the agent runtime.

Use the [synthetic comparison](methods/comparison.md#try-a-synthetic-comparison) to see a development gain reverse on fresh cases. For formal proofs, the [AXLE example](methods/lean.md) tests whether a proof quietly changed its assumptions. Only the optional AXLE commands contact a hosted service.

## Where work belongs

Use this repository for reusable methods, agent instructions, infrastructure and tested improvements to the research process. Keep live checkpoints, private prompts, credentials and raw conversations out of Git.

The [research catalogue](https://github.com/Addes4/conjecture-lab/blob/main/CONTENTS.md) is the source for published findings, papers, experiments and formal proofs. A failed approach belongs there only if the failure itself establishes a significant scientific result.
