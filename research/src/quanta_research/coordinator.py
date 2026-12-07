"""Serve the private versioned desktop-to-research pipe."""

import json
import struct
import sys
from typing import BinaryIO

from quanta_research.ipc import Message, Request, parse_message

MAX_FRAME = 65_536
HEADER = struct.Struct(">I")


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject ambiguous duplicate object keys."""
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("Duplicate IPC field.")
    return result


def read_message(source: BinaryIO) -> Message | None:
    """Read a bounded frame, with clean EOF allowed at the start of a frame."""
    header = source.read(HEADER.size)
    if not header:
        return None
    (length,) = HEADER.unpack(header)
    if not 1 <= length <= MAX_FRAME:
        raise ValueError("Invalid IPC frame length.")
    body = source.read(length)
    if len(body) != length:
        raise ValueError("Incomplete IPC frame.")
    return parse_message(json.loads(body.decode("utf-8"), object_pairs_hook=unique_object))


def respond(request: Request, negotiated: bool) -> tuple[dict, bool]:
    """Return a correlated reply and the updated negotiation state."""
    envelope = {"version": 1, "id": request["id"]}
    command = request["command"]
    if command["op"] == "hello" and not negotiated:
        if 1 in command["versions"]:
            return {
                **envelope, "kind": "reply",
                "result": {"op": "hello", "version": 1, "capabilities": ["job-cancel"]},
            }, True
        code, text = "unsupported_version", "Quanta supports protocol version 1."
    elif not negotiated:
        code, text = "handshake_required", "Negotiate the Quanta protocol first."
    elif command["op"] == "hello":
        code, text = "invalid_payload", "Quanta already negotiated this session."
    else:
        code, text = "unknown_job", "The research coordinator has no job with this ID."
    return {**envelope, "kind": "error", "code": code, "message": text}, negotiated


def serve(source: BinaryIO, destination: BinaryIO) -> None:
    """Process ordered requests until clean EOF or a malformed frame."""
    negotiated = False
    last_id = 0
    while True:
        try:
            request = read_message(source)
        except (ValueError, struct.error, RecursionError):
            return
        if request is None or request["kind"] != "request" or request["id"] <= last_id:
            return
        last_id = request["id"]
        reply, negotiated = respond(request, negotiated)
        body = json.dumps(reply, separators=(",", ":"), allow_nan=False).encode("utf-8")
        destination.write(HEADER.pack(len(body)) + body)
        destination.flush()


def main() -> int:
    """Confirm the pinned interpreter and serve the host session."""
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:3] != (3, 14, 10)
        or sys.version_info.releaselevel != "final"
    ):
        return 42
    sys.stdout.buffer.write(b"Q")
    sys.stdout.buffer.flush()
    serve(sys.stdin.buffer, sys.stdout.buffer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
