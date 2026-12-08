-- migrate:up
-- Plain-text passages taken from sources, for the AI advisor's retrieval. No embeddings and no
-- pgvector: search is PostgreSQL full-text search over a generated tsvector with a GIN index.
-- A chunk always names its source. It may describe a programme and support one requirement of
-- that programme. Only chunks with status 'verified' may be used to answer.

-- Target of the composite foreign key below: a chunk's requirement belongs to its programme.
ALTER TABLE requirements
    ADD CONSTRAINT requirements_id_programme_id_key UNIQUE (id, programme_id);

CREATE TABLE knowledge_chunks (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- A source in use cannot be deleted: the answer would lose its citation.
    source_id      BIGINT NOT NULL REFERENCES sources (id) ON DELETE RESTRICT,
    programme_id   BIGINT REFERENCES programmes (id) ON DELETE CASCADE,
    requirement_id BIGINT,
    body           TEXT NOT NULL CHECK (btrim(body) <> ''),
    status         TEXT NOT NULL CHECK (status IN (
                       'verified', 'unverified', 'stale', 'missing', 'conflict')),
    -- English configuration: stemming and stop words (for example, "deadlines" matches
    -- "deadline"). The explicit configuration keeps the expression immutable.
    search         TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', body)) STORED,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT knowledge_chunks_requirement_has_programme
        CHECK (requirement_id IS NULL OR programme_id IS NOT NULL),
    -- Deleting the requirement keeps the passage and clears only the link.
    CONSTRAINT knowledge_chunks_requirement_fkey
        FOREIGN KEY (requirement_id, programme_id)
        REFERENCES requirements (id, programme_id) ON DELETE SET NULL (requirement_id)
);

CREATE INDEX knowledge_chunks_search_idx ON knowledge_chunks USING GIN (search);
CREATE INDEX knowledge_chunks_source_id_idx ON knowledge_chunks (source_id);
CREATE INDEX knowledge_chunks_programme_id_idx ON knowledge_chunks (programme_id);
CREATE INDEX knowledge_chunks_requirement_id_programme_id_idx
    ON knowledge_chunks (requirement_id, programme_id);

-- migrate:down
DROP TABLE knowledge_chunks;
ALTER TABLE requirements DROP CONSTRAINT requirements_id_programme_id_key;
