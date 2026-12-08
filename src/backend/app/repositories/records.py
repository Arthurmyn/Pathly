"""Domain records built from database rows, so every reader applies the same status rules."""

from typing import Any, Mapping

from app.domain.records import Deadline, Requirement, Source


def _source(row: Mapping[str, Any]) -> Source:
    return Source(row["url"], row["title"], row["tier"])


def requirement_record(row: Mapping[str, Any]) -> Requirement:
    """`row` has the requirement's columns and its source's `url`, `title` and `tier`."""
    return Requirement(
        kind=row["kind"],
        label=row["label"],
        operator=row["operator"],
        value=row["value"],
        pathway=row["pathway"],
        status=row["status"],
        source=_source(row),
        verified_at=row["verified_at"],
        valid_until=row["valid_until"],
        conflict_note=row["conflict_note"],
        test=row["test"],
        section_min=row["section_min"],
        unit=row["unit"],
    )


def deadline_record(row: Mapping[str, Any]) -> Deadline:
    """`row` has the deadline's columns and its source's `url`, `title` and `tier`."""
    return Deadline(
        kind=row["kind"],
        label=row["label"],
        operator=row["operator"],
        due_date=row["due_date"],
        pathway=row["pathway"],
        status=row["status"],
        source=_source(row),
        verified_at=row["verified_at"],
        valid_until=row["valid_until"],
        conflict_note=row["conflict_note"],
    )
