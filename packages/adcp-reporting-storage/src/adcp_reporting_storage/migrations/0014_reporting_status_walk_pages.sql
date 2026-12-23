CREATE TABLE IF NOT EXISTS reporting_status_walk_pages (
    walk_id TEXT NOT NULL REFERENCES reporting_status_walks(walk_id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
    payload BYTEA NOT NULL,
    PRIMARY KEY (walk_id, ordinal)
);
-- adcp-migration: 0014 reporting_status_walk_pages
-- adcp-upgrade: additive
-- adcp-lock: new-relations
