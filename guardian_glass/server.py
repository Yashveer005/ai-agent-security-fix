"""A tiny local web server for Guardian Glass.  Run:  python -m guardian_glass.server

It serves one page and runs the real assistant when you click an attack.
It listens on 127.0.0.1 only, so nothing outside your computer can reach it.
"""

import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .attacks import ATTACKS, BY_ID, run_attack

PAGE = Path(__file__).with_name("page.html")


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, data):
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/attacks":
            self._json(200, [{"id": a.id, "title": a.title, "story": a.story, "guard": a.guard} for a in ATTACKS])
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/run":
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
            attack_id = data["id"]
            says_yes = bool(data.get("manager_says_yes", False))
        except (ValueError, KeyError, TypeError):
            self._json(400, {"error": "send JSON like {\"id\": \"discount-grab\"}"})
            return
        if attack_id not in BY_ID:
            self._json(404, {"error": f"no attack called {attack_id}"})
            return
        self._json(200, run_attack(attack_id, says_yes))

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Guardian Glass is running at {url}  (press Ctrl+C to stop)")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
