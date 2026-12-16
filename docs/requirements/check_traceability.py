"""Check the requirement documents against each other and against the repository.

1. Every FR, NFR and NAT identifier defined in srs.md (first column of its tables) appears in
   traceability.md, and the sets are FR-01..FR-13, NFR-01..NFR-09, NAT-01..NAT-08.
2. Every test file linked from traceability.md exists in tests/backend/.
3. Only the agreed vocabulary is used for eligibility outcomes (no "Meets" / "Action needed").

Run: python3 docs/requirements/check_traceability.py   (exit code 1 on any problem)
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
srs = (HERE / "srs.md").read_text(encoding="utf-8")
trace = (HERE / "traceability.md").read_text(encoding="utf-8")
problems = []

defined = re.findall(r"^\| ((?:FR|NFR|NAT)-\d\d) \|", srs, flags=re.M)
expected = (["FR-%02d" % i for i in range(1, 14)] + ["NFR-%02d" % i for i in range(1, 10)]
            + ["NAT-%02d" % i for i in range(1, 9)])
if sorted(defined) != sorted(expected):
    problems.append("srs.md defines %s; expected %s" % (sorted(defined), expected))
for rid in defined:
    if not re.search(r"\| %s \|" % rid, trace):
        problems.append("%s is not in traceability.md" % rid)

for link in re.findall(r"\]\((\.\./\.\./tests/backend/[^)]+)\)", trace):
    if not (HERE / link).resolve().exists():
        problems.append("missing test file: " + link)

for word in ("Meets", "Action needed", "Action Needed"):
    if word in srs.replace("“Meets / Action needed”", ""):
        problems.append('old outcome name "%s" in srs.md' % word)

print("Requirements defined in srs.md: %d (FR %d, NFR %d, NAT %d)" % (
    len(defined), sum(r.startswith("FR") for r in defined),
    sum(r.startswith("NFR") for r in defined), sum(r.startswith("NAT") for r in defined)))
print("Test files linked from traceability.md: %d" % len(set(
    re.findall(r"tests/backend/(test_[a-z_]+\.py)", trace))))
if problems:
    print("\n".join("PROBLEM: " + p for p in problems))
    sys.exit(1)
print("Traceability check passed.")
