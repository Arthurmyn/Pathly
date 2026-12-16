"""Produce the anonymised survey export (evidence E7–E11) from the original Google Forms CSV.

The original export is NOT stored in the repository: it contains submission timestamps. Run:

    python3 -I docs/data/anonymise_survey.py "/path/to/<original export>.csv"

What the script does, and nothing else:
1. Checks that the export has 30 responses and 13 columns (timestamp + 12 questions).
2. Drops the timestamp column.
3. Masks the free-text answers listed in MASKS (exact original text -> replacement). Each mask
   is reported when it is applied; the script stops if a mask no longer matches.
4. Shuffles the rows with a fixed seed (so the order no longer follows submission time) and
   numbers them R01–R30.
5. Writes docs/data/survey_responses_anonymised.csv (UTF-8, the question texts unchanged as
   column headers).
Answers are not otherwise changed: multiple-choice answers keep the Google Forms separator ";".
"""

import csv
import random
import sys
from pathlib import Path

OUT = Path(__file__).with_name("survey_responses_anonymised.csv")
SEED = 20261023
# Free-text answers that identify a person. Found by reading all 30 answers on 16 Dec 2026.
MASKS = {"artur": "[first name removed]"}
FREE_TEXT = "Could you describe a specific difficulty you experienced during the university admission process?"

src = Path(sys.argv[1])
with src.open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.reader(handle))
header, data = rows[0], rows[1:]
assert len(header) == 13 and len(data) == 30, (len(header), len(data))
free = header.index(FREE_TEXT)

used = set()
out = []
for row in data:
    row = row[1:]  # drop the timestamp
    text = row[free - 1]
    if text in MASKS:
        row[free - 1] = MASKS[text]
        used.add(text)
    out.append(row)
missing = set(MASKS) - used
if missing:
    sys.exit("Masks that matched nothing: %s" % missing)

random.Random(SEED).shuffle(out)
with OUT.open("w", encoding="utf-8", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["respondent"] + header[1:])
    for i, row in enumerate(out, 1):
        writer.writerow(["R%02d" % i] + row)
print("Wrote %s: %d responses, %d questions; masked %d free-text answer(s); timestamps removed"
      % (OUT, len(out), len(header) - 1, len(used)))
