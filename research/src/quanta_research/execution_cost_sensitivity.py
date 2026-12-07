"""Measure execution-cost changes with pinned strategy and market inputs."""

from dataclasses import replace
from fractions import Fraction
import json
from pathlib import Path
import sys

from quanta_research.backtest_worker import persist_result
from quanta_research.experiment import Experiment, run_experiment
from quanta_research.experiment_progress import publish_progress, snapshot
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.strategy_store import StrategyStore


def cost_scenarios(base: Experiment, fee_increase: int, slippage_increase: int) -> list[tuple[str, Experiment]]:
    """Construct baseline, separate shocks and their combination where applicable."""
    if (any(type(value) is not int or value < 0 for value in (fee_increase, slippage_increase))
            or not (fee_increase or slippage_increase)
            or base.fee_bps + fee_increase > 9999 or base.slippage_bps + slippage_increase > 9999):
        raise ValueError("Choose a positive fee or slippage increase with final costs at most 9,999 basis points.")

    result = [("baseline", base)]
    if fee_increase:
        result.append(("fee", replace(base, fee_bps=base.fee_bps + fee_increase)))
    if slippage_increase:
        result.append(("slippage", replace(base, slippage_bps=base.slippage_bps + slippage_increase)))
    if fee_increase and slippage_increase:
        result.append(("combined", replace(base, fee_bps=base.fee_bps + fee_increase,
                                            slippage_bps=base.slippage_bps + slippage_increase)))
    return result


def run(root: Path, control: Path, request: dict) -> str:
    """Persist a replay for each scenario and a report linked to the original baseline."""
    def check_cancelled():
        if (control / "cancel").exists():
            raise InterruptedError()

    check_cancelled()
    base = Experiment(**request["base"])
    scenarios = cost_scenarios(base, request["fee_increase"], request["slippage_increase"])
    total = len(scenarios)
    catalog = DatasetCatalog(root)
    store = StrategyStore(root) if base.strategy_revision_id else None
    worker = ApprovedPython(root)
    outcomes = []
    baseline_gain = None
    publish_progress(control, snapshot("preparing", total))
    for label, experiment in scenarios:
        check_cancelled()
        result = run_experiment(catalog, experiment, check_cancelled,
                                python_worker=worker, strategy_store=store)
        identity = persist_result(root / "experiments", result, check_cancelled)
        metrics = result["metrics"]
        gain = metrics["net_return"]
        if not outcomes:
            baseline_gain = Fraction(*gain) if gain is not None else None
        delta = (Fraction(*gain) - baseline_gain).as_integer_ratio() if gain is not None and baseline_gain is not None else None
        outcomes.append({
            "name": label, "resultId": identity, "feeBps": experiment.fee_bps,
            "slippageBps": experiment.slippage_bps, "netReturn": gain, "deltaNetReturn": delta,
            "maxDrawdown": metrics["max_drawdown"], "fees": metrics["fees"],
            "slippageCost": metrics["execution_slippage"], "totalCost": metrics["total_execution_cost"],
            "fills": len(result["fills"]),
        })
        publish_progress(control, snapshot("replaying", total, len(outcomes)))

    publish_progress(control, snapshot("saving", total, total))
    return persist_result(root / "execution-cost", {
        "version": 1, "datasetId": base.dataset_id, "quoteAsset": result["quoteAsset"],
        "scenarios": outcomes,
    }, check_cancelled)


if __name__ == "__main__":
    try:
        root, control, request, *_ = sys.argv[1:]
        print(run(Path(root), Path(control), json.loads(request)))
    except InterruptedError:
        sys.exit(2)
    except (KeyError, ValueError, TypeError, OSError):
        sys.exit(1)
