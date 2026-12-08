"""When a Verified record stops being valid, and how a source page is fingerprinted (DIP-31).

Plain Python, no database and no network.

Expiry: `valid_until` is the last valid day. When a Verified record has none, the default is
- a requirement: `verified_at` plus DEFAULT_VALIDITY_DAYS (180), the same default the
  verification service writes;
- a deadline: the end of its admission cycle. A cycle runs from 1 September to 31 August, so a
  deadline on 15 January 2027 or on 1 October 2026 is valid until 31 August 2027.
A record is expired on `today` when that last valid day is before `today`.

Fingerprint: the SHA-256 of the page's visible text (scripts, styles and tags removed, whitespace
collapsed), so markup changes and whitespace alone do not count as a change of content.
"""

import hashlib
import html
import re
from datetime import date, timedelta
from typing import Optional

from app.domain.verification import DEFAULT_VALIDITY_DAYS

CYCLE_END_MONTH = 8
CYCLE_END_DAY = 31

_HIDDEN = re.compile(r"<(script|style|noscript)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


def admission_cycle_end(day: date) -> date:
    """31 August that closes the admission cycle `day` falls in."""
    year = day.year + 1 if day.month > CYCLE_END_MONTH else day.year
    return date(year, CYCLE_END_MONTH, CYCLE_END_DAY)


def requirement_valid_until(
    verified_at: Optional[date], valid_until: Optional[date]
) -> Optional[date]:
    if valid_until is not None:
        return valid_until
    if verified_at is not None:
        return verified_at + timedelta(days=DEFAULT_VALIDITY_DAYS)
    return None


def deadline_valid_until(due_date: Optional[date], valid_until: Optional[date]) -> Optional[date]:
    if valid_until is not None:
        return valid_until
    if due_date is not None:
        return admission_cycle_end(due_date)
    return None


def is_expired(last_valid_day: Optional[date], today: date) -> bool:
    """True when the last valid day is known and already behind `today`."""
    return last_valid_day is not None and last_valid_day < today


def page_text(content: bytes) -> str:
    """The visible text of an HTML page (or the text of a plain document)."""
    text = content.decode("utf-8", errors="replace")
    text = _COMMENT.sub(" ", _HIDDEN.sub(" ", text))
    text = html.unescape(_TAG.sub(" ", text))
    return _SPACE.sub(" ", text).strip()


def snapshot_hash(content: bytes) -> str:
    """SHA-256 (hex) of the page's visible text."""
    return hashlib.sha256(page_text(content).encode("utf-8")).hexdigest()
