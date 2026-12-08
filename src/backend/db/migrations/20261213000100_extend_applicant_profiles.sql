-- migrate:up
-- Profile API (DIP-36). The GPA is stored as entered, with its scale; the eligibility rules
-- compare only a GPA on the 4.0 scale and never convert between scales. Intake and budget are
-- the applicant's plan (for example "Fall 2027" and 20000 USD).
ALTER TABLE applicant_profiles DROP CONSTRAINT applicant_profiles_gpa_check;
ALTER TABLE applicant_profiles
    ALTER COLUMN gpa TYPE NUMERIC(5, 2),
    ADD COLUMN gpa_scale  NUMERIC(4, 1) CHECK (gpa_scale IN (4, 4.3, 5, 10, 20, 100)),
    ADD COLUMN intake     TEXT CHECK (intake ~ '^(Spring|Summer|Fall) [0-9]{4}$'),
    ADD COLUMN budget_usd INTEGER CHECK (budget_usd BETWEEN 0 AND 10000000);

-- Existing GPAs were on the 4.0 scale.
UPDATE applicant_profiles SET gpa_scale = 4 WHERE gpa IS NOT NULL;

ALTER TABLE applicant_profiles
    ADD CONSTRAINT applicant_profiles_gpa_on_scale CHECK (
        (gpa IS NULL) = (gpa_scale IS NULL) AND (gpa IS NULL OR gpa BETWEEN 0 AND gpa_scale));

-- migrate:down
-- A GPA on another scale does not fit the old 4.0 column; it is cleared.
UPDATE applicant_profiles SET gpa = NULL, gpa_scale = NULL WHERE gpa_scale IS DISTINCT FROM 4;
ALTER TABLE applicant_profiles
    DROP CONSTRAINT applicant_profiles_gpa_on_scale,
    DROP COLUMN budget_usd,
    DROP COLUMN intake,
    DROP COLUMN gpa_scale,
    ALTER COLUMN gpa TYPE NUMERIC(3, 2),
    ADD CONSTRAINT applicant_profiles_gpa_check CHECK (gpa BETWEEN 0 AND 4);
