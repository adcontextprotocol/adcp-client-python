-- A revision classifies an unchanged frozen denominator at publication time.
-- Adding the nullable column leaves retained rows on the obligation fallback.
ALTER TABLE reporting_revisions ADD COLUMN IF NOT EXISTS coverage JSONB;
