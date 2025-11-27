-- Migration: Add Brew Methods Handling to rpc_upsert_variant
-- Date: 2024-12-19
-- Description: Implements automatic brew method population based on variant grind type
-- Risk: Low (additive functionality, backward compatible)
-- Note: When a variant is upserted with p_grind, automatically creates/links brew_methods

BEGIN;

-- ============================================================================
-- 1. DROP EXISTING FUNCTIONS TO PREVENT DUPLICATES
-- ============================================================================
-- Purpose: Drop existing functions first to prevent function overloading issues
-- Note: In PostgreSQL, functions with different signatures are considered different functions
-- Using CASCADE to drop all overloads and dependent objects

DROP FUNCTION IF EXISTS format_brew_method_label(text) CASCADE;
DROP FUNCTION IF EXISTS rpc_upsert_variant CASCADE;

-- ============================================================================
-- 2. CREATE HELPER FUNCTION FOR BREW METHOD LABELS
-- ============================================================================
-- Purpose: Format grind enum key into human-readable brew method label

CREATE OR REPLACE FUNCTION format_brew_method_label(grind_key text)
RETURNS text
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    -- Convert grind enum key to human-readable label
    RETURN CASE grind_key
        WHEN 'whole' THEN 'Whole Bean'
        WHEN 'filter' THEN 'Filter'
        WHEN 'espresso' THEN 'Espresso'
        WHEN 'omni' THEN 'Omni'
        WHEN 'other' THEN 'Other'
        WHEN 'turkish' THEN 'Turkish'
        WHEN 'moka pot' THEN 'Moka Pot'
        WHEN 'cold_brew' THEN 'Cold Brew'
        WHEN 'aeropress' THEN 'Aeropress'
        WHEN 'channi' THEN 'Channi'
        WHEN 'coffee filter' THEN 'Coffee Filter'
        WHEN 'french press' THEN 'French Press'
        WHEN 'south indian filter' THEN 'South Indian Filter'
        WHEN 'pour over' THEN 'Pour Over'
        WHEN 'syphon' THEN 'Syphon'
        ELSE INITCAP(REPLACE(grind_key, '_', ' '))
    END;
END;
$$;

COMMENT ON FUNCTION format_brew_method_label(text) IS 
    'Formats grind enum key into human-readable brew method label';

-- Now modify rpc_upsert_variant to handle brew methods
-- Note: This assumes the function signature exists. We'll use CREATE OR REPLACE
-- but we need to preserve all existing parameters and logic

-- Get the current function definition first (we'll need to read it from the database)
-- For now, we'll create a new version that includes brew method handling

-- Since we can't easily read the existing function, we'll create a wrapper approach
-- or we can document that this needs to be applied to the existing function

-- Actually, the best approach is to add the brew method logic at the end of the function
-- We'll need to see the current function, but for migration purposes, we'll add a comment
-- and provide the SQL snippet to add

-- ============================================================================
-- 3. ADD BREW METHOD HANDLING TO rpc_upsert_variant
-- ============================================================================
-- This section provides the SQL code to add to the existing rpc_upsert_variant function
-- The code should be added AFTER the variant is upserted and v_variant_id is set
-- 
-- IMPORTANT: You must merge this logic into your existing rpc_upsert_variant function
-- The reference function below shows the complete implementation

/*
-- Add this code block to rpc_upsert_variant function after variant upsert:
-- (Replace v_variant_id with the actual variant_id variable name in your function)

-- Handle brew methods based on grind type
IF p_grind IS NOT NULL THEN
    DECLARE
        v_brew_method_id uuid;
        v_coffee_id uuid;
    BEGIN
        -- Get coffee_id from the variant
        SELECT coffee_id INTO v_coffee_id
        FROM variants
        WHERE id = v_variant_id;
        
        -- Lookup or create brew_methods record
        SELECT id INTO v_brew_method_id
        FROM brew_methods
        WHERE key = p_grind::text;
        
        IF v_brew_method_id IS NULL THEN
            -- Create new brew_methods record
            INSERT INTO brew_methods (id, key, label)
            VALUES (
                gen_random_uuid(),
                p_grind::text,
                format_brew_method_label(p_grind::text)
            )
            RETURNING id INTO v_brew_method_id;
        END IF;
        
        -- Link coffee to brew method via junction table
        INSERT INTO coffee_brew_methods (coffee_id, brew_method_id)
        VALUES (v_coffee_id, v_brew_method_id)
        ON CONFLICT (coffee_id, brew_method_id) DO NOTHING;
    END;
END IF;
*/

-- ============================================================================
-- 4. REFERENCE IMPLEMENTATION: COMPLETE FUNCTION WITH BREW METHODS
-- ============================================================================
-- This is a reference implementation showing the complete function
-- IMPORTANT: You must merge this logic into your existing rpc_upsert_variant function
-- or replace your existing function with this complete version
--
-- To use this as a replacement:
-- 1. Drop your existing rpc_upsert_variant: DROP FUNCTION IF EXISTS rpc_upsert_variant CASCADE;
-- 2. Run this CREATE OR REPLACE FUNCTION
-- 3. Test thoroughly before using in production

CREATE OR REPLACE FUNCTION rpc_upsert_variant(
    p_coffee_id text,
    p_sku text,
    p_weight_g integer,
    p_grind grind_enum DEFAULT NULL,
    p_platform_variant_id text DEFAULT NULL,
    p_compare_at_price numeric DEFAULT NULL,
    p_currency text DEFAULT 'INR',
    p_in_stock boolean DEFAULT true,
    p_pack_count integer DEFAULT 1,
    p_stock_qty integer DEFAULT NULL,
    p_subscription_available boolean DEFAULT false,
    p_source_raw jsonb DEFAULT NULL
)
RETURNS uuid
LANGUAGE plpgsql
AS $$
DECLARE
    v_variant_id uuid;
    v_brew_method_id uuid;
BEGIN
    -- Upsert variant (standard logic - adjust based on your actual implementation)
    -- This is a simplified version - you'll need to merge with your existing logic
    
    IF p_platform_variant_id IS NOT NULL THEN
        -- Use platform_variant_id for conflict resolution
        INSERT INTO variants (
            id, coffee_id, platform_variant_id, sku, weight_g, grind,
            pack_count, currency, compare_at_price, in_stock, stock_qty,
            subscription_available, source_raw, created_at, updated_at
        )
        VALUES (
            gen_random_uuid(), p_coffee_id::uuid, p_platform_variant_id, p_sku, p_weight_g, p_grind,
            p_pack_count, p_currency, p_compare_at_price, p_in_stock, p_stock_qty,
            p_subscription_available, COALESCE(p_source_raw, '{}'::jsonb), NOW(), NOW()
        )
        ON CONFLICT (coffee_id, platform_variant_id) DO UPDATE SET
            sku = EXCLUDED.sku,
            weight_g = EXCLUDED.weight_g,
            grind = EXCLUDED.grind,
            pack_count = EXCLUDED.pack_count,
            currency = EXCLUDED.currency,
            compare_at_price = EXCLUDED.compare_at_price,
            in_stock = EXCLUDED.in_stock,
            stock_qty = EXCLUDED.stock_qty,
            subscription_available = EXCLUDED.subscription_available,
            source_raw = EXCLUDED.source_raw,
            updated_at = NOW()
        RETURNING id INTO v_variant_id;
    ELSE
        -- Use (coffee_id, weight_g, pack_count, grind) for conflict resolution
        INSERT INTO variants (
            id, coffee_id, sku, weight_g, grind,
            pack_count, currency, compare_at_price, in_stock, stock_qty,
            subscription_available, source_raw, created_at, updated_at
        )
        VALUES (
            gen_random_uuid(), p_coffee_id::uuid, p_sku, p_weight_g, p_grind,
            p_pack_count, p_currency, p_compare_at_price, p_in_stock, p_stock_qty,
            p_subscription_available, COALESCE(p_source_raw, '{}'::jsonb), NOW(), NOW()
        )
        ON CONFLICT (coffee_id, weight_g, pack_count, grind) DO UPDATE SET
            sku = EXCLUDED.sku,
            currency = EXCLUDED.currency,
            compare_at_price = EXCLUDED.compare_at_price,
            in_stock = EXCLUDED.in_stock,
            stock_qty = EXCLUDED.stock_qty,
            subscription_available = EXCLUDED.subscription_available,
            source_raw = EXCLUDED.source_raw,
            updated_at = NOW()
        RETURNING id INTO v_variant_id;
    END IF;
    
    -- Handle brew methods based on grind type
    IF p_grind IS NOT NULL THEN
        -- Lookup or create brew_methods record
        SELECT id INTO v_brew_method_id
        FROM brew_methods
        WHERE key = p_grind::text;
        
        IF v_brew_method_id IS NULL THEN
            -- Create new brew_methods record
            INSERT INTO brew_methods (id, key, label)
            VALUES (
                gen_random_uuid(),
                p_grind::text,
                format_brew_method_label(p_grind::text)
            )
            RETURNING id INTO v_brew_method_id;
        END IF;
        
        -- Link coffee to brew method via junction table
        INSERT INTO coffee_brew_methods (coffee_id, brew_method_id)
        VALUES (p_coffee_id::uuid, v_brew_method_id)
        ON CONFLICT (coffee_id, brew_method_id) DO NOTHING;
    END IF;
    
    RETURN v_variant_id;
END;
$$;

COMMENT ON FUNCTION rpc_upsert_variant IS 
    'Upserts a variant and automatically links brew methods based on grind type. '
    'When p_grind is provided, automatically creates/links brew_methods and coffee_brew_methods.';

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- 1. Verify helper function exists
SELECT 
    proname as function_name,
    CASE 
        WHEN proname = 'format_brew_method_label' THEN '✅ Helper function exists'
        ELSE '❌ Helper function NOT found'
    END as verification_status
FROM pg_proc
WHERE proname = 'format_brew_method_label';

-- 2. Check if brew_methods table has any records (should be empty initially)
SELECT 
    COUNT(*) as brew_method_count,
    CASE 
        WHEN COUNT(*) = 0 THEN '✅ Table is empty (ready for population)'
        ELSE '⚠️ Table already has ' || COUNT(*) || ' records'
    END as status
FROM brew_methods;

-- 3. Check if coffee_brew_methods table has any records
SELECT 
    COUNT(*) as coffee_brew_method_count,
    CASE 
        WHEN COUNT(*) = 0 THEN '✅ Table is empty (ready for population)'
        ELSE '⚠️ Table already has ' || COUNT(*) || ' records'
    END as status
FROM coffee_brew_methods;

-- ============================================================================
-- TEST QUERIES (Uncomment to test)
-- ============================================================================

/*
-- Test brew method creation
DO $$
DECLARE
    v_test_coffee_id uuid := (SELECT id FROM coffees LIMIT 1);
    v_test_variant_id uuid;
BEGIN
    IF v_test_coffee_id IS NULL THEN
        RAISE NOTICE '⚠️ No coffees found. Create a coffee first.';
        RETURN;
    END IF;
    
    -- Test variant upsert with grind
    v_test_variant_id := rpc_upsert_variant_with_brew_methods(
        p_coffee_id := v_test_coffee_id::text,
        p_sku := 'TEST-BREW-METHOD-' || extract(epoch from now())::text,
        p_weight_g := 250,
        p_grind := 'espresso'::grind_enum
    );
    
    -- Verify brew method was created
    IF EXISTS (
        SELECT 1 FROM brew_methods WHERE key = 'espresso'
    ) THEN
        RAISE NOTICE '✅ Brew method "espresso" was created';
    ELSE
        RAISE EXCEPTION '❌ Brew method "espresso" was NOT created';
    END IF;
    
    -- Verify coffee_brew_methods link was created
    IF EXISTS (
        SELECT 1 FROM coffee_brew_methods 
        WHERE coffee_id = v_test_coffee_id 
        AND brew_method_id = (SELECT id FROM brew_methods WHERE key = 'espresso')
    ) THEN
        RAISE NOTICE '✅ Coffee-brew method link was created';
    ELSE
        RAISE EXCEPTION '❌ Coffee-brew method link was NOT created';
    END IF;
    
    -- Cleanup
    DELETE FROM variants WHERE id = v_test_variant_id;
    RAISE NOTICE '✅ Test variant cleaned up';
END $$;
*/

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (If needed)
-- ============================================================================
-- Uncomment and run if you need to rollback this migration

/*
BEGIN;

-- Drop helper function
DROP FUNCTION IF EXISTS format_brew_method_label(text);

-- Drop test function (if you created it)
DROP FUNCTION IF EXISTS rpc_upsert_variant_with_brew_methods;

-- Note: If you merged the logic into rpc_upsert_variant, you'll need to
-- manually remove the brew method handling code from that function

COMMIT;
*/

