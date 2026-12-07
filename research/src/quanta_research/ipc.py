"""Typed version 1 JSON messages at Quanta's local IPC boundary."""

from collections.abc import Mapping
from typing import Literal, TypedDict, cast, get_args

PROTOCOL_VERSION = 1
JobState = Literal["queued", "running", "succeeded", "failed", "cancelled", "interrupted"]
ErrorCode = Literal[
    "unsupported_version", "invalid_payload", "unknown_operation",
    "unknown_job", "handshake_required", "internal_error",
]


class Envelope(TypedDict):
    version: Literal[1]
    id: int


class HelloCommand(TypedDict):
    op: Literal["hello"]
    versions: list[int]


class CancelCommand(TypedDict):
    op: Literal["cancel"]
    job: int


class HelloResult(TypedDict):
    op: Literal["hello"]
    version: Literal[1]
    capabilities: list[str]


class CancelResult(TypedDict):
    op: Literal["cancel"]
    job: int
    state: JobState


class ProgressEvent(TypedDict):
    type: Literal["progress"]
    job: int
    sequence: int
    state: JobState


class Request(Envelope):
    kind: Literal["request"]
    command: HelloCommand | CancelCommand


class Reply(Envelope):
    kind: Literal["reply"]
    result: HelloResult | CancelResult


class ErrorMessage(Envelope):
    kind: Literal["error"]
    code: ErrorCode
    message: str


class Progress(Envelope):
    kind: Literal["event"]
    event: ProgressEvent


Message = Request | Reply | ErrorMessage | Progress
JOB_STATES = get_args(JobState)
ERROR_CODES = get_args(ErrorCode)


def _integer(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and 1 <= value <= 0xFFFF_FFFF
        and value == int(value)
    )


def _version(value: object) -> bool:
    return _integer(value) and value == PROTOCOL_VERSION


def _text(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _command(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    match value.get("op"):
        case "hello":
            versions = value.get("versions")
            return (
                value.keys() == {"op", "versions"}
                and isinstance(versions, list)
                and 1 <= len(versions) <= 8
                and all(_integer(version) for version in versions)
            )
        case "cancel":
            return value.keys() == {"op", "job"} and _integer(value["job"])
    return False


def _result(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    match value.get("op"):
        case "hello":
            capabilities = value.get("capabilities")
            return (
                value.keys() == {"op", "version", "capabilities"}
                and _version(value["version"])
                and isinstance(capabilities, list)
                and all(_text(capability) for capability in capabilities)
            )
        case "cancel":
            return (
                value.keys() == {"op", "job", "state"}
                and _integer(value["job"])
                and value["state"] in JOB_STATES
            )
    return False


def _body(value: Mapping[str, object]) -> bool:
    common = {"kind", "version", "id"}
    match value.get("kind"):
        case "request":
            return value.keys() == common | {"command"} and _command(value["command"])
        case "reply":
            return value.keys() == common | {"result"} and _result(value["result"])
        case "error":
            return (
                value.keys() == common | {"code", "message"}
                and value["code"] in ERROR_CODES
                and _text(value["message"])
            )
        case "event":
            event = value.get("event")
            return (
                value.keys() == common | {"event"}
                and isinstance(event, dict)
                and event.keys() == {"type", "job", "sequence", "state"}
                and event["type"] == "progress"
                and _integer(event["job"])
                and _integer(event["sequence"])
                and event["state"] in JOB_STATES
            )
    return False


def parse_message(value: object) -> Message:
    """Validate decoded JSON and normalise numeric fields to Python integers."""
    if not (
        isinstance(value, dict)
        and _version(value.get("version"))
        and _integer(value.get("id"))
        and _body(value)
    ):
        raise ValueError("Invalid Quanta IPC v1 message.")

    message = cast(Message, {**value, "version": PROTOCOL_VERSION, "id": int(value["id"])})
    match message["kind"]:
        case "request":
            command = message["command"]
            message["command"] = (
                {"op": "hello", "versions": [int(version) for version in command["versions"]]}
                if command["op"] == "hello"
                else {"op": "cancel", "job": int(command["job"])}
            )
        case "reply":
            result = message["result"]
            message["result"] = (
                {"op": "hello", "version": PROTOCOL_VERSION, "capabilities": result["capabilities"]}
                if result["op"] == "hello"
                else {**result, "job": int(result["job"])}
            )
        case "event":
            event = message["event"]
            message["event"] = {**event, "job": int(event["job"]), "sequence": int(event["sequence"])}
    return message
