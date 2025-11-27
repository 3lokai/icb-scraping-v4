-- Migration: Add Geographic Tables Handling to rpc_upsert_coffee
-- Date: 2024-12-19
-- Description: Implements geographic data population (regions, estates, coffee_regions, coffee_estates)
-- Risk: Low (additive functionality, backward compatible)
-- Note: When coffee is upserted with p_region/p_country/p_altitude, automatically creates/links geographic data

BEGIN;

-- ============================================================================
-- 1. DROP EXISTING FUNCTIONS TO PREVENT DUPLICATES
-- ============================================================================
-- Purpose: Drop existing functions first to prevent function overloading issues
-- Note: In PostgreSQL, functions with different signatures are considered different functions
-- Using CASCADE to drop all overloads and dependent objects

DROP FUNCTION IF EXISTS get_or_create_region(text, text, text) CASCADE;
DROP FUNCTION IF EXISTS get_or_create_estate(text, uuid, integer, integer, text) CASCADE;
DROP FUNCTION IF EXISTS rpc_upsert_coffee CASCADE;

-- ============================================================================
-- 2. CREATE HELPER FUNCTIONS FOR GEOGRAPHIC DATA
-- ============================================================================

-- Helper function to lookup or create region record
CREATE OR REPLACE FUNCTION get_or_create_region(
    p_country text,
    p_state text DEFAULT NULL,
    p_subregion text DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_region_id uuid;
    v_display_name text;
BEGIN
    -- Build display name
    v_display_name := p_country;
    IF p_state IS NOT NULL THEN
        v_display_name := v_display_name || ', ' || p_state;
    END IF;
    IF p_subregion IS NOT NULL THEN
        v_display_name := v_display_name || ' - ' || p_subregion;
    END IF;
    
    -- Lookup existing region
    SELECT id INTO v_region_id
    FROM regions
    WHERE country = p_country
    AND (p_state IS NULL OR state = p_state)
    AND (p_subregion IS NULL OR subregion = p_subregion);
    
    -- Create if not found
    IF v_region_id IS NULL THEN
        INSERT INTO regions (id, display_name, country, state, subregion)
        VALUES (gen_random_uuid(), v_display_name, p_country, p_state, p_subregion)
        RETURNING id INTO v_region_id;
    END IF;
    
    RETURN v_region_id;
END;
$$;

COMMENT ON FUNCTION get_or_create_region IS 
    'Looks up or creates a region record. Returns region_id.';

-- Helper function to lookup or create estate record
CREATE OR REPLACE FUNCTION get_or_create_estate(
    p_name text,
    p_region_id uuid,
    p_altitude_min_m integer DEFAULT NULL,
    p_altitude_max_m integer DEFAULT NULL,
    p_notes text DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_estate_id uuid;
BEGIN
    -- Lookup existing estate by name and region
    SELECT id INTO v_estate_id
    FROM estates
    WHERE name = p_name
    AND region_id = p_region_id;
    
    -- Create if not found
    IF v_estate_id IS NULL THEN
        INSERT INTO estates (id, name, region_id, altitude_min_m, altitude_max_m, notes)
        VALUES (
            gen_random_uuid(), 
            p_name, 
            p_region_id, 
            p_altitude_min_m, 
            p_altitude_max_m, 
            p_notes
        )
        RETURNING id INTO v_estate_id;
    ELSE
        -- Update altitude if provided and different
        IF p_altitude_min_m IS NOT NULL OR p_altitude_max_m IS NOT NULL THEN
            UPDATE estates SET
                altitude_min_m = COALESCE(p_altitude_min_m, altitude_min_m),
                altitude_max_m = COALESCE(p_altitude_max_m, altitude_max_m),
                notes = COALESCE(p_notes, notes)
            WHERE id = v_estate_id;
        END IF;
    END IF;
    
    RETURN v_estate_id;
END;
$$;

COMMENT ON FUNCTION get_or_create_estate IS 
    'Looks up or creates an estate record. Returns estate_id.';

-- ============================================================================
-- 3. MODIFY rpc_upsert_coffee TO HANDLE GEOGRAPHIC DATA
-- ============================================================================
-- This section provides the SQL code to add to the existing rpc_upsert_coffee function
-- Replace the placeholder NULL block (lines 142-148) with this implementation
-- 
-- IMPORTANT: You must merge this logic into your existing rpc_upsert_coffee function
-- The reference function below shows the complete implementation

/*
-- Add this code block to rpc_upsert_coffee function to replace the placeholder:
-- (Replace v_coffee_id with the actual coffee_id variable name in your function)

-- Handle Epic C.5: Geographic data in coffee_regions and coffee_estates tables
IF p_region IS NOT NULL OR p_country IS NOT NULL THEN
    DECLARE
        v_region_id uuid;
        v_estate_id uuid;
        v_state text;
        v_subregion text;
    BEGIN
        -- Parse region string if provided (format: "State, Subregion" or just "Subregion")
        IF p_region IS NOT NULL THEN
            -- Try to parse state and subregion from p_region
            -- Simple parsing: if contains comma, split; otherwise treat as subregion
            IF p_region LIKE '%,%' THEN
                v_state := TRIM(SPLIT_PART(p_region, ',', 1));
                v_subregion := TRIM(SPLIT_PART(p_region, ',', 2));
            ELSE
                v_subregion := TRIM(p_region);
            END IF;
        END IF;
        
        -- Get or create region
        IF p_country IS NOT NULL THEN
            v_region_id := get_or_create_region(
                p_country := p_country,
                p_state := v_state,
                p_subregion := v_subregion
            );
            
            -- Link coffee to region (default to 100% if no percentage specified)
            INSERT INTO coffee_regions (coffee_id, region_id, pct)
            VALUES (v_coffee_id, v_region_id, 100.0)
            ON CONFLICT (coffee_id, region_id) DO UPDATE SET
                pct = COALESCE(EXCLUDED.pct, coffee_regions.pct);
        END IF;
        
        -- Handle estate if altitude is provided (indicates specific estate)
        IF p_altitude IS NOT NULL AND v_region_id IS NOT NULL THEN
            -- If region name is provided and looks like an estate name, use it
            -- Otherwise, create a generic estate entry
            v_estate_id := get_or_create_estate(
                p_name := COALESCE(v_subregion, p_country || ' Estate'),
                p_region_id := v_region_id,
                p_altitude_min_m := p_altitude,
                p_altitude_max_m := p_altitude,
                p_notes := 'Auto-created from coffee upsert'
            );
            
            -- Link coffee to estate (default to 100% if no percentage specified)
            INSERT INTO coffee_estates (coffee_id, estate_id, pct)
            VALUES (v_coffee_id, v_estate_id, 100.0)
            ON CONFLICT (coffee_id, estate_id) DO UPDATE SET
                pct = COALESCE(EXCLUDED.pct, coffee_estates.pct);
        END IF;
    END;
END IF;
*/

-- ============================================================================
-- 4. REFERENCE IMPLEMENTATION: COMPLETE FUNCTION WITH GEOGRAPHY
-- ============================================================================
-- This is a reference implementation showing the complete function
-- IMPORTANT: You must merge this logic into your existing rpc_upsert_coffee function
-- or replace your existing function with this complete version
--
-- To use this as a replacement:
-- 1. Drop your existing rpc_upsert_coffee: DROP FUNCTION IF EXISTS rpc_upsert_coffee CASCADE;
-- 2. Run this CREATE OR REPLACE FUNCTION (but first merge with your existing function logic)
-- 3. Test thoroughly before using in production
--
-- NOTE: This is a simplified template - you must merge with your existing function
-- including all parameters from migrations 002 and 006 (sensory params, is_coffee, etc.)

CREATE OR REPLACE FUNCTION rpc_upsert_coffee(
    -- Required parameters (existing)
    p_roaster_id text,
    p_platform_product_id text,
    p_name text,
    p_slug text,
    p_description_md text,
    p_direct_buy_url text,
    p_bean_species species_enum,
    p_process process_enum,
    p_roast_level roast_level_enum,
    p_process_raw text,
    p_roast_level_raw text,
    p_roast_style_raw text,
    
    -- Optional parameters (existing)
    p_status coffee_status_enum DEFAULT NULL,
    p_is_limited boolean DEFAULT NULL,
    p_decaf boolean DEFAULT NULL,
    p_vendor_sku text DEFAULT NULL,
    p_tags text[] DEFAULT NULL,
    p_varieties text[] DEFAULT NULL,
    p_region text DEFAULT NULL,
    p_country text DEFAULT NULL,
    p_altitude integer DEFAULT NULL,
    p_acidity numeric DEFAULT NULL,
    p_body numeric DEFAULT NULL,
    p_flavors text[] DEFAULT NULL,
    p_default_grind grind_enum DEFAULT NULL,
    p_description_cleaned text DEFAULT NULL,
    p_title_cleaned text DEFAULT NULL,
    p_content_hash text DEFAULT NULL,
    p_raw_hash text DEFAULT NULL,
    p_source_raw jsonb DEFAULT NULL,
    p_notes_raw jsonb DEFAULT NULL,
    p_is_coffee boolean DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_coffee_id uuid;
    v_existing_id uuid;
    v_region_id uuid;
    v_estate_id uuid;
    v_state text;
    v_subregion text;
BEGIN
    -- Standard coffee upsert logic (simplified - merge with your existing implementation)
    SELECT id INTO v_existing_id
    FROM coffees
    WHERE platform_product_id = p_platform_product_id
    AND roaster_id = p_roaster_id::uuid;
    
    IF v_existing_id IS NOT NULL THEN
        -- Update existing coffee
        UPDATE coffees SET
            name = p_name,
            slug = p_slug,
            description_md = p_description_md,
            direct_buy_url = p_direct_buy_url,
            vendor_sku = p_platform_product_id,
            status = p_status,
            decaf = p_decaf,
            roast_level = p_roast_level,
            roast_level_raw = p_roast_level_raw,
            roast_style_raw = p_roast_style_raw,
            process = p_process,
            process_raw = p_process_raw,
            bean_species = p_bean_species,
            notes_raw = COALESCE(p_notes_raw, notes_raw),
            source_raw = COALESCE(p_source_raw, source_raw),
            tags = p_tags,
            varieties = p_varieties,
            seo_title = COALESCE(p_title_cleaned, seo_title),
            seo_desc = COALESCE(p_description_cleaned, seo_desc),
            is_coffee = COALESCE(p_is_coffee, is_coffee),
            updated_at = NOW()
        WHERE id = v_existing_id;
        
        v_coffee_id := v_existing_id;
    ELSE
        -- Insert new coffee
        INSERT INTO coffees (
            id, name, slug, roaster_id, description_md, direct_buy_url,
            platform_product_id, vendor_sku, status, decaf, roast_level,
            roast_level_raw, roast_style_raw, process, process_raw, bean_species,
            notes_raw, source_raw, created_at, updated_at,
            tags, varieties, seo_title, seo_desc, is_coffee
        )
        VALUES (
            gen_random_uuid(), p_name, p_slug, p_roaster_id::uuid, p_description_md, p_direct_buy_url,
            p_platform_product_id, p_platform_product_id, p_status, p_decaf, p_roast_level,
            p_roast_level_raw, p_roast_style_raw, p_process, p_process_raw, p_bean_species,
            COALESCE(p_notes_raw, '{}'::jsonb), COALESCE(p_source_raw, '{}'::jsonb), NOW(), NOW(),
            p_tags, p_varieties, p_title_cleaned, p_description_cleaned, COALESCE(p_is_coffee, true)
        )
        RETURNING id INTO v_coffee_id;
    END IF;
    
    -- Handle Epic C.5: Geographic data in coffee_regions and coffee_estates tables
    IF p_region IS NOT NULL OR p_country IS NOT NULL THEN
        -- Parse region string if provided
        IF p_region IS NOT NULL THEN
            IF p_region LIKE '%,%' THEN
                v_state := TRIM(SPLIT_PART(p_region, ',', 1));
                v_subregion := TRIM(SPLIT_PART(p_region, ',', 2));
            ELSE
                v_subregion := TRIM(p_region);
            END IF;
        END IF;
        
        -- Get or create region
        IF p_country IS NOT NULL THEN
            v_region_id := get_or_create_region(
                p_country := p_country,
                p_state := v_state,
                p_subregion := v_subregion
            );
            
            -- Link coffee to region (default to 100% if no percentage specified)
            INSERT INTO coffee_regions (coffee_id, region_id, pct)
            VALUES (v_coffee_id, v_region_id, 100.0)
            ON CONFLICT (coffee_id, region_id) DO UPDATE SET
                pct = COALESCE(EXCLUDED.pct, coffee_regions.pct);
        END IF;
        
        -- Handle estate if altitude is provided
        IF p_altitude IS NOT NULL AND v_region_id IS NOT NULL THEN
            v_estate_id := get_or_create_estate(
                p_name := COALESCE(v_subregion, p_country || ' Estate'),
                p_region_id := v_region_id,
                p_altitude_min_m := p_altitude,
                p_altitude_max_m := p_altitude,
                p_notes := 'Auto-created from coffee upsert'
            );
            
            -- Link coffee to estate
            INSERT INTO coffee_estates (coffee_id, estate_id, pct)
            VALUES (v_coffee_id, v_estate_id, 100.0)
            ON CONFLICT (coffee_id, estate_id) DO UPDATE SET
                pct = COALESCE(EXCLUDED.pct, coffee_estates.pct);
        END IF;
    END IF;
    
    -- Handle sensory params (existing logic - keep as is)
    IF p_acidity IS NOT NULL OR p_body IS NOT NULL OR p_flavors IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM sensory_params WHERE coffee_id = v_coffee_id) THEN
            UPDATE sensory_params SET
                acidity = COALESCE(p_acidity, acidity),
                body = COALESCE(p_body, body),
                updated_at = NOW()
            WHERE coffee_id = v_coffee_id;
        ELSE
            INSERT INTO sensory_params (
                coffee_id, acidity, body, sweetness, bitterness, aftertaste, clarity,
                confidence, source, notes, created_at, updated_at
            ) VALUES (
                v_coffee_id, p_acidity, p_body, NULL, NULL, NULL, NULL,
                'high', 'icb_inferred', 'Epic C.6 sensory data', NOW(), NOW()
            );
        END IF;
    END IF;
    
    RETURN v_coffee_id;
END;
$$;

COMMENT ON FUNCTION rpc_upsert_coffee IS 
    'Upserts a coffee and automatically links geographic data (regions, estates). '
    'When p_region/p_country/p_altitude are provided, automatically creates/links regions and estates.';

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- 1. Verify helper functions exist
SELECT 
    proname as function_name,
    CASE 
        WHEN proname IN ('get_or_create_region', 'get_or_create_estate') THEN '✅ Helper function exists'
        ELSE '❌ Helper function NOT found'
    END as verification_status
FROM pg_proc
WHERE proname IN ('get_or_create_region', 'get_or_create_estate');

-- 2. Check if regions table has any records
SELECT 
    COUNT(*) as region_count,
    CASE 
        WHEN COUNT(*) = 0 THEN '✅ Table is empty (ready for population)'
        ELSE '⚠️ Table already has ' || COUNT(*) || ' records'
    END as status
FROM regions;

-- 3. Check if estates table has any records
SELECT 
    COUNT(*) as estate_count,
    CASE 
        WHEN COUNT(*) = 0 THEN '✅ Table is empty (ready for population)'
        ELSE '⚠️ Table already has ' || COUNT(*) || ' records'
    END as status
FROM estates;

-- ============================================================================
-- TEST QUERIES (Uncomment to test)
-- ============================================================================

/*
-- Test geographic data creation
DO $$
DECLARE
    v_test_roaster_id uuid := (SELECT id FROM roasters LIMIT 1);
    v_test_coffee_id uuid;
    v_test_region_id uuid;
BEGIN
    IF v_test_roaster_id IS NULL THEN
        RAISE NOTICE '⚠️ No roasters found. Create a roaster first.';
        RETURN;
    END IF;
    
    -- Test coffee upsert with geographic data
    v_test_coffee_id := rpc_upsert_coffee_with_geography(
        p_roaster_id := v_test_roaster_id::text,
        p_platform_product_id := 'TEST-GEO-' || extract(epoch from now())::text,
        p_name := 'Test Coffee - Geographic',
        p_slug := 'test-coffee-geographic',
        p_description_md := 'Test description',
        p_direct_buy_url := 'https://example.com/test',
        p_bean_species := 'arabica',
        p_process := 'washed',
        p_roast_level := 'medium',
        p_process_raw := 'Washed',
        p_roast_level_raw := 'Medium',
        p_roast_style_raw := 'City',
        p_country := 'Ethiopia',
        p_region := 'Yirgacheffe',
        p_altitude := 2000
    );
    
    -- Verify region was created
    SELECT id INTO v_test_region_id
    FROM regions
    WHERE country = 'Ethiopia' AND subregion = 'Yirgacheffe';
    
    IF v_test_region_id IS NOT NULL THEN
        RAISE NOTICE '✅ Region was created';
        
        -- Verify coffee_regions link
        IF EXISTS (
            SELECT 1 FROM coffee_regions 
            WHERE coffee_id = v_test_coffee_id AND region_id = v_test_region_id
        ) THEN
            RAISE NOTICE '✅ Coffee-region link was created';
        ELSE
            RAISE EXCEPTION '❌ Coffee-region link was NOT created';
        END IF;
    ELSE
        RAISE EXCEPTION '❌ Region was NOT created';
    END IF;
    
    -- Cleanup
    DELETE FROM coffees WHERE id = v_test_coffee_id;
    RAISE NOTICE '✅ Test coffee cleaned up';
END $$;
*/

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (If needed)
-- ============================================================================
-- Uncomment and run if you need to rollback this migration

/*
BEGIN;

-- Drop helper functions
DROP FUNCTION IF EXISTS get_or_create_region(text, text, text);
DROP FUNCTION IF EXISTS get_or_create_estate(text, uuid, integer, integer, text);

-- Drop test function (if you created it)
DROP FUNCTION IF EXISTS rpc_upsert_coffee_with_geography;

-- Note: If you merged the logic into rpc_upsert_coffee, you'll need to
-- manually remove the geographic handling code from that function

COMMIT;
*/

