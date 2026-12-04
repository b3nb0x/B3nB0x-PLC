"""B3nB0x-PLC Web-HMI: live dashboard over MQTT-over-WebSocket.

Connects the browser to mosquitto's WebSocket port and renders all
`b3nb0x_plc/+/+` states with toggle controls for writeable registers.

Run:  python3 -m b3nb0x_plc_hmi [--port 8088]
Requires a browser with MQTT-over-WS access to the broker (mqtt.js from CDN).
"""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INDEX_HTML = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<title>B3nB0x-PLC HMI</title>
<style>
 body { font-family: system-ui, sans-serif; background: #111; color: #eee; }
 h1 { font-size: 20px; } .dev { margin-bottom: 24px; }
 .card { display: inline-block; background: #1e1e1e; border-radius: 8px;
         padding: 12px 16px; margin: 6px; min-width: 140px; }
 .val { font-size: 22px; font-weight: bold; margin-top: 4px; }
 .on { color: #4caf50; } .off { color: #888; } .warn { color: #ffb300; }
 button { padding: 6px 14px; cursor: pointer; border-radius: 4px;
          border: none; margin-top: 6px; }
 .btn-on { background: #4caf50; } .btn-off { background: #555; color: #ddd; }
</style>
<script src="https://unpkg.com/mqtt@5/dist/mqtt.min.js"></script>
</head><body>
<h1>B3nB0x-PLC HMI</h1>
<div id="app"><i>verbinde mit Broker...</i></div>
<script>
const app = document.getElementById('app');
const state = {};
const client = mqtt.connect('ws://' + location.hostname + ':9001', {
    clientId: 'b3nb0x-plc-hmi-' + Math.random().toString(16).slice(2) });

function esc(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
function isOn(v) { return v === true || v === 'True' || v === 'ON'; }

function render() {
  let html = '';
  for (const [dev, regs] of Object.entries(state)) {
    html += `<div class="dev"><h2>${esc(dev)}</h2>`;
    for (const [reg, val] of Object.entries(regs)) {
      const on = isOn(val);
      if (typeof val === 'boolean' || val === 'True' || val === 'False') {
        html += `<div class="card"><div>${esc(reg)}</div>
          <div class="val ${on ? 'on' : 'off'}">${on ? 'ON' : 'OFF'}</div>
          <button class="${on ? 'btn-off' : 'btn-on'}"
            onclick="toggle('${dev}','${reg}',${!on})">
            ${on ? 'AUS' : 'EIN'}</button></div>`;
      } else {
        html += `<div class="card"><div>${esc(reg)}</div>
          <div class="val">${esc(String(val))}</div></div>`;
      }
    }
    html += '</div>';
  }
  app.innerHTML = html || '<i>keine Daten</i>';
}

function setVal(dev, reg, v) { (state[dev] = state[dev] || {})[reg] = v; render(); }

client.on('connect', () => client.subscribe('b3nb0x_plc/+/+'));
client.on('message', (topic, payload) => {
  const parts = topic.split('/');
  if (parts[0] !== 'b3nb0x_plc' || parts.length < 4) return;
  if (parts[2] === 'set' || parts[2] === 'status') return;
  let val;
  try { val = JSON.parse(payload.toString()).value; } catch { val = payload.toString(); }
  setVal(parts[1], parts[2], val);
});

window.toggle = (dev, reg, on) => {
  client.publish(`b3nb0x_plc/${dev}/set/${reg}`, on ? 'ON' : 'OFF');
  setVal(dev, reg, on);
};
</script></body></html>
"""


class HMIHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            body = INDEX_HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser(prog="b3nb0x-plc-hmi")
    ap.add_argument("--port", type=int, default=8088)
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), HMIHandler)
    print(f"b3nb0x-plc-hmi on http://127.0.0.1:{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
