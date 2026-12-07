"""Validate the local SQLite catalog and immutable Parquet boundary in Quanta Lab."""

import fcntl
import hashlib
import json
import os
import platform
import re
import sqlite3
import stat
import tempfile
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

START_MS = 1_735_689_600_000  # 2025-01-01 00:00 UTC
STEP_MS = 60_000
MAX_CANDLES = 1_000_000
ROW_GROUP_ROWS = 8_192
SHA256 = re.compile(r"[0-9a-f]{64}")
CANDLE_SCHEMA = pa.schema(
    (name, pa.int64())
    for name in (
        "open_time_ms",
        "available_at_ms",
        "open_ticks",
        "high_ticks",
        "low_ticks",
        "close_ticks",
        "volume_atoms",
    )
)
RESULT_SCHEMA = pa.schema(
    [("eligible_rows", pa.int64()), ("sum_close_ticks", pa.int64())]
)
MIGRATIONS = (
    (
        """CREATE TABLE artifacts (
            sha256 TEXT PRIMARY KEY,
            size INTEGER NOT NULL CHECK (size > 0)
        ) STRICT""",
        """CREATE TABLE datasets (
            id TEXT PRIMARY KEY,
            artifact_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
            manifest TEXT NOT NULL
        ) STRICT""",
    ),
    (
        """CREATE TABLE runs (
            id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL REFERENCES datasets(id),
            artifact_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
            manifest TEXT NOT NULL
        ) STRICT""",
    ),
)


@dataclass(frozen=True)
class Artifact:
    """An app-owned file reached through a catalog record."""

    path: Path
    sha256: str
    size: int


def _canonical(manifest: dict) -> str:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(manifest: dict) -> str:
    """Hash the sorted, compact JSON representation of a probe manifest."""
    return hashlib.sha256(_canonical(manifest).encode("utf-8")).hexdigest()


def _file_hash(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _private_directory(path: Path) -> os.stat_result:
    info = path.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Expected an owner-only storage directory")
    return info


def _private_file(info: os.stat_result) -> None:
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
        or info.st_nlink != 1
    ):
        raise ValueError("Expected an owner-only regular file")


def migrate(db: sqlite3.Connection, target: int) -> None:
    """Advance the SQLite schema with each version change in the same transaction."""
    current = db.execute("PRAGMA user_version").fetchone()[0]
    if not 0 <= current <= target <= len(MIGRATIONS):
        raise ValueError(f"Unsupported catalog version {current} for target {target}")
    for version in range(current + 1, target + 1):
        with db:
            db.execute("BEGIN IMMEDIATE")
            for statement in MIGRATIONS[version - 1]:
                db.execute(statement)
            db.execute(f"PRAGMA user_version = {version}")


def make_candles(rows: int) -> pa.Table:
    """Generate one deterministic, complete minute-bar fixture in UTC order."""
    if not 1 <= rows <= MAX_CANDLES:
        raise ValueError("Unsupported synthetic candle count")
    indexes = pa.array(range(rows), type=pa.int64())
    open_time = pc.add(START_MS, pc.multiply(indexes, STEP_MS))
    open_ticks = pc.add(100_000, indexes)
    return pa.Table.from_arrays(
        [
            open_time,
            pc.add(open_time, STEP_MS),
            open_ticks,
            pc.add(open_ticks, 4),
            pc.subtract(open_ticks, 2),
            pc.add(open_ticks, 1),
            pc.add(indexes, 1),
        ],
        schema=CANDLE_SCHEMA,
    )


def read_summary(artifact: Artifact, as_of_ms: int) -> tuple[int, int]:
    """Read only completed candles available at the UTC research cutoff."""
    with closing(duckdb.connect(config={"threads": 1})) as db:
        return db.execute(
            """SELECT count(*), coalesce(sum(close_ticks), 0)
               FROM read_parquet(?) WHERE available_at_ms <= ?""",
            [str(artifact.path), as_of_ms],
        ).fetchone()


class Store:
    """One writer for a disposable, private P0-09 catalog and artifact directory."""

    def __init__(self, root: Path, *, version: int = len(MIGRATIONS)) -> None:
        self.root = root.absolute()
        self.staging = self.root / "staging"
        self.artifacts = self.root / "artifacts"
        self.version = version

    def __enter__(self) -> "Store":
        _private_directory(self.root)
        with ExitStack() as stack:
            lock = os.open(
                self.root / "writer.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600
            )
            stack.callback(os.close, lock)
            _private_file(os.fstat(lock))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

            for folder in (self.staging, self.artifacts):
                folder.mkdir(mode=0o700, exist_ok=True)
            if (
                _private_directory(self.staging).st_dev
                != _private_directory(self.artifacts).st_dev
            ):
                raise ValueError("Staging and artifacts must share a filesystem")
            catalog = self.root / "catalog.sqlite"
            catalog_fd = os.open(
                catalog, os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDWR, 0o600
            )
            try:
                _private_file(os.fstat(catalog_fd))
            finally:
                os.close(catalog_fd)
            for suffix in ("-wal", "-shm"):
                sidecar = catalog.with_name(catalog.name + suffix)
                try:
                    _private_file(sidecar.lstat())
                except FileNotFoundError:
                    pass
            _sync_directory(self.root)

            self.db = stack.enter_context(closing(sqlite3.connect(catalog)))
            current = self.db.execute("PRAGMA user_version").fetchone()[0]
            if not 0 <= current <= self.version <= len(MIGRATIONS):
                raise ValueError(
                    f"Unsupported catalog version {current} for target {self.version}"
                )
            if self.db.execute("PRAGMA journal_mode = WAL").fetchone() != ("wal",):
                raise ValueError("SQLite catalog requires WAL")
            self.db.execute("PRAGMA synchronous = FULL")
            self.db.execute("PRAGMA foreign_keys = ON")
            self.db.execute("PRAGMA trusted_schema = OFF")
            migrate(self.db, self.version)
            self._recover()
            self.resources = stack.pop_all()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.resources.close()

    @contextmanager
    def read_snapshot(self):
        """Read a committed catalog snapshot while a separate writer publishes."""
        _private_directory(self.root)
        _private_directory(self.artifacts)
        catalog = self.root / "catalog.sqlite"
        _private_file(catalog.lstat())
        for suffix in ("-wal", "-shm"):
            try:
                _private_file(catalog.with_name(catalog.name + suffix).lstat())
            except FileNotFoundError:
                pass
        with closing(sqlite3.connect(catalog.as_uri() + "?mode=ro", uri=True)) as db:
            self.db = db
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("BEGIN")
            if db.execute("PRAGMA user_version").fetchone() != (self.version,):
                raise ValueError("Unsupported catalog version")
            yield self

    def _verified_artifact(self, digest: str, size: int) -> Artifact:
        if not SHA256.fullmatch(digest):
            raise ValueError("Invalid artifact identity")
        path = self.artifacts / f"{digest}.parquet"
        try:
            info = path.lstat()
        except FileNotFoundError as exc:
            raise ValueError(f"Catalog artifact is missing: {digest}") from exc
        _private_file(info)
        if info.st_size != size or _file_hash(path) != digest:
            raise ValueError(f"Artifact checksum or size mismatch: {digest}")
        return Artifact(path, digest, size)

    def _recover(self) -> None:
        if self.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite catalog failed its integrity check")
        if self.db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite catalog has a broken reference")
        referenced = set()
        for digest, size in self.db.execute("SELECT sha256, size FROM artifacts"):
            referenced.add(self._verified_artifact(digest, size).path)
        for object_id, digest, manifest in self.db.execute(
            "SELECT id, artifact_sha256, manifest FROM datasets"
        ):
            self._check_manifest(object_id, digest, manifest, "candle-v1")
        if self.version >= 2:
            for object_id, dataset_id, digest, manifest in self.db.execute(
                "SELECT id, dataset_id, artifact_sha256, manifest FROM runs"
            ):
                self._check_manifest(
                    object_id, digest, manifest, "summary-v1", dataset_id
                )

        for pending in self.staging.glob("quanta-*.pending"):
            pending.unlink()
        for artifact in self.artifacts.glob("*.parquet"):
            if SHA256.fullmatch(artifact.stem) and artifact not in referenced:
                artifact.unlink()
        _sync_directory(self.staging)
        _sync_directory(self.artifacts)

    @staticmethod
    def _check_manifest(
        object_id: str,
        digest: str,
        encoded: str,
        schema: str,
        dataset_id: str | None = None,
    ) -> None:
        manifest = json.loads(encoded)
        if (
            not isinstance(manifest, dict)
            or manifest.get("schema") != schema
            or manifest.get("artifact_sha256") != digest
            or manifest.get("dataset_id") != dataset_id
            or fingerprint(manifest) != object_id
        ):
            raise ValueError(f"Catalog manifest mismatch: {object_id}")

    def _write_artifact(self, table: pa.Table) -> Artifact:
        with tempfile.NamedTemporaryFile(
            prefix="quanta-", suffix=".pending", dir=self.staging, delete=False
        ) as sink:
            staged = Path(sink.name)
            try:
                pq.write_table(
                    table,
                    sink,
                    row_group_size=ROW_GROUP_ROWS,
                    compression="zstd",
                    use_dictionary=False,
                    write_page_checksum=True,
                )
                sink.flush()
                os.fsync(sink.fileno())
                sink.seek(0)
                if not pq.read_table(sink, page_checksum_verification=True).equals(
                    table
                ):
                    raise ValueError("Staged Parquet values or schema changed")
                digest = _file_hash(staged)
                size = staged.stat().st_size
                final = self.artifacts / f"{digest}.parquet"
                if final.exists() or final.is_symlink():
                    return self._verified_artifact(digest, size)
                os.replace(staged, final)
                _sync_directory(self.artifacts)
                _sync_directory(self.staging)
                return Artifact(final, digest, size)
            finally:
                staged.unlink(missing_ok=True)

    def _register(self, artifact: Artifact) -> None:
        self.db.execute(
            "INSERT INTO artifacts VALUES (?, ?) ON CONFLICT(sha256) DO NOTHING",
            (artifact.sha256, artifact.size),
        )

    def add_dataset(self, table: pa.Table) -> str:
        """Publish a table from the trusted synthetic candle generator."""
        manifest = {
            "schema": "candle-v1",
            "source": "quanta-synthetic-minute-v1",
            "instrument": "BTC/USDT",
            "start_ms": START_MS,
            "interval_ms": STEP_MS,
            "price_tick": "0.01",
            "quantity_atom": "0.00000001",
            "rows": table.num_rows,
        }
        return self.publish_candles(table, manifest)

    def publish_candles(self, table: pa.Table, provenance: dict) -> str:
        """Publish normalized candles with their immutable source manifest."""
        if (
            table.schema != CANDLE_SCHEMA
            or not 1 <= table.num_rows <= MAX_CANDLES
            or any(column.null_count for column in table.columns)
        ):
            raise ValueError("Unsupported candle schema or row count")
        artifact = self._write_artifact(table)
        manifest = {
            **provenance,
            "schema": "candle-v1",
            "artifact_sha256": artifact.sha256,
        }
        dataset_id = fingerprint(manifest)
        with self.db:
            self._register(artifact)
            self.db.execute(
                "INSERT INTO datasets VALUES (?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (dataset_id, artifact.sha256, _canonical(manifest)),
            )
        return dataset_id

    def run(self, dataset_id: str, as_of_ms: int) -> str:
        """Recompute and publish the analytical fixture for a persisted input."""
        dataset = self.dataset(dataset_id)
        rows, close_ticks = read_summary(dataset, as_of_ms)
        table = pa.Table.from_pylist(
            [{"eligible_rows": rows, "sum_close_ticks": close_ticks}],
            schema=RESULT_SCHEMA,
        )
        artifact = self._write_artifact(table)
        manifest = {
            "schema": "summary-v1",
            "dataset_id": dataset_id,
            "as_of_ms": as_of_ms,
            "engine_source_sha256": _file_hash(Path(__file__)),
            "runtime": {
                "python": platform.python_version(),
                "sqlite": sqlite3.sqlite_version,
                "duckdb": duckdb.__version__,
                "pyarrow": pa.__version__,
            },
            "artifact_sha256": artifact.sha256,
        }
        run_id = fingerprint(manifest)
        with self.db:
            self._register(artifact)
            self.db.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (run_id, dataset_id, artifact.sha256, _canonical(manifest)),
            )
        return run_id

    def _lookup(self, table: str, object_id: str) -> Artifact:
        row = self.db.execute(
            f"""SELECT artifacts.sha256, artifacts.size FROM {table}
                JOIN artifacts ON {table}.artifact_sha256 = artifacts.sha256
                WHERE {table}.id = ?""",
            (object_id,),
        ).fetchone()
        if row is None:
            raise KeyError(object_id)
        return self._verified_artifact(*row)

    def dataset(self, dataset_id: str) -> Artifact:
        """Resolve a complete dataset version and verify its bytes."""
        return self._lookup("datasets", dataset_id)

    def result(self, run_id: str) -> Artifact:
        """Resolve a complete result and verify its bytes."""
        return self._lookup("runs", run_id)
