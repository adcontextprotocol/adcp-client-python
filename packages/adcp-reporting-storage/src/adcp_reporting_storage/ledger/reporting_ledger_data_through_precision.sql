-- Retain the source's qualification of each revision watermark. Apply after
-- the obligation-currency migration and before reconciliation migrations.
-- The backfill maps a timestamp to exact and a null watermark to unknown,
-- matching the compatibility rule used by the in-memory ledger.

DO $data_through_precision$
DECLARE
    precision_exists BOOLEAN;
    precision_type OID;
    precision_collation NAME;
    precision_default TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('adcp.reporting.schema'), hashtext(current_schema()));
    LOCK TABLE reporting_revisions IN ACCESS EXCLUSIVE MODE;

    SELECT EXISTS (
        SELECT 1 FROM pg_attribute
        WHERE attrelid = 'reporting_revisions'::regclass
          AND attname = 'data_through_precision'
          AND NOT attisdropped
    ) INTO precision_exists;
    IF NOT precision_exists THEN
        -- A stored generated value backfills retained rows as part of the table
        -- rewrite, without firing immutable-publication or outbox triggers.
        ALTER TABLE reporting_revisions ADD COLUMN data_through_precision TEXT COLLATE "C"
            GENERATED ALWAYS AS (
                CASE WHEN data_through IS NULL THEN 'unknown' ELSE 'exact' END
            ) STORED;
        ALTER TABLE reporting_revisions
            ALTER COLUMN data_through_precision DROP EXPRESSION;
    END IF;

    SELECT a.atttypid, co.collname, pg_get_expr(d.adbin, d.adrelid)
    INTO precision_type, precision_collation, precision_default
    FROM pg_attribute a
    LEFT JOIN pg_collation co ON co.oid = a.attcollation
    LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE a.attrelid = 'reporting_revisions'::regclass
      AND a.attname = 'data_through_precision'
      AND NOT a.attisdropped;
    IF precision_type <> 'text'::regtype
       OR precision_collation IS DISTINCT FROM 'C'
       OR precision_default IS NOT NULL THEN
        RAISE EXCEPTION 'Unexpected reporting_revisions.data_through_precision definition'
            USING HINT = 'Inspect the adopter schema; precision must be C-collated text with no default.';
    END IF;

    IF EXISTS (
        SELECT 1 FROM reporting_revisions
        WHERE data_through_precision IS NULL
           OR data_through_precision NOT IN ('exact', 'lower_bound', 'unknown')
           OR (data_through_precision = 'unknown') <> (data_through IS NULL)
    ) THEN
        RAISE EXCEPTION 'Invalid reporting revision data-through precision evidence';
    END IF;

    ALTER TABLE reporting_revisions ALTER COLUMN data_through_precision SET NOT NULL;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'reporting_revisions'::regclass
          AND conname = 'reporting_revisions_data_through_precision_value'
    ) THEN
        ALTER TABLE reporting_revisions
            ADD CONSTRAINT reporting_revisions_data_through_precision_value
            CHECK (data_through_precision IN ('exact', 'lower_bound', 'unknown'));
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'reporting_revisions'::regclass
          AND conname = 'reporting_revisions_data_through_precision_pairing'
    ) THEN
        ALTER TABLE reporting_revisions
            ADD CONSTRAINT reporting_revisions_data_through_precision_pairing CHECK (
                (data_through_precision = 'unknown' AND data_through IS NULL)
                OR (
                    data_through_precision IN ('exact', 'lower_bound')
                    AND data_through IS NOT NULL
                )
            );
    END IF;
END
$data_through_precision$;

-- A process on the preceding storage contract does not name the new column.
-- Fill its omitted evidence during the rolling-deploy expand phase.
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
