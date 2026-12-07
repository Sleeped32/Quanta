"""Run a controlled structured-strategy experiment with one boolean output fixed."""

from dataclasses import replace
from fractions import Fraction
import json
from pathlib import Path
import sys

from quanta_research.backtest_worker import persist_result
from quanta_research.experiment import Experiment, resolve_experiment_definition, run_experiment
from quanta_research.experiment_progress import publish_progress, snapshot
from quanta_research.isolated_python import ApprovedPython
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.strategy_store import StrategyStore
from quanta_research.structured_strategy import compile_strategy


def ablate(definition: dict, target: str, forced: bool) -> dict:
    """Replace one reachable condition with a built-in constant predicate."""
    if type(forced) is not bool:
        raise ValueError("Choose a fixed boolean output.")
    plan = compile_strategy(definition)
    nodes = {node.name: node for node in plan.nodes}
    chosen = nodes.get(target)
    if chosen is None or chosen.output_type != "boolean":
        raise ValueError("Choose a named boolean component from the strategy.")
    pending = [plan.entry, plan.exit]
    visited = set()
    while pending:
        node = pending.pop()
        if node not in visited:
            visited.add(node)
            pending.extend(nodes[node].refs)
    if target not in visited:
        raise ValueError("Choose a component reachable from entry or exit.")

    constant = next((node.name for node in plan.nodes if node.op in ("constant", "close", "high", "low")), None)
    extra = []
    if constant is None:
        if len(nodes) == 64:
            raise ValueError("This strategy needs room for the ablation constant.")
        constant = next(f"ablation_value_{index}" for index in range(65)
                        if f"ablation_value_{index}" not in nodes)
        extra.append({"id": constant, "op": "constant", "version": 1, "value": 0})
    substitute = {
        "id": target, "op": "ge" if forced else "gt", "version": 1,
        "left": constant, "right": constant,
    }
    variant = {**definition, "nodes": [
        substitute if node["id"] == target else node for node in definition["nodes"]
    ] + extra}
    compile_strategy(variant)
    return variant


def run(root: Path, control: Path, request: dict) -> str:
    """Persist the original and counterfactual replay with paired metric differences."""
    def check_cancelled():
        if (control / "cancel").exists():
            raise InterruptedError()

    check_cancelled()
    baseline = Experiment(**request["base"])
    if baseline.strategy != "structured":
        raise ValueError("Component ablation requires a structured strategy.")
    target = request["node"]
    forced = request["forced"]
    store = StrategyStore(root) if baseline.strategy_revision_id else None
    original, _ = resolve_experiment_definition(baseline, store)
    variant = replace(baseline, definition=ablate(original, target, forced), strategy_revision_id=None)
    catalog = DatasetCatalog(root)
    worker = ApprovedPython(root)
    publish_progress(control, snapshot("preparing", 2))
    outcomes = []
    for index, experiment in enumerate((baseline, variant), 1):
        check_cancelled()
        result = run_experiment(catalog, experiment, check_cancelled,
                                python_worker=worker, strategy_store=store)
        identity = persist_result(root / "experiments", result, check_cancelled)
        outcomes.append({
            "resultId": identity, "strategyRevision": result["strategyRevision"],
            "netReturn": result["metrics"]["net_return"],
            "maxDrawdown": result["metrics"]["max_drawdown"], "fills": len(result["fills"]),
        })
        publish_progress(control, snapshot("replaying", 2, index))

    before, after = outcomes
    def difference(metric):
        one, two = before[metric], after[metric]
        return (Fraction(*two) - Fraction(*one)).as_integer_ratio() if one is not None and two is not None else None

    publish_progress(control, snapshot("saving", 2, 2))
    return persist_result(root / "component-ablation", {
        "version": 1, "datasetId": baseline.dataset_id, "node": target, "forced": forced,
        "baseline": before, "variant": after,
        "deltaNetReturn": difference("netReturn"), "deltaMaxDrawdown": difference("maxDrawdown"),
    }, check_cancelled)


if __name__ == "__main__":
    try:
        root, control, request, *_ = sys.argv[1:]
        print(run(Path(root), Path(control), json.loads(request)))
    except InterruptedError:
        sys.exit(2)
    except (KeyError, ValueError, TypeError, OSError):
        sys.exit(1)
