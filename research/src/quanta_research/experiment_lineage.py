"""Trace saved jobs to their queue, data, strategy and replay provenance."""

from contextlib import closing
import json
from pathlib import Path
import signal
import sqlite3
import sys

from quanta_research.backtest_worker import reopen_result
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.strategy_store import StrategyStore

CHAIN_LIMIT = 32
STUDY_FOLDERS = {
    "walk_forward": "walk-forward",
    "component_ablation": "component-ablation",
    "execution_cost": "execution-cost",
}


def job_link(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"], "state": row["state"], "resultId": row["result_id"],
        "retryOf": row["retry_of"],
        "recovery": row["recovery_mode"] if "recovery_mode" in row.keys() else None,
    }


def _read_queue(db: sqlite3.Connection, job_id: int) -> dict:
    db.row_factory = sqlite3.Row
    row = db.execute("SELECT * FROM experiment_jobs WHERE id=?", (job_id,)).fetchone()
    if row is None:
        raise ValueError("Saved experiment unavailable.")
    ancestors = []
    previous = row["retry_of"]
    while previous is not None and len(ancestors) < CHAIN_LIMIT:
        parent = db.execute("SELECT * FROM experiment_jobs WHERE id=?", (previous,)).fetchone()
        if parent is None:
            break
        ancestors.append(job_link(parent))
        previous = parent["retry_of"]
    child_rows = db.execute(
        "SELECT * FROM experiment_jobs WHERE retry_of=? ORDER BY id LIMIT ?", (job_id, CHAIN_LIMIT + 1),
    ).fetchall()
    batch = None
    if row["batch_id"] is not None:
        group = db.execute("SELECT * FROM experiment_batches WHERE id=?", (row["batch_id"],)).fetchone()
        if group is not None:
            trials = db.execute(
                "SELECT * FROM experiment_jobs WHERE batch_id=? AND retry_of IS NULL ORDER BY id LIMIT 16",
                (group["id"],),
            )
            batch = {
                "id": group["id"], "kind": group["kind"], "spaceId": group["space_id"],
                "seed": group["search_seed"], "method": json.loads(group["search_method"] or "null"),
                "trials": [job_link(trial) for trial in trials],
            }
    template = None
    if "template_id" in row.keys() and row["template_id"] is not None:
        saved = db.execute("SELECT id, name, source_job FROM experiment_templates WHERE id=?",
                           (row["template_id"],)).fetchone()
        if saved is not None:
            template = {"id": saved["id"], "name": saved["name"], "sourceJob": saved["source_job"]}
    return {
        "job": {**job_link(row), "createdAt": row["created_at"], "startedAt": row["started_at"],
                "finishedAt": row["finished_at"], "wallSeconds": row["wall_seconds"],
                "addressSpaceMib": row["address_space_mib"]},
        "ancestors": ancestors, "retries": [job_link(child) for child in child_rows[:CHAIN_LIMIT]],
        "partialAncestors": previous is not None, "partialRetries": len(child_rows) > CHAIN_LIMIT,
        "batch": batch, "template": template, "trialParameters": json.loads(row["trial_parameters"] or "null"),
        "configuration": json.loads(row["config"]),
    }


def _dataset_chain(root: Path, dataset_id: str | None) -> list[dict]:
    if not dataset_id:
        return []
    catalog = DatasetCatalog(root)
    nodes = []
    for _ in range(CHAIN_LIMIT):
        try:
            manifest, artifact = catalog.describe(dataset_id)
        except (KeyError, ValueError, OSError, sqlite3.Error):
            nodes.append({"id": dataset_id, "status": "unavailable"})
            break
        nodes.append({
            "id": dataset_id, "status": "verified", "parentId": manifest["parent"],
            "instrument": manifest["instrument"]["instrumentId"], "venue": manifest["instrument"]["venue"],
            "timeframeMs": manifest["timeframeMs"], "rows": manifest["rowCount"],
            "candleSha256": manifest["candleSha256"], "artifactSha256": artifact,
            "kind": manifest["acquisition"].get("kind"), "role": manifest["acquisition"].get("role"),
        })
        dataset_id = manifest["parent"]
        if dataset_id is None:
            break
    return nodes


def _strategy_chain(root: Path, revision: str | None) -> list[dict]:
    if not revision:
        return []
    store = StrategyStore(root)
    nodes = []
    for _ in range(CHAIN_LIMIT):
        try:
            record = store.resolve(revision)
        except (KeyError, ValueError, OSError, sqlite3.Error):
            nodes.append({"id": revision, "status": "unavailable"})
            break
        nodes.append({
            "id": revision, "status": "verified", "kind": record["kind"],
            "strategyId": record["strategy_id"], "compiledRevision": record["compiled_revision"],
            "parentId": record.get("parent_id"),
        })
        revision = record.get("parent_id")
        if revision is None:
            break
    return nodes


def _artifact(root: Path, result_id: str | None, workflow: str | None) -> dict | None:
    if not result_id:
        return None
    folder = STUDY_FOLDERS.get(workflow, "experiments")
    try:
        result = reopen_result(root / folder, result_id)
    except (KeyError, ValueError, OSError):
        return {"id": result_id, "status": "unavailable"}

    children = []
    if workflow == "walk_forward":
        for fold in result["folds"]:
            children.extend({"label": f"Fold {fold['fold']} training", "id": trial["result"]}
                            for trial in fold["trainingTrials"])
            children.append({"label": f"Fold {fold['fold']} held-out", "id": fold["testResult"]})
    elif workflow == "component_ablation":
        children.extend({"label": name, "id": result[name]["resultId"]} for name in ("baseline", "variant"))
    elif workflow == "execution_cost":
        children.extend({"label": case["name"], "id": case["resultId"]} for case in result["scenarios"])
    return {
        "id": result_id, "status": "verified", "version": result.get("version"),
        "engine": result.get("engine"), "engineSha256": result.get("engineSha256"),
        "candleSha256": result.get("candleSha256"), "policy": result.get("policy"),
        "strategyRevision": result.get("strategyRevision"),
        "metricRegistryVersion": result.get("metricRegistryVersion"), "children": children,
    }


def read_lineage(root: Path, job_id: int) -> dict:
    """Read one consistent queue snapshot and verify the provenance it references."""
    path = root.parent / "catalog.sqlite3"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        lineage = _read_queue(db, job_id)

    configuration = lineage.pop("configuration")
    workflow = configuration.get("workflow")
    base = configuration.get("base", configuration)
    inputs = {name: base[name] for name in (
        "strategy", "engine", "initial_cash", "period", "fee_bps", "slippage_bps", "stop_bps", "target_bps",
    ) if base.get(name) is not None}
    return {
        **lineage, "workflow": workflow if workflow in STUDY_FOLDERS else None, "inputs": inputs,
        "datasets": _dataset_chain(root, base.get("dataset_id")),
        "strategies": _strategy_chain(root, base.get("strategy_revision_id")),
        "artifact": _artifact(root, lineage["job"]["resultId"], workflow),
    }


if __name__ == "__main__":
    signal.alarm(20)
    try:
        root, job_id = sys.argv[1:]
        print(json.dumps({"valid": True, **read_lineage(Path(root), int(job_id))}))
    except (KeyError, ValueError, TypeError, OSError, sqlite3.Error):
        print(json.dumps({"valid": False, "error": "Could not read the saved experiment lineage."}))
