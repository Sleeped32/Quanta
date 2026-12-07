"""Serve a deterministic loopback-only OpenCode Go fixture for native Quanta Lab."""

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PREFIX = "/inference/go"
MODEL = {
    "id": "quanta-mock-chat",
    "type": "chat",
    "modalities": {"input": ["text"], "output": ["text"]},
    "api": {"chat-completions": {}},
    "capabilities": {
        "reasoning": {"supported": True, "effort": ["low", "high"]},
        "structured_output": True,
    },
}
DEMO = "Quanta demo catalog (synthetic): BTC/USDT, 10 completed one-minute candles; the demo has no orders or live positions."


class MockServer(ThreadingHTTPServer):
    """Track sanitized observations and retry identity for the scripted desktop flow."""

    def __init__(self, path: Path):
        super().__init__(("127.0.0.1", 0), Handler)
        self.path = path
        self.events = []
        self.guard = threading.Lock()
        self.stopped_request = None

    def record(self, **event: object) -> None:
        with self.guard:
            self.events.append(event)
            scratch = self.path.with_suffix(".tmp")
            scratch.write_text(json.dumps(self.events, indent=2) + "\n")
            scratch.replace(self.path)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: MockServer

    def log_message(self, fmt: str, *args: object) -> None:
        pass

    def authorized(self) -> bool:
        if self.headers.get("Authorization") == "Bearer quanta-local-mock":
            return True
        self.send_error(401)
        return False

    def do_GET(self) -> None:
        if not self.authorized():
            return
        if self.path != PREFIX + "/v1/models":
            self.send_error(404)
            return
        payload = json.dumps({"data": [MODEL]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
        self.server.record(probe="catalog", status=200)

    def event(self, delta: dict, *, stop: bool = False) -> None:
        event = {"choices": [{"index": 0, "delta": delta}]}
        if stop:
            event["choices"][0]["finish_reason"] = "stop"
        payload = f"data: {json.dumps(event)}\r\n\r\n".encode()
        self.wfile.write(payload)
        self.wfile.flush()

    def do_POST(self) -> None:
        if not self.authorized():
            return
        if self.path != PREFIX + "/openai/v1/chat/completions":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 200_000:
            self.send_error(413)
            return
        body = json.loads(self.rfile.read(size))
        turns = body["messages"]
        prompt = turns[-1]["content"]
        demo = turns[0] == {"role": "system", "content": DEMO}
        structured = "response_format" in body
        reasoning = body.get("reasoning_effort")
        held = prompt == "Hold for stop"
        first_hold = held and self.server.stopped_request is None
        if first_hold:
            self.server.stopped_request = body
        self.server.record(
            probe="hold" if first_hold else "retry" if held else "chat",
            roles=[turn["role"] for turn in turns],
            demo=demo,
            structured=structured,
            reasoning=reasoning,
            same_request=(self.server.stopped_request == body) if held else None,
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        if structured:
            self.event(
                {
                    "reasoning_content": "fixture reasoning must not appear in the transcript"
                }
            )
            self.event({"content": '{"summary":'})
            time.sleep(0.75)
            self.event({"content": '"The synthetic catalog has 10 candles."}'})
        elif first_hold:
            self.event({"content": "Partial reply before stop."})
            self.connection.settimeout(20)
            try:
                closed = self.connection.recv(1) == b""
            except TimeoutError:
                closed = False
            self.server.record(probe="cancel", socket_closed=closed)
            return
        else:
            self.event({"content": "Mock reply: "})
            time.sleep(0.75)
            self.event({"content": "complete."})
        self.event({}, stop=True)
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    with MockServer(args.report) as server:
        print(server.server_port, flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
