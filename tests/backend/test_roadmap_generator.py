"""Roadmap generator (DIP-40): tasks from gaps, dates, ordering, cycles and deadline checks.

No database: the generator is pure Python.
"""

import ast
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.domain.eligibility import Profile
from app.domain.matching import evaluate
from app.domain.records import DataStatus, Deadline, Requirement, Source
from app.domain.roadmap import (
    DATED,
    DOCUMENT_CHECK,
    STANDARD_DOCUMENTS,
    TO_VERIFY,
    CycleError,
    DeadlineViolation,
    GapInput,
    RoadmapError,
    Task,
    check_plan,
    generate,
    order_tasks,
)

TODAY = date(2026, 12, 10)
D = date(2027, 6, 1)  # the application deadline in most tests
TIER1 = Source("https://example.edu/admissions", "Official admissions page", 1)
TIER2 = Source("https://example.edu/news", "University news post", 2)
DOC_KEYS = [k for k, _, _ in STANDARD_DOCUMENTS] + [DOCUMENT_CHECK]


def deadline(due=D, status="verified", kind="application", **changes):
    row = {
        "kind": kind,
        "label": "Application deadline",
        "operator": "lte",
        "due_date": None if status == "missing" else due,
        "pathway": "Standard",
        "status": status,
        "source": TIER1,
        "verified_at": date(2026, 9, 1),
        "valid_until": date(2027, 9, 1),
        "conflict_note": "The faculty page says 15 May." if status == "conflict" else None,
    }
    row.update(changes)
    return Deadline(**row)


def gap(rid=1, kind="gpa_min", outcome="not_met", status=DataStatus.VERIFIED, value=3.0,
        test=None, has_value=True):  # fmt: skip
    return GapInput(rid, kind, "Requirement %d" % rid, value, test, outcome, status,
                    "Why requirement %d is a gap." % rid, has_value)  # fmt: skip


def plan(gaps=(), deadlines=None, today=TODAY):
    deadlines = {"application": deadline()} if deadlines is None else deadlines
    return generate(list(gaps), deadlines, today)


def keys(roadmap):
    return [t.key for t in roadmap.tasks]


def by_key(roadmap):
    return {t.key: t for t in roadmap.tasks}


def task(key, due=None, after=(), offset=10, kind="application"):
    return Task(key, key, "reason", "action", offset, kind, None, tuple(after), due,
                DATED if due else TO_VERIFY)  # fmt: skip


def assert_valid_order(tasks):
    seen = set()
    for t in tasks:
        assert set(t.depends_on) <= seen, "%s comes before %s" % (t.key, t.depends_on)
        seen.add(t.key)


# --- tasks from gaps ---------------------------------------------------------------------------


def test_without_gaps_the_plan_has_the_standard_documents_and_the_submission():
    roadmap = plan()
    assert keys(roadmap)[-1] == "submit"
    assert set(keys(roadmap)) == set(DOC_KEYS) | {"submit"}
    assert set(by_key(roadmap)["submit"].depends_on) == set(DOC_KEYS)
    assert set(by_key(roadmap)[DOCUMENT_CHECK].depends_on) == set(DOC_KEYS[:-1])


def test_a_met_requirement_gives_no_task():
    assert keys(plan([gap(outcome="met")])) == keys(plan())


def test_not_met_language_closes_the_gap_register_take_and_send():
    tasks = by_key(plan([gap(7, "language_min", value=6.5, test="ielts")]))
    assert tasks["req-7-register"].title == "Register for IELTS"
    assert tasks["req-7-take"].title == "Take IELTS (target 6.5 or more)"
    assert tasks["req-7-take"].depends_on == ("req-7-register",)
    assert tasks["req-7-send"].depends_on == ("req-7-take",)
    assert {
        tasks[k].gap_requirement_id for k in ("req-7-register", "req-7-take", "req-7-send")
    } == {7}
    assert tasks["req-7-take"].reason == "Why requirement 7 is a gap."


def test_a_pending_language_test_skips_the_registration():
    tasks = by_key(plan([gap(7, "language_min", "pending", value=6.5, test="toefl")]))
    assert "req-7-register" not in tasks
    assert tasks["req-7-take"].depends_on == ()
    assert tasks["req-7-send"].title == "Send the official TOEFL score report"


@pytest.mark.parametrize("outcome, expected", [("not_met", ["req-3-register", "req-3-take"]),
                                               ("pending", ["req-3-take"])])  # fmt: skip
def test_exam_tasks(outcome, expected):
    tasks = by_key(plan([gap(3, "exam_required", outcome, value=["GRE", "GMAT"])]))
    assert sorted(k for k in tasks if k.startswith("req-3")) == expected
    assert tasks["req-3-take"].title == "Take the GRE or GMAT"


@pytest.mark.parametrize(
    "kind, key, words",
    [("gpa_min", "req-1-ask", "offset the GPA"), ("degree_required", "req-1-ask", "degree"),
     ("work_experience_min", "req-1-gain", "work experience")],
)  # fmt: skip
def test_other_not_met_gaps_give_one_action(kind, key, words):
    tasks = by_key(plan([gap(1, kind)]))
    assert words in tasks[key].title and tasks[key].type == "action"
    assert [k for k in tasks if k.startswith("req-1")] == [key]


@pytest.mark.parametrize(
    "status, has_value, title",
    [(DataStatus.UNVERIFIED, True, "Verify with the university: Requirement 4"),
     (DataStatus.STALE, False, "Verify with the university: Requirement 4"),
     (DataStatus.CONFLICT, True, "Verify with the university: Requirement 4"),
     (DataStatus.MISSING, True, "Verify with the university: Requirement 4"),
     (DataStatus.VERIFIED, False, "Confirm and add to your profile: Requirement 4"),
     (DataStatus.VERIFIED, True, "Confirm the details of your result: Requirement 4")],
)  # fmt: skip
def test_unknown_yields_one_verify_or_confirm_task(status, has_value, title):
    tasks = by_key(plan([gap(4, "language_min", "unknown", status, test="ielts",
                             has_value=has_value)]))  # fmt: skip
    gap_tasks = [t for t in tasks.values() if t.gap_requirement_id == 4]
    assert len(gap_tasks) == 1
    assert gap_tasks[0].type == "verify" and gap_tasks[0].title == title


def test_a_documents_gap_points_to_the_package_check_and_adds_no_duplicates():
    roadmap = plan([gap(9, "documents_ready", value=True)])
    assert by_key(roadmap)[DOCUMENT_CHECK].gap_requirement_id == 9
    assert by_key(roadmap)[DOCUMENT_CHECK].reason == "Why requirement 9 is a gap."
    assert keys(roadmap) and set(keys(roadmap)) == set(DOC_KEYS) | {"submit"}


def test_every_gap_that_is_not_met_has_a_task():
    gaps = [gap(1, "gpa_min"), gap(2, "language_min", test="ielts", value=6.5),
            gap(3, "exam_required", "pending", value="GRE"), gap(4, "degree_required",
            "unknown", DataStatus.STALE), gap(5, "work_experience_min"),
            gap(6, "documents_ready", value=True)]  # fmt: skip
    ids = {t.gap_requirement_id for t in plan(gaps).tasks}
    assert ids >= {1, 2, 3, 4, 5, 6}


def test_input_from_the_matching_engine():
    requirement = Requirement("gpa_min", "GPA at least 3.0", "gte", 3.0, "Standard", "verified",
                              TIER2, date(2026, 9, 1), date(2027, 3, 1))  # fmt: skip
    match = evaluate(Profile(gpa=3.9, gpa_scale=4), requirement, TODAY)
    item = GapInput.of(11, requirement, match, profile_has_value=True)
    assert item.outcome == "unknown" and item.status is DataStatus.UNVERIFIED
    assert by_key(plan([item]))["req-11-verify"].reason == match.explanation


@pytest.mark.parametrize(
    "bad", [gap(outcome="maybe"), gap(kind="citizenship")], ids=["outcome", "kind"]
)
def test_unknown_outcome_or_kind_is_rejected(bad):
    with pytest.raises(RoadmapError):
        plan([bad])


def test_two_gaps_for_the_same_requirement_are_rejected():
    with pytest.raises(RoadmapError, match="Two tasks have the key"):
        plan([gap(1), gap(1)])


# --- dates -------------------------------------------------------------------------------------


def test_dates_count_back_from_a_verified_deadline():
    roadmap = plan([gap(2, "language_min", test="ielts", value=6.5)])
    tasks = by_key(roadmap)
    assert tasks["req-2-register"].due_date == D - timedelta(days=150)
    assert tasks["submit"].due_date == D - timedelta(days=3)
    assert all(t.date_status == DATED and t.due_date <= D for t in roadmap.tasks)
    assert roadmap.deadline_dates == {"application": D}


def test_a_date_already_past_becomes_today_and_never_passes_the_deadline():
    today = D - timedelta(days=100)
    tasks = by_key(plan([gap(2, "language_min", test="ielts", value=6.5)], today=today))
    assert tasks["req-2-register"].due_date == today and tasks["req-2-register"].asap
    assert tasks["req-2-send"].due_date == D - timedelta(days=60)
    assert not tasks["req-2-send"].asap


def test_on_the_deadline_day_itself_every_task_is_today():
    roadmap = plan(today=D)
    assert {t.due_date for t in roadmap.tasks} == {D}


@pytest.mark.parametrize(
    "deadlines, fragment",
    [({"application": deadline(status="unverified")}, "unverified"),
     ({"application": deadline(status="stale")}, "stale"),
     ({"application": deadline(status="missing")}, "missing"),
     ({"application": deadline(status="conflict")}, "The faculty page says 15 May."),
     ({"application": deadline(source=TIER2)}, "unverified"),
     ({"application": deadline(valid_until=TODAY - timedelta(days=1))}, "stale"),
     ({}, "No deadline is stored"),
     ({"application": deadline(due=TODAY - timedelta(days=1))}, "next intake")],
    ids=["unverified", "stale", "missing", "conflict", "tier-2", "expired", "none", "passed"],
)  # fmt: skip
def test_a_deadline_that_is_not_verified_leaves_every_date_to_be_verified(deadlines, fragment):
    roadmap = plan([gap(1)], deadlines)
    assert all(t.due_date is None and t.date_status == TO_VERIFY for t in roadmap.tasks)
    assert not any(t.asap for t in roadmap.tasks)
    first = roadmap.tasks[0]
    assert first.key == "verify-deadline-application" and first.type == "verify"
    assert fragment in first.reason
    assert roadmap.deadline_dates == {"application": None}


def test_a_documents_deadline_dates_the_documents_and_is_its_own_track():
    docs_due = D - timedelta(days=30)
    roadmap = plan([gap(1)], {"application": deadline(),
                              "documents": deadline(docs_due, kind="documents")})  # fmt: skip
    tasks = by_key(roadmap)
    assert tasks["doc-cv"].due_date == docs_due - timedelta(days=45)
    assert tasks[DOCUMENT_CHECK].deadline_kind == "documents"
    assert tasks["req-1-ask"].due_date == D - timedelta(days=90)
    assert set(tasks["submit"].depends_on) == {"req-1-ask"}


def test_an_unverified_documents_deadline_leaves_only_the_documents_undated():
    documents = deadline(kind="documents", status="unverified")
    roadmap = plan([gap(1)], {"application": deadline(), "documents": documents})
    tasks = by_key(roadmap)
    assert all(tasks[k].date_status == TO_VERIFY for k in DOC_KEYS)
    assert tasks["req-1-ask"].date_status == DATED and tasks["submit"].date_status == DATED
    assert "verify-deadline-documents" in tasks and "verify-deadline-application" not in tasks


# --- ordering ----------------------------------------------------------------------------------


def test_every_task_comes_after_the_tasks_it_waits_for():
    gaps = [gap(2, "language_min", test="ielts", value=6.5), gap(3, "exam_required", value="GRE")]
    assert_valid_order(plan(gaps).tasks)


def test_free_tasks_are_ordered_by_due_date():
    tasks = [task("b", date(2027, 3, 1)), task("a", date(2027, 4, 1)), task("c", date(2027, 2, 1))]
    assert [t.key for t in order_tasks(tasks)] == ["c", "b", "a"]


def test_a_dependency_outranks_an_earlier_date():
    # "late" is dated later but "early" waits for it, so the date only breaks ties.
    tasks = [task("early", date(2027, 1, 1), after=["late"]), task("late", date(2027, 2, 1)),
             task("middle", date(2027, 1, 15))]  # fmt: skip
    assert [t.key for t in order_tasks(tasks)] == ["middle", "late", "early"]


def test_ties_go_to_the_larger_offset_then_the_key_and_undated_tasks_come_last():
    day = date(2027, 3, 1)
    tasks = [task("z", None, offset=500), task("b", day, offset=10), task("a", day, offset=10),
             task("c", day, offset=30)]  # fmt: skip
    assert [t.key for t in order_tasks(tasks)] == ["c", "a", "b", "z"]


def test_undated_tasks_follow_the_offsets_so_the_deadline_check_comes_first():
    roadmap = plan([gap(2, "language_min", test="ielts", value=6.5)],
                   {"application": deadline(status="unverified")})  # fmt: skip
    order = keys(roadmap)
    # offsets 180, 150, then 120 for both the passport and the test: the key breaks the tie
    assert order[:4] == ["verify-deadline-application", "req-2-register", "doc-passport",
                         "req-2-take"]  # fmt: skip
    assert order[-1] == "submit"


def test_the_order_does_not_depend_on_the_input_order():
    tasks = list(plan([gap(2, "language_min", test="ielts", value=6.5), gap(5)]).tasks)
    expected = [t.key for t in order_tasks(tasks)]
    rng = random.Random(40)
    for _ in range(20):
        rng.shuffle(tasks)
        assert [t.key for t in order_tasks(tasks)] == expected


# --- cycles ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "tasks, cycle",
    [([task("a", after=["a"])], "a -> a"),
     ([task("a", after=["b"]), task("b", after=["a"])], "a -> b -> a"),
     ([task("a", after=["c"]), task("b", after=["a"]), task("c", after=["b"]),
       task("free")], "a -> c -> b -> a")],
    ids=["self", "two", "three"],
)  # fmt: skip
def test_a_cycle_is_rejected_and_named(tasks, cycle):
    with pytest.raises(CycleError) as error:
        order_tasks(tasks)
    assert cycle in str(error.value)


def test_a_cycle_behind_a_free_part_of_the_plan_is_found():
    tasks = [task("start"), task("x", after=["start", "y"]), task("y", after=["x"]),
             task("after", after=["x"])]  # fmt: skip
    with pytest.raises(CycleError, match="x -> y -> x"):
        order_tasks(tasks)


def test_a_dependency_on_a_task_that_is_not_in_the_plan_is_rejected():
    with pytest.raises(RoadmapError, match="a waits for ghost"):
        order_tasks([task("a", after=["ghost"])])


def test_duplicate_keys_are_rejected():
    with pytest.raises(RoadmapError, match="Two tasks"):
        order_tasks([task("a"), task("a")])


# --- deadline violations -----------------------------------------------------------------------


def test_a_task_on_its_deadline_is_accepted():
    check_plan([task("a", D)], {"application": D})


def test_a_task_dated_after_its_deadline_is_rejected():
    with pytest.raises(DeadlineViolation) as error:
        check_plan([task("a", D + timedelta(days=1))], {"application": D})
    assert error.value.problems == [
        "a is dated 2027-06-02, after its application deadline 2027-06-01"
    ]


def test_each_task_is_checked_against_its_own_deadline():
    docs = D - timedelta(days=30)
    tasks = [
        task("form", D - timedelta(days=5)),
        task("cv", D - timedelta(days=5), kind="documents"),
    ]
    with pytest.raises(DeadlineViolation, match="cv is dated .* after its documents deadline"):
        check_plan(tasks, {"application": D, "documents": docs})


def test_a_task_dated_before_a_task_it_waits_for_is_rejected():
    tasks = [task("take", D - timedelta(days=10)), task("send", D - timedelta(days=20), ["take"])]
    with pytest.raises(DeadlineViolation, match="send is dated .* before take"):
        check_plan(tasks, {"application": D})


def test_every_violation_is_reported():
    tasks = [task("a", D + timedelta(days=1)), task("b", D + timedelta(days=2)),
             task("c", D - timedelta(days=9), ["a"])]  # fmt: skip
    with pytest.raises(DeadlineViolation) as error:
        check_plan(tasks, {"application": D})
    assert len(error.value.problems) == 3


def test_dates_to_be_verified_are_not_checked():
    check_plan([task("a", None), task("b", D + timedelta(days=5))], {"application": None})
    check_plan([task("a", D + timedelta(days=5), kind="documents")], {"application": D})


def test_random_plans_are_ordered_and_never_pass_a_deadline():
    rng = random.Random(40)
    kinds = ["gpa_min", "language_min", "exam_required", "degree_required",
             "work_experience_min", "documents_ready"]  # fmt: skip
    statuses = list(DataStatus)
    for _ in range(500):
        gaps = [gap(i, kind, rng.choice(["met", "not_met", "pending", "unknown"]),
                    rng.choice(statuses), value=rng.choice([3.0, "GRE", ["GRE", "GMAT"]]),
                    test=rng.choice(["ielts", "toefl"]), has_value=rng.random() < 0.5)
                for i, kind in enumerate(rng.sample(kinds, rng.randint(0, 6)))]  # fmt: skip
        gaps = [g for g in gaps if not (g.outcome == "pending" and g.kind not in
                                        ("language_min", "exam_required"))]  # fmt: skip
        today = TODAY + timedelta(days=rng.randint(0, 200))
        deadlines = {"application": deadline(D, rng.choice(["verified", "unverified", "stale"]))}
        if rng.random() < 0.5:
            deadlines["documents"] = deadline(D - timedelta(days=rng.randint(0, 60)),
                                              kind="documents")  # fmt: skip
        roadmap = generate(gaps, deadlines, today)
        assert_valid_order(roadmap.tasks)
        if "documents" not in deadlines:  # a documents deadline is a track of its own
            assert roadmap.tasks[-1].key == "submit"
        for t in roadmap.tasks:
            limit = roadmap.deadline_dates[t.deadline_kind]
            assert (t.due_date is None) == (limit is None)
            assert t.due_date is None or today <= t.due_date <= limit
        assert {g.requirement_id for g in gaps if g.outcome != "met"} <= {
            t.gap_requirement_id for t in roadmap.tasks
        }


def test_the_generator_does_not_depend_on_the_web_layer_or_the_database():
    path = Path(__file__).resolve().parents[2] / "src/backend/app/domain/roadmap.py"
    banned = {"fastapi", "starlette", "pydantic", "psycopg", "psycopg_pool", "os", "socket"}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names = [node.module]
        assert not {n.split(".")[0] for n in names} & banned, names
