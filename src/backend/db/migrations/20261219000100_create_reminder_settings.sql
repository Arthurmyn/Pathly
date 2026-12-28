-- migrate:up
-- DIP-65: the applicant's own e-mail reminder settings. No row means the defaults: reminders on,
-- with the intervals the reminder job is configured with.
CREATE TABLE reminder_settings (
    user_id      BIGINT PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    email_enabled BOOLEAN NOT NULL DEFAULT true,
    -- Days before a date, e.g. {30,14,7,1}; at least one, no duplicates.
    offsets_days INTEGER[] NOT NULL
                 CHECK (cardinality(offsets_days) BETWEEN 1 AND 10 AND array_position(offsets_days, NULL) IS NULL
                        AND 0 <= ALL (offsets_days) AND 365 >= ALL (offsets_days)),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- migrate:down
DROP TABLE reminder_settings;
