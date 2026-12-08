"""Administrator's catalogue: universities, sources, programmes, requirements and deadlines.

Plain SQL on psycopg, no ORM. Every method works on the connection's current transaction; the
router wraps each write in its own savepoint and turns database errors into HTTP answers.

Status of a requirement or deadline (see app/domain/verification.py):
- A new record is Unverified when it has a value (or date) and Missing when it has none. It is
  never Verified on creation: that needs a Tier 1 source and an archived snapshot, so it goes
  through PATCH /admin/requirements/{id}/status.
- Editing what a record says (value, operator, kind, test, section minimum, source) takes away
  what was checked: the record goes back to Unverified, or to Missing when the value is removed.
  The move must be an allowed transition, so a Verified record cannot lose its value directly.
  For a requirement the move is written to verification_log, like any other status change.
- Editing only the label, pathway or unit changes no status.
"""

from decimal import Decimal
from typing import Any, Dict, List, Optional

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from app.domain.records import DataStatus
from app.domain.verification import check_transition


_RETURN = {
    "universities": "id, name, country, website_url",
    "sources": "id, url, title, tier",
    "programmes": "id, university_id, slug, name, level, field, language, format, official_url",
    "requirements": "id, programme_id, source_id, kind, label, operator, value, test, "
    "section_min, unit, pathway, status, verified_at, valid_until, conflict_note",
    "deadlines": "id, programme_id, source_id, kind, label, operator, due_date, pathway, "
    "status, verified_at, valid_until, conflict_note",
}
# What a record says; changing one of these takes away its verification.
_REQUIREMENT_CONTENT = ("source_id", "kind", "operator", "value", "test", "section_min")
_DEADLINE_CONTENT = ("source_id", "kind", "operator", "due_date")


class NotFound(LookupError):
    """The record does not exist."""


class InUse(RuntimeError):
    """The record cannot be changed because other records depend on it."""


def _adapt(table: str, values: Dict[str, Any]) -> Dict[str, Any]:
    if table == "requirements" and values.get("value") is not None:
        values = dict(values, value=Jsonb(values["value"]))
    return values


class CatalogueService:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    # --- generic helpers --------------------------------------------------------------------------

    def _insert(self, table: str, values: Dict[str, Any]) -> dict:
        values = _adapt(table, values)
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING {}").format(
            sql.Identifier(table),
            sql.SQL(", ").join(sql.Identifier(c) for c in values),
            sql.SQL(", ").join(sql.Placeholder() for _ in values),
            sql.SQL(_RETURN[table]),
        )
        return self._conn.execute(query, list(values.values())).fetchone()

    def _update(self, table: str, row_id: int, values: Dict[str, Any]) -> dict:
        values = _adapt(table, values)
        query = sql.SQL("UPDATE {} SET {} WHERE id = %s RETURNING {}").format(
            sql.Identifier(table),
            sql.SQL(", ").join(
                sql.SQL("{} = {}").format(sql.Identifier(c), sql.Placeholder()) for c in values
            ),
            sql.SQL(_RETURN[table]),
        )
        return self._conn.execute(query, list(values.values()) + [row_id]).fetchone()

    def _get(self, table: str, row_id: int) -> dict:
        row = self._conn.execute(
            sql.SQL("SELECT {} FROM {} WHERE id = %s").format(
                sql.SQL(_RETURN[table]), sql.Identifier(table)
            ),
            (row_id,),
        ).fetchone()
        if row is None:
            raise NotFound("%s %s does not exist" % (table, row_id))
        return row

    def _list(self, table: str, order: str, limit: int, offset: int, where=None, params=()):
        query = sql.SQL("SELECT {} FROM {}{} ORDER BY {} LIMIT %s OFFSET %s").format(
            sql.SQL(_RETURN[table]),
            sql.Identifier(table),
            sql.SQL(" WHERE " + where if where else ""),
            sql.SQL(order),
        )
        return self._conn.execute(query, list(params) + [limit, offset]).fetchall()

    def _delete(self, table: str, row_id: int) -> None:
        deleted = self._conn.execute(
            sql.SQL("DELETE FROM {} WHERE id = %s").format(sql.Identifier(table)), (row_id,)
        )
        if deleted.rowcount == 0:
            raise NotFound("%s %s does not exist" % (table, row_id))

    # --- universities -----------------------------------------------------------------------------

    def create_university(self, values: Dict[str, Any]) -> dict:
        return self._insert("universities", values)

    def get_university(self, university_id: int) -> dict:
        return self._get("universities", university_id)

    def list_universities(self, limit: int, offset: int) -> List[dict]:
        return self._list("universities", "name, country, id", limit, offset)

    def update_university(self, university_id: int, values: Dict[str, Any]) -> dict:
        self._get("universities", university_id)
        return self._update("universities", university_id, values)

    def delete_university(self, university_id: int) -> None:
        self._delete("universities", university_id)

    # --- sources ----------------------------------------------------------------------------------

    def create_source(self, values: Dict[str, Any]) -> dict:
        return self._insert("sources", values)

    def get_source(self, source_id: int) -> dict:
        return self._get("sources", source_id)

    def list_sources(self, limit: int, offset: int) -> List[dict]:
        return self._list("sources", "title, id", limit, offset)

    def update_source(self, source_id: int, values: Dict[str, Any]) -> dict:
        """The title can always change. The URL and the tier say what the source is, so they can
        change only while nothing relies on the source: no record, no snapshot, no passage."""
        current = self._get("sources", source_id)
        changed = {k: v for k, v in values.items() if current[k] != v}
        if set(changed) & {"url", "tier"} and self._source_in_use(source_id):
            raise InUse(
                "The source is used by records or has snapshots, so its URL and tier cannot "
                "change; add a new source instead"
            )
        return self._update("sources", source_id, changed) if changed else current

    def delete_source(self, source_id: int) -> None:
        self._delete("sources", source_id)

    def _source_in_use(self, source_id: int) -> bool:
        return self._conn.execute(
            "SELECT EXISTS (SELECT 1 FROM requirements WHERE source_id = %(s)s) "
            "OR EXISTS (SELECT 1 FROM deadlines WHERE source_id = %(s)s) "
            "OR EXISTS (SELECT 1 FROM source_snapshots WHERE source_id = %(s)s) "
            "OR EXISTS (SELECT 1 FROM knowledge_chunks WHERE source_id = %(s)s) AS used",
            {"s": source_id},
        ).fetchone()["used"]

    # --- programmes -------------------------------------------------------------------------------

    def create_programme(self, values: Dict[str, Any]) -> dict:
        return self._insert("programmes", values)

    def get_programme(self, programme_id: int) -> dict:
        return self._get("programmes", programme_id)

    def programme_detail(self, programme_id: int) -> dict:
        programme = self._get("programmes", programme_id)
        children = {}
        for table in ("requirements", "deadlines"):
            children[table] = self._list(
                table, "id", 1000, 0, where="programme_id = %s", params=(programme_id,)
            )
        return dict(programme, **children)

    def list_programmes(self, limit: int, offset: int, university_id: Optional[int]) -> List[dict]:
        if university_id is None:
            return self._list("programmes", "name, level, id", limit, offset)
        return self._list(
            "programmes",
            "name, level, id",
            limit,
            offset,
            where="university_id = %s",
            params=(university_id,),
        )

    def update_programme(self, programme_id: int, values: Dict[str, Any]) -> dict:
        self._get("programmes", programme_id)
        return self._update("programmes", programme_id, values)

    def delete_programme(self, programme_id: int) -> None:
        """Also deletes the programme's requirements and deadlines (the database cascades)."""
        self._delete("programmes", programme_id)

    # --- requirements -----------------------------------------------------------------------------

    def create_requirement(self, programme_id: int, values: Dict[str, Any]) -> dict:
        self._get("programmes", programme_id)
        status = DataStatus.MISSING if values.get("value") is None else DataStatus.UNVERIFIED
        return self._insert(
            "requirements", dict(values, programme_id=programme_id, status=status.value)
        )

    def get_requirement(self, requirement_id: int) -> dict:
        return self._get("requirements", requirement_id)

    def update_requirement(
        self, requirement_id: int, values: Dict[str, Any], admin_id: int
    ) -> dict:
        """Apply `values` (already validated as a whole). See the module docstring for status."""
        current = self._lock("requirements", requirement_id)
        changed = {k: v for k, v in values.items() if not _same(current[k], v)}
        if not changed:
            return self._get("requirements", requirement_id)
        edited = [c for c in _REQUIREMENT_CONTENT if c in changed]
        new_value = changed.get("value", current["value"])
        reset = self._reset_for_edit(current, new_value, edited)
        if reset:
            changed.update(reset["columns"])
        row = self._update("requirements", requirement_id, changed)
        if reset and reset["log"]:
            self._conn.execute(
                "INSERT INTO verification_log "
                "(requirement_id, admin_id, from_status, to_status, note) "
                "VALUES (%s, %s, %s, %s, %s)",
                (requirement_id, admin_id, current["status"], row["status"], reset["note"]),
            )
        return row

    def delete_requirement(self, requirement_id: int) -> None:
        """Refused (InUse by the foreign key) once the requirement has verification history."""
        self._delete("requirements", requirement_id)

    # --- deadlines --------------------------------------------------------------------------------

    def create_deadline(self, programme_id: int, values: Dict[str, Any]) -> dict:
        self._get("programmes", programme_id)
        status = DataStatus.MISSING if values.get("due_date") is None else DataStatus.UNVERIFIED
        return self._insert(
            "deadlines", dict(values, programme_id=programme_id, status=status.value)
        )

    def get_deadline(self, deadline_id: int) -> dict:
        return self._get("deadlines", deadline_id)

    def update_deadline(self, deadline_id: int, values: Dict[str, Any]) -> dict:
        """Like update_requirement. The log has no place for deadlines yet, so none is written."""
        current = self._lock("deadlines", deadline_id)
        changed = {k: v for k, v in values.items() if not _same(current[k], v)}
        if not changed:
            return self._get("deadlines", deadline_id)
        edited = [c for c in _DEADLINE_CONTENT if c in changed]
        new_date = changed.get("due_date", current["due_date"])
        reset = self._reset_for_edit(current, new_date, edited)
        if reset:
            changed.update(reset["columns"])
        return self._update("deadlines", deadline_id, changed)

    def delete_deadline(self, deadline_id: int) -> None:
        self._delete("deadlines", deadline_id)

    # --- shared by requirements and deadlines -----------------------------------------------------

    def _lock(self, table: str, row_id: int) -> dict:
        row = self._conn.execute(
            sql.SQL("SELECT * FROM {} WHERE id = %s FOR UPDATE").format(sql.Identifier(table)),
            (row_id,),
        ).fetchone()
        if row is None:
            raise NotFound("%s %s does not exist" % (table, row_id))
        return row

    @staticmethod
    def _reset_for_edit(current: dict, new_value: Any, edited: List[str]):
        """The columns that take away the verification after an edit of the content, or None.

        Raises TransitionError when the status cannot move (for example Verified to Missing).
        """
        if not edited:
            return None
        now = DataStatus(current["status"])
        target = DataStatus.MISSING if new_value is None else DataStatus.UNVERIFIED
        if target is now:
            return None  # Unverified stays Unverified, Missing stays Missing
        check_transition(now, target, None, new_value is not None)
        columns = {
            "status": target.value,
            "verified_at": None,
            "valid_until": None,
            "conflict_note": None,
            "source_changed_at": None,
        }
        if "snapshot_id" in current:
            columns["snapshot_id"] = None
        return {
            "columns": columns,
            "log": True,
            "note": "Edited %s; the earlier verification no longer applies" % ", ".join(edited),
        }


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def _same(stored: Any, new: Any) -> bool:
    """True when writing `new` would not change `stored` (3 and 3.0 are the same number)."""
    if _is_number(stored) and _is_number(new):
        return float(stored) == float(new)
    return type(stored) is type(new) and stored == new
