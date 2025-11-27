-- Migration: Add Complete Sensory Parameters to rpc_upsert_coffee
-- Date: 2024-12-19
-- Description: Adds p_sweetness, p_bitterness, p_aftertaste, p_clarity parameters to rpc_upsert_coffee
-- Risk: Low (additive parameters with defaults, backward compatible)
-- Note: Completes sensory_params implementation - all 6 sensory parameters now supported

BEGIN;

-- ============================================================================
-- 1. DROP EXISTING FUNCTION TO PREVENT DUPLICATES
-- ============================================================================
-- Purpose: Drop existing function first to prevent function overloading issues
-- Note: In PostgreSQL, functions with different signatures are considered different functions
-- Using CASCADE to drop all overloads and dependent objects

DROP FUNCTION IF EXISTS rpc_upsert_coffee CASCADE;

-- ============================================================================
-- 2. MODIFY rpc_upsert_coffee FUNCTION TO ADD COMPLETE SENSORY PARAMETERS
-- ============================================================================
-- Purpose: Enable setting all sensory parameters during coffee creation/update
-- Impact: All sensory_params fields can now be populated via rpc_upsert_coffee
-- Backward Compatibility: New parameters have DEFAULT NULL, so existing calls continue to work
--
-- IMPORTANT: This includes ALL parameters from previous migrations:
-- - Migration 002: p_is_coffee
-- - Migration 005: geographic parameters (p_region, p_country, p_altitude) + geographic handling logic
-- - Migration 006: complete sensory parameters (p_sweetness, p_bitterness, p_aftertaste, p_clarity)
--
-- PREREQUISITE: Migration 005 must be applied first to create helper functions:
--   - get_or_create_region()
--   - get_or_create_estate()
-- 
-- If migration 005 hasn't been applied, geographic handling will be skipped with a notice.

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
    p_is_coffee boolean DEFAULT NULL,
    
    -- NEW: Complete sensory parameters
    p_sweetness numeric DEFAULT NULL,
    p_bitterness numeric DEFAULT NULL,
    p_aftertaste numeric DEFAULT NULL,
    p_clarity numeric DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_coffee_id uuid;
    v_existing_id uuid;
BEGIN
    -- Check if coffee already exists by platform_product_id and roaster_id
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
            updated_at = NOW(),
            
            -- Epic C.3: Tags & Notes
            tags = p_tags,
            
            -- Epic C.5: Varieties & Geographic
            varieties = p_varieties,
            
            -- Epic C.7: Text Cleaning
            seo_title = COALESCE(p_title_cleaned, seo_title),
            seo_desc = COALESCE(p_description_cleaned, seo_desc),
            
            -- NEW: Update is_coffee field if provided, otherwise keep existing value
            is_coffee = COALESCE(p_is_coffee, is_coffee)
        WHERE id = v_existing_id;
        
        v_coffee_id := v_existing_id;
    ELSE
        -- Insert new coffee
        INSERT INTO coffees (
            id, name, slug, roaster_id, description_md, direct_buy_url,
            platform_product_id, vendor_sku, status, decaf, roast_level,
            roast_level_raw, roast_style_raw, process, process_raw, bean_species,
            notes_raw, source_raw, created_at, updated_at,
            
            -- Epic C.3: Tags & Notes
            tags,
            
            -- Epic C.5: Varieties & Geographic
            varieties,
            
            -- Epic C.7: Text Cleaning
            seo_title, seo_desc,
            
            -- NEW: Add is_coffee column
            is_coffee
        ) VALUES (
            gen_random_uuid(), p_name, p_slug, p_roaster_id::uuid, p_description_md, p_direct_buy_url,
            p_platform_product_id, p_platform_product_id, p_status, p_decaf, p_roast_level,
            p_roast_level_raw, p_roast_style_raw, p_process, p_process_raw, p_bean_species,
            COALESCE(p_notes_raw, '{}'::jsonb), COALESCE(p_source_raw, '{}'::jsonb), NOW(), NOW(),
            
            -- Epic C.3: Tags & Notes
            p_tags,
            
            -- Epic C.5: Varieties & Geographic
            p_varieties,
            
            -- Epic C.7: Text Cleaning
            p_title_cleaned, p_description_cleaned,
            
            -- NEW: Default to true if not provided (assume coffee unless explicitly marked as non-coffee)
            COALESCE(p_is_coffee, true)
        ) RETURNING id INTO v_coffee_id;
    END IF;
    
    -- Handle Epic C.5: Geographic data in coffee_regions and coffee_estates tables
    -- NOTE: This requires helper functions from migration 005: get_or_create_region, get_or_create_estate
    -- If those functions don't exist, this block will fail - apply migration 005 first
    IF p_region IS NOT NULL OR p_country IS NOT NULL THEN
        DECLARE
            v_region_id uuid;
            v_estate_id uuid;
            v_state text;
            v_subregion text;
        BEGIN
            -- Parse region string if provided (format: "State, Subregion" or just "Subregion")
            IF p_region IS NOT NULL THEN
                IF p_region LIKE '%,%' THEN
                    v_state := TRIM(SPLIT_PART(p_region, ',', 1));
                    v_subregion := TRIM(SPLIT_PART(p_region, ',', 2));
                ELSE
                    v_subregion := TRIM(p_region);
                END IF;
            END IF;
            
            -- Get or create region (requires get_or_create_region from migration 005)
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
            
            -- Handle estate if altitude is provided (requires get_or_create_estate from migration 005)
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
        EXCEPTION
            WHEN undefined_function THEN
                -- Helper functions don't exist - geographic handling skipped
                -- This is expected if migration 005 hasn't been applied yet
                RAISE NOTICE 'Geographic helper functions not found. Apply migration 005 first to enable geographic data handling.';
        END;
    END IF;
    
    -- Handle Epic C.6: Sensory data in sensory_params table
    -- UPDATED: Now handles all 6 sensory parameters
    IF p_acidity IS NOT NULL OR p_body IS NOT NULL OR p_sweetness IS NOT NULL 
       OR p_bitterness IS NOT NULL OR p_aftertaste IS NOT NULL OR p_clarity IS NOT NULL 
       OR p_flavors IS NOT NULL THEN
        -- Check if sensory_params record exists
        IF EXISTS (SELECT 1 FROM sensory_params WHERE coffee_id = v_coffee_id) THEN
            -- Update existing sensory_params with all provided parameters
            UPDATE sensory_params SET
                acidity = COALESCE(p_acidity, acidity),
                body = COALESCE(p_body, body),
                sweetness = COALESCE(p_sweetness, sweetness),
                bitterness = COALESCE(p_bitterness, bitterness),
                aftertaste = COALESCE(p_aftertaste, aftertaste),
                clarity = COALESCE(p_clarity, clarity),
                updated_at = NOW()
            WHERE coffee_id = v_coffee_id;
        ELSE
            -- Insert new sensory_params with all provided parameters
            INSERT INTO sensory_params (
                coffee_id, acidity, body, sweetness, bitterness, aftertaste, clarity,
                confidence, source, notes, created_at, updated_at
            ) VALUES (
                v_coffee_id, 
                p_acidity, 
                p_body, 
                p_sweetness, 
                p_bitterness, 
                p_aftertaste, 
                p_clarity,
                'high', 
                'icb_inferred', 
                'Epic C.6 sensory data', 
                NOW(), 
                NOW()
            );
        END IF;
            
        -- Handle flavor notes
        IF p_flavors IS NOT NULL AND array_length(p_flavors, 1) > 0 THEN
            -- This would require additional logic to find/create flavor_note records
            -- For now, we'll store this in the notes field
            UPDATE sensory_params 
            SET notes = COALESCE(notes, '') || ' Flavors: ' || array_to_string(p_flavors, ', ')
            WHERE coffee_id = v_coffee_id;
        END IF;
    END IF;
    
    -- Handle Epic C.6: Hash data
    IF p_content_hash IS NOT NULL OR p_raw_hash IS NOT NULL THEN
        -- Store hash data in source_raw for now
        -- This could be moved to a separate table if needed
        UPDATE coffees 
        SET source_raw = COALESCE(source_raw, '{}'::jsonb) || 
            jsonb_build_object(
                'content_hash', p_content_hash,
                'raw_hash', p_raw_hash
            )
        WHERE id = v_coffee_id;
    END IF;
    
    RETURN v_coffee_id;
END;
$$;

-- ============================================================================
-- 2. ADD FUNCTION COMMENT
-- ============================================================================
-- Purpose: Document the new sensory parameters for future reference

COMMENT ON FUNCTION rpc_upsert_coffee(
    text, text, text, text, text, text, species_enum, process_enum, roast_level_enum,
    text, text, text, coffee_status_enum, boolean, boolean, text, text[], text[],
    text, text, integer, numeric, numeric, text[], grind_enum, text, text, text, text,
    jsonb, jsonb, boolean, numeric, numeric, numeric, numeric
) IS 
    'Upserts a coffee record and returns the coffee ID. '
    'Now includes complete sensory parameters: p_acidity, p_body, p_sweetness, p_bitterness, p_aftertaste, p_clarity. '
    'All sensory parameters are optional and default to NULL. '
    'If p_is_coffee is NULL: on INSERT defaults to true, on UPDATE keeps existing value.';

-- ============================================================================
-- VERIFICATION QUERIES (Run these after migration to verify)
-- ============================================================================

-- 1. Verify function exists with new parameters
SELECT 
    proname as function_name,
    pg_get_function_arguments(oid) as arguments,
    CASE 
        WHEN pg_get_function_arguments(oid) LIKE '%p_sweetness%' 
         AND pg_get_function_arguments(oid) LIKE '%p_bitterness%'
         AND pg_get_function_arguments(oid) LIKE '%p_aftertaste%'
         AND pg_get_function_arguments(oid) LIKE '%p_clarity%' THEN '✅ All sensory parameters found'
        ELSE '❌ Some sensory parameters NOT found'
    END as verification_status
FROM pg_proc
WHERE proname = 'rpc_upsert_coffee';

-- 2. Verify function can be called (syntax check only - won't execute)
-- Check that function accepts the correct number of parameters
SELECT 
    proname,
    pronargs as parameter_count,
    CASE 
        WHEN pronargs >= 35 THEN '✅ Function has correct parameter count (includes all sensory params)'
        ELSE '⚠️ Parameter count may be incorrect'
    END as parameter_check
FROM pg_proc
WHERE proname = 'rpc_upsert_coffee';

-- 3. Test function call with complete sensory parameters
-- NOTE: Replace the UUIDs with actual roaster_id from your database
-- This example uses gen_random_uuid() to generate valid UUIDs for testing
-- 
-- IMPORTANT: This will create a test coffee record. Delete it after verification if needed.
/*
DO $$
DECLARE
    v_test_roaster_id uuid := gen_random_uuid();
    v_test_product_id text := 'test-sensory-' || extract(epoch from now())::text;
    v_coffee_id uuid;
BEGIN
    -- Test INSERT with all sensory parameters
    v_coffee_id := rpc_upsert_coffee(
        p_roaster_id := v_test_roaster_id::text,
        p_platform_product_id := v_test_product_id,
        p_name := 'Test Coffee - Complete Sensory',
        p_slug := 'test-coffee-complete-sensory',
        p_description_md := 'Test description for complete sensory parameters',
        p_direct_buy_url := 'https://example.com/test',
        p_bean_species := 'arabica',
        p_process := 'washed',
        p_roast_level := 'medium',
        p_process_raw := 'Washed',
        p_roast_level_raw := 'Medium',
        p_roast_style_raw := 'City',
        -- Test all sensory parameters
        p_acidity := 8.5,
        p_body := 6.0,
        p_sweetness := 7.0,
        p_bitterness := 3.0,
        p_aftertaste := 8.0,
        p_clarity := 9.0
    );
    
    -- Verify all sensory parameters were set correctly
    IF EXISTS (
        SELECT 1 FROM sensory_params 
        WHERE coffee_id = v_coffee_id 
        AND acidity = 8.5
        AND body = 6.0
        AND sweetness = 7.0
        AND bitterness = 3.0
        AND aftertaste = 8.0
        AND clarity = 9.0
    ) THEN
        RAISE NOTICE '✅ Test PASSED: All sensory parameters set correctly';
    ELSE
        RAISE EXCEPTION '❌ Test FAILED: Sensory parameters not set correctly';
    END IF;
    
    -- Clean up test record
    DELETE FROM coffees WHERE id = v_coffee_id;
    RAISE NOTICE '✅ Test record cleaned up';
END $$;
*/

-- 4. Verify backward compatibility (function should work without new sensory params)
-- NOTE: This test also requires valid UUIDs. Uncomment and modify if needed.
/*
DO $$
DECLARE
    v_test_roaster_id uuid := gen_random_uuid();
    v_test_product_id text := 'test-backward-compat-sensory-' || extract(epoch from now())::text;
    v_coffee_id uuid;
BEGIN
    -- Test INSERT without new sensory parameters (should default to NULL)
    v_coffee_id := rpc_upsert_coffee(
        p_roaster_id := v_test_roaster_id::text,
        p_platform_product_id := v_test_product_id,
        p_name := 'Test Coffee - Backward Compat Sensory',
        p_slug := 'test-coffee-backward-compat-sensory',
        p_description_md := 'Test description',
        p_direct_buy_url := 'https://example.com/test',
        p_bean_species := 'arabica',
        p_process := 'washed',
        p_roast_level := 'medium',
        p_process_raw := 'Washed',
        p_roast_level_raw := 'Medium',
        p_roast_style_raw := 'City'
        -- New sensory parameters not provided - should default to NULL
    );
    
    -- Verify function worked (coffee was created)
    IF EXISTS (
        SELECT 1 FROM coffees 
        WHERE id = v_coffee_id
    ) THEN
        RAISE NOTICE '✅ Backward compatibility PASSED: Function works without new sensory params';
    ELSE
        RAISE EXCEPTION '❌ Backward compatibility FAILED: Function did not work';
    END IF;
    
    -- Clean up test record
    DELETE FROM coffees WHERE id = v_coffee_id;
    RAISE NOTICE '✅ Test record cleaned up';
END $$;
*/

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (If needed)
-- ============================================================================
-- Uncomment and run if you need to rollback this migration
-- Note: This will remove the new sensory parameters, reverting to previous version

/*
BEGIN;

-- Recreate function without new sensory parameters
-- (Copy the function definition from migration 002 without p_sweetness, p_bitterness, p_aftertaste, p_clarity)
-- This requires manually removing those parameters from the function signature and logic

COMMIT;
*/

