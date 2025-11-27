-- Migration: Enhance Scraping Schema for Better Monitoring
-- Date: 2024-12-19
-- Description: Adds run_type tracking, fixes created_at constraint, adds validation_warnings, and performance indexes
-- Risk: Low (additive changes only, backward compatible)
-- Note: This is for a fresh database - no existing data to migrate

BEGIN;

-- ============================================================================
-- 1. CREATE RUN_TYPE ENUM
-- ============================================================================
-- Purpose: Distinguish between full cadence, price cadence, manual, and single roaster runs
-- Impact: Enables better filtering and monitoring in dashboard

DO $$ 
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'run_type_enum') THEN
        CREATE TYPE run_type_enum AS ENUM (
            'full_cadence',    -- Monthly full product scrape
            'price_cadence',   -- Weekly price-only scrape
            'manual',          -- Manually triggered run
            'single_roaster'  -- Single roaster run
        );
    END IF;
END $$;

-- ============================================================================
-- 2. ADD RUN_TYPE TO SCRAPE_RUNS TABLE
-- ============================================================================
-- Purpose: Track what type of run was executed for better analytics

-- Add column if it doesn't exist
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'scrape_runs' AND column_name = 'run_type'
    ) THEN
        ALTER TABLE scrape_runs 
        ADD COLUMN run_type run_type_enum DEFAULT 'manual';
        
        -- Add comment
        COMMENT ON COLUMN scrape_runs.run_type IS 
            'Type of scraping run: full_cadence (monthly), price_cadence (weekly), manual, or single_roaster';
    END IF;
END $$;

-- ============================================================================
-- 3. CREATE INDEXES FOR SCRAPE_RUNS
-- ============================================================================
-- Purpose: Optimize dashboard queries for filtering runs by type and date

-- Index for filtering by run_type
CREATE INDEX IF NOT EXISTS idx_scrape_runs_run_type 
ON scrape_runs(run_type);

-- Composite index for filtering by type and date (most common query pattern)
CREATE INDEX IF NOT EXISTS idx_scrape_runs_type_date 
ON scrape_runs(run_type, started_at DESC);

-- ============================================================================
-- 4. FIX SCRAPE_ARTIFACTS.CREATED_AT CONSTRAINT
-- ============================================================================
-- Purpose: Required for 1-month retention policy cleanup queries
-- Impact: Ensures created_at is always set for proper artifact lifecycle management
-- Note: Fresh database - no existing NULL values to update

-- Make column NOT NULL and add default (if not already set)
DO $$ 
BEGIN
    -- Check if constraint needs to be added
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'scrape_artifacts' 
        AND column_name = 'created_at' 
        AND is_nullable = 'YES'
    ) THEN
        ALTER TABLE scrape_artifacts 
        ALTER COLUMN created_at SET NOT NULL,
        ALTER COLUMN created_at SET DEFAULT NOW();
        
        -- Add comment
        COMMENT ON COLUMN scrape_artifacts.created_at IS 
            'Timestamp when artifact was created. Used for 1-month retention policy cleanup.';
    END IF;
END $$;

-- ============================================================================
-- 5. ADD VALIDATION_WARNINGS TO SCRAPE_ARTIFACTS
-- ============================================================================
-- Purpose: Separate warnings (data quality issues) from errors (validation failures)
-- Impact: Better dashboard filtering and monitoring

-- Add column if it doesn't exist
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'scrape_artifacts' AND column_name = 'validation_warnings'
    ) THEN
        ALTER TABLE scrape_artifacts 
        ADD COLUMN validation_warnings JSONB DEFAULT NULL;
        
        -- Add comment
        COMMENT ON COLUMN scrape_artifacts.validation_warnings IS 
            'JSON array of validation warnings (data quality issues). Separate from validation_errors.';
    END IF;
END $$;

-- ============================================================================
-- 6. CREATE PERFORMANCE INDEXES
-- ============================================================================
-- Purpose: Optimize common queries for dashboard and monitoring

-- Index for artifact retention cleanup (1 month)
-- Note: Cannot use NOW() in index predicate (it's volatile)
-- Instead, index created_at normally - queries will filter by date
CREATE INDEX IF NOT EXISTS idx_scrape_artifacts_created_at 
ON scrape_artifacts(created_at);

-- Index for filtering artifacts by validation status (errors and warnings)
CREATE INDEX IF NOT EXISTS idx_scrape_artifacts_status 
ON scrape_artifacts(validation_status)
WHERE validation_status IN ('invalid', 'warning');

-- Index for finding recent price changes (dashboard queries)
CREATE INDEX IF NOT EXISTS idx_prices_scraped_at 
ON prices(scraped_at DESC);

-- Index for filtering artifacts by run_id (common join pattern)
CREATE INDEX IF NOT EXISTS idx_scrape_artifacts_run_id 
ON scrape_artifacts(scrape_run_id)
WHERE scrape_run_id IS NOT NULL;

-- ============================================================================
-- 7. NOTES ON VALIDATION_STATUS
-- ============================================================================
-- Note: validation_status is a TEXT field (not an enum)
-- Supported values: 'valid', 'invalid', 'pending_review', 'warning'
-- Use validation_warnings JSONB field to store detailed warning information
-- Fresh database - no existing data to migrate

-- ============================================================================
-- 8. ADD COMMENTS FOR DOCUMENTATION
-- ============================================================================

COMMENT ON TABLE scrape_runs IS 
    'Tracks scraping run execution. Use run_type to distinguish between cadence types.';

COMMENT ON COLUMN scrape_runs.stats_json IS 
    'JSON object containing run statistics: products_processed, errors_count, warnings_count, duration_seconds, etc.';

COMMENT ON TABLE scrape_artifacts IS 
    'Stores HTML artifacts and validation results. Artifacts older than 1 month should be cleaned up.';

COMMENT ON COLUMN scrape_artifacts.validation_status IS 
    'Validation status: valid, invalid, pending_review, or warning';

COMMENT ON COLUMN scrape_artifacts.validation_errors IS 
    'JSON array of validation errors (blocking issues)';

COMMENT ON COLUMN scrape_artifacts.saved_html_path IS 
    'Local filesystem path to saved HTML artifact. Files older than 1 month should be deleted.';

-- ============================================================================
-- VERIFICATION QUERIES (Run these after migration to verify)
-- ============================================================================

-- Verify run_type enum exists
-- SELECT typname FROM pg_type WHERE typname = 'run_type_enum';

-- Verify run_type column exists
-- SELECT column_name, data_type, column_default 
-- FROM information_schema.columns 
-- WHERE table_name = 'scrape_runs' AND column_name = 'run_type';

-- Verify created_at is NOT NULL
-- SELECT column_name, is_nullable 
-- FROM information_schema.columns 
-- WHERE table_name = 'scrape_artifacts' AND column_name = 'created_at';

-- Verify validation_warnings column exists
-- SELECT column_name, data_type 
-- FROM information_schema.columns 
-- WHERE table_name = 'scrape_artifacts' AND column_name = 'validation_warnings';

-- Verify indexes were created
-- SELECT indexname, indexdef 
-- FROM pg_indexes 
-- WHERE tablename IN ('scrape_runs', 'scrape_artifacts', 'prices')
-- ORDER BY tablename, indexname;

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (If needed)
-- ============================================================================
-- Uncomment and run if you need to rollback this migration

/*
BEGIN;

-- Drop indexes
DROP INDEX IF EXISTS idx_scrape_artifacts_run_id;
DROP INDEX IF EXISTS idx_prices_scraped_at;
DROP INDEX IF EXISTS idx_scrape_artifacts_status;
DROP INDEX IF EXISTS idx_scrape_artifacts_created_at;
DROP INDEX IF EXISTS idx_scrape_runs_type_date;
DROP INDEX IF EXISTS idx_scrape_runs_run_type;

-- Remove columns
ALTER TABLE scrape_artifacts DROP COLUMN IF EXISTS validation_warnings;
ALTER TABLE scrape_runs DROP COLUMN IF EXISTS run_type;

-- Revert created_at (make nullable again)
ALTER TABLE scrape_artifacts 
ALTER COLUMN created_at DROP NOT NULL,
ALTER COLUMN created_at DROP DEFAULT;

-- Drop enum (only if no other tables use it)
DROP TYPE IF EXISTS run_type_enum;

COMMIT;
*/

