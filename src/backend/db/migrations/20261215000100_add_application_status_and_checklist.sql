-- migrate:up
-- DIP-42: the status of an application and the applicant's ticks on its checklist.
-- The status replaces the enrolled flag: an enrolled application keeps that fact as its status.
ALTER TABLE applications
    ADD COLUMN status TEXT NOT NULL DEFAULT 'shortlisted' CHECK (status IN (
        'shortlisted', 'preparing', 'submitted', 'accepted', 'rejected', 'withdrawn', 'enrolled')),
    ADD COLUMN status_changed_at TIMESTAMPTZ NOT NULL DEFAULT now();

UPDATE applications SET status = 'enrolled' WHERE enrolled;

ALTER TABLE applications DROP COLUMN enrolled;

-- The checklist itself is built from the programme's requirements when it is read, so it always
-- follows them; only what the applicant ticked is stored. item_key is "req-<requirement id>" or
-- "doc-<name>" for a standard document. A row means the item is done.
CREATE TABLE application_checklist_ticks (
    application_id BIGINT NOT NULL REFERENCES applications (id) ON DELETE CASCADE,
    item_key       TEXT NOT NULL CHECK (item_key ~ '^(req-[0-9]+|doc-[a-z0-9]+(-[a-z0-9]+)*)$'),
    done_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Also serves lookups by application_id (leading column).
    PRIMARY KEY (application_id, item_key)
);

-- migrate:down
DROP TABLE application_checklist_ticks;

ALTER TABLE applications ADD COLUMN enrolled BOOLEAN NOT NULL DEFAULT false;

UPDATE applications SET enrolled = (status = 'enrolled');

ALTER TABLE applications DROP COLUMN status_changed_at, DROP COLUMN status;
