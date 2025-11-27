-- Pre-Migration Check: Verify Core Tables Exist
-- Date: 2024-12-19
-- Purpose: Verify that required tables exist before applying enhancements
-- Run this first to ensure your base schema is in place

-- This script checks for the existence of core tables required by the scraping system
-- If any tables are missing, you'll need to create your base schema first

DO $$
DECLARE
    missing_tables TEXT[] := ARRAY[]::TEXT[];
    tbl_name TEXT;
BEGIN
    -- Check for required tables
    FOR tbl_name IN 
        SELECT unnest(ARRAY[
            'roasters',
            'coffees',
            'variants',
            'prices',
            'product_sources',
            'scrape_runs',
            'scrape_artifacts',
            'enrichments',
            'llm_cache',
            'coffee_images'
        ])
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND information_schema.tables.table_name = tbl_name
        ) THEN
            missing_tables := array_append(missing_tables, tbl_name);
        END IF;
    END LOOP;
    
    -- Report results
    IF array_length(missing_tables, 1) > 0 THEN
        RAISE NOTICE '⚠️  Missing tables detected: %', array_to_string(missing_tables, ', ');
        RAISE NOTICE 'Please create your base schema first before running migration 001';
    ELSE
        RAISE NOTICE '✅ All required tables exist. Safe to proceed with migration 001.';
    END IF;
END $$;

-- Check for required columns in scrape_runs
DO $$
DECLARE
    missing_columns TEXT[] := ARRAY[]::TEXT[];
    col_name TEXT;
BEGIN
    FOR col_name IN 
        SELECT unnest(ARRAY['id', 'started_at', 'status', 'stats_json', 'source_id'])
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns 
            WHERE information_schema.columns.table_name = 'scrape_runs' 
            AND information_schema.columns.column_name = col_name
        ) THEN
            missing_columns := array_append(missing_columns, col_name);
        END IF;
    END LOOP;
    
    IF array_length(missing_columns, 1) > 0 THEN
        RAISE NOTICE '⚠️  Missing columns in scrape_runs: %', array_to_string(missing_columns, ', ');
    ELSE
        RAISE NOTICE '✅ scrape_runs table structure is correct.';
    END IF;
END $$;

-- Check for required columns in scrape_artifacts
DO $$
DECLARE
    missing_columns TEXT[] := ARRAY[]::TEXT[];
    col_name TEXT;
BEGIN
    FOR col_name IN 
        SELECT unnest(ARRAY['id', 'scrape_run_id', 'url', 'created_at', 'validation_status'])
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns 
            WHERE information_schema.columns.table_name = 'scrape_artifacts' 
            AND information_schema.columns.column_name = col_name
        ) THEN
            missing_columns := array_append(missing_columns, col_name);
        END IF;
    END LOOP;
    
    IF array_length(missing_columns, 1) > 0 THEN
        RAISE NOTICE '⚠️  Missing columns in scrape_artifacts: %', array_to_string(missing_columns, ', ');
    ELSE
        RAISE NOTICE '✅ scrape_artifacts table structure is correct.';
    END IF;
END $$;

-- Summary
SELECT 
    'Schema Check Complete' AS status,
    'Review the notices above. If all checks pass, proceed with 001_enhance_scraping_schema.sql' AS next_step;

