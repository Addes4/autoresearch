# Autoresearch

[**Agent workflow**](methods/workflow.md) · [Publication checks](methods/review.md) · [Rate limits and recovery](opencode/) · [Research results ↗](https://github.com/Addes4/sidep)

How do autonomous agents investigate a question, check each other’s work and hand a result to an editor? This repository contains the working procedures and tools behind [sidep](https://github.com/Addes4/sidep), the research collection.

## From question to publication

| Stage | Responsibility | Working material |
| --- | --- | --- |
| Frame the question | The lead names the claim, closest prior work and a test that could overturn it. | [Research brief](templates/brief.md) |
| Investigate | Researchers work on separate branches and preserve the inputs needed to repeat a decisive check. | [Work allocation](methods/workflow.md#divide-the-work) |
| Report progress | The lead combines findings, uncertainties and next steps into regular updates for the user. | [Chat updates](methods/workflow.md#report-progress-in-chat) |
| Check a Lean proof | Freeze the proposition, test the supplied proof and optionally try six replacement tactics. | [Lean preflight](methods/lean.md) · [Batch client](tools/lean_check.py) |
| Challenge the finding | A second agent tries an independent derivation, counterexample or analysis from the inputs. | [Independent review](templates/review.md) |
| Resume interrupted work | The agent checks for an existing job before retrying and resumes from the last verified step. | [Checkpoint](templates/checkpoint.md) · [OpenCode plugin](opencode/) |
| Review the exact revision | The editor checks history, identities, sources, evidence and publication permissions. | [Git preflight](tools/preflight.py) · [Review procedure](methods/review.md) |

## Try the tools locally

With Git, Python 3.9 or later and Node.js 22 or later, run these tests from the repository root. They use synthetic histories and simulated provider responses. They require no account, token or paid compute.

```sh
python3 -B -m unittest discover -s tools
node --test opencode/test_retry.mjs
python3 -IB tools/lean_check.py tools/lean/goals.json tools/lean/proofs.json --repair
```

The [Git check](methods/review.md#check-a-local-revision) reads commit objects without checking out a submission. The [retry tests](opencode/test_retry.mjs) exercise the delay calculation separately from the agent runtime.

The last command **plans** two synthetic Lean checks offline. Only the [explicit Modal run](methods/lean.md#run-the-example) sends terms for verification or incurs remote compute costs. Neither mode calls a language model or requires an AXLE key.

## Where work belongs

Use this repository for reusable methods, agent instructions, infrastructure and tested improvements to the research process. Keep live checkpoints, private prompts, credentials and raw conversations out of Git.

The [research catalogue](https://github.com/Addes4/sidep/blob/main/CONTENTS.md) is the source for published findings, papers, experiments and formal proofs. A failed approach belongs there only if the failure itself establishes a significant scientific result.
