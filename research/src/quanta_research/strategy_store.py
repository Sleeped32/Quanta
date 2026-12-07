"""Private editable strategy drafts and immutable, checksum-verified revisions."""

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat

from quanta_research.isolated_python import SOURCE_LIMIT
from quanta_research.programmatic_strategy import compile_programmatic_draft
from quanta_research.python_components import MAX_VERSION, PythonComponent, is_identifier, is_sha256
from quanta_research.source_validation import validate_source
from quanta_research.structured_strategy import FIELDS, compile_strategy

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
    if "parent_id" in draft and not is_sha256(draft["parent_id"]):
        raise ValueError("Invalid parent strategy revision.")
    fields = draft.keys() - {"parent_id"}
    if kind == "structured":
        if "template_origin" in fields:
            origin = draft["template_origin"]
            if (not isinstance(origin, dict) or origin.keys() != {"id", "version"} or not is_identifier(origin["id"])
                    or type(origin["version"]) is not int or not 1 <= origin["version"] <= MAX_VERSION):
                raise ValueError("Invalid strategy template origin.")
            fields -= {"template_origin"}
        if fields != {"definition"} or not isinstance(draft["definition"], dict):
            raise ValueError("Expected an editable structured definition.")
    elif (
        fields != {"manifest", "source"}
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
                CREATE TABLE IF NOT EXISTS component_versions (
                    component_id TEXT NOT NULL, version INTEGER NOT NULL,
                    digest TEXT NOT NULL UNIQUE, data BLOB NOT NULL, PRIMARY KEY(component_id, version)
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(f"{self.path.as_uri()}?mode=rw", uri=True, timeout=1)

    def save_draft(self, kind: str, draft: object) -> None:
        """Save an editable document, including invalid intermediate definitions."""
        data = _draft_bytes(kind, draft)
        self._resolve_parent(kind, draft)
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
        parent = self._resolve_parent(kind, draft)
        if kind == "structured":
            definition = draft["definition"]
            plan = compile_strategy(definition)
            definition = {**definition, "nodes": sorted(definition["nodes"], key=lambda node: node["id"])}
            components = definition.pop("python_components", [])
            if components:
                definition["python_components"] = sorted(components, key=lambda component: (component["id"], component["version"]))
            content = {"definition": definition}
            if "template_origin" in draft:
                content["template_origin"] = draft["template_origin"]
        else:
            definition, plan = compile_programmatic_draft(draft)
            content = {"definition": definition, "source": draft["source"]}
        record = {
            "schema": 1, "kind": kind, "strategy_id": plan.strategy_id,
            "compiled_revision": plan.revision, **content,
        }
        if parent:
            if all(parent.get(field) == value for field, value in record.items()):
                return self._version_metadata(parent)
            record["parent_id"] = parent["id"]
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
        return self._version_metadata({"id": key, **record})

    def _resolve_parent(self, kind: str, draft: dict) -> dict | None:
        parent_id = draft.get("parent_id")
        if parent_id is None:
            return None
        parent = self.resolve(parent_id)
        if parent["kind"] != kind:
            raise ValueError("The parent revision has a different strategy type.")
        return parent

    @staticmethod
    def _version_metadata(record: dict) -> dict:
        return {field: record[field] for field in ("id", "kind", "strategy_id", "compiled_revision")}

    def branch(self, key: str, strategy_id: str) -> dict:
        """Prepare a working copy with a new strategy ID and a pinned parent."""
        record = self.resolve(key)
        if not is_identifier(strategy_id) or strategy_id == record["strategy_id"]:
            raise ValueError("Choose a new strategy ID for the branch.")
        definition = {**record["definition"], "id": strategy_id}
        if record["kind"] == "structured":
            draft = {"definition": definition, "parent_id": key}
            if "template_origin" in record:
                draft["template_origin"] = record["template_origin"]
            return draft
        definition.pop("source_sha256")
        definition.pop("dependencies_sha256")
        return {
            "manifest": json.dumps(definition, indent=2), "source": record["source"], "parent_id": key,
        }

    def lineage(self, key: str) -> dict:
        """Read a bounded page of verified ancestors from a published revision."""
        versions = []
        while len(versions) < PAGE_SIZE:
            record = self.resolve(key)
            versions.append(self._version_metadata(record))
            key = record.get("parent_id")
            if key is None:
                break
        return {"versions": versions, "next": key}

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
        if row is None or not isinstance(row[0], bytes) or sha256(row[0]).hexdigest() != key:
            raise ValueError("The published strategy revision is missing or damaged.")
        return {"id": key, **json.loads(row[0])}

    def publish_component(self, declaration: object, source: object) -> dict:
        """Publish exact source and metadata under one immutable component version."""
        if not isinstance(declaration, dict):
            raise ValueError("Expected a Python component manifest object.")
        identity = validate_source(source, entry_point="evaluate", positional_args=2)
        if "error" in identity:
            raise ValueError(f"Python source: {identity['error']}")
        definition = {**declaration, **identity}
        component = PythonComponent.parse(definition)
        if component.id in FIELDS:
            raise ValueError("A Python version cannot replace a built-in component.")
        data = _canonical({"schema": 1, "definition": definition, "source": source})
        digest = sha256(data).hexdigest()
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO component_versions VALUES (?, ?, ?, ?)",
                (component.id, component.version, digest, data),
            )
            stored = db.execute(
                "SELECT digest, data FROM component_versions WHERE component_id = ? AND version = ?",
                (component.id, component.version),
            ).fetchone()
            if stored != (digest, data):
                raise ValueError("This component version is already published. Choose a new version.")
        return {"id": digest, "definition": definition}

    def list_components(self, offset: int = 0) -> list[dict]:
        """Read one page of verified component declarations without returning source."""
        if type(offset) is not int or not 0 <= offset <= 1_000_000:
            raise ValueError("Invalid component library page.")
        with closing(self._connect()) as db:
            rows = db.execute("SELECT digest, data FROM component_versions ORDER BY rowid DESC LIMIT ? OFFSET ?",
                              (PAGE_SIZE, offset))
            return [{"id": digest, "definition": self._decode_component(digest, data)["definition"]}
                    for digest, data in rows]

    def resolve_component(self, component_id: str, version: int) -> dict:
        """Read a published component and verify the exact source snapshot."""
        if not is_identifier(component_id) or type(version) is not int or not 1 <= version <= MAX_VERSION:
            raise ValueError("Invalid published component version.")
        with closing(self._connect()) as db:
            row = db.execute("SELECT digest, data FROM component_versions WHERE component_id = ? AND version = ?",
                             (component_id, version)).fetchone()
        if row is None:
            raise ValueError("The published component version was not found.")
        digest, data = row
        record = self._decode_component(digest, data)
        if (record["definition"]["id"], record["definition"]["version"]) != (component_id, version):
            raise ValueError("The published component version is damaged.")
        return record

    @staticmethod
    def _decode_component(digest: str, data: bytes) -> dict:
        if not isinstance(data, bytes) or sha256(data).hexdigest() != digest:
            raise ValueError("The published component version is damaged.")
        return {"id": digest, **json.loads(data)}
