"""Framed v1 JSON messages for the Quanta Lab Python endpoints."""

import json
import struct
from typing import BinaryIO

VERSION = 1
MAX_FRAME = 65_536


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
