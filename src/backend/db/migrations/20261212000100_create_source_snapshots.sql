-- migrate:up
-- Archive of the pages and documents used as sources (DIP-32). A snapshot keeps the content as
-- it was retrieved (an HTML page, a PDF or plain text), the retrieval time, the SHA-256 of the
-- content and the fingerprint of its visible text that the daily job compares with the live
-- page (DIP-31). Snapshots are added, never changed. Every Verified requirement points to the
-- snapshot of its own source it was verified against.
CREATE TABLE source_snapshots (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- A source with snapshots cannot be deleted: the evidence would be lost.
    source_id      BIGINT NOT NULL REFERENCES sources (id) ON DELETE RESTRICT,
    retrieved_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    content_type   TEXT NOT NULL CHECK (content_type ~ '^[a-z]+/[a-z0-9.+-]+$'),
    content        BYTEA NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 5242880),
    -- The database recomputes the hash, so a stored hash always matches the stored content.
    content_sha256 TEXT NOT NULL CHECK (content_sha256 = encode(sha256(content), 'hex')),
    fingerprint    TEXT NOT NULL CHECK (fingerprint ~ '^[0-9a-f]{64}$'),
    -- Target of the composite foreign key from requirements.
    UNIQUE (id, source_id)
);

-- Latest snapshot of a source; the leading column also serves the foreign key.
CREATE INDEX source_snapshots_source_id_retrieved_at_idx
    ON source_snapshots (source_id, retrieved_at DESC, id DESC);

-- The latest snapshot replaces the fingerprint columns DIP-31 kept on sources.
ALTER TABLE sources
    DROP CONSTRAINT sources_snapshot_has_time,
    DROP COLUMN snapshot_hash,
    DROP COLUMN snapshot_at;

ALTER TABLE requirements
    ADD COLUMN snapshot_id BIGINT,
    -- The snapshot belongs to the requirement's own source.
    ADD CONSTRAINT requirements_snapshot_fkey
        FOREIGN KEY (snapshot_id, source_id)
        REFERENCES source_snapshots (id, source_id) ON DELETE RESTRICT,
    ADD CONSTRAINT requirements_verified_has_snapshot
        CHECK (status <> 'verified' OR snapshot_id IS NOT NULL);

CREATE INDEX requirements_snapshot_id_source_id_idx ON requirements (snapshot_id, source_id);

-- migrate:down
DROP INDEX requirements_snapshot_id_source_id_idx;
ALTER TABLE requirements
    DROP CONSTRAINT requirements_verified_has_snapshot,
    DROP CONSTRAINT requirements_snapshot_fkey,
    DROP COLUMN snapshot_id;

ALTER TABLE sources
    ADD COLUMN snapshot_hash TEXT CHECK (snapshot_hash ~ '^[0-9a-f]{64}$'),
    ADD COLUMN snapshot_at   TIMESTAMPTZ,
    ADD CONSTRAINT sources_snapshot_has_time
        CHECK ((snapshot_hash IS NULL) = (snapshot_at IS NULL));

-- Keep the change check working: the fingerprint of each source's latest snapshot.
UPDATE sources s
SET snapshot_hash = latest.fingerprint, snapshot_at = latest.retrieved_at
FROM (
    SELECT DISTINCT ON (source_id) source_id, fingerprint, retrieved_at
    FROM source_snapshots
    ORDER BY source_id, retrieved_at DESC, id DESC
) AS latest
WHERE latest.source_id = s.id;

DROP TABLE source_snapshots;
