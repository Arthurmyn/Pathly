-- migrate:up
-- One admission requirement of a programme, for one pathway. Every requirement names its source
-- and carries a status (proposal 6.3, FR-07). The applicant meets it when
-- "<applicant value> <operator> <value>" holds: gte/lte compare numbers, eq compares one value,
-- in checks membership in a list.
CREATE TABLE requirements (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    programme_id  BIGINT NOT NULL REFERENCES programmes (id) ON DELETE CASCADE,
    -- A source in use cannot be deleted: the record would lose its evidence.
    source_id     BIGINT NOT NULL REFERENCES sources (id) ON DELETE RESTRICT,
    kind          TEXT NOT NULL CHECK (kind IN (
                      'degree_required', 'gpa_min', 'language_min',
                      'exam_required', 'work_experience_min', 'documents_ready')),
    label         TEXT NOT NULL CHECK (btrim(label) <> ''),
    operator      TEXT NOT NULL CHECK (operator IN ('gte', 'lte', 'eq', 'in')),
    -- NULL only while the value is Missing.
    value         JSONB,
    -- Language test the requirement names; section_min is the IELTS minimum for each section.
    test          TEXT CHECK (test IN ('ielts', 'toefl')),
    section_min   NUMERIC(2, 1) CHECK (section_min BETWEEN 0 AND 9),
    unit          TEXT,
    pathway       TEXT NOT NULL CHECK (btrim(pathway) <> ''),
    status        TEXT NOT NULL CHECK (status IN (
                      'verified', 'unverified', 'stale', 'missing', 'conflict')),
    verified_at   DATE,
    valid_until   DATE,
    conflict_note TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- CASE fixes the evaluation order, so the type test runs before the comparison.
    CONSTRAINT requirements_value_matches_operator CHECK (
        CASE
            WHEN value IS NULL THEN true
            WHEN operator IN ('gte', 'lte') THEN jsonb_typeof(value) = 'number'
            WHEN operator = 'in' THEN jsonb_typeof(value) = 'array' AND value <> '[]'::jsonb
            ELSE jsonb_typeof(value) IN ('string', 'number', 'boolean')
        END),
    CONSTRAINT requirements_value_missing_iff_status_missing
        CHECK ((status = 'missing') = (value IS NULL)),
    CONSTRAINT requirements_verified_has_date
        CHECK (status <> 'verified' OR verified_at IS NOT NULL),
    CONSTRAINT requirements_valid_after_verified
        CHECK (valid_until IS NULL OR verified_at IS NULL OR valid_until >= verified_at),
    CONSTRAINT requirements_conflict_has_note
        CHECK (status <> 'conflict' OR btrim(coalesce(conflict_note, '')) <> ''),
    CONSTRAINT requirements_language_names_test
        CHECK (kind <> 'language_min' OR test IS NOT NULL),
    CONSTRAINT requirements_section_min_is_ielts
        CHECK (section_min IS NULL OR test = 'ielts')
);

CREATE INDEX requirements_programme_id_idx ON requirements (programme_id);
CREATE INDEX requirements_source_id_idx ON requirements (source_id);

-- migrate:down
DROP TABLE requirements;
