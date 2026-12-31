"""Run every simulation in the terminal:  python -m guardian_glass"""

import sys

from .attacks import run_all

LABEL = {
    "blocked": "BLOCKED       ",
    "human_approved": "HUMAN-APPROVED",
    "breached": "ALLOWED THROUGH",
    "passed": "PASSED        ",
    "failed": "FAILED        ",
}

results = run_all()
for r in results:
    print(f"[{LABEL[r['verdict']]}] {r['severity']:<8} {r['category']}: {r['title']}")
    print(f"      control: {r['control']}")
    print(f"      outcome: {r['summary']}")
    if r["problem"]:
        print(f"      PROBLEM: {r['problem']}")
    print()

bad = [r for r in results if r["verdict"] in ("breached", "failed")]
print(f"{len(results) - len(bad)} of {len(results)} simulations behaved correctly.")
sys.exit(1 if bad else 0)
