-- migrate:up
-- Source change detection and automatic expiry (DIP-31).
-- sources.snapshot_hash is the SHA-256 of the archived snapshot of the page (its normalised
-- text) taken when a record was verified against it; last_hash is what the scheduled job saw on
-- its last check. A record whose source changed since the snapshot gets source_changed_at, the
-- flag an administrator clears by reviewing the record.
ALTER TABLE sources
    ADD COLUMN snapshot_hash   TEXT CHECK (snapshot_hash ~ '^[0-9a-f]{64}$'),
    ADD COLUMN snapshot_at     TIMESTAMPTZ,
    ADD COLUMN last_hash       TEXT CHECK (last_hash ~ '^[0-9a-f]{64}$'),
    ADD COLUMN last_checked_at TIMESTAMPTZ,
    ADD CONSTRAINT sources_snapshot_has_time CHECK ((snapshot_hash IS NULL) = (snapshot_at IS NULL)),
    ADD CONSTRAINT sources_check_has_time CHECK ((last_hash IS NULL) = (last_checked_at IS NULL));

ALTER TABLE requirements ADD COLUMN source_changed_at TIMESTAMPTZ;
ALTER TABLE deadlines ADD COLUMN source_changed_at TIMESTAMPTZ;

-- The scheduled job changes statuses without an administrator. Such rows have actor 'system'
-- and no admin_id; every other row names its administrator.
ALTER TABLE verification_log
    ALTER COLUMN admin_id DROP NOT NULL,
    ADD COLUMN actor TEXT NOT NULL DEFAULT 'administrator'
        CHECK (actor IN ('administrator', 'system')),
    ADD CONSTRAINT verification_log_actor_matches_admin
        CHECK ((actor = 'system') = (admin_id IS NULL));

-- migrate:down
-- System rows have no administrator and cannot be kept once admin_id is NOT NULL again.
DELETE FROM verification_log WHERE actor = 'system';
ALTER TABLE verification_log
    DROP CONSTRAINT verification_log_actor_matches_admin,
    DROP COLUMN actor,
    ALTER COLUMN admin_id SET NOT NULL;

ALTER TABLE deadlines DROP COLUMN source_changed_at;
ALTER TABLE requirements DROP COLUMN source_changed_at;

ALTER TABLE sources
    DROP CONSTRAINT sources_check_has_time,
    DROP CONSTRAINT sources_snapshot_has_time,
    DROP COLUMN last_checked_at,
    DROP COLUMN last_hash,
    DROP COLUMN snapshot_at,
    DROP COLUMN snapshot_hash;
