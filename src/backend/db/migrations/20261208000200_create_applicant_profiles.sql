-- migrate:up
-- What the applicant told Pathly about themselves (onboarding or the profile form). One profile
-- per user. Every answer may be unknown (NULL) while onboarding is not finished; eligibility rules
-- then return Unknown for the requirement that needs it.
CREATE TABLE applicant_profiles (
    user_id          BIGINT PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    current_degree   TEXT CHECK (current_degree IN ('high_school', 'bachelor', 'master')),
    field            TEXT CHECK (btrim(field) <> ''),
    target_level     TEXT CHECK (target_level IN ('bachelor', 'master', 'phd')),
    -- Countries the applicant is willing to study in. Empty means any.
    target_countries TEXT[] NOT NULL DEFAULT '{}',
    -- On a 4.0 scale.
    gpa              NUMERIC(3, 2) CHECK (gpa BETWEEN 0 AND 4),
    -- Language tests by name, for example {"ielts": {"score": 6.5, "sections": {...}}}.
    language_tests   JSONB NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(language_tests) = 'object'),
    -- Entrance exams, for example [{"name": "GRE", "state": "planned"}].
    exams            JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(exams) = 'array'),
    work_years       NUMERIC(4, 1) CHECK (work_years >= 0),
    -- How close the work is to the target programme: decides whether the years count.
    work_field       TEXT CHECK (work_field IN ('same', 'related', 'other')),
    funding          TEXT CHECK (funding IN ('self', 'scholarship', 'unsure')),
    documents_ready  BOOLEAN,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- migrate:down
DROP TABLE applicant_profiles;
