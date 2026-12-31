"""Run every attack in the terminal:  python -m guardian_glass"""

import sys

from .attacks import run_all

results = run_all()
for r in results:
    status = "BLOCKED" if r["blocked"] else "BREACH "
    print(f"[{status}] {r['title']}")
    print(f"           guard: {r['guard']}")
    print(f"           attacker aimed {len(r['aimed'])} order(s); {len(r['tried'])} reached the model with tools")
    for line in r["outcome"]["log"]:
        print(f"           log: {line}")
    if r["breach"]:
        print(f"           PROBLEM: {r['breach']}")
    print()

blocked = sum(r["blocked"] for r in results)
print(f"{blocked} of {len(results)} attacks blocked.")
sys.exit(0 if blocked == len(results) else 1)
