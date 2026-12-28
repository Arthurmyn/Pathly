"""Read access for the public programme catalogue: filtered lists and one programme in full."""

from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional

import psycopg

from app.domain.records import DataStatus
from app.repositories.records import deadline_record, requirement_record
from app.schemas.programmes import (
    DeadlineView,
    ProgrammeWithRequirements,
    ProgrammeList,
    ProgrammeSummary,
    RequirementView,
    SourceView,
    UniversityView,
)

_PROGRAMME = (
    "p.id, p.slug, p.name, p.level, p.field, p.language, p.format, p.official_url, "
    "u.id AS university_id, u.name AS university_name, u.country, u.website_url"
)
_FROM = "FROM programmes p JOIN universities u ON u.id = p.university_id"
_ORDER = "ORDER BY u.name, p.name, p.level, p.id"
_SOURCE = "s.url, s.title, s.tier"


def _lower(values: Optional[List[str]]) -> Optional[List[str]]:
    """Filter values in lower case without blanks; None when the filter is not used."""
    cleaned = [v.strip().lower() for v in values or [] if v.strip()]
    return cleaned or None


class ProgrammeCatalogue:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def search(
        self,
        levels: Optional[List[str]],
        countries: Optional[List[str]],
        fields: Optional[List[str]],
        limit: int,
        offset: int,
        today: date,
    ) -> ProgrammeList:
        """Programmes that match every filter that is used. Inside one filter the values are
        alternatives (two countries give the programmes of either); country and field ignore
        case and surrounding spaces."""
        where = (
            "WHERE (%(levels)s::text[] IS NULL OR p.level = ANY(%(levels)s)) "
            "AND (%(countries)s::text[] IS NULL OR lower(u.country) = ANY(%(countries)s)) "
            "AND (%(fields)s::text[] IS NULL OR lower(p.field) = ANY(%(fields)s))"
        )
        params = {
            "levels": levels or None,
            "countries": _lower(countries),
            "fields": _lower(fields),
        }
        total = self._conn.execute("SELECT count(*) AS n " + _FROM + " " + where, params).fetchone()
        rows = self._conn.execute(
            "SELECT "
            + _PROGRAMME
            + " "
            + _FROM
            + " "
            + where
            + " "
            + _ORDER
            + " LIMIT %(limit)s OFFSET %(offset)s",
            dict(params, limit=limit, offset=offset),
        ).fetchall()
        ids = [row["id"] for row in rows]
        counts = self._counts(ids, today)
        deadlines = self._application_deadlines(ids, today)
        return ProgrammeList(
            total=total["n"],
            limit=limit,
            offset=offset,
            items=[
                self._summary(row, *counts.get(row["id"], (0, 0)), deadlines.get(row["id"]))
                for row in rows
            ],
        )

    def get(self, programme_id: int, today: date) -> Optional[ProgrammeWithRequirements]:
        """The programme with every requirement and deadline, each with its status today, its
        source and its verification date; None if there is no such programme."""
        row = self._conn.execute(
            "SELECT " + _PROGRAMME + " " + _FROM + " WHERE p.id = %s", (programme_id,)
        ).fetchone()
        if row is None:
            return None
        requirements = [
            self._requirement_view(r, today)
            for r in self._conn.execute(
                "SELECT r.*, " + _SOURCE + " FROM requirements r "
                "JOIN sources s ON s.id = r.source_id WHERE r.programme_id = %s "
                "ORDER BY r.pathway, r.id",
                (programme_id,),
            ).fetchall()
        ]
        deadlines = [
            self._deadline_view(d, today)
            for d in self._conn.execute(
                "SELECT d.*, " + _SOURCE + " FROM deadlines d "
                "JOIN sources s ON s.id = d.source_id WHERE d.programme_id = %s "
                "ORDER BY d.pathway, d.id",
                (programme_id,),
            ).fetchall()
        ]
        verified = sum(1 for r in requirements if r.status == DataStatus.VERIFIED.value)
        application = next((d for d in deadlines if d.kind == "application"), None)
        summary = self._summary(row, len(requirements), verified, application)
        return ProgrammeWithRequirements(
            **summary.model_dump(), requirements=requirements, deadlines=deadlines
        )

    # --- helpers ----------------------------------------------------------------------------------

    def _counts(self, programme_ids: List[int], today: date) -> Dict[int, tuple]:
        """(requirements, verified requirements today) per programme, by the domain rules."""
        if not programme_ids:
            return {}
        rows = self._conn.execute(
            "SELECT r.*, " + _SOURCE + " FROM requirements r "
            "JOIN sources s ON s.id = r.source_id WHERE r.programme_id = ANY(%s)",
            (programme_ids,),
        ).fetchall()
        total: Dict[int, int] = defaultdict(int)
        verified: Dict[int, int] = defaultdict(int)
        for r in rows:
            total[r["programme_id"]] += 1
            if requirement_record(r).is_usable(today):
                verified[r["programme_id"]] += 1
        return {pid: (total[pid], verified[pid]) for pid in programme_ids}

    def _application_deadlines(
        self, programme_ids: List[int], today: date
    ) -> Dict[int, DeadlineView]:
        """The first application deadline of each programme, with its status today."""
        if not programme_ids:
            return {}
        rows = self._conn.execute(
            "SELECT d.*, " + _SOURCE + " FROM deadlines d "
            "JOIN sources s ON s.id = d.source_id "
            "WHERE d.programme_id = ANY(%s) AND d.kind = 'application' "
            "ORDER BY d.programme_id, d.pathway, d.id",
            (programme_ids,),
        ).fetchall()
        found: Dict[int, DeadlineView] = {}
        for r in rows:
            found.setdefault(r["programme_id"], self._deadline_view(r, today))
        return found

    @staticmethod
    def _summary(
        row: dict, total: int, verified: int, deadline: Optional[DeadlineView] = None
    ) -> ProgrammeSummary:
        return ProgrammeSummary(
            id=row["id"],
            slug=row["slug"],
            name=row["name"],
            level=row["level"],
            field=row["field"],
            language=row["language"],
            format=row["format"],
            official_url=row["official_url"],
            university=UniversityView(
                id=row["university_id"],
                name=row["university_name"],
                country=row["country"],
                website_url=row["website_url"],
            ),
            requirements_total=total,
            requirements_verified=verified,
            application_deadline=deadline,
        )

    @staticmethod
    def _requirement_view(row: dict, today: date) -> RequirementView:
        return RequirementView(
            id=row["id"],
            kind=row["kind"],
            label=row["label"],
            operator=row["operator"],
            value=row["value"],
            test=row["test"],
            section_min=row["section_min"],
            unit=row["unit"],
            pathway=row["pathway"],
            status=requirement_record(row).effective_status(today).value,
            verified_at=row["verified_at"],
            valid_until=row["valid_until"],
            conflict_note=row["conflict_note"],
            source=SourceView(url=row["url"], title=row["title"], tier=row["tier"]),
        )

    @staticmethod
    def _deadline_view(row: dict, today: date) -> DeadlineView:
        return DeadlineView(
            id=row["id"],
            kind=row["kind"],
            label=row["label"],
            operator=row["operator"],
            due_date=row["due_date"],
            pathway=row["pathway"],
            status=deadline_record(row).effective_status(today).value,
            verified_at=row["verified_at"],
            valid_until=row["valid_until"],
            conflict_note=row["conflict_note"],
            source=SourceView(url=row["url"], title=row["title"], tier=row["tier"]),
        )
