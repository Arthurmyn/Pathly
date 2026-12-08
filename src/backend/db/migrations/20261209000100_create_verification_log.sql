-- migrate:up
-- Audit trail of status changes of requirements made by administrators (FR-07). A row is
-- written for every change; re-verifying a record (verified to verified) is a change too.
-- Rows are never updated. A requirement or an administrator with history cannot be deleted,
-- so the trail cannot be lost by a cascade.
CREATE TABLE verification_log (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    requirement_id BIGINT NOT NULL REFERENCES requirements (id) ON DELETE RESTRICT,
    admin_id       BIGINT NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    from_status    TEXT NOT NULL CHECK (from_status IN (
                       'verified', 'unverified', 'stale', 'missing', 'conflict')),
    to_status      TEXT NOT NULL CHECK (to_status IN (
                       'verified', 'unverified', 'stale', 'missing', 'conflict')),
    note           TEXT CHECK (btrim(note) <> ''),
    at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- History of one requirement in time order; the leading column also serves the foreign key.
CREATE INDEX verification_log_requirement_id_at_idx ON verification_log (requirement_id, at);
CREATE INDEX verification_log_admin_id_idx ON verification_log (admin_id);

-- migrate:down
DROP TABLE verification_log;
