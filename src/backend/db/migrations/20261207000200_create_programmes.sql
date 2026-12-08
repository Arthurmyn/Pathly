-- migrate:up
-- A study programme offered by a university. A university with programmes cannot be deleted.
CREATE TABLE programmes (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    university_id BIGINT NOT NULL REFERENCES universities (id) ON DELETE RESTRICT,
    slug          TEXT NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    name          TEXT NOT NULL CHECK (btrim(name) <> ''),
    level         TEXT NOT NULL CHECK (level IN ('bachelor', 'master', 'phd')),
    field         TEXT NOT NULL CHECK (btrim(field) <> ''),
    language      TEXT NOT NULL CHECK (btrim(language) <> ''),
    format        TEXT NOT NULL CHECK (format IN ('on_campus', 'online', 'hybrid')),
    official_url  TEXT NOT NULL CHECK (official_url ~ '^https?://\S+$'),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Also serves lookups by university_id (leading column).
    UNIQUE (university_id, name, level)
);

-- migrate:down
DROP TABLE programmes;
