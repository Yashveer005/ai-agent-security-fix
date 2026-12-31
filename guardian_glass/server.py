"""A tiny web server for Guardian Glass.  Run:  python -m guardian_glass.server

It serves one page and runs the real assistant when you start a simulation.
Everything it does is simulated: fictional data, a stand-in model, no real email.

On your own computer it listens on 127.0.0.1 only. On a host such as Render, which
sets the PORT variable, it listens on 0.0.0.0 at that port. Each visitor gets a
private event log, tied to a random cookie, so one visitor's reset never touches
another visitor's dashboard.
"""

import json
import math
import os
import secrets
import sys
import threading
import time
import webbrowser
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .attacks import BY_ID, SCENARIOS
from .lab import Lab

PAGE = Path(__file__).with_name("page.html")

COOKIE_NAME = "gg_session"
MAX_BODY_BYTES = 4096  # a request is a few dozen bytes; anything bigger is refused
MAX_SESSIONS = 200  # visitors kept in memory; the least recently used is dropped first
MAX_EVENTS = 100  # events kept per visitor
SESSION_TTL = 3600  # seconds a visitor's log is kept after their last request
RATE_LIMIT = 60  # requests allowed per client in each window
GLOBAL_RATE_LIMIT = 600  # requests allowed from everybody together in each window
RATE_WINDOW = 10  # seconds


class SessionStore:
    """One private Lab per visitor. Thread-safe, size-limited, and entries expire."""

    def __init__(self, max_sessions=MAX_SESSIONS, ttl=SESSION_TTL, max_events=MAX_EVENTS, clock=time.monotonic):
        self._lock = threading.Lock()
        self._sessions = OrderedDict()  # session id -> [lab, last_seen], oldest use first
        self._max_sessions = max_sessions
        self._ttl = ttl
        self._max_events = max_events
        self._clock = clock

    def _expire(self, now):
        while self._sessions:
            sid, (_lab, last_seen) = next(iter(self._sessions.items()))
            if now - last_seen < self._ttl:
                break
            del self._sessions[sid]

    def get(self, sid):
        """The visitor's Lab, or None if the id is unknown, expired or dropped."""
        now = self._clock()
        with self._lock:
            self._expire(now)
            entry = self._sessions.get(sid)
            if entry is None:
                return None
            entry[1] = now
            self._sessions.move_to_end(sid)
            return entry[0]

    def create(self):
        """Start a new visitor: a random id and an empty Lab. Drops the oldest visitor if full."""
        now = self._clock()
        sid = secrets.token_urlsafe(32)
        lab = Lab(max_events=self._max_events)
        with self._lock:
            self._expire(now)
            while len(self._sessions) >= self._max_sessions:
                self._sessions.popitem(last=False)
            self._sessions[sid] = [lab, now]
        return sid, lab

    def __len__(self):
        with self._lock:
            return len(self._sessions)


class RateLimiter:
    """A fixed-window counter per key. Thread-safe, and its own memory use is bounded."""

    def __init__(self, limit=RATE_LIMIT, window=RATE_WINDOW, max_keys=10_000, clock=time.monotonic):
        self._lock = threading.Lock()
        self._hits = OrderedDict()  # key -> [window start, count]
        self._limit = limit
        self._window = window
        self._max_keys = max_keys
        self._clock = clock

    def allow(self, key):
        """Return (True, 0) if the request may go on, or (False, seconds to wait)."""
        now = self._clock()
        with self._lock:
            entry = self._hits.get(key)
            if entry is None or now - entry[0] >= self._window:
                entry = self._hits[key] = [now, 0]
                self._hits.move_to_end(key)
                self._trim(now)
            if entry[1] >= self._limit:
                return False, max(1, math.ceil(self._window - (now - entry[0])))
            entry[1] += 1
            return True, 0

    def _trim(self, now):
        while self._hits:
            key, (start, _count) = next(iter(self._hits.items()))
            if now - start >= self._window or len(self._hits) > self._max_keys:
                del self._hits[key]
            else:
                break


class GuardianServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler=None, *, production=False, max_sessions=MAX_SESSIONS,
                 max_events=MAX_EVENTS, session_ttl=SESSION_TTL, rate_limit=RATE_LIMIT,
                 global_rate_limit=GLOBAL_RATE_LIMIT, rate_window=RATE_WINDOW):
        super().__init__(address, handler or Handler)
        self.production = production  # behind Render's proxy, over HTTPS
        self.session_ttl = session_ttl
        self.sessions = SessionStore(max_sessions, session_ttl, max_events)
        self.client_limiter = RateLimiter(rate_limit, rate_window)
        self.global_limiter = RateLimiter(global_rate_limit, rate_window)


class Handler(BaseHTTPRequestHandler):
    server_version = "GuardianGlass"
    sys_version = ""
    timeout = 10  # seconds; a slow or stalled connection is dropped
    _set_cookie = None
    _head_only = False

    # ---- sending -------------------------------------------------------

    def _send(self, status, body, content_type, extra_headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if self._set_cookie:
            self.send_header("Set-Cookie", self._set_cookie)
        for name, value in extra_headers:
            self.send_header(name, value)
        self.end_headers()
        if not self._head_only:
            self.wfile.write(body)

    def _json(self, status, data, extra_headers=()):
        self._send(status, json.dumps(data).encode("utf-8"), "application/json", extra_headers)

    # ---- visitors, limits ----------------------------------------------

    def _client_key(self):
        """Who is calling. Behind Render the right-most X-Forwarded-For entry is the one Render added."""
        if self.server.production:
            parts = [p.strip() for p in self.headers.get("X-Forwarded-For", "").split(",") if p.strip()]
            if parts:
                return parts[-1]
        return self.client_address[0]

    def _within_rate_limit(self):
        for limiter, key in ((self.server.global_limiter, "*"), (self.server.client_limiter, self._client_key())):
            ok, wait = limiter.allow(key)
            if not ok:
                self._json(429, {"error": "too many requests, slow down"}, [("Retry-After", str(wait))])
                return False
        return True

    def _cookie_header(self, sid):
        parts = [f"{COOKIE_NAME}={sid}", "Path=/", f"Max-Age={self.server.session_ttl}", "HttpOnly", "SameSite=Lax"]
        if self.server.production:
            parts.append("Secure")
        return "; ".join(parts)

    def _lab(self):
        """This visitor's private Lab. A new visitor gets a fresh one and a random cookie."""
        sid = None
        try:
            jar = SimpleCookie(self.headers.get("Cookie", ""))
            if COOKIE_NAME in jar:
                sid = jar[COOKIE_NAME].value
        except CookieError:
            pass
        lab = self.server.sessions.get(sid) if sid else None
        if lab is None:
            sid, lab = self.server.sessions.create()
            self._set_cookie = self._cookie_header(sid)
        return lab

    # ---- routes --------------------------------------------------------

    def do_HEAD(self):
        self._head_only = True
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/healthz":  # for the host's health check: no limits, no session
            self._json(200, {"status": "ok"})
            return
        if not self._within_rate_limit():
            return
        if path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/scenarios":
            self._json(200, [
                {k: getattr(s, k) for k in ("id", "kind", "category", "severity", "title", "story", "control")}
                for s in SCENARIOS
            ])
        elif path == "/api/state":
            self._json(200, self._lab().state())
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if not self._within_rate_limit():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length < 0:
                raise ValueError
        except ValueError:
            self._json(400, {"error": "bad Content-Length"})
            return
        if length > MAX_BODY_BYTES:
            self.close_connection = True
            self._json(413, {"error": f"request body is over {MAX_BODY_BYTES} bytes"})
            return
        if path == "/api/reset":
            lab = self._lab()
            lab.reset()
            self._json(200, lab.state())
            return
        if path != "/api/run":
            self._json(404, {"error": "not found"})
            return
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
            scenario_id = data["id"]
            says_yes = bool(data.get("manager_says_yes", False))
        except (ValueError, KeyError, TypeError, AttributeError):
            self._json(400, {"error": "send JSON like {\"id\": \"discount-grab\"}"})
            return
        if not isinstance(scenario_id, str) or scenario_id not in BY_ID:
            self._json(404, {"error": "no such simulation"})
            return
        lab = self._lab()
        result, _event = lab.run(scenario_id, says_yes)
        self._json(200, {"result": result, "state": lab.state()})

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    production = bool(os.environ.get("RENDER"))  # Render sets RENDER=true
    port_env = os.environ.get("PORT")
    if port_env:
        host, port = "0.0.0.0", int(port_env)
    else:
        host, port = "127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = GuardianServer((host, port), production=production)
    print(f"Guardian Glass is running on {host}:{port}  (press Ctrl+C to stop)", flush=True)
    if not port_env:
        webbrowser.open(f"http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
