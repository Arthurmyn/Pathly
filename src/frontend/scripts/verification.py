"""Second-reviewer verification of the pilot records (DIP-55).

  python3 scripts/verification.py checklist   write docs/verification/checklist.md (what to re-check, with page and quote)
  python3 scripts/verification.py apply       apply docs/verification/log.csv to lib/data/official-records.json
  python3 scripts/verification.py report      write docs/verification/report.md (coverage and correction rate)
  python3 scripts/verification.py review NAME [YYYY-MM-DD]
                                              go through the unreviewed records one by one and append your decisions to the log

A record is one entered item of official-records.json: a deadline (P03:deadline), a requirement value
(P06:req:language_min:toefl) or a fact (P01:fact:application_fee). The member who enters a record cannot
review it: the log row is refused when its reviewer is the record's `enteredBy`. The log is append-only; when
a record has several rows, the latest one counts and the earlier ones stay as history.

Decisions:  confirmed  the page says what the record says       -> Unverified becomes Verified
            corrected  the record was wrong; the row carries the corrected text, value and quote -> Verified
            rejected   the page does not support the record      -> Missing, value removed
Stale, Conflict and Missing records keep their status on "confirmed" (a past-cycle date is still past).
Verified needs a Tier 1 source and an archived page, so a record whose page is not archived cannot be verified.
The correction rate is (corrected + rejected) / reviewed.
"""
# ruff: noqa: E501

import csv
import gzip
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RECORDS = ROOT / "src/frontend/lib/data/official-records.json"
LOG = ROOT / "docs/verification/log.csv"
OUT = ROOT / "docs/verification"
FIELDS = [
    "record_id",
    "reviewer",
    "reviewed_at",
    "decision",
    "corrected_text",
    "corrected_value",
    "corrected_quote",
    "comment",
]
DECISIONS = {"confirmed", "corrected", "rejected"}
REQUIREMENT_DAYS = 180  # same default as backend app/domain/freshness.py


def iter_records(data):
    for pid, prog in data["programmes"].items():
        if prog["deadline"]:
            yield f"{pid}:deadline", pid, "deadline", prog["deadline"]
        for key, rec in prog["requirements"].items():
            yield f"{pid}:req:{key}", pid, "requirement", rec
        for fact in prog["facts"]:
            yield f"{pid}:fact:{fact['key']}", pid, "fact", fact


def page_text(pid, name="main"):
    import html

    p = ROOT / f"docs/snapshots/{pid}/{name}.html.gz"
    if not p.exists():
        return None
    s = gzip.decompress(p.read_bytes()).decode("utf-8", errors="ignore")
    s = re.sub(r"(?is)<(script|style|noscript).*?</\1>", "", s)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def valid_until(kind, rec, reviewed: date) -> str:
    if kind == "deadline" and rec.get("date"):
        d = date.fromisoformat(rec["date"])
        return date(d.year + (1 if d.month >= 9 else 0), 8, 31).isoformat()
    return (reviewed + timedelta(days=REQUIREMENT_DAYS)).isoformat()


def read_log(path=LOG):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def apply(records_path=RECORDS, log_path=LOG):
    data = json.loads(Path(records_path).read_text())
    index = {rid: (pid, kind, rec) for rid, pid, kind, rec in iter_records(data)}
    latest, errors = {}, []
    for n, row in enumerate(read_log(log_path), 2):
        where = f"log row {n}"
        if row["record_id"] not in index:
            errors.append(f"{where}: unknown record {row['record_id']}")
            continue
        _, _, rec = index[row["record_id"]]
        reviewer = row["reviewer"].strip()
        if not reviewer:
            errors.append(f"{where}: reviewer is empty")
            continue
        if reviewer.lower() == str(data.get("enteredBy", "")).lower():
            errors.append(f"{where}: {reviewer} entered the records and cannot review them")
            continue
        if row["decision"] not in DECISIONS:
            errors.append(f"{where}: decision must be one of {sorted(DECISIONS)}")
            continue
        try:
            date.fromisoformat(row["reviewed_at"])
        except ValueError:
            errors.append(f"{where}: reviewed_at must be YYYY-MM-DD")
            continue
        if row["decision"] == "corrected" and not (
            row["corrected_text"] and row["corrected_quote"]
        ):
            errors.append(f"{where}: a correction needs corrected_text and corrected_quote")
            continue
        latest[row["record_id"]] = row
    if errors:
        raise SystemExit("\n".join(errors))
    for rid, row in latest.items():
        pid, kind, rec = index[rid]
        rec.setdefault("enteredStatus", rec["status"])
        rec.setdefault("enteredText", rec.get("text"))
        decision, reviewed = row["decision"], date.fromisoformat(row["reviewed_at"])
        if decision == "corrected":
            text = page_text(pid, rec.get("page", "main"))
            if text is None or re.sub(r"\s+", " ", row["corrected_quote"]).strip() not in text:
                raise SystemExit(f"{rid}: the corrected quote is not in the archived page")
            rec["text"], rec["quote"] = row["corrected_text"], row["corrected_quote"]
            if row["corrected_value"]:
                v = row["corrected_value"]
                if kind == "deadline":
                    rec["date"] = v
                else:
                    rec["value"] = json.loads(v)
        if decision == "rejected":
            rec["status"] = "missing"
            rec["verifiedAt"] = rec["validUntil"] = None
            if kind == "deadline":
                rec["date"] = None
            elif kind == "requirement":
                rec["value"] = None
        else:
            rec["status"] = (
                "verified"
                if rec["enteredStatus"] in ("unverified", "verified")
                else rec["enteredStatus"]
            )
            if rec["status"] == "verified":
                if page_text(pid, rec.get("page", "main")) is None:
                    raise SystemExit(f"{rid}: cannot be Verified, its page is not archived")
                rec["verifiedAt"] = reviewed.isoformat()
                rec["validUntil"] = valid_until(kind, rec, reviewed)
        rec["review"] = {
            "reviewer": row["reviewer"].strip(),
            "reviewedAt": reviewed.isoformat(),
            "decision": decision,
        }
    Path(records_path).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    return len(latest)


def stats(records_path=RECORDS, log_path=LOG):
    data = json.loads(Path(records_path).read_text())
    recs = list(iter_records(data))
    log = read_log(log_path)
    latest = {r["record_id"]: r for r in log}
    count = {d: sum(1 for r in latest.values() if r["decision"] == d) for d in DECISIONS}
    reviewed = len(latest)
    return {
        "records": len(recs),
        "reviewed": reviewed,
        "open": len(recs) - reviewed,
        **count,
        "rate": (count["corrected"] + count["rejected"]) / reviewed if reviewed else None,
        "log_rows": len(log),
        "by_programme": recs,
        "latest": latest,
        "data": data,
    }


def review(reviewer, day=None):
    """Interactive re-check: show each unreviewed record with its quote, ask for a decision, append to the log.

    The script only shows whether the quote is in the archived page; the reviewer reads the page and decides.
    """
    data = json.loads(RECORDS.read_text())
    if reviewer.lower() == str(data.get("enteredBy", "")).lower():
        raise SystemExit(f"{reviewer} entered the records and cannot review them")
    day = day or date.today().isoformat()
    done = {r["record_id"] for r in read_log()}
    manifest = json.loads((ROOT / "docs/snapshots/manifest.json").read_text())
    todo = [x for x in iter_records(data) if x[0] not in done]
    print(
        f"{len(todo)} record(s) to review. Keys: c = confirmed, r = rejected, s = skip, q = quit. Corrections go in log.csv by hand."
    )
    with open(LOG, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        for rid, pid, kind, rec in todo:
            archived = page_text(pid, rec.get("page", "main")) is not None and re.sub(
                r"\s+", " ", rec["quote"]
            ).strip() in page_text(pid, rec.get("page", "main"))
            m = manifest[f"{pid}/{rec.get('page', 'main')}"]
            print(
                f"\n== {rid}\nEntered: {rec.get('text')}\nQuote:   {rec['quote']}\nPage:    {m['url']}\nQuote found in the archived page: {'yes' if archived else 'NO (page not archived or quote missing)'}"
            )
            while (ans := input("[c/r/s/q] ").strip().lower()) not in {"c", "r", "s", "q"}:
                pass
            if ans == "q":
                break
            if ans == "s":
                continue
            comment = input("comment (optional): ").strip() if ans == "r" else ""
            w.writerow(
                {
                    "record_id": rid,
                    "reviewer": reviewer,
                    "reviewed_at": day,
                    "decision": "confirmed" if ans == "c" else "rejected",
                    "comment": comment,
                }
            )
            f.flush()


def report():
    s = stats()
    rate = (
        "not yet measurable: no record has been reviewed"
        if s["rate"] is None
        else f"{s['rate']:.1%} ({s['corrected']} corrected + {s['rejected']} rejected of {s['reviewed']} reviewed)"
    )
    lines = [
        "# Verification report (DIP-55)",
        "",
        "Generated by `src/frontend/scripts/verification.py report`. Do not edit by hand.",
        "",
        f"- Records entered from official pages: {s['records']}",
        f"- Reviewed by a second member: {s['reviewed']}",
        f"- Still to review: {s['open']}",
        f"- Confirmed: {s['confirmed']}, corrected: {s['corrected']}, rejected: {s['rejected']}",
        f"- Correction rate: {rate}",
        f"- Log rows (including superseded ones): {s['log_rows']}",
        "",
        "| Programme | Records | Reviewed | Corrected or rejected |",
        "|---|---|---|---|",
    ]
    per = {}
    for rid, pid, _, _ in s["by_programme"]:
        e = per.setdefault(pid, [0, 0, 0])
        e[0] += 1
        row = s["latest"].get(rid)
        if row:
            e[1] += 1
            e[2] += row["decision"] != "confirmed"
    for pid, (a, b, c) in sorted(per.items()):
        if a:
            lines.append(f"| {pid} | {a} | {b} | {c} |")
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[3:9]))


def checklist():
    data = json.loads(RECORDS.read_text())
    manifest = json.loads((ROOT / "docs/snapshots/manifest.json").read_text())
    lines = [
        "# Re-check list for the second reviewer (DIP-55)",
        "",
        "For each record: open the page, find the quoted sentence, check the entered text and value, then add one row to `log.csv` (see README.md). The member who entered the records cannot review them.",
        "",
    ]
    for rid, pid, kind, rec in iter_records(data):
        m = manifest[f"{pid}/{rec.get('page', 'main')}"]
        lines += [
            f"## {rid}",
            f"- Entered: {rec.get('text')}"
            + (f" (value: {rec.get('value')})" if kind == "requirement" else "")
            + (f" (date: {rec.get('date')})" if kind == "deadline" else ""),
            f"- Quote: “{rec['quote']}”",
            f"- Page: {m['url']} (retrieved {m['retrievedAt']})",
            f"- Snapshot: `{m['file']}`",
            f"- Status now: {rec['status']}",
            "",
        ]
    (OUT / "checklist.md").write_text("\n".join(lines))
    print(f"{sum(1 for _ in iter_records(data))} records")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "apply":
        print(f"applied {apply()} reviewed record(s)")
    elif cmd == "review" and len(sys.argv) >= 3:
        review(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif cmd == "report":
        report()
    elif cmd == "checklist":
        checklist()
    else:
        raise SystemExit(__doc__)
