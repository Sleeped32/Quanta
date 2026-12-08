"""Portable offline report from a checksum-verified experiment artifact."""

import csv
from decimal import Decimal, InvalidOperation
import errno
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from quanta_research.backtest_worker import reopen_result
from quanta_research.market_catalog import DatasetCatalog
from quanta_research.metric_registry import COMPATIBLE_METRIC_REGISTRIES, metric_catalog
from quanta_research.research_observations import research_observations
from quanta_research.signal_diagnostics import signal_diagnostics

REPORT_VERSION = 1
CONFIG_FIELDS = ("initial_cash", "strategy", "strategy_revision_id", "period", "fee_bps", "slippage_bps",
                 "stop_bps", "target_bps")
SOURCE_FIELDS = ("kind", "version", "format", "provider", "sourceSha256", "seed", "generator",
                 "generatorVersion", "template", "startMs", "endMs", "asOfMs", "timestampUnit", "availability")


def _metric_cells(value) -> tuple[str, str, str]:
    if value is None:
        return "", "", ""
    if isinstance(value, list) and len(value) == 2 and all(type(part) is int for part in value) and value[1] > 0:
        return "", str(value[0]), str(value[1])
    if type(value) in (int, str):
        try:
            number = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError("Unexpected report metric value.") from exc
        if number.is_finite() and re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", str(value)):
            return str(value), "", ""
    raise ValueError("Unexpected report metric value.")


def _metrics_csv(metrics: dict, definitions: dict, quote_asset: str | None) -> bytes:
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("metric", "value", "numerator", "denominator", "unit", "quote_asset"))
    asset = quote_asset if isinstance(quote_asset, str) and re.fullmatch(r"[A-Z0-9]{1,32}", quote_asset) else ""
    for key, value in sorted(metrics.items()):
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", key):
            raise ValueError("Unexpected report metric name.")
        unit = definitions.get(key, {}).get("unit", "")
        writer.writerow((key, *_metric_cells(value), unit, asset if unit == "quote_currency" else ""))
    return stream.getvalue().encode()


def _dataset_context(root: Path, config: dict, result: dict) -> dict:
    key = config["dataset_id"]
    identity = {"id": key, "candleSha256": result.get("candleSha256")}
    try:
        dataset, _ = DatasetCatalog(root).resolve(key)
    except (KeyError, OSError):
        return identity
    if identity["candleSha256"] and dataset["candleSha256"] != identity["candleSha256"]:
        raise ValueError("Saved result references a different candle checksum.")
    acquisition = dataset["acquisition"]
    source = {field: acquisition[field] for field in SOURCE_FIELDS if field in acquisition}
    if dataset["instrument"]["venue"] == "synthetic":
        source["synthetic"] = True
        parameters = acquisition.get("parameters")
        if acquisition.get("kind") == "synthetic" and isinstance(parameters, dict):
            source["parameters"] = parameters
    return {
        **identity, "candleSha256": dataset["candleSha256"],
        "instrument": dataset["instrument"], "timeframeMs": dataset["timeframeMs"], "rowCount": dataset["rowCount"],
        "source": source,
    }


def _publish(directory: Path, files: dict[str, bytes]) -> None:
    directory.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".report-", dir=directory.parent) as staging:
        stage = Path(staging)
        for name, content in files.items():
            with (stage / name).open("xb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        fd = os.open(stage, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        try:
            stage.rename(directory)
        except OSError as exc:
            if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            if not all((directory / name).read_bytes() == content for name, content in files.items()):
                raise ValueError("The existing report differs from its verified export.") from exc
        fd = os.open(directory.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def export_report(root: Path, key: str) -> dict:
    """Publish reproducible CSV metrics and a manifest with inputs and evidence references."""
    result = reopen_result(root / "experiments", key)
    version = result.get("metricRegistryVersion")
    metrics = result["metrics"]
    config = result["config"]
    quote_asset = result.get("quoteAsset")
    definitions = {item["key"]: item for item in metric_catalog() if item["key"] in metrics} if (
        version in COMPATIBLE_METRIC_REGISTRIES
    ) else {}
    csv_content = _metrics_csv(metrics, definitions, quote_asset)
    marks = result.get("marks", [])
    diagnostics = signal_diagnostics(result)
    manifest = {
        "schemaVersion": REPORT_VERSION, "resultId": key, "resultSchemaVersion": result["version"],
        "engine": result.get("engine"), "engineSha256": result.get("engineSha256"), "policy": result.get("policy"),
        "strategyRevision": result.get("strategyRevision"),
        "dataset": _dataset_context(root, config, result),
        "config": {field: config[field] for field in CONFIG_FIELDS if field in config},
        "quoteAsset": quote_asset, "metricRegistryVersion": version,
        "coverage": {"firstMarkMs": marks[0]["at_ms"] if marks else None,
                     "lastMarkMs": marks[-1]["at_ms"] if marks else None},
        "counts": {key: len(result[key]) for key in ("decisions", "orders", "fills")},
        "metrics": metrics, "metricDefinitions": definitions,
        "observations": research_observations(result, diagnostics),
        "files": {"metrics.csv": {"sha256": sha256(csv_content).hexdigest()}},
    }
    encoded = json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False).encode() + b"\n"
    directory = root / "reports" / ("v1-" + sha256(encoded).hexdigest())
    _publish(directory, {"report.json": encoded, "metrics.csv": csv_content})
    return {"manifest": str(directory / "report.json"), "metrics": str(directory / "metrics.csv")}
