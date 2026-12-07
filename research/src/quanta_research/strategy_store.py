"""Private editable strategy drafts and immutable, checksum-verified revisions."""

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat

from quanta_research.isolated_python import SOURCE_LIMIT
from quanta_research.programmatic_strategy import compile_programmatic
from quanta_research.python_components import is_sha256
from quanta_research.source_validation import validate_source
from quanta_research.structured_strategy import compile_strategy

KINDS = ("structured", "programmatic")
MAX_PAYLOAD_BYTES = 256 * 1024
PAGE_SIZE = 16


def _canonical(value: object) -> bytes:
    try:
        data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    except (ValueError, TypeError, RecursionError) as error:
        raise ValueError("Invalid strategy document.") from error
    if len(data) > MAX_PAYLOAD_BYTES:
        raise ValueError("Strategy document exceeds the storage limit.")
    return data


def _validate_kind(kind: object) -> None:
    if kind not in KINDS:
        raise ValueError("Unsupported strategy type.")


def _draft_bytes(kind: str, draft: object) -> bytes:
    _validate_kind(kind)
    if not isinstance(draft, dict):
        raise ValueError("Invalid strategy draft.")
    if kind == "structured":
        if draft.keys() != {"definition"} or not isinstance(draft["definition"], dict):
            raise ValueError("Expected an editable structured definition.")
    elif (
        draft.keys() != {"manifest", "source"}
        or not isinstance(draft["source"], str)
        or not isinstance(draft["manifest"], str)
        or len(draft["source"].encode()) > SOURCE_LIMIT
        or len(draft["manifest"].encode()) > 16 * 1024
    ):
        raise ValueError("Expected bounded Python source and manifest text.")
    return _canonical(draft)


class StrategyStore:
    """Store strategy documents under the app-controlled research data root."""

    def __init__(self, root: Path):
        directory = root / "strategy-studio"
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise ValueError("Strategy library directory must be private.")
        self.path = (directory / "revisions-v1.sqlite3").absolute()
        try:
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        info = self.path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError("Strategy library file must be private.")
        with closing(self._connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS strategy_drafts (
                    kind TEXT PRIMARY KEY, data BLOB NOT NULL
                );
                CREATE TABLE IF NOT EXISTS strategy_versions (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL, strategy_id TEXT NOT NULL,
                    compiled_revision TEXT NOT NULL, data BLOB NOT NULL
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(f"{self.path.as_uri()}?mode=rw", uri=True, timeout=1)

    def save_draft(self, kind: str, draft: object) -> None:
        """Save an editable document, including invalid intermediate definitions."""
        data = _draft_bytes(kind, draft)
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO strategy_drafts VALUES (?, ?) ON CONFLICT(kind) DO UPDATE SET data = excluded.data",
                (kind, data),
            )

    def load_draft(self, kind: str) -> dict | None:
        """Read the saved editable document for the requested editor."""
        _validate_kind(kind)
        with closing(self._connect()) as db:
            row = db.execute("SELECT data FROM strategy_drafts WHERE kind = ?", (kind,)).fetchone()
        return json.loads(row[0]) if row else None

    def publish(self, kind: str, draft: dict) -> dict:
        """Publish a validated snapshot under its content digest."""
        _draft_bytes(kind, draft)
        if kind == "structured":
            definition = draft["definition"]
            plan = compile_strategy(definition)
            definition = {**definition, "nodes": sorted(definition["nodes"], key=lambda node: node["id"])}
            components = definition.pop("python_components", [])
            if components:
                definition["python_components"] = sorted(components, key=lambda component: component["id"])
            content = {"definition": definition}
        else:
            try:
                definition = json.loads(draft["manifest"])
            except (ValueError, RecursionError) as error:
                raise ValueError("The programmatic manifest is not valid JSON.") from error
            if not isinstance(definition, dict):
                raise ValueError("Expected a programmatic manifest object.")
            identity = validate_source(draft["source"])
            if "error" in identity:
                raise ValueError(f"Python source: {identity['error']}")
            definition = {**definition, **identity}
            plan = compile_programmatic(definition)
            definition["values"] = dict(plan.values)
            content = {"definition": definition, "source": draft["source"]}
        record = {
            "schema": 1, "kind": kind, "strategy_id": plan.strategy_id,
            "compiled_revision": plan.revision, **content,
        }
        data = _canonical(record)
        key = sha256(data).hexdigest()
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO strategy_versions VALUES (?, ?, ?, ?, ?)",
                (key, kind, plan.strategy_id, plan.revision, data),
            )
            stored, = db.execute("SELECT data FROM strategy_versions WHERE id = ?", (key,)).fetchone()
            if stored != data:
                raise ValueError("The stored strategy revision failed its checksum.")
        return {"id": key, "kind": kind, "strategy_id": plan.strategy_id, "compiled_revision": plan.revision}

    def list_versions(self, offset: int = 0, kind: str | None = None) -> list[dict]:
        """Read one page of revision metadata without reading source bodies."""
        if type(offset) is not int or not 0 <= offset <= 1_000_000:
            raise ValueError("Invalid strategy library page.")
        if kind is not None:
            _validate_kind(kind)
        with closing(self._connect()) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """SELECT id, kind, strategy_id, compiled_revision
                   FROM strategy_versions WHERE (? IS NULL OR kind = ?) ORDER BY rowid DESC LIMIT ? OFFSET ?""",
                (kind, kind, PAGE_SIZE, offset),
            )
            return [dict(row) for row in rows]

    def resolve(self, key: str) -> dict:
        """Read and verify an immutable revision by content digest."""
        if not is_sha256(key):
            raise ValueError("Invalid published strategy revision.")
        with closing(self._connect()) as db:
            row = db.execute("SELECT data FROM strategy_versions WHERE id = ?", (key,)).fetchone()
        if row is None or sha256(row[0]).hexdigest() != key:
            raise ValueError("The published strategy revision is missing or damaged.")
        return {"id": key, **json.loads(row[0])}
