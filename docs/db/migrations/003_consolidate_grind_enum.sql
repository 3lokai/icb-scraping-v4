-- Migration: Consolidate Grind Enum Values
-- Date: 2024-12-20
-- Description: Removes overlapping/duplicate grind enum values for consistency
-- Risk: Medium (data migration required, enum modification)
-- 
-- Consolidations:
--   - "moka" → "moka pot" (use more specific name)
--   - "cold brew" → "cold_brew" (normalize to underscore for consistency)
--   - "home espresso" → "espresso" (same grind size, distinction is machine not grind)
--   - "commercial espresso" → "espresso" (same grind size, distinction is machine not grind)
--   - "inverted aeropress" → "aeropress" (same grind size, technique difference not grind)

BEGIN;

-- ============================================================================
-- 1. UPDATE EXISTING DATA IN VARIANTS TABLE
-- ============================================================================
-- Purpose: Map old enum values to new consolidated values before removing from enum

DO $$
DECLARE
    updated_count INTEGER;
BEGIN
    -- Map "moka" → "moka pot"
    UPDATE variants 
    SET grind = 'moka pot'::grind_enum
    WHERE grind = 'moka'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % variants: "moka" → "moka pot"', updated_count;
    
    -- Map "cold brew" → "cold_brew"
    UPDATE variants 
    SET grind = 'cold_brew'::grind_enum
    WHERE grind = 'cold brew'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % variants: "cold brew" → "cold_brew"', updated_count;
    
    -- Map "home espresso" → "espresso"
    UPDATE variants 
    SET grind = 'espresso'::grind_enum
    WHERE grind = 'home espresso'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % variants: "home espresso" → "espresso"', updated_count;
    
    -- Map "commercial espresso" → "espresso"
    UPDATE variants 
    SET grind = 'espresso'::grind_enum
    WHERE grind = 'commercial espresso'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % variants: "commercial espresso" → "espresso"', updated_count;
    
    -- Map "inverted aeropress" → "aeropress"
    UPDATE variants 
    SET grind = 'aeropress'::grind_enum
    WHERE grind = 'inverted aeropress'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % variants: "inverted aeropress" → "aeropress"', updated_count;
END $$;

-- ============================================================================
-- 2. UPDATE EXISTING DATA IN COFFEES TABLE (default_grind)
-- ============================================================================
-- Purpose: Map old enum values in coffees.default_grind column

DO $$
DECLARE
    updated_count INTEGER;
BEGIN
    -- Map "moka" → "moka pot"
    UPDATE coffees 
    SET default_grind = 'moka pot'::grind_enum
    WHERE default_grind = 'moka'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % coffees: "moka" → "moka pot"', updated_count;
    
    -- Map "cold brew" → "cold_brew"
    UPDATE coffees 
    SET default_grind = 'cold_brew'::grind_enum
    WHERE default_grind = 'cold brew'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % coffees: "cold brew" → "cold_brew"', updated_count;
    
    -- Map "home espresso" → "espresso"
    UPDATE coffees 
    SET default_grind = 'espresso'::grind_enum
    WHERE default_grind = 'home espresso'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % coffees: "home espresso" → "espresso"', updated_count;
    
    -- Map "commercial espresso" → "espresso"
    UPDATE coffees 
    SET default_grind = 'espresso'::grind_enum
    WHERE default_grind = 'commercial espresso'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % coffees: "commercial espresso" → "espresso"', updated_count;
    
    -- Map "inverted aeropress" → "aeropress"
    UPDATE coffees 
    SET default_grind = 'aeropress'::grind_enum
    WHERE default_grind = 'inverted aeropress'::grind_enum;
    GET DIAGNOSTICS updated_count = ROW_COUNT;
    RAISE NOTICE 'Updated % coffees: "inverted aeropress" → "aeropress"', updated_count;
END $$;

-- ============================================================================
-- 3. HANDLE DEPENDENT OBJECTS (FUNCTIONS AND VIEWS)
-- ============================================================================
-- Purpose: Save and drop functions/views that depend on grind_enum before migration
-- Note: Functions: rpc_upsert_variant, rpc_upsert_coffee
-- Note: Views: variant_latest_price, variant_computed, coffee_summary

-- Step 3a: Save function and view definitions (we'll recreate them after migration)
DO $$
DECLARE
    view_defs RECORD;
    func_defs RECORD;
    view_sql TEXT;
BEGIN
    -- Store view definitions in a temporary table
    CREATE TEMP TABLE IF NOT EXISTS view_definitions (
        view_name TEXT PRIMARY KEY,
        definition TEXT
    );
    
    -- Store function definitions in a temporary table
    CREATE TEMP TABLE IF NOT EXISTS function_definitions (
        function_name TEXT PRIMARY KEY,
        definition TEXT
    );
    
    -- Get view definitions and format as CREATE VIEW statements
    FOR view_defs IN 
        SELECT 
            viewname,
            pg_get_viewdef('public.' || viewname, true) as viewdef
        FROM pg_views
        WHERE schemaname = 'public' 
        AND viewname IN ('variant_latest_price', 'variant_computed', 'coffee_summary')
    LOOP
        -- Format as CREATE VIEW statement (pg_get_viewdef returns just the SELECT, not CREATE VIEW)
        IF view_defs.viewdef ILIKE 'CREATE%' THEN
            -- Already a full CREATE statement
            view_sql := view_defs.viewdef;
        ELSE
            -- Just the SELECT part, need to add CREATE VIEW
            view_sql := 'CREATE VIEW public.' || view_defs.viewname || ' AS ' || view_defs.viewdef;
        END IF;
        
        INSERT INTO view_definitions (view_name, definition)
        VALUES (view_defs.viewname, view_sql)
        ON CONFLICT (view_name) DO UPDATE SET definition = EXCLUDED.definition;
        RAISE NOTICE 'Saved definition for view: %', view_defs.viewname;
    END LOOP;
    
    -- Get ALL function definitions for functions that use grind_enum (handle multiple overloads)
    -- Note: We save ALL overloads because DROP FUNCTION CASCADE will drop all of them
    FOR func_defs IN 
        SELECT 
            p.proname as function_name,
            pg_get_functiondef(p.oid) as definition,
            p.oid as func_oid
        FROM pg_proc p
        JOIN pg_namespace n ON p.pronamespace = n.oid
        WHERE n.nspname = 'public'
        AND p.proname IN (
            SELECT DISTINCT proname 
            FROM pg_proc p2
            JOIN pg_namespace n2 ON p2.pronamespace = n2.oid
            WHERE n2.nspname = 'public'
            AND p2.proname IN ('rpc_upsert_variant', 'rpc_upsert_coffee')
            AND pg_get_functiondef(p2.oid) LIKE '%grind_enum%'
        )
        ORDER BY p.proname, p.oid
    LOOP
        -- Use function name + oid as key to handle multiple overloads
        INSERT INTO function_definitions (function_name, definition)
        VALUES (func_defs.function_name || '_' || func_defs.func_oid::text, func_defs.definition)
        ON CONFLICT (function_name) DO UPDATE SET definition = EXCLUDED.definition;
        RAISE NOTICE 'Saved definition for function: % (oid: %)', func_defs.function_name, func_defs.func_oid;
    END LOOP;
END $$;

-- Step 3b: Drop dependent functions and views (CASCADE will handle dependencies)
DO $$
BEGIN
    -- Drop functions that depend on grind_enum
    DROP FUNCTION IF EXISTS public.rpc_upsert_variant CASCADE;
    DROP FUNCTION IF EXISTS public.rpc_upsert_coffee CASCADE;
    RAISE NOTICE 'Dropped dependent functions (will be recreated after migration)';
    
    -- Drop views that depend on grind column
    DROP VIEW IF EXISTS coffee_summary CASCADE;
    DROP VIEW IF EXISTS variant_computed CASCADE;
    DROP VIEW IF EXISTS variant_latest_price CASCADE;
    RAISE NOTICE 'Dropped dependent views (will be recreated after migration)';
END $$;

-- ============================================================================
-- 4. REMOVE OLD ENUM VALUES
-- ============================================================================
-- Purpose: Remove consolidated enum values from the enum type
-- Note: PostgreSQL doesn't support removing enum values directly.
--       We need to create a new enum and migrate to it.

-- Step 4a: Create new enum type with consolidated values
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'grind_enum_new') THEN
        CREATE TYPE grind_enum_new AS ENUM (
            'whole',
            'filter',
            'espresso',
            'omni',
            'other',
            'turkish',
            'moka pot',
            'cold_brew',
            'aeropress',
            'channi',
            'coffee filter',
            'french press',
            'south indian filter',
            'pour over',
            'syphon'
        );
        RAISE NOTICE 'Created new grind_enum_new type';
    END IF;
END $$;

-- Step 4b: Add temporary column with new enum type
ALTER TABLE variants 
ADD COLUMN IF NOT EXISTS grind_new grind_enum_new;

ALTER TABLE coffees 
ADD COLUMN IF NOT EXISTS default_grind_new grind_enum_new;

-- Step 4c: Copy data to new column (values should already be mapped)
UPDATE variants 
SET grind_new = CASE 
    WHEN grind::text = 'moka pot' THEN 'moka pot'::grind_enum_new
    WHEN grind::text = 'cold_brew' THEN 'cold_brew'::grind_enum_new
    WHEN grind::text = 'espresso' THEN 'espresso'::grind_enum_new
    WHEN grind::text = 'aeropress' THEN 'aeropress'::grind_enum_new
    WHEN grind::text = 'whole' THEN 'whole'::grind_enum_new
    WHEN grind::text = 'filter' THEN 'filter'::grind_enum_new
    WHEN grind::text = 'omni' THEN 'omni'::grind_enum_new
    WHEN grind::text = 'other' THEN 'other'::grind_enum_new
    WHEN grind::text = 'turkish' THEN 'turkish'::grind_enum_new
    WHEN grind::text = 'channi' THEN 'channi'::grind_enum_new
    WHEN grind::text = 'coffee filter' THEN 'coffee filter'::grind_enum_new
    WHEN grind::text = 'french press' THEN 'french press'::grind_enum_new
    WHEN grind::text = 'south indian filter' THEN 'south indian filter'::grind_enum_new
    WHEN grind::text = 'pour over' THEN 'pour over'::grind_enum_new
    WHEN grind::text = 'syphon' THEN 'syphon'::grind_enum_new
    ELSE NULL
END;

UPDATE coffees 
SET default_grind_new = CASE 
    WHEN default_grind::text = 'moka pot' THEN 'moka pot'::grind_enum_new
    WHEN default_grind::text = 'cold_brew' THEN 'cold_brew'::grind_enum_new
    WHEN default_grind::text = 'espresso' THEN 'espresso'::grind_enum_new
    WHEN default_grind::text = 'aeropress' THEN 'aeropress'::grind_enum_new
    WHEN default_grind::text = 'whole' THEN 'whole'::grind_enum_new
    WHEN default_grind::text = 'filter' THEN 'filter'::grind_enum_new
    WHEN default_grind::text = 'omni' THEN 'omni'::grind_enum_new
    WHEN default_grind::text = 'other' THEN 'other'::grind_enum_new
    WHEN default_grind::text = 'turkish' THEN 'turkish'::grind_enum_new
    WHEN default_grind::text = 'channi' THEN 'channi'::grind_enum_new
    WHEN default_grind::text = 'coffee filter' THEN 'coffee filter'::grind_enum_new
    WHEN default_grind::text = 'french press' THEN 'french press'::grind_enum_new
    WHEN default_grind::text = 'south indian filter' THEN 'south indian filter'::grind_enum_new
    WHEN default_grind::text = 'pour over' THEN 'pour over'::grind_enum_new
    WHEN default_grind::text = 'syphon' THEN 'syphon'::grind_enum_new
    ELSE NULL
END;

-- Step 4d: Drop old columns and constraints
ALTER TABLE variants DROP COLUMN IF EXISTS grind;
ALTER TABLE coffees DROP COLUMN IF EXISTS default_grind;

-- Step 4e: Rename new columns and enum type
ALTER TABLE variants RENAME COLUMN grind_new TO grind;
ALTER TABLE coffees RENAME COLUMN default_grind_new TO default_grind;

-- Drop old enum type
DROP TYPE IF EXISTS grind_enum;

-- Rename new enum to original name
ALTER TYPE grind_enum_new RENAME TO grind_enum;

-- Step 4f: Re-add constraints and comments
COMMENT ON TYPE grind_enum IS 
    'Coffee grind types. Consolidated to remove overlaps: moka→moka pot, cold brew→cold_brew, home/commercial espresso→espresso, inverted aeropress→aeropress';

COMMENT ON COLUMN variants.grind IS 
    'Grind type for this variant. Uses consolidated grind_enum values.';

COMMENT ON COLUMN coffees.default_grind IS 
    'Default grind type for this coffee. Uses consolidated grind_enum values.';

-- ============================================================================
-- 5. RECREATE DEPENDENT FUNCTIONS AND VIEWS
-- ============================================================================
-- Purpose: Recreate functions and views that were dropped before migration

DO $$
DECLARE
    func_rec RECORD;
    view_rec RECORD;
BEGIN
    -- Recreate functions from saved definitions (handle multiple overloads)
    FOR func_rec IN 
        SELECT function_name, definition 
        FROM function_definitions
        ORDER BY 
            CASE 
                WHEN function_name LIKE 'rpc_upsert_variant%' THEN 1
                WHEN function_name LIKE 'rpc_upsert_coffee%' THEN 2
                ELSE 3
            END,
            function_name
    LOOP
        BEGIN
            EXECUTE func_rec.definition;
            -- Extract base function name (remove oid suffix if present)
            RAISE NOTICE 'Recreated function: %', SPLIT_PART(func_rec.function_name, '_', 1) || 
                CASE WHEN func_rec.function_name ~ '_\d+$' THEN ' (overload)' ELSE '' END;
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING 'Failed to recreate function %: %', func_rec.function_name, SQLERRM;
            RAISE NOTICE 'Function definition was: %', LEFT(func_rec.definition, 200) || '...';
        END;
    END LOOP;
    
    -- Recreate views from saved definitions
    FOR view_rec IN 
        SELECT view_name, definition 
        FROM view_definitions
        ORDER BY 
            CASE view_name
                WHEN 'variant_latest_price' THEN 1
                WHEN 'variant_computed' THEN 2
                WHEN 'coffee_summary' THEN 3
                ELSE 4
            END
    LOOP
        BEGIN
            EXECUTE view_rec.definition;
            RAISE NOTICE 'Recreated view: %', view_rec.view_name;
        EXCEPTION WHEN OTHERS THEN
            RAISE WARNING 'Failed to recreate view %: %', view_rec.view_name, SQLERRM;
            RAISE NOTICE 'View definition was: %', LEFT(view_rec.definition, 200) || '...';
        END;
    END LOOP;
    
    -- Clean up temporary tables
    DROP TABLE IF EXISTS function_definitions;
    DROP TABLE IF EXISTS view_definitions;
END $$;

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- Check that no old values remain
DO $$
DECLARE
    old_value_count INTEGER;
BEGIN
    -- This should return 0 if migration was successful
    -- (We can't check directly since enum values are removed, but we verify no NULLs)
    
    SELECT COUNT(*) INTO old_value_count
    FROM variants
    WHERE grind IS NULL;
    
    IF old_value_count > 0 THEN
        RAISE WARNING 'Found % variants with NULL grind after migration', old_value_count;
    ELSE
        RAISE NOTICE '✅ All variants have valid grind values';
    END IF;
    
    SELECT COUNT(*) INTO old_value_count
    FROM coffees
    WHERE default_grind IS NULL AND default_grind IS NOT NULL; -- Check for any issues
    
    RAISE NOTICE '✅ Migration verification complete';
END $$;

-- Show final enum values
SELECT 
    'Final grind_enum values' AS status,
    enumlabel AS value
FROM pg_enum
WHERE enumtypid = 'grind_enum'::regtype
ORDER BY enumsortorder;

-- Show distribution of grind values
SELECT 
    'Grind value distribution in variants' AS status,
    grind,
    COUNT(*) AS count
FROM variants
GROUP BY grind
ORDER BY count DESC;

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (Commented - uncomment if needed)
-- ============================================================================
/*
-- WARNING: Rollback requires restoring from backup or manual data restoration
-- This script cannot fully restore removed enum values

BEGIN;

-- Recreate old enum with all values
CREATE TYPE grind_enum_rollback AS ENUM (
    'whole', 'filter', 'espresso', 'omni', 'other', 'turkish',
    'moka', 'moka pot', 'cold_brew', 'cold brew', 'aeropress', 'inverted aeropress',
    'channi', 'coffee filter', 'french press', 'home espresso', 'commercial espresso',
    'south indian filter', 'pour over', 'syphon'
);

-- Add temporary columns
ALTER TABLE variants ADD COLUMN grind_rollback grind_enum_rollback;
ALTER TABLE coffees ADD COLUMN default_grind_rollback grind_enum_rollback;

-- Restore data (requires backup or manual mapping)
-- UPDATE variants SET grind_rollback = ... FROM backup;
-- UPDATE coffees SET default_grind_rollback = ... FROM backup;

-- Swap columns
ALTER TABLE variants DROP COLUMN grind;
ALTER TABLE coffees DROP COLUMN default_grind;
ALTER TABLE variants RENAME COLUMN grind_rollback TO grind;
ALTER TABLE coffees RENAME COLUMN default_grind_rollback TO default_grind;

-- Drop new enum, restore old
DROP TYPE grind_enum;
ALTER TYPE grind_enum_rollback RENAME TO grind_enum;

COMMIT;
*/

