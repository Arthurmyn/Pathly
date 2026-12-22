-- migrate:up
-- DIP-44: chunks built from Verified requirements and deadlines. A built chunk names the record it
-- was made from (requirement_id or deadline_id), the day it was verified and the last day it is
-- valid, next to the source it already has. Retrieval re-checks the live record, so these columns
-- only narrow the search; they are never the last word on whether a chunk may be used.

-- Target of the composite foreign key below: a chunk's deadline belongs to its programme.
ALTER TABLE deadlines
    ADD CONSTRAINT deadlines_id_programme_id_key UNIQUE (id, programme_id);

ALTER TABLE knowledge_chunks
    ADD COLUMN deadline_id BIGINT,
    ADD COLUMN verified_at DATE,
    ADD COLUMN valid_until DATE,
    -- true for chunks the builder owns (it may rewrite or delete them); false for hand-made ones.
    ADD COLUMN built BOOLEAN NOT NULL DEFAULT false,
    ADD CONSTRAINT knowledge_chunks_one_record
        CHECK (requirement_id IS NULL OR deadline_id IS NULL),
    ADD CONSTRAINT knowledge_chunks_deadline_has_programme
        CHECK (deadline_id IS NULL OR programme_id IS NOT NULL),
    ADD CONSTRAINT knowledge_chunks_built_has_date
        CHECK (NOT built OR verified_at IS NOT NULL),
    ADD CONSTRAINT knowledge_chunks_valid_after_verified
        CHECK (valid_until IS NULL OR verified_at IS NULL OR valid_until >= verified_at),
    -- Deleting the deadline keeps the row and clears only the link; the builder removes it.
    ADD CONSTRAINT knowledge_chunks_deadline_fkey
        FOREIGN KEY (deadline_id, programme_id)
        REFERENCES deadlines (id, programme_id) ON DELETE SET NULL (deadline_id);

CREATE INDEX knowledge_chunks_deadline_id_programme_id_idx
    ON knowledge_chunks (deadline_id, programme_id);

-- One built chunk per record.
CREATE UNIQUE INDEX knowledge_chunks_built_requirement_idx
    ON knowledge_chunks (requirement_id) WHERE built AND requirement_id IS NOT NULL;
CREATE UNIQUE INDEX knowledge_chunks_built_deadline_idx
    ON knowledge_chunks (deadline_id) WHERE built AND deadline_id IS NOT NULL;

-- migrate:down
DROP INDEX knowledge_chunks_built_deadline_idx;
DROP INDEX knowledge_chunks_built_requirement_idx;
DROP INDEX knowledge_chunks_deadline_id_programme_id_idx;
DELETE FROM knowledge_chunks WHERE built;
ALTER TABLE knowledge_chunks
    DROP CONSTRAINT knowledge_chunks_deadline_fkey,
    DROP CONSTRAINT knowledge_chunks_valid_after_verified,
    DROP CONSTRAINT knowledge_chunks_built_has_date,
    DROP CONSTRAINT knowledge_chunks_deadline_has_programme,
    DROP CONSTRAINT knowledge_chunks_one_record,
    DROP COLUMN built,
    DROP COLUMN valid_until,
    DROP COLUMN verified_at,
    DROP COLUMN deadline_id;
ALTER TABLE deadlines DROP CONSTRAINT deadlines_id_programme_id_key;
