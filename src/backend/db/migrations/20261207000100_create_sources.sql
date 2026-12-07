-- migrate:up
-- Where a requirement or a deadline comes from. Tier 1 is an official page of the institution;
-- tiers 2 and 3 are secondary and third-party sources (proposal 6.3).
CREATE TABLE sources (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    url        TEXT NOT NULL UNIQUE CHECK (url ~ '^https?://\S+$'),
    title      TEXT NOT NULL CHECK (btrim(title) <> ''),
    tier       SMALLINT NOT NULL CHECK (tier BETWEEN 1 AND 3),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- migrate:down
DROP TABLE sources;
