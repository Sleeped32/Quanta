"""Run the reference BTC/USDT simulator from a JSON scenario or pinned catalog input."""

import argparse
import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

import reference_spot
from reference_spot import Candle, Config, Intent, simulate

MAX_SPEC_BYTES = 8 * 1024 * 1024
COLUMNS = (
    "open_time_ms",
    "available_at_ms",
    "open_ticks",
    "high_ticks",
    "low_ticks",
    "close_ticks",
    "volume_atoms",
)


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


def _schedule(orders: list[dict]) -> dict[int, Intent]:
    if not isinstance(orders, list):
        raise ValueError("Orders must be a JSON array")
    scheduled = {}
    for item in orders:
        if not isinstance(item, dict) or not {"open_ms", "side"} <= item.keys() <= {
            "open_ms",
            "side",
            "quantity",
            "order_type",
        }:
            raise ValueError("Invalid scheduled order fields")
        opened = item["open_ms"]
        if type(opened) is not int or opened < 0 or opened % reference_spot.MINUTE_MS:
            raise ValueError("Scheduled open_ms must be a UTC minute boundary")
        if opened in scheduled:
            raise ValueError("duplicate scheduled order")
        scheduled[opened] = Intent(
            item["side"], item.get("quantity"), item.get("order_type", "market")
        )
    return scheduled


def _catalog_candles(root: Path, dataset_id: str) -> Iterator[Candle]:
    import pyarrow.parquet as pq
    from market_data import market_manifest
    from storage_probe import CANDLE_SCHEMA, Store, fingerprint

    with Store(root).read_snapshot() as store:
        source = market_manifest(store, dataset_id)
        if source is None:
            raise ValueError("Unknown Binance BTC/USDT dataset ID")
        _, manifest = source
        artifact = store.dataset(dataset_id)
        if (
            fingerprint(manifest) != dataset_id
            or manifest.get("artifact_sha256") != artifact.sha256
            or manifest.get("schema") != "candle-v1"
            or manifest.get("interval_ms") != reference_spot.MINUTE_MS
            or manifest.get("instrument") != "BTC/USDT"
            or manifest.get("price_tick") != "0.00000001"
            or manifest.get("quantity_atom") != "0.00000001"
        ):
            raise ValueError("Unsupported or unverified catalog manifest")
        with pq.ParquetFile(artifact.path, page_checksum_verification=True) as parquet:
            if (
                parquet.schema_arrow != CANDLE_SCHEMA
                or parquet.metadata.num_rows != manifest["rows"]
            ):
                raise ValueError("Cataloged candle schema or row count mismatch")
            for batch in parquet.iter_batches(batch_size=8192, columns=COLUMNS):
                for columns in zip(
                    *(column.to_pylist() for column in batch.columns), strict=True
                ):
                    yield Candle(*columns)


def _read_json(path: Path) -> object:
    with path.open("rb") as stream:
        source = stream.read(MAX_SPEC_BYTES + 1)
    if len(source) > MAX_SPEC_BYTES:
        raise ValueError("Scenario file is too large")
    return json.loads(source, object_pairs_hook=_unique_fields)


def _read_request(path: Path, structured: bool) -> dict:
    request = _read_json(path)
    required = {"config"} if structured else {"config", "orders"}
    if not isinstance(request, dict) or request.keys() not in (
        required | {"candles"},
        required | {"dataset_id"},
    ):
        raise ValueError(
            "Require config and exactly one of candles or dataset_id; scheduled runs also require orders"
        )
    return request


def _strategy_run(candles: Iterator[Candle], config: Config, path: Path, engine: str):
    import spot_strategy

    plan = spot_strategy.compile_strategy(_read_json(path))
    modules = [spot_strategy]
    if engine == "fast":
        import fast_spot

        fast_spot.require_supported(plan)
        run = fast_spot.run_fast(fast_spot.prepare(candles), config, plan)
        modules.append(fast_spot)
    else:
        run = spot_strategy.run_strategy(candles, config, plan)
    return run.result, {
        "strategy_engine": engine,
        "strategy_revision": run.revision,
        "conditions": run.conditions,
        "extension_sha256": plan.extension_sha256,
        "strategy_sources_sha256": {
            module.__name__: hashlib.sha256(
                Path(module.__file__).read_bytes()
            ).hexdigest()
            for module in modules
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument(
        "--store", type=Path, help="local market store for a pinned dataset_id"
    )
    parser.add_argument(
        "--strategy", type=Path, help="versioned structured strategy JSON"
    )
    parser.add_argument("--engine", choices=("reference", "fast"), default="reference")
    args = parser.parse_args()
    try:
        if args.engine == "fast" and args.strategy is None:
            raise ValueError("Fast mode requires a structured strategy")
        request = _read_request(args.scenario, structured=args.strategy is not None)
        config = Config(**request["config"])
        dataset_id = request.get("dataset_id")
        if "dataset_id" in request:
            if (
                args.store is None
                or not isinstance(dataset_id, str)
                or not re.fullmatch(r"[a-f0-9]{64}", dataset_id)
            ):
                raise ValueError(
                    "Catalog scenarios require --store and a full dataset ID"
                )
            candles = _catalog_candles(args.store, dataset_id)
        else:
            if args.store is not None or not isinstance(request["candles"], list):
                raise ValueError("Fixture scenarios require a candle array")
            candles = (Candle(*row) for row in request["candles"])
        canonical = json.dumps(
            request, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        with Path(reference_spot.__file__).open("rb") as source:
            engine_sha256 = hashlib.file_digest(source, "sha256").hexdigest()
        strategy_fields = {}
        if args.strategy is not None:
            result, strategy_fields = _strategy_run(
                candles, config, args.strategy, args.engine
            )
        else:
            scheduled = _schedule(request["orders"])
            result = simulate(
                candles, config, lambda view: scheduled.get(view.history[-1].open_ms)
            )
            unmatched = scheduled.keys() - {mark.open_ms for mark in result.marks}
            if unmatched:
                raise ValueError(f"Scheduled candle is absent: {min(unmatched)}")
        envelope = {
            **asdict(result),
            **strategy_fields,
            "dataset_id": dataset_id,
            "instrument": "BTC/USDT",
            "price_scale": reference_spot.ATOMS,
            "quantity_scale": reference_spot.ATOMS,
            "quote_scale": reference_spot.ATOMS,
            "engine_sha256": engine_sha256,
            "scenario_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        }
        print(
            json.dumps(envelope, sort_keys=True, separators=(",", ":"), allow_nan=False)
        )
    except (KeyError, OSError, ValueError, TypeError) as error:
        parser.exit(2, f"Reference simulation failed: {error}\n")


if __name__ == "__main__":
    main()
