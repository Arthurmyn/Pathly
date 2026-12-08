"""Source archive (DIP-32): stored copies of the official pages and documents used as sources.

A snapshot is the content as retrieved (an HTML page, a PDF, plain text), its media type, the
retrieval time, the SHA-256 of the content and the fingerprint of its visible text
(app/domain/freshness.py). Snapshots are only added, never changed; the database checks that
the stored SHA-256 matches the stored content.

Archiving a page also records it as the source's last check (`last_hash`), so the daily job
(DIP-31) compares later versions of the page with this one. A Verified requirement points to the
snapshot it was verified against (VerificationService), and `evidence` traces it back.
"""

import hashlib
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable, Optional

import psycopg
from psycopg.rows import dict_row

from app.domain.freshness import snapshot_hash
from app.jobs.fetch import MAX_BYTES, Document, fetch_document, media_type

FetchDocument = Callable[[str], Document]

_SNAPSHOT = "id, source_id, retrieved_at, content_type, content_sha256, fingerprint, size"
_SNAPSHOT_SELECT = (
    "SELECT id, source_id, retrieved_at, content_type, content_sha256, fingerprint, "
    "octet_length(content) AS size FROM source_snapshots"
)


class SourceNotFound(LookupError):
    """No source has the given id."""


@dataclass(frozen=True)
class Snapshot:
    """A stored snapshot, without its content (see `SourceArchive.content`)."""

    id: int
    source_id: int
    retrieved_at: datetime
    content_type: str
    content_sha256: str
    fingerprint: str
    size: int


@dataclass(frozen=True)
class Evidence:
    """What a requirement was verified against."""

    requirement_id: int
    status: str
    verified_at: Optional[date]
    source_url: str
    source_tier: int
    snapshot: Snapshot


class SourceArchive:
    def __init__(self, conn: psycopg.Connection) -> None:
        self._conn = conn

    def archive(self, source_id: int, fetch: FetchDocument = fetch_document) -> Snapshot:
        """Download the source's URL now and store it. Raises FetchError if it cannot."""
        with self._conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute("SELECT url FROM sources WHERE id = %s", (source_id,)).fetchone()
        if row is None:
            raise SourceNotFound("Source %s does not exist" % source_id)
        # Downloaded outside the transaction that stores it.
        document = fetch(row["url"])
        return self.store(source_id, document.content, document.content_type)

    def store(self, source_id: int, content: bytes, content_type: str) -> Snapshot:
        """Store content the administrator already has (for example a downloaded PDF)."""
        if not content:
            raise ValueError("A snapshot needs content")
        if len(content) > MAX_BYTES:
            raise ValueError("A snapshot is limited to %d bytes" % MAX_BYTES)
        fingerprint = snapshot_hash(content)
        with self._conn.transaction(), self._conn.cursor(row_factory=dict_row) as cur:
            source = cur.execute(
                "SELECT id FROM sources WHERE id = %s FOR UPDATE", (source_id,)
            ).fetchone()
            if source is None:
                raise SourceNotFound("Source %s does not exist" % source_id)
            row = cur.execute(
                "INSERT INTO source_snapshots "
                "(source_id, content_type, content, content_sha256, fingerprint) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id, source_id, retrieved_at, "
                "content_type, content_sha256, fingerprint, octet_length(content) AS size",
                (
                    source_id,
                    media_type(content_type),
                    content,
                    hashlib.sha256(content).hexdigest(),
                    fingerprint,
                ),
            ).fetchone()
            cur.execute(
                "UPDATE sources SET last_hash = %s, last_checked_at = %s WHERE id = %s",
                (fingerprint, row["retrieved_at"], source_id),
            )
        return Snapshot(**row)

    def latest(self, source_id: int) -> Optional[Snapshot]:
        with self._conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute(
                _SNAPSHOT_SELECT + " WHERE source_id = %s "
                "ORDER BY retrieved_at DESC, id DESC LIMIT 1",
                (source_id,),
            ).fetchone()
        return Snapshot(**row) if row else None

    def content(self, snapshot_id: int) -> Optional[Document]:
        """The stored bytes and media type of a snapshot."""
        with self._conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute(
                "SELECT content, content_type FROM source_snapshots WHERE id = %s",
                (snapshot_id,),
            ).fetchone()
        return Document(bytes(row["content"]), row["content_type"]) if row else None

    def evidence(self, requirement_id: int) -> Optional[Evidence]:
        """The source and snapshot behind a requirement; None if it has no snapshot."""
        with self._conn.cursor(row_factory=dict_row) as cur:
            row = cur.execute(
                "SELECT r.id AS requirement_id, r.status, r.verified_at, s.url, s.tier, "
                "ss.id, ss.source_id, ss.retrieved_at, ss.content_type, ss.content_sha256, "
                "ss.fingerprint, octet_length(ss.content) AS size "
                "FROM requirements r "
                "JOIN source_snapshots ss ON ss.id = r.snapshot_id AND ss.source_id = r.source_id "
                "JOIN sources s ON s.id = r.source_id WHERE r.id = %s",
                (requirement_id,),
            ).fetchone()
        if row is None:
            return None
        return Evidence(
            requirement_id=row["requirement_id"],
            status=row["status"],
            verified_at=row["verified_at"],
            source_url=row["url"],
            source_tier=row["tier"],
            snapshot=Snapshot(**{k: row[k] for k in _SNAPSHOT.split(", ")}),
        )
