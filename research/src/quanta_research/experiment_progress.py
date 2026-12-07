"""Small, atomic status snapshots for one running experiment."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def snapshot(phase: str, total: int = 0, processed: int = 0, fills: int = 0,
             mark: dict | None = None, quote_asset: str | None = None) -> dict:
    return {
        "version": 1, "phase": phase, "total": total, "processed": processed, "fills": fills,
        "mark_ms": mark["at_ms"] if mark else None, "equity": mark["equity"] if mark else None,
        "quote_asset": quote_asset,
    }


def publish_progress(control: Path, value: dict) -> None:
    """Replace the snapshot as a single operation; a progress write never fails a run."""
    try:
        with NamedTemporaryFile(dir=control, prefix=".progress-", delete_on_close=False) as stage:
            stage.write(json.dumps(value, separators=(",", ":")).encode())
            stage.flush()
            Path(stage.name).replace(control / "progress.json")
    except OSError:
        return
