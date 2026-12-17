# Maintaining autoresearch

Keep this repository focused on reusable research methods, agent infrastructure and their tests. Publish scientific results in [Conjecture Lab](https://github.com/Addes4/conjecture-lab) and link to the original evidence. Avoid a second manuscript index.

Read the [workflow](methods/workflow.md) and [review procedure](methods/review.md). Work on a topic branch in an isolated checkout. Encourage subagents for independent review or distinct investigations and give each writer a separate scope.

The lead must [update the user in chat](methods/workflow.md#report-progress-in-chat) at the start, every 10–15 minutes during active research, and at pause or completion. Report important findings, failed approaches, blockers and unexpected costs immediately. Combine subagent reports into one concise update that distinguishes tentative findings from verified results and says what comes next.

Use synthetic fixtures and offline checks. Run `python3 -B -m unittest discover -s tools` and `node --test opencode/test_retry.mjs`. State runtime limits and distinguish simulated behavior from live tests. Keep filled checkpoints, private conversations, credentials, personal information and local paths out of publications.

Use Modal for Lean and Lake runs, proof searches and substantial computations. Base [formal verification](methods/lean.md#release-checks) on independent review of the statement and a clean build of the pinned project. Limit optional AXLE checks to free anonymous use with synthetic examples or explicitly approved public source. Never send drafts or private material to AXLE.

On a temporary rate limit, honor the provider delay, check whether any job is already running and resume from a checkpoint. Do not bypass hard limits. Submit changes through pull requests. Verify author and committer identity before publication. Leave integration to the editor.
