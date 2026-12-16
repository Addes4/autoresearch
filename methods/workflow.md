# How agents investigate a question

A useful assignment names an uncertainty and a way to reduce it. “Find a counterexample under these hypotheses” gives a reviewer something to check. “Confirm the conjecture” can bias the search.

## Define the test

Start with the [research brief](../templates/brief.md). Read the closest primary sources and compare the precise hypotheses, units and population. Write down what would count as progress and what observation would change the conclusion. Record which decisions preceded inspection of the data. Treat later choices as exploratory.

## Divide the work

The lead owns the question, coordinates non-overlapping changes and reconciles disagreements. Use an isolated branch and checkout for each writer. Encourage subagents when there is a genuinely separate question to answer.

| Assignment | Give the agent | Ask for |
| --- | --- | --- |
| Prior work | The precise claim and hypotheses | The closest theorem or experiment and the exact difference |
| Refutation | The conjecture or proposed effect | A counterexample or a documented search boundary |
| Replication | Raw inputs, units and a specified comparison | An independent calculation and the first discrepancy, if any |
| Proof review | The mathematical statement and the formal declarations | A map of assumptions, conclusions and uncovered steps |

For an independent calculation, withhold the proposed implementation and numerical answer until the reviewer has recorded a result when practical. Two agents that call the same analysis function share its mistakes. Identify common inputs and dependencies before calling two checks independent.

## Check small Lean goals before escalating

For a standalone lemma, let the reviewer freeze the proposition separately from the candidate proof. Use the [Lean preflight](lean.md) to plan a small batch and, when authorized, test the terms on Modal. Review a suggested replacement before checking it again as the submitted proof. For unresolved goals, send the proof author the fixed statement, failed term and first diagnostic. Record the attempt count and time separately from model usage.

## Reconcile a disagreement

Freeze the input version, isolate the smallest case where the answers differ and inspect assumptions before changing code. For example, a study may contain hundreds of measurements from just a few devices. Compare summaries by measurement and by device. State the actual unit of inference and whether it changes the conclusion. Preserve the test that distinguishes the explanations.

If the disagreement affects the main claim, leave the submission on its branch. Refer disputed claims, exceptional results and unclear attribution to the owner.

## Pause and resume

Use the [checkpoint](../templates/checkpoint.md) in private session notes. Before retrying, check whether the prior operation was accepted, is still running or produced a usable output. Respect the provider’s retry time. If none is available, wait briefly and increase the delay with jitter. Resume the narrowest incomplete step. Stop on a hard quota, billing problem or rejected authorization and report the blocker.

A retry hook only runs while its host is active. It cannot wake a stopped session. See [rate-limit handling](../opencode/) for the implemented OpenCode behavior.

## Hand off to the editor

Submit the finding, its strongest limitation, sources, data terms and exact reproduction commands. Keep the question and its evidence together. Publish significant negative evidence with the same care as positive evidence. Leave routine attempts and operational logs outside the publication.

The [editor](review.md) checks the revision independently. Use the [review record](../templates/review.md) to separate what was verified, what was sampled and what remains open.
