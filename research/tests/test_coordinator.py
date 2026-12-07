"""Verify malformed streams and real request/reply byte framing."""

import io
import json
import struct
import unittest

from quanta_research.coordinator import MAX_FRAME, serve


def request(request_id, op, **payload):
    body = json.dumps({
        "kind": "request", "version": 1, "id": request_id,
        "command": {"op": op, **payload},
    }).encode()
    return struct.pack(">I", len(body)) + body


def responses(data):
    output = io.BytesIO()
    serve(io.BytesIO(data), output)
    frames = io.BytesIO(output.getvalue())
    replies = []
    while header := frames.read(4):
        length, = struct.unpack(">I", header)
        replies.append(json.loads(frames.read(length)))
    return replies


class CoordinatorTest(unittest.TestCase):
    def test_requires_negotiation_and_correlates_replies(self):
        before, rejected, hello, cancelled = responses(
            request(1, "cancel", job=3)
            + request(2, "hello", versions=[2])
            + request(3, "hello", versions=[2, 1])
            + request(4, "cancel", job=3)
        )
        self.assertEqual([reply["id"] for reply in (before, rejected, hello, cancelled)], [1, 2, 3, 4])
        self.assertEqual(before["code"], "handshake_required")
        self.assertEqual(rejected["code"], "unsupported_version")
        self.assertEqual(hello["result"]["version"], 1)
        self.assertEqual(cancelled["code"], "unknown_job")

    def test_malformed_and_replayed_frames_close_the_session(self):
        hello = request(1, "hello", versions=[1])
        for invalid in (
            b"\x00", struct.pack(">I", 0), struct.pack(">I", MAX_FRAME + 1),
            struct.pack(">I", 4) + b"{}",
            struct.pack(">I", 2) + b"\xff\xff",
            struct.pack(">I", 2) + b"{}",
            struct.pack(">I", 2) + b"[]",
            request(1, "cancel", job=2),
            request(2, "cancel", job=False),
        ):
            with self.subTest(invalid=invalid):
                self.assertEqual(len(responses(hello + invalid + request(3, "cancel", job=2))), 1)
