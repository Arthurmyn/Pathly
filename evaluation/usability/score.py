"""Check the usability records and compute the SUS score (DIP-75). See README.md in this folder.

python3 evaluation/usability/score.py [--records DIR] [--out FILE]
"""

import argparse
import csv
import json
import re
import statistics
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
MINIMUM = 8
TARGET = 70
TASKS = ("1", "2", "3", "4", "5")
QUESTIONS = tuple("q%d" % n for n in range(1, 11))
SESSION_COLUMNS = ("participant", "date", "consent", "device", "language", *QUESTIONS)
TASK_COLUMNS = ("participant", "task", "result", "seconds", "errors", "hints", "note")
ALLOWED = {
    "consent": ("yes",),
    "device": ("laptop", "phone", "tablet"),
    "language": ("ru", "en", "kk"),
    "result": ("done", "helped", "failed"),
}


def sus(ratings):
    """The score (0 to 100) of ten ratings from 1 to 5, in the order of the questionnaire."""
    if len(ratings) != 10 or any(r not in range(1, 6) for r in ratings):
        raise ValueError("SUS needs ten ratings from 1 to 5")
    return 2.5 * sum(r - 1 if i % 2 == 0 else 5 - r for i, r in enumerate(ratings))


def read(path, columns):
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != columns:
            raise ValueError("%s must have the columns %s" % (path.name, ", ".join(columns)))
        return list(reader)


def problems(sessions, tasks):
    """Every mistake in the records, as text. Empty when they can be used."""
    found, seen = [], set()

    def check(row, where, names):
        if None in row or None in row.values():
            found.append("%s: wrong number of columns" % where)
            return False
        if not re.fullmatch(r"P\d{2}", row["participant"]) or row["participant"] == "P00":
            found.append("%s: participant must be a code like P01" % where)
        for name in names:
            if row[name] not in ALLOWED[name]:
                found.append("%s: %s must be one of %s" % (where, name, ", ".join(ALLOWED[name])))
        if "@" in "".join(row.values()):
            found.append("%s: looks like an e-mail address; remove personal data" % where)
        return True

    for line, row in enumerate(sessions, 2):
        where = "sessions.csv line %d" % line
        if not check(row, where, ("consent", "device", "language")):
            continue
        if row["participant"] in seen:
            found.append("%s: %s appears twice" % (where, row["participant"]))
        seen.add(row["participant"])
        try:
            date.fromisoformat(row["date"])
        except ValueError:
            found.append("%s: date must look like 2027-01-12" % where)
        bad = [q for q in QUESTIONS if row[q] not in ("1", "2", "3", "4", "5")]
        if bad:
            found.append("%s: %s must be 1 to 5" % (where, ", ".join(bad)))

    done = set()
    for line, row in enumerate(tasks, 2):
        where = "tasks.csv line %d" % line
        if not check(row, where, ("result",)):
            continue
        key = (row["participant"], row["task"])
        if row["task"] not in TASKS:
            found.append("%s: task must be 1 to 5" % where)
        if key in done:
            found.append("%s: task %s of %s appears twice" % (where, row["task"], key[0]))
        done.add(key)
        if row["participant"] not in seen:
            found.append("%s: %s is not in sessions.csv" % (where, row["participant"]))
        numbers = {n: row[n] for n in ("seconds", "errors", "hints")}
        bad = [n for n, value in numbers.items() if not re.fullmatch(r"[0-9]+", value)]
        if bad:
            found.append("%s: %s must be a whole number" % (where, ", ".join(bad)))
            continue
        if int(row["seconds"]) == 0:
            found.append("%s: seconds must be more than 0" % where)
        if (row["result"] == "done" and int(row["hints"])) or (
            row["result"] == "helped" and not int(row["hints"])
        ):
            found.append("%s: done means no hint, helped means at least one" % where)
    for participant in sorted(seen):
        missing = [t for t in TASKS if (participant, t) not in done]
        if missing:
            found.append("%s: no record of task %s" % (participant, ", ".join(missing)))
    return found


def summary(sessions, tasks):
    scores = {s["participant"]: sus([int(s[q]) for q in QUESTIONS]) for s in sessions}
    values = list(scores.values())
    per_task = {}
    for t in TASKS:
        rows = [r for r in tasks if r["task"] == t]
        completed = [int(r["seconds"]) for r in rows if r["result"] != "failed"]
        per_task[t] = {
            **{name: sum(r["result"] == name for r in rows) for name in ALLOWED["result"]},
            "median_seconds_when_completed": statistics.median(completed) if completed else None,
            "errors": sum(int(r["errors"]) for r in rows),
            "hints": sum(int(r["hints"]) for r in rows),
        }
    return {
        "participants": len(scores),
        "sus": {
            "mean": round(statistics.mean(values), 1),
            "median": statistics.median(values),
            "standard_deviation": round(statistics.stdev(values), 1) if len(values) > 1 else None,
            "lowest": min(values),
            "highest": max(values),
            "target": TARGET,
            "target_met": statistics.mean(values) >= TARGET,
            "per_participant": scores,
        },
        "tasks": per_task,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--records", type=Path, default=HERE / "records")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        sessions = read(args.records / "sessions.csv", SESSION_COLUMNS)
        tasks = read(args.records / "tasks.csv", TASK_COLUMNS)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    found = problems(sessions, tasks)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    if not sessions:
        print("No sessions recorded yet.")
        return 1 if args.out else 0
    result = summary(sessions, tasks)
    print(json.dumps(result, indent=2))
    if len(sessions) < MINIMUM:
        print("Not final: %d of %d participants." % (len(sessions), MINIMUM), file=sys.stderr)
        return 1
    if args.out:
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
