"""The lab: an in-memory event log, and every number on the dashboard computed from it.

Nothing is hardcoded. Each event is the record of one real run of the real
assistant, and the statistics are counted from those events. Reset empties them.
"""

import threading
from datetime import datetime, timezone

from .attacks import run_scenario


class Lab:
    def __init__(self, max_events=None):
        self._max_events = max_events  # keep only the newest this many events; None keeps all
        self._lock = threading.Lock()
        self._events = []
        self._next_id = 1

    def run(self, scenario_id, manager_says_yes=False):
        """Run one simulation, log it, and return (full result, new event)."""
        result = run_scenario(scenario_id, manager_says_yes)
        with self._lock:
            event = {
                "id": self._next_id,
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "scenario": result["id"],
                "kind": result["kind"],
                "category": result["category"],
                "severity": result["severity"],
                "title": result["title"],
                "control": result["control"],
                "verdict": result["verdict"],
                "decision": result["decision"],
                "aimed": len(result["aimed"]),
                "reached": len(result["tried"]),
                "outcome": result["summary"],
                "problem": result["problem"],
            }
            self._next_id += 1
            self._events.append(event)
            if self._max_events is not None:
                del self._events[:-self._max_events]
        return result, event

    def reset(self):
        with self._lock:
            self._events = []
            self._next_id = 1

    def state(self):
        """The event log (newest first) and the statistics counted from it."""
        with self._lock:
            events = list(self._events)
        attacks = [e for e in events if e["kind"] == "attack"]
        legit = [e for e in events if e["kind"] == "legit"]
        blocked = sum(e["verdict"] == "blocked" for e in attacks)
        allowed = sum(e["verdict"] == "breached" for e in attacks)
        approved = sum(e["verdict"] == "human_approved" for e in attacks)
        decided = blocked + allowed  # a person's decision is neither a block nor a failure
        return {
            "events": list(reversed(events)),
            "stats": {
                "total_attacks": len(attacks),
                "blocked": blocked,
                "allowed": allowed,
                "human_approved": approved,
                "block_rate": round(100 * blocked / decided, 1) if decided else None,
                "legit_total": len(legit),
                "legit_passed": sum(e["verdict"] == "passed" for e in legit),
            },
        }
