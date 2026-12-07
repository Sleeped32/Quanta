"""Describe the empirical spread and conditional Monte Carlo error of saved paths."""

from decimal import Decimal, InvalidOperation, localcontext
import json
from pathlib import Path
import signal
import sys

Z_95 = Decimal("1.959963984540054")


def _percentiles(values: list[Decimal]) -> dict[str, str]:
    values.sort()
    result = {}
    for label, percentile in (("p05", 5), ("median", 50), ("p95", 95)):
        rank = Decimal((len(values) - 1) * percentile) / 100
        lower = int(rank)
        upper = min(lower + 1, len(values) - 1)
        value = values[lower] + (values[upper] - values[lower]) * (rank - lower)
        result[label] = format(value, ".16g")
    return result


def summarize_outcomes(outcomes: list[dict[str, str]]) -> dict:
    """Return empirical central intervals and a Wilson interval for the simulated loss rate."""
    if not isinstance(outcomes, list) or not 1 <= len(outcomes) <= 512:
        raise ValueError("Select a resampling report with 1–512 path outcomes.")
    try:
        gains = [Decimal(path["netReturn"]) for path in outcomes]
        depths = [Decimal(path["maxDrawdown"]) for path in outcomes]
    except (TypeError, KeyError, InvalidOperation) as error:
        raise ValueError("The report contains invalid path outcomes.") from error
    if any(not gain.is_finite() or gain < -1 for gain in gains) or any(
        not depth.is_finite() or not 0 <= depth <= 1 for depth in depths
    ):
        raise ValueError("The report contains invalid path outcomes.")

    paths = len(gains)
    losses = sum(gain < 0 for gain in gains)
    with localcontext() as context:
        context.prec = 34
        context.Emax = 9_999_999
        context.Emin = -9_999_999
        rate = Decimal(losses) / paths
        z_squared = Z_95**2
        scale = 1 + z_squared / paths
        center = (rate + z_squared / (2 * paths)) / scale
        margin = Z_95 * (rate * (1 - rate) / paths + z_squared / (4 * paths**2)).sqrt() / scale
        loss_rate = {
            "count": losses, "estimate": format(rate, ".16g"),
            "lower95": format(max(Decimal(0), center - margin) if losses else Decimal(0), ".16g"),
            "upper95": format(min(Decimal(1), center + margin) if losses < paths else Decimal(1), ".16g"),
        }
        return {"paths": paths, "netReturn": _percentiles(gains),
                "maxDrawdown": _percentiles(depths), "lossRate": loss_rate}


def run(root: Path, resampling_id: str) -> dict:
    """Verify a saved resampling report and publish its linked uncertainty analysis."""
    from quanta_research.backtest_worker import persist_result, reopen_result

    source = reopen_result(root / "resampling", resampling_id)
    if source["version"] != 1 or source["method"] != "moving_block" or source["paths"] != len(source["outcomes"]):
        raise ValueError("Invalid resampling report.")
    report = {
        "version": 1, "method": "empirical_percentiles_and_wilson",
        "resamplingId": resampling_id, "resultId": source["resultId"],
        **summarize_outcomes(source["outcomes"]),
    }
    identity = persist_result(root / "uncertainty", report)
    return {**report, "id": identity}


if __name__ == "__main__":
    signal.alarm(20)
    try:
        root, identity = sys.argv[1:]
        print(json.dumps({"valid": True, **run(Path(root), identity)}))
    except ValueError as error:
        print(json.dumps({"valid": False, "error": str(error)}))
    except (KeyError, TypeError, OSError):
        print(json.dumps({"valid": False, "error": "Could not read the simulated paths or save the uncertainty report."}))
