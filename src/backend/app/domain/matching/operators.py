"""The comparison operators of the matching engine. Pure functions, no profile or record here.

`apply(operator, actual, expected)` answers whether the applicant's value `actual` satisfies the
requirement's `expected` value:

| Operator | Plain words | Meaning |
|---|---|---|
| `gte` | at least | `actual >= expected` (numbers or dates) |
| `lte` | at most | `actual <= expected` (numbers or dates) |
| `eq` | equals | `actual == expected`; text ignores case and surrounding spaces |
| `in` | one of | `actual` is one of the list `expected` |
| `exists` | is present | `actual` is not empty; `expected` is not read |
| `before` | before a date | the date `actual` is strictly earlier than the date `expected` |

When `actual` is a collection (the exams an applicant has), `eq` means "contains `expected`"
and `in` means "contains any of the list `expected`".
Values that cannot be compared (text against a number, `before` on numbers) raise OperatorError;
the engine turns that into an Unknown result and never guesses.
"""

import math
from datetime import date
from enum import Enum
from typing import Any

_TOLERANCE = 1e-9


class OperatorError(ValueError):
    """The two values cannot be compared with this operator."""


class Operator(str, Enum):
    GTE = "gte"
    LTE = "lte"
    EQ = "eq"
    IN = "in"
    EXISTS = "exists"
    BEFORE = "before"

    @classmethod
    def parse(cls, name: Any) -> "Operator":
        try:
            return cls(name)
        except ValueError:
            raise OperatorError("Unknown operator: %r" % (name,)) from None

    @property
    def phrase(self) -> str:
        """How the operator reads in an explanation: "is at least 3"."""
        return _PHRASES[self]


_PHRASES = {
    Operator.GTE: "at least",
    Operator.LTE: "at most",
    Operator.EQ: "equal to",
    Operator.IN: "one of",
    Operator.EXISTS: "present",
    Operator.BEFORE: "before",
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_collection(value: Any) -> bool:
    return isinstance(value, (list, tuple, set, frozenset))


def _is_date(value: Any) -> bool:
    return isinstance(value, date)  # datetime is a date too, and compares with datetime only


def _text(value: Any) -> str:
    return value.strip().lower() if isinstance(value, str) else value


def _equal(actual: Any, expected: Any) -> bool:
    if _is_number(actual) and _is_number(expected):
        return math.isclose(actual, expected, rel_tol=0, abs_tol=_TOLERANCE)
    if isinstance(actual, str) and isinstance(expected, str):
        return _text(actual) == _text(expected)
    if isinstance(actual, bool) or isinstance(expected, bool):
        if isinstance(actual, bool) and isinstance(expected, bool):
            return actual == expected
        raise OperatorError("A yes/no value can only be compared with a yes/no value")
    if _is_date(actual) and _is_date(expected):
        return actual == expected
    raise OperatorError(
        "Cannot compare %s with %s" % (type(actual).__name__, type(expected).__name__)
    )


def _order(actual: Any, expected: Any) -> int:
    """-1, 0 or 1; only numbers with numbers and dates with dates."""
    if _is_number(actual) and _is_number(expected):
        if math.isclose(actual, expected, rel_tol=0, abs_tol=_TOLERANCE):
            return 0
        return -1 if actual < expected else 1
    if _is_date(actual) and _is_date(expected):
        return (actual > expected) - (actual < expected)
    raise OperatorError("Cannot order %s and %s" % (type(actual).__name__, type(expected).__name__))


def is_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if _is_collection(value):
        return len(value) > 0
    return True


def apply(operator: Operator, actual: Any, expected: Any = None) -> bool:
    """True when `actual` satisfies `operator` against `expected` (see the module docstring)."""
    operator = Operator.parse(operator)
    if operator is Operator.EXISTS:
        return is_present(actual)
    if actual is None:
        raise OperatorError("There is no value to compare")
    if _is_collection(actual):
        return _apply_to_collection(operator, actual, expected)
    if operator is Operator.EQ:
        return _equal(actual, expected)
    if operator is Operator.IN:
        if not _is_collection(expected):
            raise OperatorError("'in' needs a list of values")
        return any(_equal_or_false(actual, item) for item in expected)
    if operator is Operator.GTE:
        return _order(actual, expected) >= 0
    if operator is Operator.LTE:
        return _order(actual, expected) <= 0
    # BEFORE
    if not (_is_date(actual) and _is_date(expected)):
        raise OperatorError("'before' compares two dates")
    return _order(actual, expected) < 0


def _equal_or_false(actual: Any, expected: Any) -> bool:
    """Membership test: an item of another type is simply not a match."""
    try:
        return _equal(actual, expected)
    except OperatorError:
        return False


def _apply_to_collection(operator: Operator, actual: Any, expected: Any) -> bool:
    if operator is Operator.EQ:
        return any(_equal_or_false(item, expected) for item in actual)
    if operator is Operator.IN:
        if not _is_collection(expected):
            raise OperatorError("'in' needs a list of values")
        return any(_equal_or_false(item, wanted) for item in actual for wanted in expected)
    raise OperatorError("'%s' cannot be applied to a collection" % operator.value)
