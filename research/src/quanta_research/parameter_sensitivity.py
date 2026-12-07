"""Compare search candidates that differ along exactly one parameter."""

from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import pairwise
import json
from pathlib import Path
import signal
from statistics import median
import sys


def _decimal(value: Fraction) -> str:
    with localcontext() as context:
        context.prec = 34
        return format(Decimal(value.numerator) / Decimal(value.denominator), ".16g")


def compare_trials(trials: list[tuple[dict[str, int], Fraction, str]]) -> list[dict]:
    """Group exact return differences between adjacent observed levels under fixed controls."""
    if not trials:
        return []
    names = sorted(trials[0][0])
    if any(sorted(params) != names for params, _, _ in trials):
        raise ValueError("The trial parameter sets differ.")
    effects = []
    for parameter in names:
        controls = defaultdict(list)
        for params, gain, key in trials:
            fixed = tuple((name, params[name]) for name in names if name != parameter)
            controls[fixed].append((params[parameter], gain, key))

        steps = defaultdict(list)
        for fixed, members in sorted(controls.items()):
            for lower, upper in pairwise(sorted(members)):
                before, gain_before, result_before = lower
                after, gain_after, result_after = upper
                if before == after:
                    raise ValueError("The study contains duplicate original parameter candidates.")
                steps[before, after].append((dict(fixed), result_before, result_after, gain_after - gain_before))
        for (before, after), matches in sorted(steps.items()):
            deltas = [delta for _, _, _, delta in matches]
            effects.append({
                "parameter": parameter, "from": before, "to": after,
                "minimum": _decimal(min(deltas)), "median": _decimal(median(deltas)),
                "maximum": _decimal(max(deltas)),
                "pairs": [{"controls": fixed, "fromResult": initial, "toResult": final,
                           "delta": _decimal(delta)} for fixed, initial, final, delta in matches],
            })
    return effects


def run(root: Path, source: dict) -> dict:
    """Verify comparable saved replays and publish a sensitivity report."""
    from quanta_research.backtest_worker import persist_result, reopen_result

    trial_count = source["trialCount"]
    candidates = source["trials"]
    if (source["kind"] not in ("grid", "random", "optuna") or not 1 <= trial_count <= 16
            or len(candidates) > trial_count):
        raise ValueError("Choose a saved parameter search with up to 16 original trials.")

    controls = None
    observed = []
    observations = []
    for position, trial in enumerate(candidates, 1):
        params = trial["parameters"]
        identity = trial["resultId"]
        replay = reopen_result(root / "experiments", identity)
        configuration = replay["config"]
        if not params or any(type(value) is not int or configuration.get(name) != value
                             for name, value in params.items()):
            raise ValueError("A saved replay differs from its recorded trial parameters.")
        fixed = {
            "config": {name: value for name, value in configuration.items() if name not in params},
            "engine": replay.get("engineSha256"),
            "candles": replay.get("candleSha256"),
            "policy": replay.get("policy"),
        }
        if controls is None:
            controls = fixed
        elif controls != fixed:
            raise ValueError("The saved trials differ in pinned inputs or fixed configuration.")
        gain = replay["metrics"]["net_return"]
        if gain is not None:
            exact_gain = Fraction(*gain)
            observed.append((params, exact_gain, identity))
            observations.append({"trial": trial.get("trial", position), "parameters": params,
                                 "netReturn": _decimal(exact_gain), "resultId": identity})

    report = {"version": 2, "batchId": source["id"], "batchKind": source["kind"],
              "datasetId": controls["config"].get("dataset_id") if controls is not None else None,
              "trialCount": trial_count, "completedTrials": len(candidates), "comparedTrials": len(observed),
              "observations": observations, "effects": compare_trials(observed)}
    identity = persist_result(root / "sensitivity", report)
    return {**report, "id": identity}


if __name__ == "__main__":
    signal.alarm(60)
    try:
        root, _batch, request = sys.argv[1:]
        print(json.dumps({"valid": True, **run(Path(root), json.loads(request))}))
    except ValueError as error:
        print(json.dumps({"valid": False, "error": str(error)}))
    except (KeyError, TypeError, ArithmeticError, OSError):
        print(json.dumps({"valid": False, "error": "Could not read comparable saved search trials."}))
