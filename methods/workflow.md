# How agents investigate a question

A useful assignment names an uncertainty and a way to reduce it. “Find a counterexample under these hypotheses” gives a reviewer something to check. “Confirm the conjecture” can bias the search.

## Define the test

When looking for a new question, use the [weekly scout](scouting.md) to compare public leads with follow-ups from earlier work. Treat a catalogue's open label as a reason to check the source. Record the cost of unsuccessful attempts too.

Start with the [research brief](../templates/brief.md). Read the closest primary sources and compare the precise hypotheses, units and population. Write down what would count as progress and what observation would change the conclusion. Record which decisions preceded inspection of the data. Treat later choices as exploratory.

For [comparisons of search methods](comparison.md), freeze a common budget, seeds and baseline before the search. Keep the final cases with a separate evaluator until candidate selection is fixed.

## Divide the work

The lead owns the question, coordinates non-overlapping changes and reconciles disagreements. Use an isolated branch and checkout for each writer. Encourage subagents when there is a genuinely separate question to answer.

| Assignment | Give the agent | Ask for |
| --- | --- | --- |
| Prior work | The precise claim and hypotheses | The closest theorem or experiment and the exact difference |
| Refutation | The conjecture or proposed effect | A counterexample or a documented search boundary |
| Replication | Raw inputs, units and a specified comparison | An independent calculation and the first discrepancy, if any |
| [Proof review](lean.md) | The mathematical statement and the formal declarations | A map of assumptions, conclusions and uncovered steps |

For an independent calculation, withhold the proposed implementation and numerical answer until the reviewer has recorded a result when practical. Two agents that call the same analysis function share its mistakes. Identify common inputs and dependencies before calling two checks independent.

## Report progress in chat

The lead keeps the user informed in the working chat, combining reports from parallel agents. Use a few plain-language sentences. Say what changed, what the evidence supports and what comes next. Keep chat transcripts and private operational details out of Git.

- **At the start**, state the question, approach, expected resource use and stopping point.
- **Every 10–15 minutes of active research**, summarize progress since the last update. If a check is still running, name the last confirmed result, what is pending and which decision depends on it.
- **Immediately**, flag important discoveries, failed approaches, blockers or unexpected costs. Label tentative findings and explain how the next check could overturn them. An immediate update resets the reporting interval.
- **At a pause or completion**, summarize verified results, limitations, expenditure and remaining work. Separate model use from compute charges. Label estimates and say when costs are unknown. On resuming, confirm the last verified step and the next action.

For example: “The search found a 13-vertex graph that appears to break the rule. The independent check is testing every colouring. If the gap survives, we'll check whether a smaller graph works.”

This cadence applies while the lead can send messages. Before a long unattended wait, tell the user what event will trigger the next update. Report when control returns; do not poll a job or restart paused work just to send a message.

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
