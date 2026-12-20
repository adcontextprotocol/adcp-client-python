-- AdCP Reliable Reporting ledger — durable obligations, revisions, and status.
--
-- Run this followed by reporting_ledger_account_generations.sql and
-- reporting_ledger_obligation_currency.sql and reporting_ledger_reconciliation.sql in ONE
-- transaction (psql --single-transaction -f ... -f ...), or call
-- PgReportingLedgerStore.create_schema(). CREATE TABLE IF NOT EXISTS alone
-- does not upgrade the global configuration primary key from 8.0.0-beta.15.
-- See docs/reporting-ledger-migration.md before upgrading live workers.
--
-- COLLATE "C" on identifier columns avoids locale-dependent case folding — on
-- some locales "Buy-A" and "buy-a" compare equal, which would collapse two
-- distinct accounts or revisions into one. "C" is the byte-for-byte comparison
-- reporting evidence actually requires.
--
-- Every immutable write also appends to reporting_ledger_changes in the same
-- transaction. That feed is what makes `changes_after` exact: a consumer that
-- persists a checkpoint and replays from it cannot miss a record or see the
-- same record twice under a different identity.

-- Serialize bootstrap/upgrade before touching catalog objects: IF NOT EXISTS
-- by itself can still race another CREATE TABLE on an empty schema. The
-- standalone account-generations migration uses the same advisory lock.
SELECT pg_advisory_xact_lock(hashtext('adcp.reporting.schema'), hashtext(current_schema()));

CREATE TABLE IF NOT EXISTS reporting_configurations (
    delivery_config_id      TEXT COLLATE "C" NOT NULL,
    delivery_config_version INTEGER          NOT NULL,
    account_id              TEXT COLLATE "C" NOT NULL,
    consumer_id             TEXT COLLATE "C" NOT NULL,
    report_definition_id    TEXT COLLATE "C" NOT NULL,
    reporting_profile       TEXT             NOT NULL,
    feed_purpose            TEXT             NOT NULL,
    required_finality       TEXT             NOT NULL,
    account_timezone        TEXT             NOT NULL DEFAULT 'UTC',
    schedule                JSONB            NOT NULL,
    media_buy_ids           JSONB            NOT NULL DEFAULT '[]'::jsonb,
    activated_at            TIMESTAMPTZ,
    deactivated_at          TIMESTAMPTZ,
    automated_recovery_seconds DOUBLE PRECISION NOT NULL DEFAULT 21600,
    status_retention_days   INTEGER          NOT NULL DEFAULT 400,
    -- Content-addressed report definition and row schema (URI + digest). Core
    -- wire records are self-describing; without this a retained revision
    -- cannot name what it was produced under.
    definition              JSONB,
    -- Binds the whole generation so a re-put with changed content is a
    -- detectable conflict rather than a silent edit of retained evidence.
    content_sha256          TEXT COLLATE "C" NOT NULL,
    -- Maintenance imports stay readable only to their validated owner; never runnable.
    quarantined BOOLEAN NOT NULL DEFAULT FALSE,
    -- Period-close leasing. A worker that dies mid-close releases its work by
    -- expiry instead of wedging the period forever.
    lease_worker_id         TEXT COLLATE "C",
    lease_expires_at        TIMESTAMPTZ,
    -- '' for an account-level generation; a reporting subscription keeps one
    -- generation per resolved offering of a version. A new ledger is created
    -- on the widened key; reporting_ledger_account_generations.sql upgrades
    -- one created by an earlier release.
    offering_id             TEXT COLLATE "C" NOT NULL DEFAULT '',
    PRIMARY KEY (account_id, consumer_id, delivery_config_id, delivery_config_version, offering_id)
);

CREATE INDEX IF NOT EXISTS reporting_configurations_account_idx
    ON reporting_configurations (account_id);

-- Supports "lease the least recently worked generation" without a full scan.
CREATE INDEX IF NOT EXISTS reporting_configurations_lease_idx
    ON reporting_configurations (lease_expires_at NULLS FIRST);

-- Durable round-robin fairness for period-close leasing.
--
-- `reporting_configurations_lease_idx` above cannot deliver the "least recently
-- worked" order its own comment promises. `release_period_close` clears
-- `lease_expires_at`, so every released generation ties at NULL and the winner
-- is whichever tuple the scan happens to yield first: a worker that releases at
-- the end of every turn re-leases the same generation forever and never closes
-- any other account's periods. Ordering by expiry *first* is a second
-- starvation path -- the acquisition filter has already dropped every live
-- lease, so a peer that is released each turn is permanently NULL and outranks
-- a generation whose worker crashed, which then stays expired forever.
--
-- The fairness rank therefore lives in its own private SDK table, stamped on
-- acquisition (release only clears the lease, so there is nowhere else to
-- record it) and persisted so it survives a worker restart.
--
-- The `adcp_` prefix is deliberate and load-bearing. `schema_objects()`
-- enumerates every table in the current schema whose name starts with
-- `reporting_`, and the A/B+C conformance suites assert that the installed
-- object set is *exactly* their manifests. A new `reporting_*` table, or a new
-- column on `reporting_configurations`, would therefore break exact object
-- identity for every older binary: adding it to the required manifest would
-- make old installations fail validation, and leaving it out would break the
-- exhaustive comparison. Outside that prefix the table is invisible to the
-- catalog contract, so old manifests, `reporting_configurations`'s shape and
-- its retained evidence all stay byte-identical.
CREATE SEQUENCE IF NOT EXISTS adcp_reporting_configuration_lease_turn_seq AS BIGINT;

-- No foreign key: the reference is resolved by the lazy LEFT JOIN instead, so
-- nothing is added to `reporting_configurations` and a generation that is
-- deleted simply stops being joined.
CREATE TABLE IF NOT EXISTS adcp_reporting_configuration_lease_turns (
    account_id              TEXT COLLATE "C" NOT NULL,
    consumer_id             TEXT COLLATE "C" NOT NULL,
    delivery_config_id      TEXT COLLATE "C" NOT NULL,
    delivery_config_version INTEGER          NOT NULL,
    lease_turn              BIGINT           NOT NULL,
    PRIMARY KEY (account_id, consumer_id, delivery_config_id, delivery_config_version)
);

-- Mutable exact-period claims live outside the immutable reporting catalog.
-- Expiry permits takeover after process death; the token fences stale writers.
CREATE TABLE IF NOT EXISTS adcp_reporting_period_leases (
    lease_key TEXT COLLATE "C" PRIMARY KEY,
    lease_token TEXT COLLATE "C" NOT NULL,
    lease_expires_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS reporting_obligations (
    reporting_obligation_id TEXT COLLATE "C" NOT NULL PRIMARY KEY,
    account_id              TEXT COLLATE "C" NOT NULL,
    consumer_id             TEXT COLLATE "C" NOT NULL,
    delivery_config_id      TEXT COLLATE "C" NOT NULL,
    delivery_config_version INTEGER          NOT NULL,
    report_definition_id    TEXT COLLATE "C" NOT NULL,
    reporting_profile       TEXT             NOT NULL,
    feed_purpose            TEXT             NOT NULL,
    period_key              TEXT             NOT NULL,
    period_start            TIMESTAMPTZ      NOT NULL,
    period_end              TIMESTAMPTZ      NOT NULL,
    source_timezone         TEXT             NOT NULL,
    expected_at             TIMESTAMPTZ      NOT NULL,
    scope_resolved_at       TIMESTAMPTZ      NOT NULL,
    automated_recovery_deadline_at TIMESTAMPTZ NOT NULL,
    required_finality       TEXT             NOT NULL,
    coverage_status         TEXT             NOT NULL DEFAULT 'full',
    media_buy_ids           JSONB            NOT NULL DEFAULT '[]'::jsonb,
    package_ids             JSONB            NOT NULL DEFAULT '[]'::jsonb,
    schedule                JSONB            NOT NULL,
    -- Frozen with the obligation, not read from the live configuration: a
    -- definition that changes later must not retroactively re-describe a
    -- period that already closed.
    definition              JSONB,
    created_at              TIMESTAMPTZ      NOT NULL,
    -- NULL is unknown legacy currency, never an implicit USD default. The
    -- currency migration installs validation and immutability on all schemas.
    currency                TEXT COLLATE "C",
    offering_id             TEXT COLLATE "C" NOT NULL DEFAULT ''
);

-- One obligation per logical period. Without this, two workers racing a period
-- close could commit two obligations and a seller could quietly publish twice
-- and pick a winner.
--
-- A new ledger keys it by offering_id too. An earlier release's ledger keeps
-- its six-column key here (PostgreSQL resolves the columns of CREATE INDEX IF
-- NOT EXISTS before the name): reporting_ledger_account_generations.sql
-- upgrades it.
DO $obligation_period_key$
BEGIN
    IF to_regclass(quote_ident(current_schema()) || '.reporting_obligations_period_key') IS NULL THEN
        CREATE UNIQUE INDEX reporting_obligations_period_key
            ON reporting_obligations
               (account_id, consumer_id, delivery_config_id, delivery_config_version, offering_id,
                period_start, period_end);
    END IF;
END
$obligation_period_key$;

CREATE INDEX IF NOT EXISTS reporting_obligations_account_idx
    ON reporting_obligations (account_id, period_end DESC);

CREATE TABLE IF NOT EXISTS reporting_revisions (
    reporting_revision_id   TEXT COLLATE "C" NOT NULL PRIMARY KEY,
    account_id              TEXT COLLATE "C" NOT NULL,
    reporting_obligation_id TEXT COLLATE "C" NOT NULL
        REFERENCES reporting_obligations (reporting_obligation_id),
    finality                TEXT             NOT NULL,
    revision_content_sha256 TEXT COLLATE "C" NOT NULL,
    row_count               BIGINT           NOT NULL,
    control_totals          JSONB            NOT NULL DEFAULT '[]'::jsonb,
    coverage                JSONB,
    observed_at             TIMESTAMPTZ      NOT NULL,
    data_through            TIMESTAMPTZ,
    data_through_precision  TEXT COLLATE "C" NOT NULL,
    created_at              TIMESTAMPTZ      NOT NULL,
    supersedes_reporting_revision_id TEXT COLLATE "C",
    finality_basis          TEXT,
    finality_policy_id      TEXT,
    finalized_at            TIMESTAMPTZ,
    -- Core promises a committed revision stays readable for
    -- status_retention_days. `readable` records reality; `readable_at_commit`
    -- remembers that it once was, so the health projection can name the
    -- revision that opened the gap rather than an arbitrary one.
    readable                BOOLEAN          NOT NULL DEFAULT TRUE,
    readable_at_commit      BOOLEAN          NOT NULL DEFAULT TRUE,
    source_publication_id   TEXT COLLATE "C",
    source_manifest_sha256  TEXT COLLATE "C",
    -- Binds what was published, excluding mutable readability.
    content_sha256          TEXT COLLATE "C" NOT NULL,
    CONSTRAINT reporting_revisions_data_through_precision_value CHECK (
        data_through_precision IN ('exact', 'lower_bound', 'unknown')
    ),
    CONSTRAINT reporting_revisions_data_through_precision_pairing CHECK (
        (data_through_precision = 'unknown' AND data_through IS NULL)
        OR (data_through_precision IN ('exact', 'lower_bound') AND data_through IS NOT NULL)
    )
);

-- Binaries from the preceding storage contract omit the precision column.
-- Keep their inserts valid during the expand phase while retaining the same
-- exact/unknown compatibility rule as the SDK default.
CREATE OR REPLACE FUNCTION reporting_revision_fill_data_through_precision()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN
    IF NEW.data_through_precision IS NULL THEN
        NEW.data_through_precision := CASE
            WHEN NEW.data_through IS NULL THEN 'unknown'
            ELSE 'exact'
        END;
    END IF;
    RETURN NEW;
END
$function$;

DROP TRIGGER IF EXISTS reporting_revision_fill_data_through_precision
    ON reporting_revisions;
CREATE TRIGGER reporting_revision_fill_data_through_precision
BEFORE INSERT ON reporting_revisions
FOR EACH ROW EXECUTE FUNCTION reporting_revision_fill_data_through_precision();

-- An official revision is terminal: at most one per obligation. A later source
-- correction is an adjustment, never a second official close.
CREATE UNIQUE INDEX IF NOT EXISTS reporting_revisions_one_official
    ON reporting_revisions (reporting_obligation_id)
    WHERE finality = 'official';

-- Supersession must not fork: a given revision may be superseded at most once.
CREATE UNIQUE INDEX IF NOT EXISTS reporting_revisions_one_successor
    ON reporting_revisions (supersedes_reporting_revision_id)
    WHERE supersedes_reporting_revision_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS reporting_revisions_obligation_idx
    ON reporting_revisions (account_id, reporting_obligation_id);

-- Scheduler metadata for successful source observations. This is deliberately
-- separate from immutable revisions: an unchanged refresh must advance the
-- execution ordinal and cadence clock without publishing duplicate bytes.
CREATE TABLE IF NOT EXISTS reporting_restatement_checkpoints (
    reporting_obligation_id TEXT COLLATE "C" NOT NULL PRIMARY KEY
        REFERENCES reporting_obligations (reporting_obligation_id),
    account_id              TEXT COLLATE "C" NOT NULL,
    checked_at              TIMESTAMPTZ      NOT NULL,
    next_observation        BIGINT           NOT NULL CHECK (next_observation >= 1),
    provisional_until       TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS reporting_restatement_checkpoints_account_idx
    ON reporting_restatement_checkpoints (account_id, checked_at);

-- Mutable scheduling state; it does not enter the immutable ledger change feed.
CREATE TABLE IF NOT EXISTS adcp_reporting_producer_retry_schedules (
    scope_key        TEXT COLLATE "C" PRIMARY KEY,
    retry_not_before TIMESTAMPTZ NOT NULL,
    attempt          INTEGER NOT NULL CHECK (attempt >= 0),
    blocked          BOOLEAN NOT NULL DEFAULT FALSE,
    recorded_at      TIMESTAMPTZ NOT NULL
);

-- Legacy inline rows, one JSONB value per row. Row storage migrates them to
-- verified chunks and then renames this table to
-- adcp_reporting_legacy_revision_rows_v0 (never truncates it), so a binary that
-- predates chunked rows fails closed instead of writing rows nobody reads. Do not
-- recreate the table once it has been retired.
DO $legacy_rows$
BEGIN
    IF to_regclass(quote_ident(current_schema()) || '.adcp_reporting_legacy_revision_rows_v0') IS NULL THEN
        CREATE TABLE IF NOT EXISTS reporting_revision_rows (
            reporting_revision_id TEXT COLLATE "C" NOT NULL
                REFERENCES reporting_revisions (reporting_revision_id),
            ordinal               BIGINT           NOT NULL,
            row_payload           JSONB            NOT NULL,
            PRIMARY KEY (reporting_revision_id, ordinal)
        );
    END IF;
END
$legacy_rows$;

CREATE TABLE IF NOT EXISTS reporting_adjustments (
    reporting_adjustment_id TEXT COLLATE "C" NOT NULL PRIMARY KEY,
    account_id              TEXT COLLATE "C" NOT NULL,
    adjusts_reporting_revision_id TEXT COLLATE "C" NOT NULL
        REFERENCES reporting_revisions (reporting_revision_id),
    reason_code             TEXT             NOT NULL,
    reason_detail           TEXT,
    accounting_period_start TIMESTAMPTZ      NOT NULL,
    accounting_period_end   TIMESTAMPTZ      NOT NULL,
    control_total_deltas    JSONB            NOT NULL DEFAULT '[]'::jsonb,
    correction_observed_at  TIMESTAMPTZ      NOT NULL,
    created_at              TIMESTAMPTZ      NOT NULL
);

CREATE INDEX IF NOT EXISTS reporting_adjustments_revision_idx
    ON reporting_adjustments (account_id, adjusts_reporting_revision_id);

-- PREVIEW: sync_reporting_status. Created unconditionally because DDL is
-- cheap and a migration mid-rollout is not; the ingest that writes here is off
-- until an adopter enables it. See adcp/reporting/ledger/consumer_status.py.
CREATE TABLE IF NOT EXISTS reporting_consumer_statuses (
    reporting_status_id     TEXT COLLATE "C" NOT NULL,
    account_id              TEXT COLLATE "C" NOT NULL,
    -- Derived from authenticated transport, never from the request body.
    consumer_id             TEXT COLLATE "C" NOT NULL,
    delivery_config_id      TEXT COLLATE "C" NOT NULL,
    delivery_config_version INTEGER          NOT NULL,
    report_definition_id    TEXT COLLATE "C" NOT NULL,
    period_start            TIMESTAMPTZ      NOT NULL,
    period_end              TIMESTAMPTZ      NOT NULL,
    period_source_timezone  TEXT             NOT NULL,
    consumer_status         TEXT             NOT NULL,
    status_as_of            TIMESTAMPTZ      NOT NULL,
    recorded_at             TIMESTAMPTZ      NOT NULL,
    supersedes_reporting_status_id TEXT COLLATE "C",
    -- Nullable by design: obligation_missing is filed precisely when the
    -- seller's ledger omitted the period, so requiring a seller-issued
    -- obligation id would make the first missing report invisible again.
    reporting_obligation_id TEXT COLLATE "C",
    reporting_revision_id   TEXT COLLATE "C",
    observed_revision_content_sha256 TEXT COLLATE "C",
    failure_code            TEXT,
    consumer_commit_ref     TEXT,
    seller_ledger_snapshot_id TEXT,
    seller_ledger_as_of     TIMESTAMPTZ,
    superseded              BOOLEAN          NOT NULL DEFAULT FALSE,
    content_sha256          TEXT COLLATE "C" NOT NULL,
    offering_id             TEXT COLLATE "C" NOT NULL DEFAULT '',
    PRIMARY KEY (account_id, consumer_id, reporting_status_id)
);

-- Exactly one unsuperseded leaf per logical chain. This is what makes
-- supersession atomic: a concurrent update naming a stale leaf hits this
-- constraint instead of forking the chain, so a successful retry cannot erase
-- a recorded outage.
CREATE UNIQUE INDEX IF NOT EXISTS reporting_consumer_statuses_one_leaf
    ON reporting_consumer_statuses
       (account_id, consumer_id, delivery_config_id, delivery_config_version,
        report_definition_id, period_start, period_end)
    WHERE superseded = FALSE;

CREATE UNIQUE INDEX IF NOT EXISTS reporting_consumer_statuses_one_successor
    ON reporting_consumer_statuses (account_id, consumer_id, supersedes_reporting_status_id)
    WHERE supersedes_reporting_status_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS reporting_consumer_statuses_chain_idx
    ON reporting_consumer_statuses (account_id, consumer_id, period_end DESC);

-- AdCP 3.2.0-rc.3 additions to tables created by an earlier SDK. ADD COLUMN
-- IF NOT EXISTS keeps create_schema() an upgrade path, not just a bootstrap:
-- an adopter that installed the rc.2 schema gets these on the next boot
-- without a hand-written migration, and a fresh install is unaffected.
ALTER TABLE reporting_consumer_statuses
    ADD COLUMN IF NOT EXISTS mismatch_code TEXT;

ALTER TABLE reporting_configurations
    ADD COLUMN IF NOT EXISTS authoritative_party TEXT NOT NULL DEFAULT 'seller';

-- Reporting scope all_media_buys (AdCP 3.2) and per-buy coverage evidence.
--
-- reporting_configurations.media_buy_scope: 'media_buy_ids' reports exactly
-- the generation's media_buy_ids, where [] is a proven zero-buy scope; an
-- 'all_media_buys' generation stores [] and freezes each period's buy set when
-- the producer closes it. Existing generations are exact-scope, so the default
-- keeps them unchanged.
--
-- reporting_obligations.coverage: the core/reporting-coverage.json partition
-- frozen with the obligation at its scope-resolution boundary, plus private
-- package-to-buy attribution for revision classification. NULL on obligations
-- that retained only coverage_status.
--
-- Adding the columns and checks takes a brief ACCESS EXCLUSIVE lock on both
-- tables and the checks scan existing rows. Earlier-release processes keep
-- running beside them for exact-scope generations only: admit no
-- all_media_buys generation until every process is on storage contract 3.
DO $all_media_buys$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('adcp.reporting.schema'), hashtext(current_schema()));
    ALTER TABLE reporting_configurations
        ADD COLUMN IF NOT EXISTS media_buy_scope TEXT NOT NULL DEFAULT 'media_buy_ids';
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'reporting_configurations'::regclass
          AND conname = 'reporting_configurations_media_buy_scope_check'
    ) THEN
        ALTER TABLE reporting_configurations
            ADD CONSTRAINT reporting_configurations_media_buy_scope_check
            CHECK (media_buy_scope IN ('media_buy_ids', 'all_media_buys')
                   AND (media_buy_scope = 'media_buy_ids' OR media_buy_ids = '[]'::jsonb));
    END IF;
    ALTER TABLE reporting_obligations ADD COLUMN IF NOT EXISTS coverage JSONB;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'reporting_obligations'::regclass
          AND conname = 'reporting_obligations_coverage_check'
    ) THEN
        ALTER TABLE reporting_obligations
            ADD CONSTRAINT reporting_obligations_coverage_check
            CHECK (coverage IS NULL OR (jsonb_typeof(coverage) = 'object'
                   AND coverage->>'status' = coverage_status));
    END IF;
END
$all_media_buys$;

-- Durable issue lifecycle. Every other issue in this ledger has a *derived*
-- identity, because the conditions they name are monotone for one immutable
-- obligation: once a qualifying revision is associated, REPORT_OVERDUE cannot
-- recur. A consumer mismatch is not monotone -- the buyer can supersede, the
-- seller can restate, the disagreement can clear and come back -- and rc.3
-- requires opened_at to survive every re-emission because it anchors the
-- escalation clock. A derived timestamp would reset on each poll and an
-- unattended mismatch would never escalate.
--
-- issue_key identifies the condition; issue_id identifies one occurrence of
-- it. Retirement bumps generation, so a recurrence after resolved/waived gets
-- a new issue_id and a new opened_at, while an unresolved condition keeps both
-- across a severity change from delayed to action_required.
CREATE TABLE IF NOT EXISTS reporting_issue_lifecycle (
    issue_key    TEXT COLLATE "C" NOT NULL,
    account_id   TEXT COLLATE "C" NOT NULL,
    generation   INTEGER          NOT NULL,
    issue_id     TEXT COLLATE "C" NOT NULL,
    -- Caller-scoped issues (every consumer mismatch) carry the consumer whose
    -- statement caused them; NULL is a seller-wide condition.
    consumer_id  TEXT COLLATE "C",
    opened_at    TIMESTAMPTZ      NOT NULL,
    issue_state  TEXT             NOT NULL DEFAULT 'open',
    -- Inert correlation text for the party's own tracker. Never dereferenced.
    external_ref TEXT,
    retired_at   TIMESTAMPTZ,
    PRIMARY KEY (account_id, issue_key, generation)
);

-- At most one live occurrence per condition. 'waived' counts as live: waiving
-- records an agreement to stop *acting*, not a finding that the reporting is
-- fine, so the occurrence must keep blocking a new one -- otherwise the next
-- poll would open a fresh occurrence and republish the very issue the parties
-- agreed to stop acting on. Only 'resolved' frees the condition to recur.
--
-- This is also what makes
-- ensure_issue_opened() safe under concurrent reads: two readers of the same
-- condition collide on this index and converge on one row instead of opening
-- two occurrences with two different opened_at values -- which would give the
-- same disagreement two escalation clocks.
CREATE UNIQUE INDEX IF NOT EXISTS reporting_issue_lifecycle_one_live
    ON reporting_issue_lifecycle (account_id, issue_key)
    WHERE issue_state IN ('open', 'acknowledged', 'waived');

CREATE UNIQUE INDEX IF NOT EXISTS reporting_issue_lifecycle_issue_id
    ON reporting_issue_lifecycle (issue_id);

-- Rc.6 binds a bilateral waiver to one immutable statement and diagnosed
-- conflict. A separate table preserves older binaries' column fingerprints;
-- historical waivers are never backfilled with invented agreement evidence.
CREATE TABLE IF NOT EXISTS reporting_issue_waiver_bindings (
    account_id TEXT COLLATE "C" NOT NULL,
    issue_key TEXT COLLATE "C" NOT NULL,
    generation INTEGER NOT NULL,
    reporting_status_id TEXT COLLATE "C" NOT NULL,
    conflict_sha256 TEXT COLLATE "C" NOT NULL CHECK (conflict_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (account_id, issue_key, generation),
    FOREIGN KEY (account_id, issue_key, generation)
        REFERENCES reporting_issue_lifecycle (account_id, issue_key, generation)
);

-- The per-account change feed. `seq` orders every immutable record across
-- kinds so `changes_after` is exact.
--
-- Appends take a transaction-scoped advisory lock on the account, which makes
-- sequence order equal commit order *within an account*. Without it, a
-- transaction that grabbed a low sequence but committed late would be invisible
-- to a consumer that had already checkpointed past it — a silently lost record,
-- which is the one failure a reporting ledger must not have. Contention is
-- per-account and the appends are short.
CREATE TABLE IF NOT EXISTS reporting_ledger_changes (
    seq          BIGSERIAL        NOT NULL PRIMARY KEY,
    account_id   TEXT COLLATE "C" NOT NULL,
    consumer_id  TEXT COLLATE "C" NOT NULL,
    record_kind  TEXT             NOT NULL,
    record_id    TEXT COLLATE "C" NOT NULL,
    committed_at TIMESTAMPTZ      NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS reporting_ledger_changes_record
    ON reporting_ledger_changes (account_id, consumer_id, record_kind, record_id);

CREATE INDEX IF NOT EXISTS reporting_ledger_changes_feed_idx
    ON reporting_ledger_changes (account_id, consumer_id, seq);
