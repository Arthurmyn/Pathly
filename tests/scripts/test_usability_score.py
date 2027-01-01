"""The SUS score and the checks of the usability records (DIP-75). All records here are invented."""

import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("score", ROOT / "evaluation/usability/score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


def session(n, ratings=(4, 2) * 5, **over):
    row = dict(participant="P%02d" % n, date="2027-01-12", consent="yes", device="laptop")
    row.update(language="ru", **{"q%d" % i: str(r) for i, r in enumerate(ratings, 1)})
    return {**row, **over}


def task(n, number, **over):
    row = dict(participant="P%02d" % n, task=str(number), result="done", seconds="60")
    return {**row, "errors": "1", "hints": "0", "note": "", **over}


def tasks(count):
    return [task(n, t) for n in range(1, count + 1) for t in range(1, 6)]


def save(folder, sessions, rows):
    for name, columns, data in (
        ("sessions.csv", score.SESSION_COLUMNS, sessions),
        ("tasks.csv", score.TASK_COLUMNS, rows),
    ):
        with (folder / name).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, columns)
            writer.writeheader()
            writer.writerows(data)


@pytest.mark.parametrize(
    "ratings, expected",
    [
        ([5, 1] * 5, 100),
        ([1, 5] * 5, 0),
        ([3] * 10, 50),
        ([4, 2] * 5, 75),
        ([5, 2, 4, 1, 4, 2, 5, 1, 4, 3], 82.5),
    ],
)
def test_sus_score(ratings, expected):
    assert score.sus(ratings) == expected


@pytest.mark.parametrize("ratings", [[3] * 9, [0] + [3] * 9, [6] + [3] * 9])
def test_sus_refuses_wrong_ratings(ratings):
    with pytest.raises(ValueError):
        score.sus(ratings)


def test_the_stored_records_are_valid():
    records = ROOT / "evaluation/usability/records"
    sessions = score.read(records / "sessions.csv", score.SESSION_COLUMNS)
    assert score.problems(sessions, score.read(records / "tasks.csv", score.TASK_COLUMNS)) == []


@pytest.mark.parametrize(
    "sessions, rows, message",
    [
        ([session(1, participant="Anna")], [], "code like P01"),
        ([session(1, consent="")], tasks(1), "consent"),
        ([session(1, q3="")], tasks(1), "q3 must be 1 to 5"),
        ([session(1, date="12.01.2027")], tasks(1), "date"),
        ([session(1), session(1)], tasks(1), "appears twice"),
        ([session(1)], tasks(1)[:4], "no record of task 5"),
        ([session(1)], tasks(2), "P02 is not in sessions.csv"),
        ([session(1)], [*tasks(1), task(1, 1)], "task 1 of P01 appears twice"),
        ([session(1)], [*tasks(1)[:4], task(1, 5, seconds="1:20")], "whole number"),
        ([session(1)], [*tasks(1)[:4], task(1, 5, hints="1")], "done means no hint"),
        ([session(1)], [*tasks(1)[:4], task(1, 5, result="helped")], "done means no hint"),
        ([session(1)], [*tasks(1)[:4], task(1, 5, note="a@b.kz")], "personal data"),
    ],
)
def test_mistakes_are_reported(sessions, rows, message):
    assert any(message in p for p in score.problems(sessions, rows))


def test_eight_sessions_give_a_result(tmp_path):
    rows = tasks(8)
    rows[0].update(result="failed", seconds="420")
    rows[5].update(result="helped", hints="1", seconds="90")
    save(tmp_path, [session(1, [3] * 10), *(session(n) for n in range(2, 9))], rows)
    out = tmp_path / "result.json"
    assert score.main(["--records", str(tmp_path), "--out", str(out)]) == 0
    result = json.loads(out.read_text())
    assert result["participants"] == 8
    assert (result["sus"]["mean"], result["sus"]["target_met"]) == (71.9, True)
    first = result["tasks"]["1"]
    assert (first["done"], first["helped"], first["failed"], first["errors"]) == (6, 1, 1, 8)
    assert first["median_seconds_when_completed"] == 60  # the failed attempt is left out


@pytest.mark.parametrize("count", [0, 7])
def test_no_result_is_saved_before_eight_sessions(tmp_path, count):
    save(tmp_path, [session(n) for n in range(1, count + 1)], tasks(count))
    out = tmp_path / "result.json"
    assert score.main(["--records", str(tmp_path), "--out", str(out)]) == 1
    assert not out.exists()
