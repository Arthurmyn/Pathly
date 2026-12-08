-- migrate:up
-- The latest outcome of one requirement for one application (FR-08), as the deterministic rules
-- computed it on evaluated_on. A new evaluation replaces the row. The record status is the
-- effective status on that date: a record that is not Verified can only give Unknown.
CREATE TABLE eligibility_results (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id BIGINT NOT NULL REFERENCES applications (id) ON DELETE CASCADE,
    requirement_id BIGINT NOT NULL REFERENCES requirements (id) ON DELETE CASCADE,
    outcome        TEXT NOT NULL CHECK (outcome IN ('met', 'not_met', 'pending', 'unknown')),
    status         TEXT NOT NULL CHECK (status IN (
                       'verified', 'unverified', 'stale', 'missing', 'conflict')),
    explanation    TEXT NOT NULL CHECK (btrim(explanation) <> ''),
    evaluated_on   DATE NOT NULL,
    CONSTRAINT eligibility_results_unverified_is_unknown
        CHECK (status = 'verified' OR outcome = 'unknown'),
    -- Also serves lookups by application_id (leading column).
    UNIQUE (application_id, requirement_id)
);

CREATE INDEX eligibility_results_requirement_id_idx ON eligibility_results (requirement_id);

-- migrate:down
DROP TABLE eligibility_results;
