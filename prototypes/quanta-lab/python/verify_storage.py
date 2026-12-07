"""Exercise the P0-09 storage boundary using disposable synthetic stores."""

import hashlib
import json
import os
import platform
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event
from time import perf_counter
from unittest.mock import patch

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from storage_probe import (
    START_MS,
    STEP_MS,
    Store,
    fingerprint,
    make_candles,
    migrate,
    read_summary,
)

EVIDENCE = {}


def child(root: Path, case: str, *args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, __file__, "--child", root, case, *map(str, args)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def reader(root: Path) -> sqlite3.Connection:
    return sqlite3.connect((root / "catalog.sqlite").as_uri() + "?mode=ro", uri=True)


def kill_at(boundary: str) -> None:
    print(boundary, flush=True)
    os.kill(os.getpid(), signal.SIGKILL)


def cutoff(rows: int) -> int:
    return START_MS + rows * STEP_MS


def expected_summary(rows: int) -> tuple[int, int]:
    # Close ticks start at 100_001 and advance by one.
    return rows, rows * 100_001 + rows * (rows - 1) // 2


def child_main(root: Path, case: str, args: list[str]) -> None:
    if case == "migration":
        with closing(sqlite3.connect(root / "catalog.sqlite")) as db:
            db.set_trace_callback(
                lambda sql: kill_at(case) if sql == "PRAGMA user_version = 2" else None
            )
            migrate(db, 2)
        return

    with Store(root) as store:
        if case == "repeat":
            (run_id,) = args
            run = store.result(run_id)
            (encoded,) = store.db.execute(
                "SELECT manifest FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            manifest = json.loads(encoded)
            dataset_id = manifest["dataset_id"]
            dataset = store.dataset(dataset_id)
            with closing(duckdb.connect(config={"threads": 1})) as db:
                observed = db.execute(
                    "SELECT eligible_rows, sum_close_ticks FROM read_parquet(?)",
                    [str(run.path)],
                ).fetchone()
            replayed = store.run(dataset_id, manifest["as_of_ms"])
            if replayed != run_id:
                raise ValueError("Replay did not reproduce the stored run identity")
            print(
                json.dumps(
                    {
                        "dataset": dataset.sha256,
                        "run": run_id,
                        "output": run.sha256,
                        "result": observed,
                    }
                )
            )
            return

        dataset_id, value = args
        horizon = int(value)

        def partial_write(_table: pa.Table, sink, **_options: object) -> None:
            sink.write(b"PAR1 incomplete")
            sink.flush()
            kill_at(case)

        if case == "staging":
            with patch("storage_probe.pq.write_table", partial_write):
                store.run(dataset_id, horizon)
        elif case == "before-commit":
            store.db.set_trace_callback(
                lambda sql: kill_at(case) if sql == "COMMIT" else None
            )
            store.run(dataset_id, horizon)
        elif case == "after-commit":
            store.run(dataset_id, horizon)
            kill_at(case)
        else:
            raise ValueError(case)


class StorageChecks(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(
            self.enterContext(tempfile.TemporaryDirectory(prefix="quanta-p0-09-"))
        )

    def check_killed(self, outcome: subprocess.CompletedProcess, phase: str) -> int:
        self.assertEqual(outcome.returncode, -signal.SIGKILL, outcome.stderr)
        self.assertEqual(outcome.stdout.strip(), phase)
        return outcome.returncode

    def test_catalog_upgrade_and_backup(self) -> None:
        with Store(self.root, version=1) as store:
            dataset_id = store.add_dataset(make_candles(100))
            original = store.dataset(dataset_id)
        status = self.check_killed(child(self.root, "migration"), "migration")
        with closing(reader(self.root)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertIsNone(
                db.execute(
                    "SELECT name FROM sqlite_schema WHERE name = 'runs'"
                ).fetchone()
            )

        backup = self.root / "restore"
        backup.mkdir(mode=0o700)
        with Store(self.root) as store:
            self.assertEqual(store.db.execute("PRAGMA user_version").fetchone(), (2,))
            self.assertEqual(store.dataset(dataset_id), original)
            run_id = store.run(dataset_id, cutoff(90))
            output = store.result(run_id)
            newer_id = store.add_dataset(make_candles(101))
            self.assertNotEqual(newer_id, dataset_id)
            self.assertEqual(store.dataset(dataset_id), original)
            with closing(sqlite3.connect(backup / "catalog.sqlite")) as backup_db:
                store.db.backup(backup_db)
            (backup / "catalog.sqlite").chmod(0o600)
            shutil.copytree(self.root / "artifacts", backup / "artifacts")
        restored = child(backup, "repeat", run_id)
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(
            json.loads(restored.stdout),
            {
                "dataset": original.sha256,
                "run": run_id,
                "output": output.sha256,
                "result": list(expected_summary(90)),
            },
        )

        with closing(sqlite3.connect(self.root / "catalog.sqlite")) as db:
            db.execute("PRAGMA user_version = 3")
        with self.assertRaisesRegex(ValueError, "catalog version"):
            with Store(self.root):
                self.fail("A future catalog opened")
        with closing(reader(self.root)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (3,))
        EVIDENCE["migration"] = {
            "start": 1,
            "interrupted_exit": status,
            "after_interruption": 1,
            "upgraded": 2,
            "original_preserved": True,
            "new_input_version_preserved_original_run": True,
            "separate_backup_restored": True,
            "future_version_rejected": True,
        }

    def test_concurrent_snapshot_read_and_publish(self) -> None:
        with Store(self.root) as store:
            dataset_id = store.add_dataset(make_candles(10_000))
            original_run = store.run(dataset_id, cutoff(9_000))
            original = store.dataset(dataset_id)
        at_commit, release = Event(), Event()

        def publish() -> str:
            def wait_before_commit(sql: str) -> None:
                if sql == "COMMIT":
                    at_commit.set()
                    release.wait(20)

            with Store(self.root) as store:
                store.db.set_trace_callback(wait_before_commit)
                return store.run(dataset_id, cutoff(9_999))

        with (
            ThreadPoolExecutor(max_workers=1) as pool,
            closing(reader(self.root)) as db,
        ):
            db.execute("BEGIN")
            self.assertEqual(
                db.execute("SELECT id FROM runs").fetchall(), [(original_run,)]
            )
            future = pool.submit(publish)
            try:
                self.assertTrue(at_commit.wait(10), "Publisher did not reach COMMIT")
                self.assertFalse(future.done())
                with self.assertRaises(BlockingIOError):
                    with Store(self.root):
                        self.fail("A second writer acquired the store")
                self.assertEqual(
                    db.execute("SELECT id FROM runs").fetchall(), [(original_run,)]
                )
                self.assertEqual(
                    read_summary(original, cutoff(9_000)), expected_summary(9_000)
                )
                self.assertFalse(future.done())
            finally:
                release.set()
            new_run = future.result(timeout=10)
            self.assertEqual(
                db.execute("SELECT id FROM runs").fetchall(), [(original_run,)]
            )
            db.commit()
            self.assertEqual(
                set(db.execute("SELECT id FROM runs")), {(original_run,), (new_run,)}
            )
        with Store(self.root) as store:
            self.assertEqual(store.dataset(dataset_id), original)
            store.result(new_run)
        EVIDENCE["concurrency"] = {
            "journal": "wal",
            "prior_snapshot_count_during_and_after_commit": 1,
            "new_snapshot_count": 2,
            "duckdb_eligible_rows_during_commit": 9_000,
            "second_writer_rejected": True,
        }

    def test_kill_boundaries_and_retry(self) -> None:
        observations = []
        with Store(self.root) as store:
            dataset_id = store.add_dataset(make_candles(100))
            first_run = store.run(dataset_id, cutoff(50))
            first = store.result(first_run)
        for phase, rows, pending, orphan, committed in (
            ("staging", 60, 1, 0, 0),
            ("before-commit", 70, 0, 1, 0),
            ("after-commit", 80, 0, 0, 1),
        ):
            with self.subTest(phase=phase):
                with closing(reader(self.root)) as db:
                    prior = set(db.execute("SELECT id FROM runs"))
                status = self.check_killed(
                    child(self.root, phase, dataset_id, cutoff(rows)), phase
                )
                self.assertEqual(
                    len(list((self.root / "staging").glob("*.pending"))), pending
                )
                with closing(reader(self.root)) as db:
                    count = db.execute("SELECT count(*) FROM artifacts").fetchone()[0]
                    observed = set(db.execute("SELECT id FROM runs"))
                self.assertEqual(len(observed - prior), committed)
                self.assertEqual(
                    len(list((self.root / "artifacts").glob("*.parquet"))) - count,
                    orphan,
                )
                with Store(self.root) as store:
                    self.assertEqual(store.result(first_run), first)
                    self.assertEqual(list((self.root / "staging").iterdir()), [])
                    self.assertEqual(
                        len(list((self.root / "artifacts").glob("*.parquet"))), count
                    )
                    if committed:
                        ((completed_run,),) = observed - prior
                        store.result(completed_run)
                    retry = store.run(dataset_id, cutoff(rows))
                    self.assertEqual(store.run(dataset_id, cutoff(rows)), retry)
                    if committed:
                        self.assertEqual(observed - prior, {(retry,)})
                    self.assertEqual(
                        store.db.execute("SELECT count(*) FROM runs").fetchone(),
                        (len(prior) + 1,),
                    )
                observations.append(
                    {
                        "phase": phase,
                        "exit": status,
                        "staged": pending,
                        "orphans": orphan,
                        "visible": committed,
                        "retry": retry,
                    }
                )
        EVIDENCE["interruption"] = observations

    def test_refuses_damaged_and_invalid_objects(self) -> None:
        with Store(self.root) as store:
            dataset_id = store.add_dataset(make_candles(100))
            self.assertEqual(
                store.db.execute("PRAGMA journal_mode").fetchone(), ("wal",)
            )
            self.assertEqual(store.db.execute("PRAGMA synchronous").fetchone(), (2,))
            self.assertEqual(store.db.execute("PRAGMA foreign_keys").fetchone(), (1,))
            run_id = store.run(dataset_id, cutoff(60))
            artifact = store.result(run_id)
            with self.assertRaisesRegex(ValueError, "candle schema"):
                store.add_dataset(pa.table({"wrong": [1]}))
            with patch("storage_probe.pq.write_table") as fake:
                fake.side_effect = lambda _table, sink, **_: sink.write(
                    b"PAR1 incomplete"
                )
                with self.assertRaises(ValueError):
                    store.run(dataset_id, cutoff(59))
            self.assertEqual(
                store.db.execute("SELECT count(*) FROM runs").fetchone(), (1,)
            )
            with self.assertRaises(sqlite3.IntegrityError):
                with store.db:
                    store.db.execute(
                        "DELETE FROM artifacts WHERE sha256 = ?", (artifact.sha256,)
                    )
            self.assertEqual(list((self.root / "staging").iterdir()), [])

        original = artifact.path.read_bytes()
        artifact.path.write_bytes(
            original[:8] + bytes([original[8] ^ 1]) + original[9:]
        )
        with self.assertRaisesRegex(ValueError, "checksum"):
            with Store(self.root):
                self.fail("A damaged artifact opened")
        artifact.path.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            with Store(self.root):
                self.fail("A missing artifact opened")
        outside = self.root / "outside.parquet"
        outside.write_bytes(original)
        outside.chmod(0o600)
        artifact.path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "regular file"):
            with Store(self.root):
                self.fail("A symlink artifact opened")
        artifact.path.unlink()
        artifact.path.write_bytes(original)
        artifact.path.chmod(0o600)
        with Store(self.root) as store:
            self.assertEqual(store.result(run_id), artifact)
            with store.db:
                store.db.execute("UPDATE runs SET manifest = '{}'")
        with self.assertRaisesRegex(ValueError, "manifest"):
            with Store(self.root):
                self.fail("A damaged manifest opened")
        EVIDENCE["integrity"] = {
            "wal_full_sync_and_foreign_keys": True,
            "invalid_schema_rejected": True,
            "malformed_stage_rejected": True,
            "same_size_corruption_rejected": True,
            "missing_artifact_rejected": True,
            "symlink_rejected": True,
            "altered_manifest_rejected": True,
        }

    def test_scale_and_reproducibility(self) -> None:
        trials = []
        for trial in range(1, 4):
            for size in (10_000, 1_000_000):
                with self.subTest(trial=trial, size=size):
                    trials.append(self.scale_trial(trial, size))
        for size in (10_000, 1_000_000):
            matching = [entry for entry in trials if entry["rows"] == size]
            for key in ("dataset_id", "dataset_sha256", "run_id", "output_sha256"):
                self.assertEqual(len({entry[key] for entry in matching}), 1, key)
        EVIDENCE["scale_trials"] = trials

    def scale_trial(self, trial: int, size: int) -> dict:
        root = self.root / f"{trial}-{size}"
        root.mkdir(mode=0o700)
        visible = size - 17
        with Store(root) as store:
            tick = perf_counter()
            table = make_candles(size)
            build_ms = (perf_counter() - tick) * 1_000
            tick = perf_counter()
            dataset_id = store.add_dataset(table)
            write_ms = (perf_counter() - tick) * 1_000
            dataset = store.dataset(dataset_id)
            parquet = pq.ParquetFile(dataset.path)
            self.assertEqual(parquet.metadata.num_rows, size)
            self.assertGreater(parquet.num_row_groups, 1)
            self.assertTrue(parquet.read(columns=["open_time_ms"])[0].equals(table[0]))
            with closing(duckdb.connect(config={"threads": 1})) as db:
                violations, distinct, first_open, last_open = db.execute(
                    """SELECT count(*) FILTER (WHERE available_at_ms - open_time_ms <> ?
                         OR (open_time_ms - ?) % ? <> 0
                         OR low_ticks > least(open_ticks, close_ticks)
                         OR high_ticks < greatest(open_ticks, close_ticks)
                         OR volume_atoms <= 0),
                         count(DISTINCT open_time_ms), min(open_time_ms), max(open_time_ms)
                       FROM read_parquet(?)""",
                    [STEP_MS, START_MS, STEP_MS, str(dataset.path)],
                ).fetchone()
            self.assertEqual(
                (violations, distinct, first_open, last_open),
                (0, size, START_MS, cutoff(size - 1)),
            )
            tick = perf_counter()
            summary = read_summary(dataset, cutoff(visible))
            summary_ms = (perf_counter() - tick) * 1_000
            self.assertEqual(summary, expected_summary(visible))
            self.assertEqual(
                read_summary(dataset, cutoff(visible) - 1),
                expected_summary(visible - 1),
            )
            run_id = store.run(dataset_id, cutoff(visible))
            output = store.result(run_id)
            manifest = store.db.execute("SELECT manifest FROM datasets").fetchone()[0]
            self.assertEqual(fingerprint(json.loads(manifest)), dataset_id)
            self.assertEqual(
                hashlib.sha256(dataset.path.read_bytes()).hexdigest(), dataset.sha256
            )
            self.assertEqual(
                hashlib.sha256(output.path.read_bytes()).hexdigest(), output.sha256
            )
        tick = perf_counter()
        reproduced = child(root, "repeat", run_id)
        reopen_ms = (perf_counter() - tick) * 1_000
        self.assertEqual(reproduced.returncode, 0, reproduced.stderr)
        self.assertEqual(
            json.loads(reproduced.stdout),
            {
                "dataset": dataset.sha256,
                "run": run_id,
                "output": output.sha256,
                "result": list(summary),
            },
        )
        return {
            "trial": trial,
            "rows": size,
            "eligible_rows": visible,
            "sum_close_ticks": summary[1],
            "row_groups": parquet.num_row_groups,
            "dataset_id": dataset_id,
            "dataset_sha256": dataset.sha256,
            "dataset_bytes": dataset.size,
            "run_id": run_id,
            "output_sha256": output.sha256,
            "output_bytes": output.size,
            "build_ms": round(build_ms, 2),
            "publish_ms": round(write_ms, 2),
            "duckdb_ms": round(summary_ms, 2),
            "fresh_process_verify_ms": round(reopen_ms, 2),
        }


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        child_main(Path(sys.argv[2]), sys.argv[3], sys.argv[4:])
    else:
        result = unittest.main(exit=False).result
        if not result.wasSuccessful():
            sys.exit(1)
        environment = {
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "duckdb": duckdb.__version__,
            "pyarrow": pa.__version__,
            "architecture": platform.machine(),
        }
        print(
            json.dumps(
                {"environment": environment, **EVIDENCE}, indent=2, sort_keys=True
            )
        )
