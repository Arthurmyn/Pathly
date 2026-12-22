-- migrate:up
-- Onboarding (DIP-45). What the language model extracts from the applicant's own words is kept
-- here as a proposal until the applicant confirms it; only then is it written to
-- applicant_profiles, the only profile that matching reads.
CREATE TABLE onboarding_drafts (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    -- The proposed profile, in the shape of PUT /profile; every value already validated.
    proposal     JSONB NOT NULL CHECK (jsonb_typeof(proposal) = 'object'),
    -- Values the model returned that failed validation: [{"field", "value", "reason"}].
    rejected     JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(rejected) = 'array'),
    status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'confirmed')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at TIMESTAMPTZ,
    CHECK ((status = 'confirmed') = (confirmed_at IS NOT NULL))
);
-- At most one open draft per applicant.
CREATE UNIQUE INDEX onboarding_drafts_one_open ON onboarding_drafts (user_id) WHERE status = 'open';
CREATE INDEX onboarding_drafts_user_id ON onboarding_drafts (user_id);

-- One row per call to the language model, for evaluation and the hourly limit. No text: neither
-- what the applicant wrote nor what the model answered.
CREATE TABLE onboarding_extractions (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    draft_id        BIGINT REFERENCES onboarding_drafts (id) ON DELETE SET NULL,
    call_id         TEXT NOT NULL,
    provider        TEXT NOT NULL,
    model           TEXT NOT NULL,
    model_version   TEXT NOT NULL,
    served_model    TEXT,
    outcome         TEXT NOT NULL,
    duration_ms     INTEGER NOT NULL CHECK (duration_ms >= 0),
    accepted_fields TEXT[] NOT NULL DEFAULT '{}',
    rejected_fields TEXT[] NOT NULL DEFAULT '{}',
    at              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX onboarding_extractions_user_at ON onboarding_extractions (user_id, at);
CREATE INDEX onboarding_extractions_draft_id ON onboarding_extractions (draft_id);

-- migrate:down
DROP TABLE onboarding_extractions;
DROP TABLE onboarding_drafts;
