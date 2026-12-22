-- migrate:up
-- DIP-43: one row per e-mail reminder that was sent, so a daily job never sends the same one
-- twice. subject_key names what the reminder is about: "deadline-<id>" or "task-<roadmap task
-- key>" (task ids change with every roadmap version, keys do not). due_date and offset_days are
-- part of the identity: when a date moves, the reminders for the new date are sent again.
CREATE TABLE reminders (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id BIGINT NOT NULL REFERENCES applications (id) ON DELETE CASCADE,
    kind           TEXT NOT NULL CHECK (kind IN ('deadline', 'task')),
    subject_key    TEXT NOT NULL CHECK (btrim(subject_key) <> ''),
    due_date       DATE NOT NULL,
    -- Days before due_date the reminder was configured for (0 = on the day).
    offset_days    INTEGER NOT NULL CHECK (offset_days >= 0),
    sent_on        DATE NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Also serves lookups by application_id (leading column).
    UNIQUE (application_id, subject_key, due_date, offset_days)
);

-- migrate:down
DROP TABLE reminders;
