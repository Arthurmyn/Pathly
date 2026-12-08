-- migrate:up
-- The current roadmap of an application (FR-09). Regenerating it replaces the roadmap and its
-- tasks. deadline_id is the verified deadline the task dates count back from; it is NULL when
-- the deadline is not Verified, and then no task has a date.
CREATE TABLE roadmaps (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id BIGINT NOT NULL UNIQUE REFERENCES applications (id) ON DELETE CASCADE,
    deadline_id    BIGINT REFERENCES deadlines (id) ON DELETE SET NULL,
    generated_on   DATE NOT NULL
);

CREATE INDEX roadmaps_deadline_id_idx ON roadmaps (deadline_id);

-- migrate:down
DROP TABLE roadmaps;
