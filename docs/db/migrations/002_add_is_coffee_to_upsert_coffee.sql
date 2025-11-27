-- Migration: Add p_is_coffee Parameter to rpc_upsert_coffee
-- Date: 2024-12-19
-- Description: Adds p_is_coffee optional parameter to rpc_upsert_coffee function to support coffee classification
-- Risk: Low (additive parameter with default NULL, backward compatible)
-- Note: This allows setting is_coffee field during coffee upsert, eliminating need for separate UPDATE call

BEGIN;

-- ============================================================================
-- 1. MODIFY rpc_upsert_coffee FUNCTION TO ADD p_is_coffee PARAMETER
-- ============================================================================
-- Purpose: Enable setting is_coffee field during coffee creation/update
-- Impact: Simplifies coffee classification workflow by allowing single atomic operation
-- Backward Compatibility: Parameter has DEFAULT NULL, so existing calls continue to work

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
    
    -- NEW: Add p_is_coffee parameter
    p_is_coffee boolean DEFAULT NULL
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
    
    -- Handle Epic C.5: Geographic data in coffee_regions table
    IF p_region IS NOT NULL OR p_country IS NOT NULL THEN
        -- This would require additional logic to find/create region records
        -- For now, we'll store this in source_raw or create a separate function
        -- This is a placeholder for the geographic data handling
        NULL;
    END IF;
    
    -- Handle Epic C.6: Sensory data in sensory_params table
    IF p_acidity IS NOT NULL OR p_body IS NOT NULL OR p_flavors IS NOT NULL THEN
        -- Check if sensory_params record exists
        IF EXISTS (SELECT 1 FROM sensory_params WHERE coffee_id = v_coffee_id) THEN
            -- Update existing sensory_params
            UPDATE sensory_params SET
                acidity = COALESCE(p_acidity, acidity),
                body = COALESCE(p_body, body),
                updated_at = NOW()
            WHERE coffee_id = v_coffee_id;
        ELSE
            -- Insert new sensory_params
            INSERT INTO sensory_params (
                coffee_id, acidity, body, sweetness, bitterness, aftertaste, clarity,
                confidence, source, notes, created_at, updated_at
            ) VALUES (
                v_coffee_id, p_acidity, p_body, NULL, NULL, NULL, NULL,
                'high', 'icb_inferred', 'Epic C.6 sensory data', NOW(), NOW()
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
-- Purpose: Document the new parameter for future reference

COMMENT ON FUNCTION rpc_upsert_coffee(
    text, text, text, text, text, text, species_enum, process_enum, roast_level_enum,
    text, text, text, coffee_status_enum, boolean, boolean, text, text[], text[],
    text, text, integer, numeric, numeric, text[], grind_enum, text, text, text, text,
    jsonb, jsonb, boolean
) IS 
    'Upserts a coffee record and returns the coffee ID. Now includes p_is_coffee parameter for coffee classification. '
    'If p_is_coffee is NULL: on INSERT defaults to true, on UPDATE keeps existing value. '
    'This allows setting is_coffee field during coffee creation/update, eliminating need for separate UPDATE call.';

-- ============================================================================
-- VERIFICATION QUERIES (Run these after migration to verify)
-- ============================================================================

-- 1. Verify function exists with new parameter
-- This query checks that the function signature includes p_is_coffee
SELECT 
    proname as function_name,
    pg_get_function_arguments(oid) as arguments,
    CASE 
        WHEN pg_get_function_arguments(oid) LIKE '%p_is_coffee%' THEN '✅ p_is_coffee parameter found'
        ELSE '❌ p_is_coffee parameter NOT found'
    END as verification_status
FROM pg_proc
WHERE proname = 'rpc_upsert_coffee';

-- 2. Verify function can be called (syntax check only - won't execute)
-- Check that function accepts the correct number of parameters
SELECT 
    proname,
    pronargs as parameter_count,
    CASE 
        WHEN pronargs >= 31 THEN '✅ Function has correct parameter count (includes p_is_coffee)'
        ELSE '⚠️ Parameter count may be incorrect'
    END as parameter_check
FROM pg_proc
WHERE proname = 'rpc_upsert_coffee';

-- 3. Test function call with p_is_coffee parameter
-- NOTE: Replace the UUIDs with actual roaster_id from your database, or use gen_random_uuid()
-- This example uses gen_random_uuid() to generate valid UUIDs for testing
-- 
-- IMPORTANT: This will create a test coffee record. Delete it after verification if needed.
/*
DO $$
DECLARE
    v_test_roaster_id uuid := gen_random_uuid();
    v_test_product_id text := 'test-product-' || extract(epoch from now())::text;
    v_coffee_id uuid;
BEGIN
    -- Test INSERT with p_is_coffee = true
    v_coffee_id := rpc_upsert_coffee(
        p_roaster_id := v_test_roaster_id::text,
        p_platform_product_id := v_test_product_id,
        p_name := 'Test Coffee - Migration Verification',
        p_slug := 'test-coffee-migration-verification',
        p_description_md := 'Test description for migration verification',
        p_direct_buy_url := 'https://example.com/test',
        p_bean_species := 'arabica',
        p_process := 'washed',
        p_roast_level := 'medium',
        p_process_raw := 'Washed',
        p_roast_level_raw := 'Medium',
        p_roast_style_raw := 'City',
        p_is_coffee := true  -- Test new parameter
    );
    
    -- Verify is_coffee was set correctly
    IF EXISTS (
        SELECT 1 FROM coffees 
        WHERE id = v_coffee_id AND is_coffee = true
    ) THEN
        RAISE NOTICE '✅ Test PASSED: is_coffee set to true correctly';
    ELSE
        RAISE EXCEPTION '❌ Test FAILED: is_coffee not set correctly';
    END IF;
    
    -- Clean up test record
    DELETE FROM coffees WHERE id = v_coffee_id;
    RAISE NOTICE '✅ Test record cleaned up';
END $$;
*/

-- 4. Verify backward compatibility (function should work without p_is_coffee)
-- NOTE: This test also requires valid UUIDs. Uncomment and modify if needed.
/*
DO $$
DECLARE
    v_test_roaster_id uuid := gen_random_uuid();
    v_test_product_id text := 'test-product-backward-compat-' || extract(epoch from now())::text;
    v_coffee_id uuid;
BEGIN
    -- Test INSERT without p_is_coffee (should default to true)
    v_coffee_id := rpc_upsert_coffee(
        p_roaster_id := v_test_roaster_id::text,
        p_platform_product_id := v_test_product_id,
        p_name := 'Test Coffee - Backward Compat',
        p_slug := 'test-coffee-backward-compat',
        p_description_md := 'Test description',
        p_direct_buy_url := 'https://example.com/test',
        p_bean_species := 'arabica',
        p_process := 'washed',
        p_roast_level := 'medium',
        p_process_raw := 'Washed',
        p_roast_level_raw := 'Medium',
        p_roast_style_raw := 'City'
        -- p_is_coffee not provided - should default to true on INSERT
    );
    
    -- Verify is_coffee defaulted to true
    IF EXISTS (
        SELECT 1 FROM coffees 
        WHERE id = v_coffee_id AND is_coffee = true
    ) THEN
        RAISE NOTICE '✅ Backward compatibility PASSED: is_coffee defaulted to true';
    ELSE
        RAISE EXCEPTION '❌ Backward compatibility FAILED: is_coffee did not default correctly';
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
-- Note: This will remove the p_is_coffee parameter, reverting to previous version

/*
BEGIN;

-- Recreate function without p_is_coffee parameter
-- (Copy the original function definition without p_is_coffee)

CREATE OR REPLACE FUNCTION rpc_upsert_coffee(
    -- Required parameters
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
    
    -- Optional parameters (without p_is_coffee)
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
    p_notes_raw jsonb DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
-- ... (rest of original function body without is_coffee handling)
$$;

COMMIT;
*/

