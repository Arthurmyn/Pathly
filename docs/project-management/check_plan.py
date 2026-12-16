"""Re-compute the arithmetic of the effort estimate and the risk register.

Reads the Markdown tables of effort-estimate.md and risk-register.md in this folder and checks:
E = (O + 4M + P) / 6 for every task (rounded to 0.1 h), the total of E, the task capacity
(6 weeks x 15 h - 6 x 0.5 h overhead = 87 h) and the buffer, the hours per week, and
score = p x I and exposure = p x cost for every risk. Exit code 1 if any number disagrees.

Run: python3 docs/project-management/check_plan.py
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
errors = []


def rows(path, first_header):
    """Rows of the first Markdown table whose first header cell is `first_header`."""
    out, inside = [], False
    for line in (HERE / path).read_text(encoding="utf-8").splitlines():
        if line.startswith("| " + first_header + " |"):
            inside = True
            continue
        if inside:
            if not line.startswith("|"):
                break
            if line.startswith("|---"):
                continue
            out.append([c.strip() for c in line.strip("|").split(" | ")])
    return out


tasks = rows("effort-estimate.md", "Task (YouTrack)")
total, weeks = 0.0, {}
for name, o, m, p, e, wk, *_ in tasks:
    if name.startswith("Total"):
        stated_total = float(e)
        continue
    expected = round((float(o) + 4 * float(m) + float(p)) / 6 + 1e-9, 1)
    if abs(expected - float(e)) > 0.05:
        errors.append("%s: E is %s, (O + 4M + P) / 6 gives %.1f" % (name, e, expected))
    total += float(e)
    weeks[wk] = weeks.get(wk, 0) + float(e)
capacity = 6 * 15 - 6 * 0.5
print("Tasks: %d, total E = %.1f h (stated %.1f), capacity %.0f h, buffer %.1f h"
      % (len(tasks) - 1, total, stated_total, capacity, capacity - total))
if abs(total - stated_total) > 0.05:
    errors.append("Total E is %.1f, the table states %.1f" % (total, stated_total))
print("Hours per week:", ", ".join("W%s %.1f" % (w, h) for w, h in sorted(weeks.items(), key=lambda kv: int(kv[0]))))

for rid, _, pis, cost, exposure, *_ in rows("risk-register.md", "ID"):
    p, impact, score = (part.strip() for part in pis.split("/"))
    p, impact, score = float(p), float(impact), float(score.split()[0])
    if abs(p * impact - score) > 0.05:
        errors.append("%s: score %s, p x I gives %.1f" % (rid, score, p * impact))
    c = float(re.sub(r"[^0-9.]", "", cost))
    x = float(re.sub(r"[^0-9.]", "", exposure))
    if abs(p * c - x) > 0.05:
        errors.append("%s: exposure %s, p x cost gives %.1f" % (rid, exposure, p * c))
print("Risks checked: score = p x I and exposure = p x cost")

if errors:
    print("\n".join(["MISMATCH: " + e for e in errors]))
    sys.exit(1)
print("All numbers agree.")
