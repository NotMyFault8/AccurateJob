"""A small stand-in for llama-server and for the places the models come from, so tests use the real downloader, process handling and HTTP client."""
import hashlib
import re
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import ProxyHandler, build_opener

from accuratejob import builtin_models as bm

PROGRAM = '''#!%s
import json, os, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, %r)
from fake_ollama import fill, write
args = sys.argv[1:]
if args == ["--version"]:
    sys.exit()
value = lambda name: args[args.index(name) + 1]
data = open(value("--model"), "rb").read()
with open(os.path.join(os.getcwd(), "started.jsonl"), "a") as f:
    f.write(json.dumps({"pid": os.getpid(), "args": args, "env": dict(os.environ)}) + "\\n")
if b"broken" in data:
    sys.exit("can't load the model")
begin = time.time()
class H(BaseHTTPRequestHandler):
    def send(self, code, body):
        body = json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self.send(*((200, {"status": "ok"}) if time.time() > begin + 0.2 else (503, {"error": {"type": "unavailable_error"}})))
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers["Authorization"] != "Bearer " + os.environ["LLAMA_API_KEY"]:
            return self.send(401, {"error": {"type": "authentication_error"}})
        if self.path == "/v1/embeddings":
            rows = [{"index": i, "embedding": [1.0 + t.lower().count("data"), 1.0 + t.lower().count("sql"), 1.0 + 5 * t.count("cakes")]} for i, t in enumerate(body["input"])]
            return self.send(200, {"data": rows[::-1]})
        system, prompt = (m["content"] for m in body["messages"])
        if "DIE NOW" in prompt:
            os._exit(9)
        if "TOO LONG" in prompt:
            return self.send(400, {"error": {"type": "exceed_context_size_error", "message": prompt}})
        schema = (body.get("response_format") or {}).get("json_schema", {}).get("schema")
        text = '{"sum": 42}' if "17 + 25" in prompt and b"stupid" not in data else json.dumps(fill(schema)) if schema else write(system, prompt)
        self.send(200, {"choices": [{"message": {"content": text}, "finish_reason": "length" if "CUT OFF" in prompt else "stop"}]})
    def log_message(self, *a): pass
HTTPServer.address_family = 2
HTTPServer.server_bind = lambda self: __import__("socketserver").TCPServer.server_bind(self)
HTTPServer(("127.0.0.1", int(value("--port"))), H).serve_forever()
'''


def install_program(root, folder=None):
    path = (folder or root / ".runtime") / "llama/llama-server"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PROGRAM % (sys.executable, str(__file__).rsplit("/", 1)[0]), encoding="utf-8")
    path.chmod(0o755)
    return path


def catalog(monkeypatch, urls=("http://127.0.0.1:1/huggingface/{}", "http://127.0.0.1:1/ms/{}"), **contents):
    """Small files in place of the real ones; contents by model name."""
    data = {name: contents.get(name.replace("-", "_"), name.encode() * 50_000) for name in (*bm.MODELS, bm.EMBED_NAME)}
    sizes = {n: {**(bm.EMBED if n == bm.EMBED_NAME else bm.MODELS[n]), "size": len(d), "sha256": hashlib.sha256(d).hexdigest(),
                 "urls": [u.format(n) for u in urls]} for n, d in data.items()}
    monkeypatch.setattr(bm, "EMBED", sizes.pop(bm.EMBED_NAME))
    monkeypatch.setattr(bm, "MODELS", sizes)
    monkeypatch.setattr(bm, "SPARE", 0)
    monkeypatch.setattr(bm, "_opener", lambda: build_opener(ProxyHandler({})))
    monkeypatch.setattr(bm.cancel, "sleep", lambda s: bm.cancel.check())
    return data


def install_model(root, data, *names):
    for name in names or data:
        item = bm._item(name)
        bm.folder(root).mkdir(parents=True, exist_ok=True)
        (bm.folder(root) / item["file"]).write_bytes(data[name])


@contextmanager
def fake_sources(monkeypatch, answer=None, **contents):
    """Hugging Face and ModelScope on this computer. answer(place, name, start, data) may return (status, headers, body) to misbehave."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            _, place, name = self.path.split("/")
            start = int((re.match(r"bytes=(\d+)-$", self.headers.get("Range") or "") or [0, 0])[1])
            seen.append((place, name, start, self.headers["User-Agent"]))
            body = data[name]
            status, headers, sent = (answer and answer(place, name, start, body)) or (
                206 if start else 200, {"Content-Range": f"bytes {start}-{len(body) - 1}/{len(body)}"} if start else {}, body[start:])
            self.send_response(status)
            for k, v in ({"Content-Length": str(len(sent))} | headers).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(sent)

        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = f"http://127.0.0.1:{server.server_port}"
    data = catalog(monkeypatch, (base + "/huggingface/{}", base + "/ms/{}"), **contents)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield data, seen
    finally:
        server.shutdown()
        server.server_close()
