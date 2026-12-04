"""Engineering web server: REST API + single-page ST editor.

Run: python -m b3nb0x_plc_eng.server [--port 8080]
  PUT /api/program   {"source": "..."}     load ST
  POST /api/start | /api/stop
  GET  /api/image                         process image
  POST /api/image   {"name": ..., "value": ...}  force a variable
"""
from __future__ import annotations

import argparse
import json
import threading

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .runtime import SoftRuntime

INDEX_HTML = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<title>B3nB0x-PLC Engineering</title>
<style>
 body { font-family: system-ui, sans-serif; margin: 0; display: flex; height: 100vh; }
 .editor { flex: 1; display: flex; flex-direction: column; border-right: 1px solid #ccc; }
 .pane { padding: 8px; }
 textarea { flex: 1; font-family: ui-monospace, monospace; font-size: 14px;
            padding: 12px; border: none; resize: none; outline: none; }
 .watch { flex: 1; overflow: auto; }
 table { border-collapse: collapse; width: 100%; }
 td, th { border-bottom: 1px solid #eee; padding: 4px 8px; text-align: left; }
 button { padding: 6px 14px; margin-right: 6px; cursor: pointer; }
 #status { font-weight: bold; margin-left: 8px; }
 .ok { color: #0a0; } .err { color: #c00; }
</style></head><body>
<div class="editor">
 <div class="pane">
  <button onclick="load()">Laden</button>
  <button onclick="start()">Start</button>
  <button onclick="stop()">Stop</button>
  <span id="status"></span>
 </div>
 <textarea id="src" spellcheck="false">// IEC 61131-3 Structured Text
// Variablen setzen: API oder hier zuweisen
pump := start AND NOT fault AND level &gt;= 3;
IF pump THEN runtime_h := runtime_h + 1; END_IF
</textarea>
</div>
<div class="watch pane"><h3>Prozessabbild</h3>
<table id="img"><thead><tr><th>Variable</th><th>Wert</th></tr></thead>
<tbody></tbody></table></div>
<script>
const $ = id => document.getElementById(id);
async function api(path, body, method) {
  const r = await fetch('/api/' + path, body ? {method: method||'PUT', body: JSON.stringify(body),
    headers:{'Content-Type':'application/json'}} : {});
  const j = await r.json().catch(() => ({}));
  if (j.error) setStatus(j.error, 'err'); else if (j.status) setStatus(j.status, 'ok');
  return j;
}
async function load() { await api('program', {source: $('src').value}); }
async function start() { await load(); await api('start', {}, 'POST'); }
async function stop() { await api('stop', {}, 'POST'); }
function setStatus(t, cls) { const s = $('status'); s.textContent = t; s.className = cls; }
async function refresh() {
  const img = await api('image');
  const tb = $('img').querySelector('tbody');
  tb.innerHTML = Object.entries(img).map(([k, v]) =>
    `<tr><td>${k}</td><td>${v}</td></tr>`).join('');
}
setInterval(refresh, 1000); refresh();
</script></body></html>
"""


class EngHandler(BaseHTTPRequestHandler):
    runtime: SoftRuntime = None  # set by serve()

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path == "/api/image":
            self._json(self.runtime.get_all())
        elif self.path == "/api/status":
            self._json({"status": self.runtime.status})
        elif self.path == "/":
            body = INDEX_HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._json({"error": "not found"}, 404)

    def do_PUT(self):
        if self.path == "/api/program":
            try:
                src = self._body().get("source", "")
                self.runtime.load(src)
                self._json({"status": "loaded"})
            except Exception as exc:
                self._json({"error": str(exc)}, 400)
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path == "/api/start":
            self.runtime.start()
            self._json({"status": self.runtime.status})
        elif self.path == "/api/stop":
            self.runtime.stop()
            self._json({"status": self.runtime.status})
        elif self.path == "/api/image":
            b = self._body()
            self.runtime.set(b.get("name", ""), b.get("value"))
            self._json(self.runtime.get_all())
        else:
            self._json({"error": "not found"}, 404)

    def log_message(self, *args):
        pass


def serve(port: int, cycle_ms: int):
    rt = SoftRuntime(cycle_ms=cycle_ms)
    EngHandler.runtime = rt
    srv = ThreadingHTTPServer(("127.0.0.1", port), EngHandler)
    print(f"b3nb0x-plc-eng on http://127.0.0.1:{port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        rt.stop()
        srv.shutdown()


def main():
    ap = argparse.ArgumentParser(prog="b3nb0x-plc-eng")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--cycle-ms", type=int, default=100)
    args = ap.parse_args()
    serve(args.port, args.cycle_ms)


if __name__ == "__main__":
    main()
