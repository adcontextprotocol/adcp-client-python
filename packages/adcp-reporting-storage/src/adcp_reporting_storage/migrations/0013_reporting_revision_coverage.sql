-- adcp-migration: 0013 reporting_revision_coverage
-- adcp-upgrade: additive
-- A revision may classify frozen constituents as not owed without changing
-- the obligation's scope-resolution evidence. NULL retains the obligation
-- projection for revisions committed by earlier workers.

-- include: ledger/reporting_ledger_revision_coverage.sql
