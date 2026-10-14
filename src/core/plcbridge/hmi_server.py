"""HMI Server wrapper for module system.

Wraps the standalone HMI (src/hmi/plcbridge_hmi.py) for use as a module.
"""
from __future__ import annotations

import logging
import os
import sys

log = logging.getLogger("plcbridge.hmi_server")


def run_hmi(host: str = "0.0.0.0", port: int = 8088):
    """Run the HMI server.

    This is a wrapper around the standalone HMI in src/hmi/plcbridge_hmi.py
    """
    # Add the hmi directory to path
    hmi_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "hmi")
    if os.path.exists(hmi_path) and hmi_path not in sys.path:
        sys.path.insert(0, hmi_path)

    try:
        # Import and run the HMI
        from plcbridge_hmi import main as hmi_main
        
        # Override sys.argv for the HMI
        sys.argv = ["plcbridge-hmi", "--host", host, "--port", str(port)]
        hmi_main()
    except ImportError:
        # Fallback: Run a simple HTTP server with the HMI HTML
        from http.server import HTTPServer, BaseHTTPRequestHandler
        
        # Read the HMI HTML from the standalone file
        hmi_file = os.path.join(hmi_path, "plcbridge_hmi.py")
        
        class HMIHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                # Serve a simple HMI page
                html = """<!DOCTYPE html>
<html>
<head>
    <title>PLC-Bridge HMI</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 2rem; }
        h1 { color: #60a5fa; }
        .card { background: #1e293b; border-radius: 1rem; padding: 1.5rem; margin: 1rem 0; }
        .value { font-size: 2rem; font-weight: bold; color: #4ade80; }
        a { color: #60a5fa; }
    </style>
</head>
<body>
    <h1>📊 PLC-Bridge HMI</h1>
    <div class="card">
        <p>HMI Dashboard is running.</p>
        <p>Full HMI available at: <a href="http://localhost:8088">http://localhost:8088</a></p>
        <p><a href="/">← Back to Dashboard</a></p>
    </div>
</body>
</html>"""
                body = html.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            
            def log_message(self, format, *args):
                log.debug("HMI: %s", format % args)
        
        server = HTTPServer((host, port), HMIHandler)
        log.info("HMI Server started on http://%s:%d", host, port)
        print(f"\n📊 HMI Dashboard: http://{host}:{port}\n")
        server.serve_forever()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="PLC-Bridge HMI Server")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", "-p", type=int, default=8088)
    args = ap.parse_args()
    run_hmi(args.host, args.port)
