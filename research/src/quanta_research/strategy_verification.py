"""Preflight reports for structured and Python strategy drafts."""

from collections.abc import Iterable

from quanta_research.isolated_python import ApprovedPython
from quanta_research.programmatic_strategy import compile_programmatic_draft
from quanta_research.structured_strategy import Node, compile_strategy


def _minimum_history(node: Node, prior: int) -> int:
    if node.component:
        return prior + node.component.warmup_bars - 1
    if node.op in ("sma", "ema", "rolling_high", "rolling_low", "bollinger_upper", "bollinger_lower"):
        return prior + node.param - 1
    if node.op in ("lag", "rsi"):
        return prior + node.param
    if node.op in ("cross_above", "cross_below"):
        return prior + 1
    return prior


def _approval_state(identities: Iterable[tuple[str, str]], worker: ApprovedPython | None) -> str:
    needed = set(identities)
    if not needed:
        return "built_in"
    if worker is None:
        return "required"
    try:
        for source, dependencies in needed:
            worker.bind(source, dependencies)
    except (ValueError, OSError):
        return "required"
    try:
        worker.probe()
    except (ValueError, OSError):
        return "isolation_unavailable"
    return "approved"


def verify_structured(definition: object, worker: ApprovedPython | None = None) -> dict:
    """Compile, trace dependency coverage and calculate minimum contiguous warm-up."""
    plan = compile_strategy(definition)
    dependencies = {node.name: node.refs for node in plan.nodes}
    history = {}
    for node in plan.nodes:
        history[node.name] = _minimum_history(node, max((history[ref] for ref in node.refs), default=1))
    needed = set()
    pending = [plan.entry, plan.exit]
    while pending:
        name = pending.pop()
        if name not in needed:
            needed.add(name)
            pending.extend(dependencies[name])
    unused = sorted(dependencies.keys() - needed)
    identities = (
        (node.component.source_sha256, node.component.dependencies_sha256)
        for node in plan.nodes if node.component
    )
    return {
        "revision": plan.revision,
        "warmup": {"entry": history[plan.entry], "exit": history[plan.exit]},
        "node_count": len(plan.nodes),
        "approval": _approval_state(identities, worker),
        "issues": [{"message": "These components do not feed the entry or exit conditions.", "nodes": unused}]
        if unused else [],
    }


def verify_programmatic(draft: object, worker: ApprovedPython | None = None) -> dict:
    """Validate a Python manifest, callback signature and matching execution grant."""
    _, plan = compile_programmatic_draft(draft)
    return {
        "revision": plan.revision,
        "warmup": {"lookback": plan.lookback_bars},
        "approval": _approval_state([(plan.source_sha256, plan.dependencies_sha256)], worker),
        "issues": [],
    }
