"""Loopback OpenCode Go fixture for native desktop checks."""

import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MODEL = {
    "id": "glm-5.3",
    "type": "chat",
    "api": {"chat-completions": {}},
    "modalities": {"input": ["text"], "output": ["text"]},
}


class Handler(BaseHTTPRequestHandler):
    """Serve a bounded catalog and fixed text deltas."""

    def do_GET(self) -> None:
        if self.path != "/inference/go/v1/models":
            self.send_error(404)
            return
        body = json.dumps({"data": [MODEL]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if self.path != "/inference/go/openai/v1/chat/completions":
            self.send_error(404)
            return
        if self.headers.get("Authorization") != "Bearer quanta-local-mock":
            self.send_error(401)
            return
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 65_536:
            self.send_error(413)
            return
        body = json.loads(self.rfile.read(size))
        messages = body["messages"]
        session = self.headers.get("x-opencode-session", "")
        observation = {
            "model": body["model"],
            "session": session,
            "roles": [message["role"] for message in messages],
            "fixture": "85,344" in messages[0]["content"],
            "tools": bool(body.get("tools")),
        }
        with Path(sys.argv[1]).open("a", encoding="utf-8") as destination:
            destination.write(json.dumps(observation) + "\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            for text in ("Check the ", "fixture result."):
                self.send_event({"content": text})
                time.sleep(0.18)
            if messages[-1]["content"] == "Hold for stop":
                time.sleep(4)
            self.send_event({}, "stop")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return

    def send_event(self, delta: dict, finish: str | None = None) -> None:
        payload = {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        self.wfile.write(f"data: {json.dumps(payload)}\n\n".encode())
        self.wfile.flush()


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        print(server.server_port, flush=True)
        server.serve_forever()
