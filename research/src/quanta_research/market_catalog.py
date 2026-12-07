"""Versioned research datasets backed by a private SQLite catalog and immutable Parquet."""

from contextlib import closing
from dataclasses import asdict
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from quanta_research.market_normalize import NormalizedHistory
from quanta_research.market_parquet import CandleFile, write_parquet


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


class DatasetCatalog:
    def __init__(self, root: Path):
        self.root = root
        self.objects = root / "objects"
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.objects.mkdir(mode=0o700, exist_ok=True)
        self.database = root / "datasets-v1.sqlite3"
        with closing(sqlite3.connect(self.database)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS datasets (
                id TEXT PRIMARY KEY, manifest BLOB NOT NULL, artifact TEXT NOT NULL,
                parent TEXT REFERENCES datasets(id))""")

    def publish(self, history: NormalizedHistory, acquisition: dict, *, parent: str | None = None,
                check_cancelled=lambda: None) -> str:
        """Atomically register a complete version. Cancellation callbacks raise to stop."""
        check_cancelled()
        with TemporaryDirectory(dir=self.root) as stage:
            path = Path(stage) / "candles.parquet"
            write_parquet(path, history)
            content = sha256()
            with CandleFile(path) as stored:
                for candle in stored.candles():
                    content.update(_canonical(candle) + b"\n")
                instrument, timeframe = stored.instrument, stored.timeframe_ms
            manifest = _canonical({
                "version": 1, "instrument": instrument, "timeframeMs": timeframe,
                "acquisition": acquisition, "parent": parent, "rowCount": len(history.candles),
                "quality": asdict(history.quality), "candleSha256": content.hexdigest(),
            })
            key = sha256(manifest).hexdigest()
            artifact = _checksum(path)
            final = self.objects / (artifact + ".parquet")
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                check_cancelled()
                if parent is not None and not db.execute(
                    "SELECT 1 FROM datasets WHERE id=?", (parent,)
                ).fetchone():
                    raise ValueError("Unknown parent dataset.")
                try:
                    os.link(path, final)
                except FileExistsError:
                    if _checksum(final) != artifact:
                        raise ValueError("Stored artifact checksum mismatch.")
                directory = os.open(self.objects, os.O_DIRECTORY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
                check_cancelled()
                db.execute("INSERT OR IGNORE INTO datasets VALUES (?,?,?,?)",
                           (key, manifest, artifact, parent))
            return key

    def resolve(self, key: str) -> tuple[dict, Path]:
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute("SELECT manifest,artifact FROM datasets WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError("Unknown dataset version.")
        manifest, artifact = row
        if sha256(manifest).hexdigest() != key or not re.fullmatch("[0-9a-f]{64}", artifact):
            raise ValueError("Invalid dataset catalog record.")
        path = self.objects / (artifact + ".parquet")
        if _checksum(path) != artifact:
            raise ValueError("Dataset artifact checksum mismatch.")
        return json.loads(manifest), path
