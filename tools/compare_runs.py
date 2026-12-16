"""Select at a common budget, then audit fixed candidates on fresh cases."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys


class InputError(ValueError):
    """Validation errors safe to display without exposing input or paths."""


def require(condition, message):
    if not condition:
        raise InputError(message)


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def number(token):
    # Bound exponentiation before constructing exact rationals for decimal ties.
    require(token not in ("NaN", "Infinity", "-Infinity"), "Expected a finite number")
    require(len(token) <= 128, "Numeric token too long")
    mantissa, _, exponent = token.lower().partition("e")
    if exponent:
        require(abs(int(exponent)) <= 128, "Exponent outside supported range")
    return Fraction(token) if exponent or "." in mantissa else int(token)


def read_json(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_float=number,
                      parse_int=number, parse_constant=number)


def fields(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()),
            f"Expected exactly these fields: {names}")


def label(value):
    return isinstance(value, str) and value != "" and value == value.strip()


def positive(value):
    return type(value) is int and value > 0


def validate(plan):
    fields(plan, "metric direction baseline challenger unit budget seeds development holdout")
    require(all(label(plan[k]) for k in ("metric", "unit", "baseline", "challenger")),
            "Expected nonempty names")
    require(plan["baseline"] != plan["challenger"], "Methods must differ")
    require(plan["direction"] in ("minimize", "maximize"), "Unknown direction")
    require(positive(plan["budget"]), "Use a positive integer budget")
    for key in ("development", "holdout", "seeds"):
        items = plan[key]
        valid = (lambda x: type(x) is int) if key == "seeds" else label
        require(isinstance(items, list) and items and all(valid(x) for x in items)
                and len(set(items)) == len(items), f"Invalid or duplicate {key}")
    require(set(plan["development"]).isdisjoint(plan["holdout"]), "Case sets overlap")


def index_runs(rows, plan):
    require(isinstance(rows, list), "Expected a list of runs")
    index = {}
    for row in rows:
        require(isinstance(row, dict) and label(row.get("method"))
                and type(row.get("seed")) is int, "Invalid method or seed")
        key = row["method"], row["seed"]
        require(key not in index, "Duplicate method and seed")
        index[key] = row
    expected = {(plan[role], s) for s in plan["seeds"] for role in ("baseline", "challenger")}
    require(index.keys() == expected, "Expected both methods for every planned seed")
    return index


def mean(scores, cases):
    require(isinstance(scores, dict) and set(scores) == set(cases), "Unexpected or missing cases")
    require(all(type(x) in (int, Fraction) for x in scores.values()), "Expected numeric scores")
    return Fraction(sum(scores.values()), len(cases))


def choose(run, plan):
    fields(run, "method seed spent trials")
    require(positive(run["spent"]) and run["spent"] >= plan["budget"],
            "Run stopped before the common budget")
    require(isinstance(run["trials"], list), "Expected a list of trials")
    best, previous, seen = None, 0, set()
    sign = 1 if plan["direction"] == "maximize" else -1
    for trial in run["trials"]:
        fields(trial, "at id scores")
        at, identity = trial["at"], trial["id"]
        require(positive(at) and previous < at <= run["spent"], "Invalid trial cost or order")
        require(label(identity) and identity not in seen, "Invalid or duplicate candidate ID")
        previous = at
        seen.add(identity)
        score = mean(trial["scores"], plan["development"])
        if at <= plan["budget"] and (best is None or sign * score > sign * best[1]):
            best = (identity, score, at)
    require(best is not None, "No eligible candidate within the budget")
    return best


def freeze(plan_bytes, run_bytes):
    plan = read_json(plan_bytes)
    validate(plan)
    runs = index_runs(read_json(run_bytes), plan)
    selected = {key: choose(run, plan) for key, run in sorted(runs.items())}
    record = {
        "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
        "runs_sha256": hashlib.sha256(run_bytes).hexdigest(),
        "selected": [{"method": method, "seed": seed, "id": choice[0], "at": choice[2]}
                     for (method, seed), choice in selected.items()],
    }
    return plan, selected, (json.dumps(record, indent=2) + "\n").encode()


def audit(plan, selected, rows):
    fresh = index_runs(rows, plan)
    scores = {}
    for key, row in fresh.items():
        fields(row, "method seed id scores")
        identity, development, _ = selected[key]
        require(row["id"] == identity, "Holdout candidate differs from the frozen selection")
        scores[key] = development, mean(row["scores"], plan["holdout"])

    sign = 1 if plan["direction"] == "maximize" else -1
    gains = []
    for seed in plan["seeds"]:
        base = scores[plan["baseline"], seed]
        other = scores[plan["challenger"], seed]
        gains.append(tuple(sign * (b - a) for a, b in zip(base, other)))
    dev, held = (sum(column) / len(gains) for column in zip(*gains))
    return {
        "metric": plan["metric"], "direction": plan["direction"],
        "budget": plan["budget"], "unit": plan["unit"],
        "baseline": plan["baseline"], "challenger": plan["challenger"],
        "paired_gains": [{"seed": s, "development": float(d), "holdout": float(h)}
                         for s, (d, h) in zip(plan["seeds"], gains)],
        "mean_development_gain": float(dev), "mean_holdout_gain": float(held),
        "holdout_wins": sum(h > 0 for _, h in gains),
        "holdout_ties": sum(h == 0 for _, h in gains),
        "holdout_losses": sum(h < 0 for _, h in gains),
        "development_gain_disappeared": dev > 0 and held <= 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("freeze", "audit"):
        cmd = commands.add_parser(action)
        for arg in ("plan", "runs", "selection"):
            cmd.add_argument(arg, type=Path)
        if action == "audit":
            cmd.add_argument("holdout", type=Path)
    args = parser.parse_args()
    try:
        plan, chosen, record = freeze(args.plan.read_bytes(), args.runs.read_bytes())
        if args.action == "freeze":
            with args.selection.open("xb") as output:
                output.write(record)
            print(f"Frozen {len(chosen)} candidates. Keep the selection with the reviewer.")
        else:
            require(args.selection.read_bytes() == record, "Plan, runs or selection changed")
            report = audit(plan, chosen, read_json(args.holdout.read_bytes()))
            print(json.dumps(report, indent=2, allow_nan=False))
    except FileExistsError:
        print("Selection already exists. Refusing to overwrite.", file=sys.stderr)
        return 2
    except (ValueError, OverflowError, OSError, RecursionError) as error:
        print(str(error) if isinstance(error, InputError) else "Invalid or unreadable input",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
