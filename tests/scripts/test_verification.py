"""The second-reviewer workflow (DIP-55): who may review, what each decision does, the correction rate."""
# ruff: noqa: E501

import csv
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "verification", ROOT / "src/frontend/scripts/verification.py"
)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

REAL = ROOT / "src/frontend/lib/data/official-records.json"
HEADER = v.FIELDS


@pytest.fixture
def work(tmp_path):
    records = tmp_path / "records.json"
    shutil.copy(REAL, records)
    log = tmp_path / "log.csv"
    return records, log


def write_log(log, rows):
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in HEADER})


def row(rid, decision="confirmed", reviewer="Artur Jaxygaliyev", **kw):
    return {
        "record_id": rid,
        "reviewer": reviewer,
        "reviewed_at": "2026-12-28",
        "decision": decision,
        **kw,
    }


def load(records):
    d = json.loads(records.read_text())
    return {rid: rec for rid, _, _, rec in v.iter_records(d)}


def test_the_committed_log_is_valid_and_every_record_has_a_status():
    recs = load(REAL)
    assert len(recs) == 39
    assert all(
        r["status"] in {"verified", "unverified", "stale", "missing", "conflict"}
        for r in recs.values()
    )
    assert json.loads(REAL.read_text())["enteredBy"]
    assert all(r["record_id"] in recs for r in v.read_log())


def test_the_member_who_entered_the_records_cannot_review_them(work):
    records, log = work
    write_log(log, [row("P01:fact:application_fee", reviewer="Claude (AI-assisted entry, DIP-54)")])
    with pytest.raises(SystemExit, match="cannot review"):
        v.apply(records, log)


def test_confirmed_makes_an_unverified_record_verified_with_a_window(work):
    records, log = work
    write_log(log, [row("P01:fact:application_fee"), row("P12:deadline")])
    assert v.apply(records, log) == 2
    recs = load(records)
    fee = recs["P01:fact:application_fee"]
    assert (
        fee["status"] == "verified"
        and fee["verifiedAt"] == "2026-12-28"
        and fee["validUntil"] == "2027-06-26"
    )
    assert fee["review"]["reviewer"] == "Artur Jaxygaliyev"
    # a deadline of 15 Feb 2027 belongs to the cycle that ends on 31 Aug 2027
    assert recs["P12:deadline"]["validUntil"] == "2027-08-31"


def test_a_stale_record_stays_stale_when_confirmed(work):
    records, log = work
    write_log(log, [row("P10:deadline")])
    v.apply(records, log)
    assert load(records)["P10:deadline"]["status"] == "stale"


def test_rejected_removes_the_value_and_makes_the_record_missing(work):
    records, log = work
    write_log(log, [row("P06:req:language_min:toefl", "rejected", comment="page says 90")])
    v.apply(records, log)
    rec = load(records)["P06:req:language_min:toefl"]
    assert rec["status"] == "missing" and rec["value"] is None


def test_a_correction_needs_a_quote_that_is_in_the_archived_page(work):
    records, log = work
    base = dict(corrected_text="USD 125", corrected_quote="this sentence is not on the page")
    write_log(log, [row("P01:fact:application_fee", "corrected", **base)])
    with pytest.raises(SystemExit, match="not in the archived page"):
        v.apply(records, log)
    write_log(log, [row("P01:fact:application_fee", "corrected", corrected_text="USD 125")])
    with pytest.raises(SystemExit, match="needs corrected_text and corrected_quote"):
        v.apply(records, log)
    good = dict(
        corrected_text="USD 125 by credit card",
        corrected_quote="The application fee of $125 is to be paid in the online application with a credit card.",
    )
    write_log(log, [row("P01:fact:application_fee", "corrected", **good)])
    v.apply(records, log)
    rec = load(records)["P01:fact:application_fee"]
    assert rec["text"] == "USD 125 by credit card" and rec["status"] == "verified"


def test_unknown_records_and_bad_decisions_are_refused(work):
    records, log = work
    write_log(log, [row("P99:deadline")])
    with pytest.raises(SystemExit, match="unknown record"):
        v.apply(records, log)
    write_log(log, [row("P01:fact:application_fee", "maybe")])
    with pytest.raises(SystemExit, match="decision must be"):
        v.apply(records, log)


def test_the_latest_row_counts_and_the_correction_rate_is_computed(work):
    records, log = work
    write_log(
        log,
        [
            row("P01:fact:application_fee", "rejected"),
            row("P01:fact:application_fee"),
            row("P12:deadline"),
            row("P06:req:language_min:ielts", "rejected"),
            row(
                "P03:deadline",
                "corrected",
                corrected_text="x",
                corrected_quote="the deadline for that application is December 1, 2026.",
            ),
        ],
    )
    v.apply(records, log)
    s = v.stats(records, log)
    assert (s["reviewed"], s["confirmed"], s["corrected"], s["rejected"], s["log_rows"]) == (
        4,
        2,
        1,
        1,
        5,
    )
    assert s["rate"] == 0.5
    assert s["open"] == 35


def test_a_record_whose_page_is_not_archived_cannot_be_verified(work):
    records, log = work
    d = json.loads(records.read_text())
    d["programmes"]["P02"]["facts"].append(
        {"key": "x", "label": "x", "text": "x", "quote": "x", "status": "unverified"}
    )
    records.write_text(json.dumps(d))
    write_log(log, [row("P02:fact:x")])
    with pytest.raises(SystemExit, match="not archived"):
        v.apply(records, log)


def test_review_appends_the_decisions_of_the_reviewer_to_the_log(work, monkeypatch):
    records, log = work
    write_log(log, [])
    monkeypatch.setattr(v, "RECORDS", records)
    monkeypatch.setattr(v, "LOG", log)
    answers = iter(["c", "r", "too vague", "s", "q"])
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))
    v.review("Artur Jaxygaliyev", "2026-12-28")
    rows = v.read_log(log)
    assert [r["decision"] for r in rows] == ["confirmed", "rejected"]
    assert rows[1]["comment"] == "too vague" and rows[0]["reviewer"] == "Artur Jaxygaliyev"


def test_review_refuses_the_one_who_entered_the_records(work, monkeypatch):
    records, log = work
    monkeypatch.setattr(v, "RECORDS", records)
    with pytest.raises(SystemExit, match="cannot review"):
        v.review("claude (ai-assisted entry, dip-54)")
