"""Roadmap generator (DIP-40, FR-09): gaps become tasks, ordered and dated against deadlines.

Pure Python: no database, no web framework, no clock (the day is an argument).

1. Tasks from gaps. Met gives no task. Not met gives the tasks that close the gap (register for
   and take a test, ask admissions about a low GPA, ...). Pending (a planned test or exam) gives
   the remaining steps. Unknown gives one "verify or confirm" task: verify the requirement with
   the university when its record is not Verified, confirm your own value when the profile lacks
   it or it cannot be compared.
2. Standard document tasks are always added, and one check of the whole package that waits for
   them. A "documents ready" gap points to that check.
3. Dates. Each task counts back `offset_days` from its deadline: the documents deadline for
   document tasks when there is one, otherwise the application deadline. A date already in the
   past becomes today (`asap`). If the deadline is not Verified on the day, or a Verified one has
   passed, no date is invented: the task's date is "to be verified" and a task to verify the
   deadline comes first.
4. Order. Topological sort of the dependencies (a task comes after every task it waits for);
   among the tasks that are free to go, the earlier due date first, then the larger offset,
   then the key, so the order is deterministic. A cycle is rejected with the tasks in it.
5. Check. A plan in which a task is dated after its deadline, or before a task it waits for, is
   rejected. The generator checks its own result; `check_plan` also serves plans edited later.
"""

import heapq
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from app.domain.matching.engine import MET, NOT_MET, PENDING, UNKNOWN, Match
from app.domain.records import DataStatus, Deadline, Requirement

ACTION, VERIFY, SUBMIT = "action", "verify", "submit"
DATED, TO_VERIFY = "dated", "to_verify"
APPLICATION, DOCUMENTS = "application", "documents"


class RoadmapError(ValueError):
    """The plan cannot be used; `problems` lists every reason, each safe to show."""

    def __init__(self, problems: Sequence[str]):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


class CycleError(RoadmapError):
    """Tasks wait for each other in a circle, so no order exists."""


class DeadlineViolation(RoadmapError):
    """A task is dated after its deadline, or before a task it waits for."""


@dataclass(frozen=True)
class GapInput:
    """One requirement and its matching result: what the generator needs from both."""

    requirement_id: int
    kind: str
    label: str
    value: Any
    test: Optional[str]
    outcome: str
    status: DataStatus
    explanation: str
    profile_has_value: bool = True

    @classmethod
    def of(
        cls, requirement_id: int, requirement: Requirement, match: Match, profile_has_value: bool
    ) -> "GapInput":
        return cls(
            requirement_id=requirement_id,
            kind=requirement.kind,
            label=requirement.label,
            value=requirement.value,
            test=requirement.test,
            outcome=match.outcome,
            status=match.status,
            explanation=match.explanation,
            profile_has_value=profile_has_value,
        )


@dataclass(frozen=True)
class Task:
    key: str  # unique inside the roadmap; dependencies refer to it
    title: str
    reason: str
    type: str  # action, verify or submit
    offset_days: int  # days before the deadline
    deadline_kind: str  # the deadline the date counts back from
    gap_requirement_id: Optional[int] = None
    depends_on: Tuple[str, ...] = ()
    due_date: Optional[date] = None  # None when the date is to be verified
    date_status: str = TO_VERIFY  # dated or to_verify
    asap: bool = False  # the planned date had passed, so the task is dated today


@dataclass(frozen=True)
class Roadmap:
    generated_on: date
    tasks: List[Task]
    # The date each deadline kind used for dating; None when it is to be verified.
    deadline_dates: Dict[str, Optional[date]] = field(default_factory=dict)


# --- step 1 and 2: the tasks ------------------------------------------------------------------

# Standard documents: (key, title, offset). The package check waits for all of them.
STANDARD_DOCUMENTS: Tuple[Tuple[str, str, int], ...] = (
    ("doc-passport", "Check that your passport is valid for the whole admission period", 120),
    ("doc-transcript", "Order the official transcript and diploma copies", 75),
    ("doc-recommendations", "Ask for recommendation letters", 60),
    ("doc-cv", "Update your CV", 45),
    ("doc-motivation", "Write the motivation letter", 45),
    ("doc-translation", "Translate and certify the documents that are not in English", 40),
)
DOCUMENT_CHECK = "doc-check"


class _Builder:
    def __init__(self) -> None:
        self.tasks: Dict[str, Task] = {}

    def add(self, key, title, reason, type_, offset, gap=None, after=(), deadline=APPLICATION):
        if key in self.tasks:
            raise RoadmapError(["Two tasks have the key %r" % key])
        self.tasks[key] = Task(key, title, reason, type_, offset, deadline, gap, tuple(after))


def _gap_tasks(builder: _Builder, gap: GapInput) -> None:
    g, why, gid = "req-%d" % gap.requirement_id, gap.explanation, gap.requirement_id
    if gap.outcome == MET:
        return
    if gap.outcome == UNKNOWN:
        if gap.status is not DataStatus.VERIFIED:
            title = "Verify with the university: %s" % gap.label
        elif gap.profile_has_value:
            title = "Confirm the details of your result: %s" % gap.label
        else:
            title = "Confirm and add to your profile: %s" % gap.label
        builder.add(g + "-verify", title, why, VERIFY, 100, gid)
        return
    if gap.outcome not in (NOT_MET, PENDING):
        raise RoadmapError(["Unknown outcome %r for requirement %d" % (gap.outcome, gid)])
    planned = gap.outcome == PENDING
    if gap.kind == "language_min":
        test = str(gap.test or "language test").upper()
        take = (g + "-take",)
        if not planned:
            builder.add(g + "-register", "Register for %s" % test, why, ACTION, 150, gid)
        builder.add(g + "-take", "Take %s (target %s or more)" % (test, gap.value), why, ACTION,
                    120, gid, () if planned else (g + "-register",))  # fmt: skip
        builder.add(g + "-send", "Send the official %s score report" % test,
                    "Needed for: %s" % gap.label, ACTION, 60, gid, take)  # fmt: skip
    elif gap.kind == "exam_required":
        exam = _names(gap.value)
        if not planned:
            builder.add(g + "-register", "Register for the %s" % exam, why, ACTION, 160, gid)
        builder.add(g + "-take", "Take the %s" % exam, why, ACTION, 110, gid,
                    () if planned else (g + "-register",))  # fmt: skip
    elif gap.kind == "gpa_min":
        builder.add(g + "-ask", "Ask admissions whether other evidence can offset the GPA",
                    why, ACTION, 90, gid)  # fmt: skip
    elif gap.kind == "degree_required":
        builder.add(g + "-ask", "Ask admissions whether your degree is accepted", why, ACTION,
                    90, gid)  # fmt: skip
    elif gap.kind == "work_experience_min":
        builder.add(g + "-gain", "Gain and document the required work experience", why, ACTION,
                    90, gid)  # fmt: skip
    elif gap.kind == "documents_ready":
        pass  # the standard document tasks and their check close this gap
    else:
        raise RoadmapError(["Unknown requirement kind %r" % (gap.kind,)])


def _names(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return " or ".join(str(v) for v in value)
    return str(value)


def _document_tasks(builder: _Builder, gaps: Sequence[GapInput], deadline: str) -> None:
    for key, title, offset in STANDARD_DOCUMENTS:
        builder.add(key, title, "Every application needs it.", ACTION, offset, deadline=deadline)
    ready_gap = next(
        (g for g in gaps if g.kind == "documents_ready" and g.outcome != MET), None
    )  # fmt: skip
    why = ready_gap.explanation if ready_gap else "Check every document against the list."
    builder.add(
        DOCUMENT_CHECK, "Check the complete document package", why,
        ACTION, 20, ready_gap.requirement_id if ready_gap else None,
        tuple(k for k, _, _ in STANDARD_DOCUMENTS), deadline,
    )  # fmt: skip


# --- step 3: dates ----------------------------------------------------------------------------


def _usable_date(deadline: Optional[Deadline], today: date) -> Tuple[Optional[date], str]:
    """The date to count back from, or None and the reason it cannot be used."""
    if deadline is None:
        return None, "No deadline is stored for the programme yet."
    status = deadline.effective_status(today)
    if status is not DataStatus.VERIFIED:
        if status is DataStatus.CONFLICT:
            return None, deadline.conflict_note or "Two sources disagree about the deadline."
        return None, "The deadline record is %s, so it cannot be used as a fact." % status.value
    if deadline.due_date < today:
        return None, "The verified deadline (%s) has passed. Check the next intake." % (
            deadline.due_date.isoformat()
        )
    return deadline.due_date, ""


def _dated(task: Task, deadline: Optional[date], today: date) -> Task:
    if deadline is None:
        return replace(task, due_date=None, date_status=TO_VERIFY, asap=False)
    planned = deadline - timedelta(days=task.offset_days)
    if planned < today:
        return replace(task, due_date=today, date_status=DATED, asap=True)
    return replace(task, due_date=planned, date_status=DATED, asap=False)


# --- step 4: order ----------------------------------------------------------------------------


def order_tasks(tasks: Iterable[Task]) -> List[Task]:
    """Topological order; ties go to the earlier due date, then the larger offset, then the key.

    Raises RoadmapError for a dependency on a task that is not in the plan, CycleError for a
    cycle (naming the tasks in it).
    """
    by_key: Dict[str, Task] = {}
    for task in tasks:
        if task.key in by_key:
            raise RoadmapError(["Two tasks have the key %r" % task.key])
        by_key[task.key] = task
    missing = sorted(
        "%s waits for %s, which is not in the plan" % (t.key, d)
        for t in by_key.values() for d in t.depends_on if d not in by_key
    )  # fmt: skip
    if missing:
        raise RoadmapError(missing)
    waiting = {key: len(set(t.depends_on)) for key, t in by_key.items()}
    needed_by: Dict[str, List[str]] = {key: [] for key in by_key}
    for task in by_key.values():
        for dep in set(task.depends_on):
            needed_by[dep].append(task.key)

    def priority(task: Task):
        return (task.due_date or date.max, -task.offset_days, task.key)

    ready = [(priority(t), t.key) for t in by_key.values() if waiting[t.key] == 0]
    heapq.heapify(ready)
    ordered: List[Task] = []
    while ready:
        _, key = heapq.heappop(ready)
        ordered.append(by_key[key])
        for later in needed_by[key]:
            waiting[later] -= 1
            if waiting[later] == 0:
                heapq.heappush(ready, (priority(by_key[later]), later))
    if len(ordered) < len(by_key):
        raise CycleError(["Tasks wait for each other in a circle: %s" % " -> ".join(
            _a_cycle(by_key, {k for k, n in waiting.items() if n > 0}))])  # fmt: skip
    return ordered


def _a_cycle(by_key: Mapping[str, Task], stuck: set) -> List[str]:
    """One cycle among the tasks left over by the sort, as a path that returns to its start."""
    # Every stuck task waits for at least one stuck task, so walking backwards must repeat.
    path: List[str] = []
    seen: Dict[str, int] = {}
    key = min(stuck)
    while key not in seen:
        seen[key] = len(path)
        path.append(key)
        key = min(d for d in by_key[key].depends_on if d in stuck)
    return path[seen[key] :] + [key]


# --- step 5: check ----------------------------------------------------------------------------


def check_plan(tasks: Sequence[Task], deadline_dates: Mapping[str, Optional[date]]) -> None:
    """Reject a plan with a task dated after its deadline or before a task it waits for.

    `deadline_dates` maps a deadline kind to the date tasks must not pass; a task whose
    deadline has no date (to be verified) is not checked against it.
    """
    by_key = {t.key: t for t in tasks}
    problems = []
    for task in tasks:
        limit = deadline_dates.get(task.deadline_kind)
        if task.due_date is not None and limit is not None and task.due_date > limit:
            problems.append(
                "%s is dated %s, after its %s deadline %s"
                % (task.key, task.due_date.isoformat(), task.deadline_kind, limit.isoformat())
            )
        for dep in task.depends_on:
            first = by_key.get(dep)
            if first and first.due_date and task.due_date and first.due_date > task.due_date:
                problems.append(
                    "%s is dated %s, before %s (%s), which it waits for"
                    % (task.key, task.due_date.isoformat(), dep, first.due_date.isoformat())
                )
    if problems:
        raise DeadlineViolation(problems)


# --- the generator ----------------------------------------------------------------------------


def generate(gaps: Sequence[GapInput], deadlines: Mapping[str, Deadline], today: date) -> Roadmap:
    """The roadmap for one application. `deadlines` maps a deadline kind to its record; the
    application deadline dates every task, and a documents deadline, if given, the documents."""
    application, why_not = _usable_date(deadlines.get(APPLICATION), today)
    documents_kind = DOCUMENTS if DOCUMENTS in deadlines else APPLICATION
    dates = {APPLICATION: application}
    reasons = {APPLICATION: why_not}
    if documents_kind == DOCUMENTS:
        dates[DOCUMENTS], reasons[DOCUMENTS] = _usable_date(deadlines[DOCUMENTS], today)

    builder = _Builder()
    for kind, label in ((APPLICATION, "application"), (DOCUMENTS, "documents")):
        if kind in dates and dates[kind] is None:
            builder.add("verify-deadline-%s" % kind, "Verify the %s deadline" % label,
                        reasons[kind], VERIFY, 180, deadline=kind)  # fmt: skip
    for gap in gaps:
        _gap_tasks(builder, gap)
    _document_tasks(builder, gaps, documents_kind)
    builder.add(
        "submit", "Submit the application on the official website",
        "Pathly does not submit applications. Submit on the university's official channel.",
        SUBMIT, 3,
        # A separate documents deadline is its own track: the documents may follow the form.
        after=tuple(k for k, t in builder.tasks.items() if t.deadline_kind == APPLICATION),
    )  # fmt: skip

    dated = [_dated(t, dates[t.deadline_kind], today) for t in builder.tasks.values()]
    ordered = order_tasks(dated)
    check_plan(ordered, dates)
    return Roadmap(today, ordered, dates)
