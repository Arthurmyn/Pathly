"""Synthetic evaluation edge cases (DIP-57): each status at least twice, values and dates on
thresholds, expected outcomes under the API's rules, and the list in docs/evaluation.md."""

import copy
import json
import re
from collections import Counter
from datetime import date

import pytest

from app.domain.eligibility import evaluate
from app.jobs import seed, seed_edge_cases
from app.repositories.profiles import to_domain
from app.repositories.records import deadline_record, requirement_record
from app.schemas.profile import ProfileIn

DATA = json.loads(seed_edge_cases.DEFAULT_FILE.read_text(encoding="utf-8"))
DAY = date.fromisoformat(DATA["evaluationDay"])
DOCS = seed_edge_cases.REPO / "docs" / "evaluation.md"
STATUSES = ("verified", "unverified", "stale", "missing", "conflict")
CASE = re.compile(r"^\[(EC-[RD]\d{2})\] ")


def rows(conn, table):
    """The loaded edge-case records of `table`, by case id, with their source."""
    found = conn.execute(
        "SELECT r.*, s.url, s.title, s.tier FROM %s r JOIN sources s ON s.id = r.source_id "
        "WHERE r.label LIKE '[EC-%%'" % table
    ).fetchall()
    return {CASE.match(r["label"]).group(1): r for r in found}


@pytest.fixture
def loaded(conn):
    seed_edge_cases.load(conn, DATA)
    return {
        "requirements": rows(conn, "requirements"),
        "deadlines": rows(conn, "deadlines"),
    }


def effective(loaded):
    statuses = {
        c: requirement_record(r).effective_status(DAY).value
        for c, r in loaded["requirements"].items()
    }
    statuses.update(
        {c: deadline_record(r).effective_status(DAY).value for c, r in loaded["deadlines"].items()}
    )
    return statuses


# --- the dataset --------------------------------------------------------------------------------


@pytest.mark.parametrize("table", ["requirements", "deadlines"])
def test_each_status_appears_at_least_twice_stored_and_on_the_evaluation_day(loaded, table):
    stored = Counter(r["status"] for r in loaded[table].values())
    today = Counter(effective(loaded)[c] for c in loaded[table])
    assert {s: stored[s] for s in STATUSES if stored[s] < 2} == {}, "stored"
    assert {s: today[s] for s in STATUSES if today[s] < 2} == {}, "on %s" % DAY


def test_every_case_is_loaded_once(loaded):
    expected = {r["case"] for r in DATA["requirements"]} | {d["case"] for d in DATA["deadlines"]}
    assert set(loaded["requirements"]) | set(loaded["deadlines"]) == expected
    assert len(expected) == len(DATA["requirements"]) + len(DATA["deadlines"])


def test_the_status_of_every_case_on_the_evaluation_day_is_the_expected_one(loaded):
    expected = {c["case"]: c["status"] for c in DATA["checks"] + DATA["deadlineChecks"]}
    assert set(expected) == set(effective(loaded))
    assert effective(loaded) == expected


@pytest.mark.parametrize("check", DATA["checks"], ids=lambda c: "%s-%s" % (c["case"], c["profile"]))
def test_expected_eligibility_outcome(loaded, check):
    profiles = {p["id"]: p["profile"] for p in DATA["profiles"]}
    profile = to_domain(ProfileIn.model_validate(profiles[check["profile"]]))
    result = evaluate(profile, requirement_record(loaded["requirements"][check["case"]]), DAY)
    assert (result.status.value, result.outcome) == (check["status"], check["outcome"]), (
        result.explanation
    )


def test_every_requirement_case_has_an_expected_outcome_and_every_profile_is_used():
    assert {c["case"] for c in DATA["checks"]} == {r["case"] for r in DATA["requirements"]}
    assert {c["profile"] for c in DATA["checks"]} == {p["id"] for p in DATA["profiles"]}


def test_deadlines_on_and_around_the_evaluation_day(loaded):
    for check in DATA["deadlineChecks"]:
        if "openOnEvaluationDay" in check:
            row = loaded["deadlines"][check["case"]]
            assert row["operator"] == "lte"
            assert (DAY <= row["due_date"]) is check["openOnEvaluationDay"], check["case"]


def test_validity_boundaries_are_the_last_valid_day_and_the_day_after(loaded):
    assert loaded["requirements"]["EC-R05"]["valid_until"] == DAY  # still Verified
    assert (DAY - loaded["requirements"]["EC-R07"]["valid_until"]).days == 1  # Stale
    assert (DAY - loaded["deadlines"]["EC-D05"]["valid_until"]).days == 1


def test_a_conflict_names_both_values_and_both_appear_in_the_archived_pages(loaded):
    pages = {s["id"]: (s["snapshot"] or {}).get("text", "") for s in DATA["sources"]}
    archived = " ".join(pages.values())
    for case, a, b in (("EC-R09", "92", "100"), ("EC-D06", "1 February", "15 February")):
        note = (loaded["requirements"].get(case) or loaded["deadlines"][case])["conflict_note"]
        assert a in note and b in note
        assert a in archived and b in archived


# --- the documentation --------------------------------------------------------------------------


def test_every_case_is_listed_in_the_evaluation_documentation_and_nothing_else():
    text = DOCS.read_text(encoding="utf-8")
    section = text[text.index("## 9.6. Dataset Edge Cases") :]
    listed = set(re.findall(r"^\| (EC-[RD]\d{2}) \|", section, flags=re.M))
    cases = {r["case"] for r in DATA["requirements"]} | {d["case"] for d in DATA["deadlines"]}
    assert listed == cases
    assert set(re.findall(r"^\| (AP-\d{2}) \|", section, flags=re.M)) == {
        p["id"] for p in DATA["profiles"]
    }


def test_the_status_count_table_in_the_documentation_matches_the_data(loaded):
    text = DOCS.read_text(encoding="utf-8")
    section = text[text.index("## 9.6. Dataset Edge Cases") :]
    documented = {
        m.group(1).lower(): tuple(int(n) for n in m.group(2, 3, 4, 5))
        for m in re.finditer(
            r"^\| (\w+) \| (\d+) / (\d+) \| (\d+) / (\d+) \|$", section, flags=re.M
        )
    }
    today = effective(loaded)
    actual = {}
    for status in STATUSES:
        counts = []
        for table in ("requirements", "deadlines"):
            counts.append(sum(r["status"] == status for r in loaded[table].values()))
            counts.append(sum(today[c] == status for c in loaded[table]))
        actual[status] = tuple(counts)
    assert documented == actual


# --- the loader ---------------------------------------------------------------------------------


def test_loading_twice_gives_the_same_rows(conn):
    tables = (
        "universities",
        "sources",
        "source_snapshots",
        "programmes",
        "requirements",
        "deadlines",
    )

    def counts():
        return {t: conn.execute("SELECT count(*) AS n FROM %s" % t).fetchone()["n"] for t in tables}

    report = seed_edge_cases.load(conn, DATA)
    first = counts()
    assert first["requirements"] == report.requirements == len(DATA["requirements"])
    assert first["deadlines"] == report.deadlines == len(DATA["deadlines"])
    assert first["source_snapshots"] == sum(1 for s in DATA["sources"] if s["snapshot"])
    seed_edge_cases.load(conn, DATA)
    assert counts() == first


def test_the_edge_cases_sit_beside_the_pilot_dataset_without_touching_it(conn):
    catalogue = json.loads((seed.DEFAULT_DATA / "catalogue.json").read_text(encoding="utf-8"))
    assert not [p for p in catalogue["programs"] if p["slug"].startswith("eval-")]
    seed.load(conn, catalogue, seed.DEFAULT_SNAPSHOTS)
    pilot = conn.execute("SELECT count(*) AS n FROM requirements").fetchone()["n"]
    seed_edge_cases.load(conn, DATA)
    seed.load(conn, catalogue, seed.DEFAULT_SNAPSHOTS)  # reloading the pilot keeps the cases
    total = conn.execute("SELECT count(*) AS n FROM requirements").fetchone()["n"]
    assert total == pilot + len(DATA["requirements"])


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d.update(synthetic=False), "not marked synthetic"),
        (lambda d: d["sources"][0].update(url="https://www.ox.ac.uk/admissions"), ".example"),
        (lambda d: d["universities"][0].update(name="Northfield University"), "(synthetic)"),
        (lambda d: d["programmes"][0].update(slug="msc-data-science"), "eval-"),
    ],
)
def test_data_that_is_not_plainly_synthetic_is_refused(conn, change, message):
    data = copy.deepcopy(DATA)
    change(data)
    with pytest.raises(ValueError, match=re.escape(message)):
        seed_edge_cases.load(conn, data)
    assert conn.execute("SELECT count(*) AS n FROM programmes").fetchone()["n"] == 0


def test_the_command_refuses_a_file_that_is_not_synthetic(tmp_path, monkeypatch):
    path = tmp_path / "real.json"
    path.write_text(json.dumps({**DATA, "synthetic": False}), encoding="utf-8")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")
    assert seed_edge_cases.main(["--data", str(path)]) == 2
