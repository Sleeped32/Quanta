"""Read-only schema and compilation operations for the structured editor."""

import json
import sys

from pathlib import Path
import sqlite3
from quanta_research.isolated_python import ApprovedPython
from quanta_research.programmatic_strategy import compile_programmatic
from quanta_research.source_validation import validate_source
from quanta_research.strategy_store import StrategyStore
from quanta_research.strategy_templates import clone_template, template_catalog
from quanta_research.strategy_verification import verify_programmatic, verify_structured
from quanta_research.structured_strategy import compile_strategy, component_catalog


def respond(request: object, root: Path | None = None) -> object:
    """Dispatch bounded editor and private strategy library requests."""
    if not isinstance(request, dict):
        raise ValueError("Unknown editor operation.")
    try:
        if request.keys() == {"op", "source"} and request["op"] == "validate_source":
            return validate_source(request["source"])
        if request == {"op": "strategy_templates"}:
            return {"templates": template_catalog()}
        if request.keys() == {"op", "template_id", "strategy_id"} and request["op"] == "clone_strategy_template":
            return {"draft": clone_template(request["template_id"], request["strategy_id"])}
        if request == {"op": "catalog"}:
            return component_catalog()
        if request.keys() == {"op", "python_components"} and request["op"] == "catalog":
            if not isinstance(request["python_components"], list):
                raise ValueError("Expected Python component declarations.")
            return component_catalog(request["python_components"])
        if request.keys() == {"op", "definition"} and request["op"] == "validate":
            return {"revision": compile_strategy(request["definition"]).revision}
        if request.keys() == {"op", "definition"} and request["op"] == "validate_programmatic":
            return compile_programmatic(request["definition"]).metadata()
        if request.keys() == {"op", "kind", "draft"} and request["op"] == "verify_strategy":
            worker = ApprovedPython(root) if root is not None else None
            if request["kind"] == "structured":
                return verify_structured(request["draft"], worker)
            if request["kind"] == "programmatic":
                return verify_programmatic(request["draft"], worker)
            raise ValueError("Unsupported strategy verification type.")
        if root is not None and request.get("op") == "preview_signal":
            if request.keys() != {"op", "dataset_id", "definition", "node_id", "offset", "count"}:
                raise ValueError("Invalid signal preview request.")
            from quanta_research.market_catalog import DatasetCatalog
            from quanta_research.signal_preview import preview_signal

            return preview_signal(
                DatasetCatalog(root), request["dataset_id"], request["definition"],
                request["node_id"], request["offset"], request["count"],
            )
        if root is not None:
            return _library_request(request, StrategyStore(root))
    except ValueError as error:
        return {"error": str(error)}
    except (OSError, sqlite3.Error):
        return {"error": "The private strategy library is unavailable."}
    raise ValueError("Unknown editor operation.")


def _library_request(request: dict, store: StrategyStore) -> object:
    operation = request.get("op")
    fields = request.keys() - {"op"}
    if operation in ("save_strategy_draft", "publish_strategy") and fields == {"kind", "draft"}:
        if operation == "publish_strategy":
            return store.publish(request["kind"], request["draft"])
        store.save_draft(request["kind"], request["draft"])
        return {"saved": True}
    if operation == "load_strategy_draft" and fields == {"kind"}:
        return {"draft": store.load_draft(request["kind"])}
    if operation == "list_strategy_versions" and fields - {"kind"} == {"offset"}:
        return {"versions": store.list_versions(request["offset"], request.get("kind"))}
    if operation == "load_strategy_version" and fields == {"id"}:
        return store.resolve(request["id"])
    if operation == "branch_strategy" and fields == {"id", "strategy_id"}:
        return {"draft": store.branch(request["id"], request["strategy_id"])}
    if operation == "strategy_lineage" and fields == {"id"}:
        return store.lineage(request["id"])
    if operation == "publish_component" and fields == {"manifest", "source"}:
        try:
            manifest = json.loads(request["manifest"])
        except (ValueError, TypeError, RecursionError) as error:
            raise ValueError("The Python component manifest is not valid JSON.") from error
        return store.publish_component(manifest, request["source"])
    if operation == "list_component_versions" and fields == {"offset"}:
        return {"components": store.list_components(request["offset"])}
    if operation == "load_component_version" and fields == {"component_id", "version"}:
        return store.resolve_component(request["component_id"], request["version"])
    raise ValueError("Unknown strategy library operation.")


if __name__ == "__main__":
    print(json.dumps(respond(json.load(sys.stdin), Path(sys.argv[1]) if len(sys.argv) == 2 else None)))
