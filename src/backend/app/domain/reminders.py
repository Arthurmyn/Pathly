"""Reminder rules (DIP-43). Pure Python: no database, no mail, no clock (the day is an argument).

A reminder is about one dated item, a deadline or a roadmap task, and is configured as a number
of days before its date (for example 7, 3 and 1). The rules:

- An item is reminded about only when its date is a fact: the caller passes deadlines whose record
  is Verified today, and tasks dated from such a deadline. Nothing here invents or guesses a date.
- On the day that is N days before the date, the N-day reminder is due. A job that missed some days
  still sends it, late, as long as the date has not passed; of several reached intervals only the
  smallest (the most urgent) is considered, so a late start never sends three e-mails at once.
- A reminder that was already sent (same item, date and interval) is not due again. When the date
  of the item changes, its reminders start over.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, List, Optional, Sequence, Set, Tuple

DEADLINE, TASK = "deadline", "task"


@dataclass(frozen=True)
class Item:
    kind: str  # deadline or task
    key: str  # stable name: deadline-<id> or task-<key>
    title: str
    due_date: date
    detail: Optional[str] = None  # for example the source of a deadline


@dataclass(frozen=True)
class Reminder:
    item: Item
    offset_days: int
    days_left: int


def parse_offsets(text: str) -> Tuple[int, ...]:
    """'7, 3,1' -> (1, 3, 7). Raises ValueError for an empty list, a non-number or a negative."""
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        raise ValueError("Give at least one reminder interval in days, for example 7,3,1")
    offsets = set()
    for part in parts:
        if not part.isdigit():
            raise ValueError("Reminder intervals are whole numbers of days, not %r" % part)
        offsets.add(int(part))
    return tuple(sorted(offsets))


def reached_offset(due_date: date, today: date, offsets: Iterable[int]) -> Optional[int]:
    """The smallest interval whose day has come and whose date has not passed, else None."""
    if today > due_date:
        return None
    reached = [n for n in offsets if due_date - timedelta(days=n) <= today]
    return min(reached) if reached else None


def due_reminders(
    items: Sequence[Item],
    today: date,
    offsets: Iterable[int],
    sent: Set[Tuple[str, date, int]],
) -> List[Reminder]:
    """The reminders to send today. `sent` holds (item key, due date, interval) already sent."""
    offsets = tuple(offsets)
    due = []
    for item in items:
        offset = reached_offset(item.due_date, today, offsets)
        if offset is None or (item.key, item.due_date, offset) in sent:
            continue
        due.append(Reminder(item, offset, (item.due_date - today).days))
    due.sort(key=lambda r: (r.item.due_date, r.item.kind, r.item.key))
    return due


def compose(programme: str, reminders: Sequence[Reminder]) -> Tuple[str, str]:
    """Subject and plain-text body of one e-mail about one application."""
    first = min(reminders, key=lambda r: r.days_left)
    subject = "Pathly reminder: %s (%s)" % (first.item.title, _when(first.days_left))
    lines = ["Your application: %s" % programme, ""]
    for r in reminders:
        lines.append(
            "- %s: %s, %s (%s)"
            % (
                "Deadline" if r.item.kind == DEADLINE else "Task",
                r.item.title,
                r.item.due_date.isoformat(),
                _when(r.days_left),
            )
        )
        if r.item.detail:
            lines.append("  " + r.item.detail)
    lines += [
        "",
        "Dates are shown only when they are verified. Check the official page before you act.",
        "Pathly does not submit applications for you.",
    ]
    return subject, "\n".join(lines)


def _when(days: int) -> str:
    if days == 0:
        return "today"
    return "tomorrow" if days == 1 else "in %d days" % days
