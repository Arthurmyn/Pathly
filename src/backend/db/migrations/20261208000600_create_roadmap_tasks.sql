-- migrate:up
-- One step of a roadmap. A task caused by a gap points to that requirement. due_date is the
-- deadline minus offset_days, or today when that date has passed (asap); it is NULL when the
-- deadline is not Verified: no date is invented.
CREATE TABLE roadmap_tasks (
    id                 BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    roadmap_id         BIGINT NOT NULL REFERENCES roadmaps (id) ON DELETE CASCADE,
    gap_requirement_id BIGINT REFERENCES requirements (id) ON DELETE SET NULL,
    title              TEXT NOT NULL CHECK (btrim(title) <> ''),
    reason             TEXT NOT NULL CHECK (btrim(reason) <> ''),
    type               TEXT NOT NULL CHECK (type IN ('action', 'verify', 'submit')),
    -- Days before the deadline.
    offset_days        INTEGER NOT NULL CHECK (offset_days >= 0),
    due_date           DATE,
    asap               BOOLEAN NOT NULL DEFAULT false,
    done               BOOLEAN NOT NULL DEFAULT false,
    CONSTRAINT roadmap_tasks_asap_has_date CHECK (NOT asap OR due_date IS NOT NULL),
    -- Target of the composite foreign keys below; also serves lookups by roadmap_id.
    UNIQUE (roadmap_id, id)
);

CREATE INDEX roadmap_tasks_gap_requirement_id_idx ON roadmap_tasks (gap_requirement_id);

-- A task may wait for several others (the submit task waits for all of them). The composite keys
-- keep both tasks in the same roadmap. Cycles are prevented by the generator, not here.
CREATE TABLE roadmap_task_dependencies (
    roadmap_id    BIGINT NOT NULL,
    task_id       BIGINT NOT NULL,
    depends_on_id BIGINT NOT NULL,
    PRIMARY KEY (task_id, depends_on_id),
    FOREIGN KEY (roadmap_id, task_id)
        REFERENCES roadmap_tasks (roadmap_id, id) ON DELETE CASCADE,
    FOREIGN KEY (roadmap_id, depends_on_id)
        REFERENCES roadmap_tasks (roadmap_id, id) ON DELETE CASCADE,
    CONSTRAINT roadmap_task_dependencies_not_self CHECK (task_id <> depends_on_id)
);

CREATE INDEX roadmap_task_dependencies_roadmap_id_task_id_idx
    ON roadmap_task_dependencies (roadmap_id, task_id);
CREATE INDEX roadmap_task_dependencies_roadmap_id_depends_on_id_idx
    ON roadmap_task_dependencies (roadmap_id, depends_on_id);

-- migrate:down
DROP TABLE roadmap_task_dependencies;
DROP TABLE roadmap_tasks;
