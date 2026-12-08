-- migrate:up
-- A programme the applicant has chosen to prepare for. Pathly does not submit applications;
-- this record holds the plan for one programme.
CREATE TABLE applications (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    -- A programme that applicants have chosen cannot be deleted.
    programme_id BIGINT NOT NULL REFERENCES programmes (id) ON DELETE RESTRICT,
    enrolled     BOOLEAN NOT NULL DEFAULT false,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Also serves lookups by user_id (leading column).
    UNIQUE (user_id, programme_id)
);

CREATE INDEX applications_programme_id_idx ON applications (programme_id);

-- migrate:down
DROP TABLE applications;
