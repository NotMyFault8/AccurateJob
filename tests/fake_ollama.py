"""A small stand-in for Ollama on localhost, so tests use the real HTTP client. It edits text by fixed rules; it is no model."""
import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def fill(schema):
    kind = schema.get("type")
    if kind == "object":
        return {k: fill(schema["properties"][k]) for k in schema.get("required", [])}
    return {"array": [], "integer": schema.get("minimum", 1), "number": 0, "boolean": False}.get(kind, (schema.get("enum") or [""])[0])


def write(system, prompt):
    if "\nDRAFT:\n" in prompt:                                      # extend: your text, plus one sentence
        return prompt.split("\nDRAFT:\n", 1)[1] + " I like checking the numbers myself."
    if "BASE ANSWER (edit this, minimally):\n" in prompt:
        return prompt.split("BASE ANSWER (edit this, minimally):\n", 1)[1].split("\n\nYOUR PREVIOUS DRAFT")[0]
    return "Plain and direct."


@contextmanager
def fake_ollama(models=("qwen3:8b", "nomic-embed-text"), write=write, embed=None, thinking=None):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def _send(self, data, code=200):
            body = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._send({"models": [{"name": m} for m in models]})

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.path, data))
            if self.path == "/api/show":
                return self._send({"thinking": {"values": thinking}} if thinking else {})
            if self.path == "/api/embed":
                vectors = [[1.0 + len(t) % 7, 1.0 + t.count("e"), 1.0] for t in data["input"]]
                return self._send({"embeddings": embed(data["input"]) if embed else vectors})
            system, prompt = (m["content"] for m in data["messages"])
            out = json.dumps(fill(data["format"])) if data.get("format") else write(system, prompt)
            if out is None:
                return self._send({"error": "model stopped"}, 500)
            self._send({"message": {"content": out}, "done": True})

        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", seen
    finally:
        server.shutdown()
        server.server_close()
