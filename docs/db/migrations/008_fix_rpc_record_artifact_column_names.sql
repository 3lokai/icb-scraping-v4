-- Migration: Fix rpc_record_artifact Column Names
-- Date: 2025-01-20
-- Description: Fixes rpc_record_artifact to use correct column names (scrape_run_id instead of run_id, artifact_data instead of saved_json)
-- Risk: Low (function replacement, no data changes)
-- Issue: RPC function was using incorrect column names causing "column does not exist" errors
-- Reference: docs/db/tables.md line 322 (scrape_run_id), line 327 (artifact_data)
-- Reference: docs/db/rpc.md line 269 (confirms scrape_run_id mapping)

BEGIN;

-- ============================================================================
-- 1. DROP EXISTING FUNCTION
-- ============================================================================
-- Purpose: Drop existing function to recreate with correct column names
-- Note: The current function uses incorrect column names:
--   - Uses 'run_id' but should be 'scrape_run_id'
--   - Uses 'saved_json' but should be 'artifact_data'

DROP FUNCTION IF EXISTS rpc_record_artifact CASCADE;

-- ============================================================================
-- 2. CREATE CORRECTED rpc_record_artifact FUNCTION
-- ============================================================================
-- Purpose: Recreate function with correct column names matching table schema
-- Column Mapping (from docs/db/tables.md):
--   - p_run_id → scrape_artifacts.scrape_run_id (NOT run_id)
--   - p_saved_json → scrape_artifacts.artifact_data (NOT saved_json)
--   - p_saved_html_path → scrape_artifacts.saved_html_path
--   - p_body_len → scrape_artifacts.body_len
--   - p_http_status → scrape_artifacts.http_status
--   - p_url → scrape_artifacts.url

CREATE OR REPLACE FUNCTION rpc_record_artifact(
    p_body_len integer,
    p_http_status integer,
    p_run_id uuid,
    p_url text,
    p_saved_html_path text DEFAULT NULL,
    p_saved_json jsonb DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_artifact_id uuid;
BEGIN
    -- Insert artifact with correct column names
    INSERT INTO scrape_artifacts(
        scrape_run_id,  -- CORRECTED: was 'run_id'
        url,
        http_status,
        body_len,
        saved_html_path,
        artifact_data   -- CORRECTED: was 'saved_json'
    )
    VALUES (
        p_run_id,
        p_url,
        p_http_status,
        p_body_len,
        p_saved_html_path,
        p_saved_json
    )
    RETURNING id INTO v_artifact_id;
    
    RETURN v_artifact_id;
END;
$$;

-- ============================================================================
-- 3. ADD FUNCTION COMMENT
-- ============================================================================
-- Purpose: Document the function and correct column mappings

COMMENT ON FUNCTION rpc_record_artifact(
    integer, integer, uuid, text, text, jsonb
) IS 
    'Records a scraping artifact and returns the artifact ID. '
    'Parameter mappings: '
    '  - p_run_id → scrape_artifacts.scrape_run_id (references scrape_runs.id) '
    '  - p_saved_json → scrape_artifacts.artifact_data (stores raw artifact JSON data) '
    '  - p_saved_html_path → scrape_artifacts.saved_html_path (local filesystem path, 1-month retention) '
    '  - p_body_len → scrape_artifacts.body_len '
    '  - p_http_status → scrape_artifacts.http_status '
    '  - p_url → scrape_artifacts.url';

-- ============================================================================
-- VERIFICATION QUERIES (Run these after migration to verify)
-- ============================================================================

-- 1. Verify function exists with correct signature
SELECT 
    proname as function_name,
    pg_get_function_arguments(oid) as arguments,
    CASE 
        WHEN pg_get_function_arguments(oid) LIKE '%p_run_id%' 
         AND pg_get_function_arguments(oid) LIKE '%p_saved_json%' THEN '✅ Function signature correct'
        ELSE '❌ Function signature incorrect'
    END as verification_status
FROM pg_proc
WHERE proname = 'rpc_record_artifact';

-- 2. Verify function can be called (syntax check)
SELECT 
    proname,
    pronargs as parameter_count,
    CASE 
        WHEN pronargs = 6 THEN '✅ Function has correct parameter count'
        ELSE '⚠️ Parameter count may be incorrect'
    END as parameter_check
FROM pg_proc
WHERE proname = 'rpc_record_artifact';

-- 3. Test function call (requires valid scrape_run_id from scrape_runs table)
-- NOTE: Replace the UUIDs with actual values from your database
-- This example uses gen_random_uuid() to generate valid UUIDs for testing
-- 
-- IMPORTANT: This will create a test artifact record. Delete it after verification if needed.
/*
DO $$
DECLARE
    v_test_run_id uuid;
    v_artifact_id uuid;
BEGIN
    -- First, create a test scrape_run (or use existing one)
    -- For testing, we'll use a random UUID - in production, use actual run_id
    v_test_run_id := gen_random_uuid();
    
    -- Test INSERT with all parameters
    v_artifact_id := rpc_record_artifact(
        p_body_len := 1234,
        p_http_status := 200,
        p_run_id := v_test_run_id,
        p_url := 'https://example.com/test-artifact',
        p_saved_html_path := '/tmp/test.html',
        p_saved_json := '{"storage_url": "https://test.supabase.co/storage/v1/object/public/bucket/path.html", "bucket": "test-bucket", "path": "test/path.html"}'::jsonb
    );
    
    -- Verify artifact was created with correct column values
    IF EXISTS (
        SELECT 1 FROM scrape_artifacts 
        WHERE id = v_artifact_id 
        AND scrape_run_id = v_test_run_id
        AND url = 'https://example.com/test-artifact'
        AND http_status = 200
        AND body_len = 1234
        AND artifact_data IS NOT NULL
    ) THEN
        RAISE NOTICE '✅ Test PASSED: Artifact created with correct column mappings';
    ELSE
        RAISE EXCEPTION '❌ Test FAILED: Artifact not created correctly';
    END IF;
    
    -- Clean up test record
    DELETE FROM scrape_artifacts WHERE id = v_artifact_id;
    RAISE NOTICE '✅ Test record cleaned up';
END $$;
*/

-- 4. Verify backward compatibility (function should work with NULL optional parameters)
-- NOTE: This test also requires valid UUIDs. Uncomment and modify if needed.
/*
DO $$
DECLARE
    v_test_run_id uuid;
    v_artifact_id uuid;
BEGIN
    -- Test INSERT without optional parameters (should default to NULL)
    v_test_run_id := gen_random_uuid();
    
    v_artifact_id := rpc_record_artifact(
        p_body_len := 5678,
        p_http_status := 200,
        p_run_id := v_test_run_id,
        p_url := 'https://example.com/test-artifact-optional'
        -- p_saved_html_path and p_saved_json not provided - should default to NULL
    );
    
    -- Verify function worked (artifact was created)
    IF EXISTS (
        SELECT 1 FROM scrape_artifacts 
        WHERE id = v_artifact_id
        AND scrape_run_id = v_test_run_id
        AND saved_html_path IS NULL
        AND artifact_data IS NULL
    ) THEN
        RAISE NOTICE '✅ Backward compatibility PASSED: Function works with NULL optional params';
    ELSE
        RAISE EXCEPTION '❌ Backward compatibility FAILED: Function did not work';
    END IF;
    
    -- Clean up test record
    DELETE FROM scrape_artifacts WHERE id = v_artifact_id;
    RAISE NOTICE '✅ Test record cleaned up';
END $$;
*/

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (If needed)
-- ============================================================================
-- Uncomment and run if you need to rollback this migration
-- Note: This will restore the function with incorrect column names (original buggy version)

/*
BEGIN;

-- Restore original (buggy) function definition
CREATE OR REPLACE FUNCTION rpc_record_artifact(
    p_body_len integer,
    p_http_status integer,
    p_run_id uuid,
    p_url text,
    p_saved_html_path text DEFAULT NULL,
    p_saved_json jsonb DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_artifact_id uuid;
BEGIN
    -- Original buggy version with incorrect column names
    INSERT INTO scrape_artifacts(run_id, url, http_status, body_len, saved_json, saved_html_path)
    VALUES (p_run_id, p_url, p_http_status, p_body_len, p_saved_json, p_saved_html_path)
    RETURNING id INTO v_artifact_id;
    
    RETURN v_artifact_id;
END;
$$;

COMMIT;
*/

