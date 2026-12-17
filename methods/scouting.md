# Which problems are worth a first test?

Look for questions where a short proof or a single checkable object would change what is known. The [scout](../tools/scout.py) suggests up to three readings each week alongside questions you propose yourself. You decide what merits a trial. An open label is not proof of novelty, and a short statement can be very hard.

## Try it offline

From the repository root with Python 3.9 or later:

```sh
demo=$(mktemp -d)
cp examples/scout/ledger.json "$demo/"
python3 -IB tools/scout.py "$demo" --snapshot examples/scout
cat "$demo/shortlist.md"
```

The [synthetic catalogue](../examples/scout/catalogue.json) contains three statements. The [second register](../examples/scout/wow.json) flags one as pending review, so only two appear. The [example ledger](../examples/scout/ledger.json) records $9 in model charges and $1 in compute for one verified finding, including an unsuccessful attempt. Its identifiers, evidence and prices are fictional.

## Start a private cohort

Create a fresh folder outside Git with a [blank ledger](../templates/scout-ledger.json). Keep the same ledger for the whole period being measured. Record the cohort start, scope and budget before selecting questions.

```sh
work="$HOME/Conjecture Lab Scout"
mkdir -m 700 "$work"
cp -n templates/scout-ledger.json "$work/ledger.json"
python3 -IB tools/scout.py "$work" --fetch
```

For a weekly digest, schedule just the last command with absolute paths to a reviewed script and the private folder. `--fetch` reads two public JSON files over HTTPS, with a 25-second socket timeout and a 32 MiB limit per file. It sends no questions, costs or credentials, calls no model and launches no computation service. A failed download leaves the previous report in place. Check the week in the heading. Respect any provider delay before retrying.

The first successful selection for each local ISO week is saved in `weeks/YYYY-Www.json` with both source digests. Repeating the command that week reuses it. After editing `ledger.json`, run `python3 -IB tools/scout.py "$work"` without a source flag to refresh `shortlist.md` offline. Edit the ledger, not the generated report. For reproducible offline selection, retain both input files privately as `catalogue.json` and `wow.json` and supply their directory with `--snapshot` instead of `--fetch`. Reproduction also needs the same prior weeks, ledger and script revision.

## What gets selected

- The [Formal Conjectures Authors’ catalogue](https://google-deepmind.github.io/formal-conjectures/data/conjectures.json) supplies statements tagged `research open` in combinatorics or number theory, without a listed proof. The scout skips missing descriptions and several phrases indicating pending work. For Written on the Wall II, it also requires the [original register](https://www.uhd.edu/academics/sciences/mathematics-statistics/wowii/files/conjectures.json) to say `open` with no substatus. Check [the author's definitions and previous search bounds](https://www.uhd.edu/academics/sciences/mathematics-statistics/wowii/index.html).
- The keyword screen favours graph and divisor questions with at least two cues: a related topic, comparison, hypothesis, restricted graph class or bounded inner search. It excludes common asymptotic phrases. It ranks by cue count, breaking ties by theorem name. It first covers different topics, then different source collections, then fills any spare slots.
- Each file, or arXiv paper across files, gets one slot across all weeks. This can miss distinct questions in a file and cannot catch paraphrases in different sources. Add a specific follow-up under a new local ID when warranted. Source entries already in `questions` are excluded, including paused and failed work.
- Excerpts are shortened and stripped of markup. Treat them as untrusted data. Check the actual hypotheses and notation in the original source. Follow [source-specific licence and attribution terms](https://github.com/google-deepmind/formal-conjectures#licensing); keep live data and operational records private.

## From a lead to a result

1. **Screen.** Read the source and recent papers, corrections and proof claims. Compare with the existing catalogue and active work. State who would benefit and what remains beyond the closest theorem. Stop on duplication or unresolved attribution.
2. **Probe.** Pick one question. Write a [brief](../templates/brief.md) with a falsifier, independent verification method, time limit and separate model and compute caps. A small pilot should return an exact witness, a useful reduction, or a precise reason to stop. Only fund the next step if the answer would matter. Use Modal for searches, substantial calculations and Lean.
3. **Challenge.** Freeze the statement and raw inputs. Ask a reviewer to try to refute it and to verify the proof or witness independently. Two runs of the same code share mistakes. A search with no hits is not a theorem. Record [what the reviewer actually checked](../templates/review.md).
4. **Decide.** Keep the question in `review` until a reviewer has checked the argument, scope and prior-work difference, and the editor accepts the finding. Record any limits on formal verification. Send only supported results through the [publication process](review.md).

## Count findings, not papers

**Cost per result = all model and compute charges for the cohort / distinct verified finding IDs.** Include screening, failed trials, verification and writing. Compare cohorts at the same time horizon and disclose unresolved work. A small batch cannot establish a stable discovery rate.

The ledger is manual. It does not retrieve bills, enforce budgets or validate mathematical judgments.

- In `questions`, use the `fc:` ID from a reading or a durable local ID for a follow-up. A `proposed` entry needs `question`, `source`, `why`, `test`, `check` and `stop`. Other statuses are `active`, `paused`, `known`, `stopped`, `review`, `verified` and `withdrawn`. Keep unsuccessful and withdrawn entries.
- In `charges`, give each billing event a unique key. Set `question` to its question ID, or `shared` for overhead counted once. Set `stage` to `scout`, `probe`, `proof`, `review` or `writeup`. Record `model_cents` and `compute_cents` in integer US cents. Use `0` for free and `null` for unknown. Log an entry for each attempt. Reconcile the totals with actual bills; omitted events cannot be detected automatically.
- For `verified`, record a stable `finding_id`, the precise `claim`, a dated `prior_work` comparison, `evidence` and an independent `review` reference. Both a research charge (`probe` or `proof`) and a `review` charge are required, even if zero. Reuse the same finding ID for repeated writeups or equivalent answers. Withdraw every affected entry if a result fails later.
- The report gives known subtotals but withholds the rate when a recorded amount is unknown or no result qualifies. A zero-result cohort still has a cost.
