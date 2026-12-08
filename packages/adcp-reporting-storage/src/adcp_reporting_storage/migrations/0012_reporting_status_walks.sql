-- adcp-migration: 0012 reporting_status_walks
-- adcp-upgrade: additive
-- adcp-lock: new-relations
-- Materialized get_reporting_status periods walks. Additive: earlier workers
-- do not read or write these tables, and the ledger evidence remains unchanged.

CREATE TABLE IF NOT EXISTS reporting_status_walks (
    walk_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    source_sequence BIGINT NOT NULL CHECK (source_sequence >= 0),
    lower_sequence BIGINT NOT NULL CHECK (lower_sequence >= 0),
    ledger_as_of TIMESTAMPTZ NOT NULL,
    filters JSONB NOT NULL,
    header JSONB NOT NULL,
    total_count INTEGER NOT NULL CHECK (total_count >= 0),
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS reporting_status_walks_expires_idx
    ON reporting_status_walks (expires_at, walk_id);

CREATE TABLE IF NOT EXISTS reporting_status_walk_records (
    walk_id TEXT NOT NULL REFERENCES reporting_status_walks(walk_id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
    record_kind TEXT NOT NULL CHECK (
        record_kind IN ('obligation', 'revision', 'adjustment', 'consumer_status')
    ),
    payload JSONB NOT NULL,
    node_count INTEGER NOT NULL CHECK (node_count >= 0),
    PRIMARY KEY (walk_id, ordinal)
);
