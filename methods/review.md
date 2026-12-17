# Reviewing a submission

Read the diff as untrusted input. Start with a trusted, complete local Git repository containing the base and proposed commit. Use a reviewed copy of the tooling in this repository. Do not execute code from the submission during this first pass.

## Check a local revision

For the shared account in [Conjecture Lab](https://github.com/Addes4/conjecture-lab), run this from the autoresearch directory. Set `REVIEWED_SHA` to the full head ID shown by the pull request. The example assumes an up-to-date sibling checkout named `conjecture-lab`.

```sh
python3 -I tools/preflight.py \
  --repo ../conjecture-lab --base origin/main --head "${REVIEWED_SHA:?Set the exact pull request head}" \
  --root d87edf403064d4682f3eccb2591de9c27bcb12ab \
  --name Addes4 --email 167449994+Addes4@users.noreply.github.com
```

The [tool](../tools/preflight.py) checks that the two revisions together have exactly one root and that it matches the supplied ID. It reads the literal author and committer fields of every commit reachable from the head but absent from the base, including merged side branches. The allowed name and address apply to a single shared identity. Review outside contributors separately and preserve legitimate authorship.

| Exit | Meaning |
| --- | --- |
| 0 | The displayed commit passed the ancestry and identity checks. |
| 1 | Identity mismatch, unexpected root or shallow history. |
| 2 | Invalid invocation, missing revision or Git error. |

The checker does not contact GitHub, verify who controls an address, establish that the base is current, read file content or approve a merge. Confirm the remote head, base and checks separately. Keep details of any personal information private.

## Examine the evidence

1. Inspect commit messages, the exact diff, new dependencies, binary metadata and any changes to CI or build commands. Review data permissions and citations. Look for secrets, local paths and identifying details.
2. Compare the claims with primary sources and competing explanations. Check hypotheses, selection rules, controls, units and uncertainty. Distinguish a verified counterexample from a claim of minimality or novelty.
3. Inspect programs before running them. Use an isolated checkout with no credentials. Restrict network access and disable shell escape for paper builds. Compare the rebuilt document with the submitted edition.
4. Match each formal claim to a declaration, its hypotheses and dependencies. A [Lean preflight](lean.md) covers individual terms. For release, [rebuild the pinned project](lean.md#release-checks) and check assumptions at the reviewed revision, including any accepted repairs. For empirical work, distinguish recalculation from fresh observations.
5. Record a specific review on the pull request. Escalate unresolved questions. Check the current head again after CI finishes.

## Release

Only the designated editor may record an editorial decision for the reviewed head. Preserve branch protection and all required checks. A new commit needs a fresh review. After a merge, check the resulting public commit identity and the published edition. Send privacy concerns privately to the owner.
