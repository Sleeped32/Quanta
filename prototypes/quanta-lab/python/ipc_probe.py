"""Serve the Quanta Lab IPC fixture over inherited pipes or a private Unix socket."""

import hashlib
import json
import os
import socket
import struct
import sys
from pathlib import Path
from typing import BinaryIO

VERSION = 1
MAX_FRAME = 65_536
CAPABILITIES = ["echo", "jobs", "stream", "artifact"]
ARTIFACT_BLOCK = bytes(range(256)) * 256
ARTIFACT_BLOCKS = 128


class InvalidFrame(Exception):
    """A framing or structural envelope error requires closing the connection."""


def read_exact(
    source: BinaryIO, size: int, *, at_boundary: bool = False
) -> bytes | None:
    data = bytearray()
    while len(data) < size:
        block = source.read(size - len(data))
        if not block:
            if at_boundary and not data:
                return None
            raise InvalidFrame("Truncated frame")
        data.extend(block)
    return bytes(data)


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidFrame("Duplicate key")
    return result


def invalid_constant(_value: str) -> None:
    raise InvalidFrame("Non-JSON constant")


def read_request(source: BinaryIO) -> dict | None:
    header = read_exact(source, 4, at_boundary=True)
    if header is None:
        return None
    (length,) = struct.unpack("!I", header)
    if not 1 <= length <= MAX_FRAME:
        raise InvalidFrame("Invalid frame length")
    body = read_exact(source, length)
    try:
        request = json.loads(
            body.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=invalid_constant,
        )
    except (UnicodeError, ValueError, RecursionError) as error:
        raise InvalidFrame("Malformed JSON") from error
    if (
        not isinstance(request, dict)
        or request.keys() != {"kind", "version", "id", "command"}
        or request["kind"] != "request"
        or not integer(request["version"], 0, 65_535)
        or not integer(request["id"], 1, 4_294_967_295)
    ):
        raise InvalidFrame("Invalid request envelope")
    return request


def write_frame(sink: BinaryIO, value: dict) -> None:
    body = json.dumps(value, separators=(",", ":"), allow_nan=False).encode()
    if not 1 <= len(body) <= MAX_FRAME:
        raise InvalidFrame("Invalid reply length")
    remaining = memoryview(struct.pack("!I", len(body)) + body)
    while remaining:
        written = sink.write(remaining)
        if not written:
            raise BrokenPipeError
        remaining = remaining[written:]
    sink.flush()


def integer(value: object, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def publish_artifact(root: Path) -> dict:
    fingerprint = hashlib.sha256()
    partial = root / "fixture.part"
    with partial.open("xb") as output:
        for _ in range(ARTIFACT_BLOCKS):
            output.write(ARTIFACT_BLOCK)
            fingerprint.update(ARTIFACT_BLOCK)
    os.replace(partial, root / "fixture.bin")
    return {
        "artifactId": "fixture-v1",
        "size": len(ARTIFACT_BLOCK) * ARTIFACT_BLOCKS,
        "sha256": fingerprint.hexdigest(),
    }


def serve(source: BinaryIO, sink: BinaryIO, root: Path) -> None:
    negotiated = False
    last_id = 0
    job = 0
    steps = 0
    sequence = 0
    status = "complete"

    while (request := read_request(source)) is not None:
        request_id = request["id"]
        if request_id <= last_id:
            raise InvalidFrame("Request ID is not increasing")
        last_id = request_id
        command = request["command"]
        envelope = {"version": VERSION, "id": request_id}

        def send(kind: str, **fields: object) -> None:
            write_frame(sink, dict(envelope, kind=kind, **fields))

        def fail(code: str, message: str) -> None:
            send("error", code=code, message=message)

        def reply(op: str, **fields: object) -> None:
            send("reply", result={"op": op, **fields})

        if request["version"] != VERSION:
            fail("unsupported_version", "The envelope version is unsupported.")
            continue
        if not isinstance(command, dict) or not isinstance(command.get("op"), str):
            fail("invalid_payload", "A typed command object is required.")
            continue

        op = command["op"]
        if op == "hello" and not negotiated:
            versions = command.get("versions")
            if (
                command.keys() != {"op", "versions"}
                or not isinstance(versions, list)
                or not 1 <= len(versions) <= 8
                or not all(integer(version, 0, 65_535) for version in versions)
            ):
                fail("invalid_payload", "Supply between one and eight versions.")
            elif VERSION not in versions:
                fail("unsupported_version", "No offered protocol version is supported.")
            else:
                negotiated = True
                reply("hello", version=VERSION, capabilities=CAPABILITIES)
            continue
        if not negotiated:
            fail("handshake_required", "Negotiate the session before using it.")
            continue

        if (
            op == "echo"
            and command.keys() == {"op", "value"}
            and integer(command["value"], 0, 4_294_967_295)
        ):
            reply("echo", value=command["value"])
        elif (
            op == "start"
            and command.keys() == {"op", "steps"}
            and integer(command["steps"], 1, 16)
        ):
            if status == "running":
                fail("busy", "The fixture already has an active job.")
                continue
            job, steps, sequence, status = request_id, command["steps"], 0, "running"
            reply("job", job=job, status=status)
        elif (
            op in {"step", "cancel"}
            and command.keys() == {"op", "job"}
            and integer(command["job"], 1, 4_294_967_295)
        ):
            if command["job"] != job:
                fail("unknown_job", "The job is not part of this session.")
                continue
            if status == "running":
                if op == "cancel":
                    status = "cancelled"
                else:
                    sequence += 1
                    send(
                        "event",
                        event={
                            "type": "progress",
                            "job": job,
                            "sequence": sequence,
                            "total": steps,
                        },
                    )
                    if sequence == steps:
                        status = "complete"
            reply("job", job=job, status=status)
        elif (
            op == "stream"
            and command.keys() == {"op", "pages"}
            and integer(command["pages"], 1, 16)
        ):
            for page in range(command["pages"]):
                values = list(range(3 * page, 3 * (page + 1)))
                send(
                    "event",
                    event={"type": "page", "sequence": page + 1, "values": values},
                )
            reply("stream", pages=command["pages"])
        elif op == "artifact" and command.keys() == {"op"}:
            try:
                reference = publish_artifact(root)
            except OSError:
                fail("artifact_unavailable", "The fixture could not be published.")
            else:
                reply("artifact", reference=reference)
        elif op in {"hello", "echo", "start", "step", "cancel", "stream", "artifact"}:
            fail(
                "invalid_payload", "The operation payload is invalid for this session."
            )
        else:
            fail("unknown_operation", "The operation is not supported.")


def main() -> int:
    """Run exactly one session and give malformed frames a distinct exit code."""
    root = Path(sys.argv[1])
    try:
        if len(sys.argv) == 2:
            serve(sys.stdin.buffer, sys.stdout.buffer, root)
        else:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.connect(sys.argv[2])
                with (
                    connection.makefile("rb") as source,
                    connection.makefile("wb") as sink,
                ):
                    serve(source, sink, root)
    except InvalidFrame:
        return 60
    except (ConnectionError, BrokenPipeError):
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
