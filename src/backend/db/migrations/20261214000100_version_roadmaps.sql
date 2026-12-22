-- migrate:up
-- An application keeps every version of its roadmap (FR-09). A recomputation writes a new
-- version and leaves the old one as it was; exactly one version per application is current.
ALTER TABLE roadmaps DROP CONSTRAINT roadmaps_application_id_key;
ALTER TABLE roadmaps
    ADD COLUMN version    INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1),
    ADD COLUMN is_current BOOLEAN NOT NULL DEFAULT true,
    ADD CONSTRAINT roadmaps_application_id_version_key UNIQUE (application_id, version);
CREATE UNIQUE INDEX roadmaps_one_current_idx ON roadmaps (application_id) WHERE is_current;

-- key is the generator's stable name for a task (for example req-12-take). It lets a new version
-- find the same task in the old one and keep it done. kept marks a done task that the current
-- plan no longer asks for; it stays in the list so finished work is never lost.
ALTER TABLE roadmap_tasks
    ADD COLUMN key  TEXT,
    ADD COLUMN kept BOOLEAN NOT NULL DEFAULT false,
    ADD CONSTRAINT roadmap_tasks_kept_is_done CHECK (NOT kept OR done),
    ADD CONSTRAINT roadmap_tasks_roadmap_id_key_key UNIQUE (roadmap_id, key);

-- migrate:down
ALTER TABLE roadmap_tasks
    DROP CONSTRAINT roadmap_tasks_roadmap_id_key_key,
    DROP CONSTRAINT roadmap_tasks_kept_is_done,
    DROP COLUMN kept,
    DROP COLUMN key;
-- Only the current version can be restored under the old one-roadmap rule.
DELETE FROM roadmaps WHERE NOT is_current;
DROP INDEX roadmaps_one_current_idx;
ALTER TABLE roadmaps
    DROP CONSTRAINT roadmaps_application_id_version_key,
    DROP COLUMN is_current,
    DROP COLUMN version,
    ADD CONSTRAINT roadmaps_application_id_key UNIQUE (application_id);
