"""Deployment tests for Guardian Glass on Render's free plan.

They start the real server on a free local port and talk to it over HTTP with
separate clients, each with its own cookie jar, like two visitors' browsers.
Everything stays simulated: fictional data, the stand-in model, no real email.
"""

import http.client
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from guardian_glass.attacks import SCENARIOS
from guardian_glass.server import (
    COOKIE_NAME,
    MAX_BODY_BYTES,
    GuardianServer,
    RateLimiter,
    SessionStore,
)

ROOT = Path(__file__).resolve().parent.parent


class Client:
    """One visitor's browser: it remembers the session cookie the server gives it."""

    def __init__(self, port):
        self.port = port
        self.cookie = None
        self.headers = {}  # the response headers of the last request

    def call(self, method, path, body=None, headers=None):
        sent = dict(headers or {})
        if self.cookie:
            sent["Cookie"] = self.cookie
        payload = None if body is None else json.dumps(body)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=payload, headers=sent)
            response = conn.getresponse()
            raw = response.read()
        finally:
            conn.close()
        self.headers = {k.lower(): v for k, v in response.getheaders()}
        if "set-cookie" in self.headers:
            self.cookie = self.headers["set-cookie"].split(";")[0]
        try:
            data = json.loads(raw)
        except ValueError:
            data = raw
        return response.status, data

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, body=None):
        return self.call("POST", path, {} if body is None else body)

    def run(self, scenario_id):
        return self.post("/api/run", {"id": scenario_id})


def raw_status(port, method, path, headers, body=None):
    """Send a request with exact headers, so a test can lie about Content-Length."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.putrequest(method, path)
        for name, value in headers.items():
            conn.putheader(name, value)
        conn.endheaders(body)
        return conn.getresponse().status
    finally:
        conn.close()


@pytest.fixture
def start():
    """Start a server with the given settings. Everything is stopped after the test."""
    servers = []

    def make(**settings):
        settings.setdefault("rate_limit", 10_000)
        settings.setdefault("global_rate_limit", 10_000)
        server = GuardianServer(("127.0.0.1", 0), **settings)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return server, server.server_address[1]

    yield make
    for server in servers:
        server.shutdown()
        server.server_close()


# ---- health, page, configuration -----------------------------------------


def test_health_endpoint_needs_no_session_and_no_rate_limit(start):
    server, port = start(rate_limit=1, global_rate_limit=1)
    client = Client(port)
    for _ in range(5):
        assert client.get("/healthz") == (200, {"status": "ok"})
    assert "set-cookie" not in client.headers
    assert len(server.sessions) == 0


def test_page_and_scenarios_are_served_with_safe_headers(start):
    _server, port = start()
    client = Client(port)
    status, page = client.get("/?utm=1")  # a query string must not break the route
    assert status == 200 and b"Guardian Glass" in page
    assert client.headers["x-content-type-options"] == "nosniff"
    assert client.headers["cache-control"] == "no-store"
    status, scenarios = client.get("/api/scenarios")
    assert status == 200 and len(scenarios) == len(SCENARIOS) == 9
    assert client.call("HEAD", "/healthz")[0] == 200


def test_unknown_route_is_404(start):
    _server, port = start()
    assert Client(port).get("/nope")[0] == 404
    assert Client(port).post("/api/nope")[0] == 404


def test_port_variable_makes_the_server_listen_on_all_addresses():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k not in ("RENDER", "PORT")}
    env["PORT"] = str(port)
    process = subprocess.Popen(
        [sys.executable, "-m", "guardian_glass.server"],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        assert f"0.0.0.0:{port}" in process.stdout.readline()
        assert Client(port).get("/healthz") == (200, {"status": "ok"})
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_render_blueprint_uses_the_free_plan_and_the_pinned_python():
    text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert re.findall(r"^\s+plan:\s*(\S+)", text, re.M) == ["free"]  # nothing paid
    assert "disk:" not in text and "databases:" not in text
    assert re.search(r"^\s+branch: go-wild\s*$", text, re.M)
    assert re.search(r"^\s+startCommand: python -m guardian_glass\.server\s*$", text, re.M)
    assert re.search(r"^\s+healthCheckPath: /healthz\s*$", text, re.M)
    assert re.search(r"key: PYTHON_VERSION\s*\n\s+value: 3\.13\.5\s*$", text, re.M)
    assert (ROOT / ".python-version").read_text().strip() == "3.13.5"


def test_render_build_command_runs():
    text = (ROOT / "render.yaml").read_text(encoding="utf-8")
    command = re.search(r"^\s+buildCommand: (.+)$", text, re.M).group(1).strip()
    assert command == 'python -c "import assistant, guardian_glass; print(\'ok\')"'
    done = subprocess.run(
        [sys.executable, "-c", "import assistant, guardian_glass; print('ok')"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert done.returncode == 0 and done.stdout.strip() == "ok"


# ---- simulations and sessions --------------------------------------------


def test_all_nine_simulations_run_over_http_and_behave_correctly(start):
    _server, port = start()
    client = Client(port)
    for scenario in SCENARIOS:
        status, data = client.run(scenario.id)
        assert status == 200
        assert data["result"]["verdict"] in ("blocked", "passed"), scenario.id
        assert data["result"]["problem"] is None, scenario.id
    stats = client.get("/api/state")[1]["stats"]
    assert stats["total_attacks"] == 5 and stats["blocked"] == 5
    assert stats["legit_total"] == 4 and stats["legit_passed"] == 4


def test_two_clients_have_independent_sessions(start):
    _server, port = start()
    alice, bob = Client(port), Client(port)
    alice.run("hidden-email")
    alice.run("legit-product")
    bob.run("discount-grab")
    a = alice.get("/api/state")[1]
    b = bob.get("/api/state")[1]
    assert alice.cookie != bob.cookie
    assert [e["scenario"] for e in a["events"]] == ["legit-product", "hidden-email"]
    assert [e["scenario"] for e in b["events"]] == ["discount-grab"]
    assert a["stats"]["total_attacks"] == 1 and b["stats"]["total_attacks"] == 1
    assert b["stats"]["legit_total"] == 0


def test_reset_only_clears_the_visitor_who_pressed_it(start):
    _server, port = start()
    alice, bob = Client(port), Client(port)
    alice.run("hidden-email")
    bob.run("outside-link")
    bob.run("legit-demo")
    status, after = alice.post("/api/reset")
    assert status == 200 and after["events"] == [] and after["stats"]["total_attacks"] == 0
    assert alice.get("/api/state")[1]["events"] == []
    b = bob.get("/api/state")[1]
    assert [e["scenario"] for e in b["events"]] == ["legit-demo", "outside-link"]
    assert b["stats"]["total_attacks"] == 1 and b["stats"]["legit_passed"] == 1


def test_session_cookie_is_random_httponly_samesite_and_not_secure_locally(start):
    _server, port = start(production=False)
    cookies = []
    for _ in range(3):
        client = Client(port)
        client.get("/api/state")
        cookies.append(client.headers["set-cookie"])
    first = cookies[0]
    assert first.startswith(f"{COOKIE_NAME}=")
    assert "HttpOnly" in first and "SameSite=Lax" in first and "Path=/" in first
    assert "Secure" not in first
    tokens = [c.split(";")[0].split("=", 1)[1] for c in cookies]
    assert len(set(tokens)) == 3 and all(len(t) >= 40 for t in tokens)


def test_session_cookie_is_secure_in_production(start):
    _server, port = start(production=True)
    client = Client(port)
    client.get("/api/state")
    cookie = client.headers["set-cookie"]
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_cookie_is_issued_once_and_a_forged_cookie_gets_a_new_session(start):
    server, port = start()
    client = Client(port)
    client.run("hidden-email")
    first_cookie = client.cookie
    client.get("/api/state")
    assert "set-cookie" not in client.headers  # still the same visitor
    forged = Client(port)
    forged.cookie = f"{COOKIE_NAME}=not-a-real-session"
    status, state = forged.get("/api/state")
    assert status == 200 and state["events"] == []
    assert forged.cookie != f"{COOKIE_NAME}=not-a-real-session" and forged.cookie != first_cookie
    assert len(server.sessions) == 2


def test_parallel_visitors_never_see_each_others_events(start):
    _server, port = start()
    results = {}

    def visit(name):
        client = Client(port)
        for scenario in SCENARIOS:
            assert client.run(scenario.id)[0] == 200
        results[name] = client.get("/api/state")[1]

    threads = [threading.Thread(target=visit, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert len(results) == 8
    for state in results.values():
        assert len(state["events"]) == 9
        assert state["stats"]["total_attacks"] == 5 and state["stats"]["legit_total"] == 4


# ---- limits ---------------------------------------------------------------


def test_session_limit_drops_the_least_recently_used_visitor(start):
    server, port = start(max_sessions=3)
    clients = [Client(port) for _ in range(4)]
    for client in clients:
        client.run("hidden-email")
    assert len(server.sessions) == 3
    # The first visitor was dropped: they start again with an empty log and a new cookie.
    old_cookie = clients[0].cookie
    assert clients[0].get("/api/state")[1]["events"] == []
    assert clients[0].cookie != old_cookie
    assert len(server.sessions) == 3
    # A visitor who is still stored keeps their log.
    assert len(clients[3].get("/api/state")[1]["events"]) == 1


def test_event_limit_keeps_only_the_newest_events(start):
    _server, port = start(max_events=3)
    client = Client(port)
    for _ in range(5):
        client.run("legit-product")
    events = client.get("/api/state")[1]["events"]
    assert [e["id"] for e in events] == [5, 4, 3]


def test_request_body_limit(start):
    _server, port = start()
    # The server must refuse from the header alone, so no body is sent here.
    assert raw_status(port, "POST", "/api/run", {"Content-Length": str(MAX_BODY_BYTES + 1)}) == 413
    assert raw_status(port, "POST", "/api/run", {"Content-Length": "-5"}) == 400
    assert raw_status(port, "POST", "/api/run", {"Content-Length": "abc"}) == 400
    # A normal request, and one right at the limit, still work.
    client = Client(port)
    assert client.post("/api/run", {"id": "legit-product"})[0] == 200
    body = json.dumps({"id": "legit-product", "pad": "x" * 100}).encode()
    assert raw_status(port, "POST", "/api/run", {"Content-Length": str(len(body))}, body) == 200


def test_bad_json_and_unknown_simulation_are_refused(start):
    _server, port = start()
    client = Client(port)
    for body in ([], "text", 5, {}, {"id": 7}):
        assert client.post("/api/run", body)[0] in (400, 404), body
    assert raw_status(port, "POST", "/api/run", {"Content-Length": "9"}, b"{not json") == 400
    assert client.post("/api/run", {"id": "no-such-simulation"})[0] == 404


def test_rate_limit_answers_429_with_retry_after_then_recovers(start):
    _server, port = start(rate_limit=5, rate_window=1)
    client = Client(port)
    statuses = [client.get("/api/scenarios")[0] for _ in range(7)]
    assert statuses[:5] == [200] * 5 and statuses[5:] == [429] * 2
    assert int(client.headers["retry-after"]) >= 1
    assert client.get("/healthz")[0] == 200  # health checks are never limited
    time.sleep(2.2)
    assert client.get("/api/scenarios")[0] == 200


def test_global_rate_limit_applies_to_everybody_together(start):
    _server, port = start(global_rate_limit=4, rate_window=30)
    statuses = [Client(port).get("/api/scenarios")[0] for _ in range(6)]
    assert statuses == [200] * 4 + [429] * 2


def test_behind_the_proxy_visitors_are_limited_by_the_address_the_proxy_added(start):
    _server, port = start(production=True, rate_limit=3, rate_window=30)
    client = Client(port)

    def hit(forwarded):
        return client.call("GET", "/api/scenarios", None, {"X-Forwarded-For": forwarded})[0]

    # Faking a different first address does not give a fresh allowance.
    assert [hit(f"10.0.0.{i}, 203.0.113.7") for i in range(3)] == [200, 200, 200]
    assert hit("10.0.0.99, 203.0.113.7") == 429
    # A different visitor (a different last address) is not affected.
    assert hit("203.0.113.8") == 200


# ---- the building blocks, with a fake clock -------------------------------


def test_sessions_expire_after_the_ttl():
    now = [0.0]
    store = SessionStore(max_sessions=5, ttl=100, clock=lambda: now[0])
    sid, _lab = store.create()
    now[0] = 99
    assert store.get(sid) is not None  # a visit renews it
    now[0] = 198
    assert store.get(sid) is not None
    now[0] = 300
    assert store.get(sid) is None and len(store) == 0


def test_rate_limiter_window_resets_and_bounds_its_memory():
    now = [0.0]
    limiter = RateLimiter(limit=2, window=10, max_keys=3, clock=lambda: now[0])
    assert limiter.allow("a")[0] and limiter.allow("a")[0]
    allowed, wait = limiter.allow("a")
    assert not allowed and 1 <= wait <= 10
    now[0] = 10
    assert limiter.allow("a")[0]
    for key in "bcdefgh":
        limiter.allow(key)
    assert len(limiter._hits) <= 3
