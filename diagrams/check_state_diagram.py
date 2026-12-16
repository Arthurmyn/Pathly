"""Check that the Mermaid state diagram lists exactly the transitions the code allows.

Parses diagrams/record-status.mmd (lines "A --> B : label", ignoring the initial pseudo-state
[*]) and compares the set of transitions with ALLOWED_TRANSITIONS in
src/backend/app/domain/verification.py. It also compares both with the expected set written by
hand in tests/backend/test_verification_rules.py, which is checked against the code by the
backend test suite.

This check does not cover diagrams/record-status.py (Figure 6): that drawing places each arrow
by hand and has no machine-readable list of transitions, so it is compared with the .mmd file by
reading it (done on 16 Dec 2026: 15 transitions, identical).

Run from the repository root: python3 diagrams/check_state_diagram.py   (exit code 1 on a mismatch)
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "backend"))

from app.domain.verification import ALLOWED_TRANSITIONS  # noqa: E402

mmd = (ROOT / "diagrams" / "record-status.mmd").read_text(encoding="utf-8")
diagram = {(a.lower(), b.lower()) for a, b in re.findall(r"^\s*(\w+)\s*-->\s*(\w+)", mmd, re.M)}
code = {(a.value, b.value) for a, targets in ALLOWED_TRANSITIONS.items() for b in targets}

test_src = (ROOT / "tests" / "backend" / "test_verification_rules.py").read_text(encoding="utf-8")
match = re.search(r"^ALLOWED = (\{.*?^\})", test_src, re.M | re.S)
test_set = ast.literal_eval(match.group(1)) if match else None

print("Transitions: diagram %d, code %d, test %s" % (len(diagram), len(code),
                                                     len(test_set) if test_set else "not found"))
problems = []
if diagram != code:
    problems.append("record-status.mmd differs from ALLOWED_TRANSITIONS: only in diagram %s; "
                    "only in code %s" % (sorted(diagram - code), sorted(code - diagram)))
if test_set != code:
    problems.append("the expected set in test_verification_rules.py differs from the code")
if problems:
    print("\n".join("MISMATCH: " + p for p in problems))
    sys.exit(1)
print("record-status.mmd, ALLOWED_TRANSITIONS and the test agree.")
