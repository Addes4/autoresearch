# Does an improvement survive a fresh test?

Compare a search method with a simple, competitive baseline at the same budget. Select each method’s candidate on development cases. Give the frozen choices to a separate evaluator who has kept the final cases hidden.

## Try a synthetic comparison

Run from the repository root with Python 3.9 or later. The [tool](../tools/compare_runs.py) reads local JSON files and never executes candidate programs.

```sh
example=examples/comparison
work=$(mktemp -d)
python3 -I tools/compare_runs.py freeze "$example/plan.json" "$example/runs.json" "$work/selection.json"
python3 -I tools/compare_runs.py audit "$example/plan.json" "$example/runs.json" "$work/selection.json" "$example/holdout.json"
```

[The plan](../examples/comparison/plan.json) minimizes loss at 10 evaluations. For seed 11, [the search](../examples/comparison/runs.json) finds two candidates with mean loss 3. The earlier one wins the tie. A better candidate arrives at evaluation 14, too late to qualify.

| Seed | Development gain | [Holdout gain](../examples/comparison/holdout.json) |
| --- | ---: | ---: |
| 11 | +2 | −2 |
| 22 | +2 | +1 |
| **Mean** | **+2** | **−0.5** |

Positive gains favor the challenger. Each seed contributes equally, with equal weight for each case within a seed. The report flags a positive development gain followed by a zero or negative holdout gain. This reversal warrants investigation. Two seeds on shared cases cannot establish overfitting, statistical significance or independent replication.

## Run a real comparison

1. **Before search**, record the metric, direction (`minimize` or `maximize`), baseline, challenger, paired seeds and a common cost unit and cutoff. Commit the plan or lodge it with the reviewer. Use opaque aliases for the holdout cases. Keep inputs, generation seeds and scores inaccessible to the search.
2. **During search**, have a trusted evaluator record one run per method and seed. Record total `spent` and strictly increasing cumulative trial costs `at` in positive integer units. Count unsuccessful attempts toward cost. Each scored trial needs a unique ID and one numeric score per development case. Use hashes of immutable candidate artifacts for real IDs. If a run stops short, resume it or report the comparison incomplete. Disclose any later change of cutoff as exploratory.
3. **Freeze the choices.** The command saves selected IDs, costs and SHA-256 hashes of the plan and run files. The reviewer keeps this original record. The audit rejects changed files, missing pairs and substituted IDs. It relies on accurate cost records and cannot authenticate artifacts or prevent someone from regenerating a selection.
4. **Audit once.** Check the artifact hashes independently. Recompute scores with a separate evaluator on every held-out case and verify the paired differences. If the results guide another search, reserve new final cases.

## Test what mattered

Remove one component at a time on development cases. Prespecify a two-sided tolerance for the change. A smaller variant within tolerance is a possible simplification. A gain beyond tolerance is a repair to test as a new candidate. A loss beyond tolerance suggests that the component helped on these cases.

The design draws on the [self-checking research loop](https://github.com/swedishScienceMafia/swedishScienceMafia/blob/adcfa2d86520c841dda02ee93fea09a022baf586/AUTORESEARCH.md) and [Mosa’s independent evaluation of search strategies](https://github.com/swedishScienceMafia/swedishScienceMafia/blob/adcfa2d86520c841dda02ee93fea09a022baf586/MOSA.md).
