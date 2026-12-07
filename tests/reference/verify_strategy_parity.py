"""Replay the pinned spot dataset and time the two Phase 0 strategy paths."""

import argparse
import hashlib
import json
import platform
import resource
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import fast_spot
import reference_spot
import spot_strategy
from fast_spot import prepare, run_fast
from reference_spot import ATOMS, MINUTE_MS, Candle, Config
from run_reference_spot import _catalog_candles
from spot_strategy import compile_strategy, run_strategy

FIXTURE = Path(__file__).with_name("spot-strategy-v1.json")


def synthetic(count: int) -> tuple[Candle, ...]:
    """Build an exact repeating triangle series with a different price at each phase."""
    rows = []
    for i in range(count):
        phase = i % 28
        close = (100 + min(phase, 28 - phase)) * ATOMS
        rows.append(
            Candle(i * MINUTE_MS, (i + 1) * MINUTE_MS, close, close, close, close, 0)
        )
    return tuple(rows)


def verify(rows, config, plan) -> dict:
    """Establish exact parity before taking any timing samples."""
    prepared = prepare(rows)
    expected = run_strategy(rows, config, plan)
    assert run_fast(prepared, config, plan) == expected, (
        "Full strategy and execution traces diverged"
    )
    measured = []
    for trial in range(3):
        operations = [
            ("reference_ms", lambda: run_strategy(rows, config, plan)),
            ("fast_full_ms", lambda: run_fast(prepare(rows), config, plan)),
            ("fast_prepared_ms", lambda: run_fast(prepared, config, plan)),
        ]
        if trial % 2:
            operations.reverse()
        timings = {}
        for name, execute in operations:
            start = perf_counter()
            observed = execute()
            timings[name] = round((perf_counter() - start) * 1000, 2)
            assert observed == expected
        measured.append(timings)
    payload = json.dumps(
        asdict(expected), sort_keys=True, separators=(",", ":")
    ).encode()
    return {
        "rows": len(rows),
        "orders": len(expected.result.orders),
        "fills": sum(order.fill is not None for order in expected.result.orders),
        "final_equity_atoms": expected.result.marks[-1].equity,
        "input_sha256": expected.result.input_sha256,
        "parity_result_sha256": hashlib.sha256(payload).hexdigest(),
        "trials": measured,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path)
    parser.add_argument("--dataset-id")
    args = parser.parse_args()
    if (args.store is None) != (args.dataset_id is None):
        parser.error("Specify both catalog arguments for a pinned replay")
    config = Config(1000 * ATOMS, fee_bps=10, slippage_bps=15)
    plan = compile_strategy(json.loads(FIXTURE.read_text()))
    data = {}
    if args.store is not None:
        data["public_spot"] = {
            "dataset_id": args.dataset_id,
            **verify(
                tuple(_catalog_candles(args.store, args.dataset_id)), config, plan
            ),
        }
    data["synthetic"] = [
        verify(synthetic(count), config, plan) for count in (10_000, 100_000)
    ]
    report = {
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "revision": plan.revision,
        "config": asdict(config),
        "source_sha256": {
            module.__name__: hashlib.sha256(
                Path(module.__file__).read_bytes()
            ).hexdigest()
            for module in (reference_spot, spot_strategy, fast_spot)
        },
        "process_high_water_rss_kib": resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss,
        **data,
    }
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
