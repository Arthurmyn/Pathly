-- migrate:up
-- Chat history (DIP-50). A conversation belongs to one user and is deleted with the account
-- (ON DELETE CASCADE), as are its messages. The advisor stores each question and its answer:
-- the answer's status (answered or the refusal reason), whether it was a refusal, and the
-- identifiers of the knowledge chunks it cites. Chunk ids are kept as plain numbers, without a
-- foreign key: the history must still say what was cited after a chunk is rebuilt or removed.
CREATE TABLE conversations (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK (kind IN ('onboarding', 'advisor')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX conversations_user_id_updated_at ON conversations (user_id, updated_at);

CREATE TABLE messages (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id BIGINT NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    author          TEXT NOT NULL CHECK (author IN ('user', 'assistant')),
    body            TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 20000),
    -- Assistant messages only: "answered" or the refusal reason of the advisor.
    status          TEXT,
    refused         BOOLEAN NOT NULL DEFAULT false,
    cited_chunk_ids BIGINT[] NOT NULL DEFAULT '{}',
    programme_id    BIGINT REFERENCES programmes (id) ON DELETE SET NULL,
    call_id         TEXT,
    at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- A user message is the question: no status, no refusal, no citations.
    CHECK (author = 'assistant' OR (status IS NULL AND NOT refused
                                    AND cardinality(cited_chunk_ids) = 0)),
    -- An answer has a status; it is a refusal exactly when the status is not "answered", and
    -- it cites at least one chunk exactly when it is not a refusal.
    CHECK (author = 'user' OR (status IS NOT NULL AND refused = (status <> 'answered')
                               AND (cardinality(cited_chunk_ids) > 0) = (NOT refused)))
);
CREATE INDEX messages_conversation_id ON messages (conversation_id, id);
CREATE INDEX messages_programme_id ON messages (programme_id);

-- migrate:down
DROP TABLE messages;
DROP TABLE conversations;
