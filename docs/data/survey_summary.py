"""Count the answers of the anonymised survey export and check the figures used in PA2.

    python3 docs/data/survey_summary.py            # check the PA2 figures (exit code 1 on a mismatch)
    python3 docs/data/survey_summary.py --markdown # print the result tables used in survey_e7_e11.md

Multiple-choice questions use the Google Forms separator ";"; their percentages are shares of
the 30 respondents, so they do not add up to 100%.
"""

import collections
import csv
import sys
from pathlib import Path

CSV = Path(__file__).with_name("survey_responses_anonymised.csv")
rows = list(csv.reader(CSV.open(encoding="utf-8")))
header, data = rows[0][1:], [r[1:] for r in rows[1:]]
N = len(data)
FREE = "Could you describe a specific difficulty you experienced during the university admission process?"


def counts(q):
    i = header.index(q)
    multi = any(";" in r[i] for r in data)
    c = collections.Counter()
    for r in data:
        for value in (r[i].split(";") if multi else [r[i]]):
            c[value] += 1
    return c, multi


def pct(n):
    return round(100.0 * n / N, 1)


# Figures quoted in the PA2 report (Section 11.1) and in docs/evidence.md (E7–E11, F4–F7).
PA2 = [
    ("E7", "What difficulties have you experienced when searching for university admission information?",
     "It was difficult to find accurate and up-to-date information.", 43.3),
    ("E7", "What difficulties have you experienced when searching for university admission information?",
     "Information was scattered across different websites.", 40.0),
    ("E8", "Which type of support would be most helpful during the university admission process?",
     "Reliable information about programmes and scholarships in one place", 60.0),
    ("E9", "Which type of support would be most helpful during the university admission process?",
     "A personalized admission plan with deadlines", 50.0),
    ("E9", "Which type of support would be most helpful during the university admission process?",
     "Reminders about documents and next steps", 43.3),
    ("E10", "Which type of support would be most helpful during the university admission process?",
     "Checking eligibility for university programmes", 36.7),
    ("E10", "Have you ever experienced difficulties that affected your university admission process?",
     "Yes, I did not meet one or more admission requirements.", 40.0),
    ("E11", "How useful would a platform that combines these features be for you?", "5", 76.7),
    ("E11", "How useful would a platform that combines these features be for you?", "4", 23.3),
]

if "--markdown" in sys.argv:
    for n, q in enumerate(header, 1):
        if q == FREE:
            answered = sum(1 for r in data if r[header.index(q)].strip())
            print("**Q%d. %s** (free text; %d of %d answered; all answers in the export)\n" % (n, q.strip(), answered, N))
            continue
        c, multi = counts(q)
        print("**Q%d. %s**%s\n" % (n, q.strip(), " (several answers allowed)" if multi else ""))
        print("| Answer | Responses | Share of %d |\n|---|---|---|" % N)
        for value, k in sorted(c.items(), key=lambda kv: (-kv[1], kv[0])):
            print("| %s | %d | %.1f%% |" % (value.replace("|", "\\|"), k, pct(k)))
        print()
    sys.exit(0)

print("Responses: %d; questions: %d" % (N, len(header)))
bad = 0
for eid, q, answer, quoted in PA2:
    c, _ = counts(q)
    actual = pct(c[answer])
    ok = abs(actual - quoted) < 0.05
    bad += not ok
    print("%-4s %-60.60s quoted %5.1f%%  data %5.1f%% (%d/%d)  %s"
          % (eid, answer, quoted, actual, c[answer], N, "OK" if ok else "MISMATCH"))
sys.exit(1 if bad else 0)
