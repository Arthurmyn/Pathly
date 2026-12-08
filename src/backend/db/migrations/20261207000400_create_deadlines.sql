-- migrate:up
-- A dated step of a programme's admission, with the same source and status rules as
-- requirements.
-- The operator reads against due_date: lte = by this date, gte = not before this date
-- (for example, applications open), eq = on this date (for example, an interview day).
CREATE TABLE deadlines (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    programme_id  BIGINT NOT NULL REFERENCES programmes (id) ON DELETE CASCADE,
    source_id     BIGINT NOT NULL REFERENCES sources (id) ON DELETE RESTRICT,
    kind          TEXT NOT NULL CHECK (kind IN (
                      'application', 'scholarship', 'documents', 'other')),
    label         TEXT NOT NULL CHECK (btrim(label) <> ''),
    operator      TEXT NOT NULL CHECK (operator IN ('lte', 'gte', 'eq')),
    -- NULL only while the date is Missing.
    due_date      DATE,
    pathway       TEXT NOT NULL CHECK (btrim(pathway) <> ''),
    status        TEXT NOT NULL CHECK (status IN (
                      'verified', 'unverified', 'stale', 'missing', 'conflict')),
    verified_at   DATE,
    valid_until   DATE,
    conflict_note TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT deadlines_date_missing_iff_status_missing
        CHECK ((status = 'missing') = (due_date IS NULL)),
    CONSTRAINT deadlines_verified_has_date
        CHECK (status <> 'verified' OR verified_at IS NOT NULL),
    CONSTRAINT deadlines_valid_after_verified
        CHECK (valid_until IS NULL OR verified_at IS NULL OR valid_until >= verified_at),
    CONSTRAINT deadlines_conflict_has_note
        CHECK (status <> 'conflict' OR btrim(coalesce(conflict_note, '')) <> '')
);

CREATE INDEX deadlines_programme_id_idx ON deadlines (programme_id);
CREATE INDEX deadlines_source_id_idx ON deadlines (source_id);

-- migrate:down
DROP TABLE deadlines;
