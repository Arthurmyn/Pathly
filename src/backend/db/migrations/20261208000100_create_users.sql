-- migrate:up
-- An account. The MVP has two roles: applicant and administrator. Sign-in data comes with the
-- authentication task; this table only identifies the person and their role.
CREATE TABLE users (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- Stored in lower case, so the unique constraint ignores case.
    email      TEXT NOT NULL UNIQUE
               CHECK (email = lower(email) AND email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    role       TEXT NOT NULL CHECK (role IN ('applicant', 'administrator')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- migrate:down
DROP TABLE users;
