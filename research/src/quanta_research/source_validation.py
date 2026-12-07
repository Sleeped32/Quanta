"""Syntax validation and stable identities for Python source documents."""

import ast
from hashlib import sha256

from quanta_research.isolated_python import SOURCE_LIMIT, STDLIB_SHA256


def validate_source(source: object, *, entry_point: str | None = None) -> dict:
    """Compile editor text for syntax without importing or executing it."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Enter Python source.")
    try:
        data = source.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("Source must be valid UTF-8.") from error
    if len(data) > SOURCE_LIMIT:
        raise ValueError("Python source exceeds the 64 KiB limit.")
    try:
        compile(source, "<strategy source>", "exec", dont_inherit=True)
    except SyntaxError as error:
        line = error.lineno or 1
        column = max(1, error.offset or 1)
        if error.text:
            column = len(error.text[:column - 1].encode("utf-16-le")) // 2 + 1
        return {"error": error.msg, "line": line, "column": column}
    if entry_point:
        tree = ast.parse(source)
        if not any(isinstance(item, ast.FunctionDef) and item.name == entry_point for item in tree.body):
            return {"error": f"Declare a top-level {entry_point} function."}
    return {"source_sha256": sha256(data).hexdigest(), "dependencies_sha256": STDLIB_SHA256}
