"""Re-compute the arithmetic of the effort estimate and the risk register.

Reads the Markdown tables of effort-estimate.md and risk-register.md in this folder and checks:
- E = (O + 4M + P) / 6 for every card of every task table (rounded to 0.1 h);
- the total of the committed table, per owner (DM, AJ) and for the team;
- the weekly-load table: every cell equals the sum of the committed cards of that owner and week;
- each owner's total fits the task capacity: 9 weeks x 15 h - 9 x 0.5 h overhead = 130.5 h,
  and the buffers stated in the capacity table;
- no week of the committed plan above 16.6 h for any owner (the maximum stated in the estimate);
- score = p x I and exposure = p x cost for every risk.
Exit code 1 if any number disagrees.

Run: python3 docs/project-management/check_plan.py
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAPACITY = 9 * 15 - 9 * 0.5
MAX_WEEK = 16.6
errors = []


def tables(path, first_header):
    """All Markdown tables of `path` whose first header cell is `first_header`."""
    found, current = [], None
    for line in (HERE / path).read_text(encoding="utf-8").splitlines():
        if line.startswith("| " + first_header + " |"):
            current = []
            found.append(current)
            continue
        if current is not None:
            if not line.startswith("|"):
                current = None
                continue
            if not line.startswith("|---"):
                current.append([c.strip() for c in line.strip().strip("|").split("|")])
    return found


def num(text):
    return float(re.sub(r"[^0-9.]", "", text))


task_tables = tables("effort-estimate.md", "Task (YouTrack)")
committed = task_tables[0]
for table in task_tables:
    for name, owner, week, o, m, p, e, *_ in table:
        if name.startswith("Total"):
            continue
        expected = round((float(o) + 4 * float(m) + float(p)) / 6 + 1e-9, 1)
        if abs(expected - float(e)) > 0.05:
            errors.append("%s: E is %s, (O + 4M + P) / 6 gives %.1f" % (name, e, expected))

per_owner, per_week = defaultdict(float), defaultdict(float)
stated_total = None
for name, owner, week, o, m, p, e, *_ in committed:
    if name.startswith("Total"):
        stated_total = float(e)
        continue
    per_owner[owner] += float(e)
    per_week[(owner, int(week))] += float(e)
team = per_owner["DM"] + per_owner["AJ"]
print("Committed cards: %d; DM %.1f h, AJ %.1f h, team %.1f h (stated %s)"
      % (len(committed) - 1, per_owner["DM"], per_owner["AJ"], team, stated_total))
if stated_total is None or abs(team - stated_total) > 0.05:
    errors.append("team total %.1f differs from the stated %s" % (team, stated_total))

for owner in ("DM", "AJ"):
    buffer = CAPACITY - per_owner[owner]
    print("%s: capacity %.1f h, buffer %.1f h" % (owner, CAPACITY, buffer))
    if buffer < 0:
        errors.append("%s exceeds the task capacity by %.1f h" % (owner, -buffer))

capacity_rows = {r[0]: r for r in tables("effort-estimate.md", "Item")[0]}
buffer_row = capacity_rows["**Buffer**"]
for owner, cell in (("DM", buffer_row[1]), ("AJ", buffer_row[2])):
    if abs(num(cell) - (CAPACITY - per_owner[owner])) > 0.05:
        errors.append("stated buffer of %s is %s" % (owner, cell))

weekly = tables("effort-estimate.md", "Week")[0]
names = {"D. Medeubek": "DM", "A. Jaxygaliyev": "AJ"}
for row in weekly:
    if row[0] not in names:
        continue
    owner = names[row[0]]
    for i, week in enumerate(range(2, 11)):
        if abs(float(row[i + 1]) - per_week[(owner, week)]) > 0.05:
            errors.append("week %d of %s: table %s, cards %.1f"
                          % (week, owner, row[i + 1], per_week[(owner, week)]))
        if per_week[(owner, week)] > MAX_WEEK + 1e-9:
            errors.append("week %d of %s is %.1f h" % (week, owner, per_week[(owner, week)]))
print("Weekly load DM:", ", ".join("W%d %.1f" % (w, per_week[("DM", w)]) for w in range(2, 11)))
print("Weekly load AJ:", ", ".join("W%d %.1f" % (w, per_week[("AJ", w)]) for w in range(2, 11)))

for rid, _, pis, cost, exposure, *_ in tables("risk-register.md", "ID")[0]:
    p, impact, score = (part.strip() for part in pis.split("/"))
    p, impact, score = float(p), float(impact), float(score.split()[0])
    if abs(p * impact - score) > 0.05:
        errors.append("%s: score %s, p x I gives %.1f" % (rid, score, p * impact))
    if abs(p * num(cost) - num(exposure)) > 0.05:
        errors.append("%s: exposure %s, p x cost gives %.1f" % (rid, exposure, p * num(cost)))
print("Risks checked: score = p x I and exposure = p x cost")

if errors:
    print("\n".join(["MISMATCH: " + e for e in errors]))
    sys.exit(1)
print("All numbers agree.")
