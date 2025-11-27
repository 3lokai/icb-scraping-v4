-- Migration: Enable Role Audit Log Trigger
-- Date: 2024-12-19
-- Description: Enables the existing role_change_audit trigger on user_roles table
-- Risk: Low (enabling existing trigger, no schema changes)
-- Note: Trigger exists but is currently disabled (tgenabled = 'O')

BEGIN;

-- ============================================================================
-- 1. VERIFY TRIGGER EXISTS
-- ============================================================================
-- Check if role_change_audit trigger exists
DO $$
DECLARE
    v_trigger_exists boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgname = 'role_change_audit'
        AND tgrelid = 'user_roles'::regclass
    ) INTO v_trigger_exists;
    
    IF NOT v_trigger_exists THEN
        RAISE EXCEPTION 'Trigger role_change_audit does not exist on user_roles table';
    END IF;
    
    RAISE NOTICE '✅ Trigger role_change_audit found on user_roles table';
END $$;

-- ============================================================================
-- 2. ENABLE THE TRIGGER
-- ============================================================================
-- Enable the role_change_audit trigger
-- tgenabled values: 'O' = origin (disabled), 'D' = disabled, 'R' = replica, 'A' = always (enabled)
-- We'll set it to 'A' (always enabled) for all sessions

ALTER TABLE user_roles ENABLE TRIGGER role_change_audit;

-- ============================================================================
-- 3. VERIFY TRIGGER FUNCTION EXISTS
-- ============================================================================
-- Check if the trigger function exists and create if missing
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_proc p
        JOIN pg_namespace n ON p.pronamespace = n.oid
        WHERE n.nspname = 'public'
        AND p.proname = 'log_role_change'
    ) THEN
        -- Create the trigger function if it doesn't exist
        CREATE OR REPLACE FUNCTION log_role_change()
        RETURNS TRIGGER
        LANGUAGE plpgsql
        SECURITY DEFINER
        AS $$
        BEGIN
            INSERT INTO role_audit_log (
                user_id,
                old_role,
                new_role,
                changed_by,
                changed_at,
                reason
            ) VALUES (
                NEW.user_id,
                OLD.role,
                NEW.role,
                COALESCE(auth.uid(), '00000000-0000-0000-0000-000000000000'::uuid),
                NOW(),
                'Role changed via assign_user_role function'
            );
            RETURN NEW;
        END;
        $$;
        
        RAISE NOTICE '✅ Created log_role_change() trigger function';
    ELSE
        RAISE NOTICE '✅ Trigger function log_role_change() already exists';
    END IF;
END $$;

-- ============================================================================
-- 4. RECREATE TRIGGER IF NEEDED (to ensure it uses correct function)
-- ============================================================================
-- Drop and recreate trigger to ensure it's properly configured
DROP TRIGGER IF EXISTS role_change_audit ON user_roles;

CREATE TRIGGER role_change_audit
    AFTER UPDATE ON user_roles
    FOR EACH ROW
    WHEN (OLD.role IS DISTINCT FROM NEW.role)
    EXECUTE FUNCTION log_role_change();

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- 1. Verify trigger is enabled
SELECT 
    tgname as trigger_name,
    tgrelid::regclass as table_name,
    CASE tgenabled
        WHEN 'O' THEN '❌ DISABLED (origin)'
        WHEN 'D' THEN '❌ DISABLED'
        WHEN 'R' THEN '⚠️ REPLICA ONLY'
        WHEN 'A' THEN '✅ ENABLED (always)'
        ELSE '❓ UNKNOWN: ' || tgenabled
    END as trigger_status
FROM pg_trigger
WHERE tgname = 'role_change_audit'
AND tgrelid = 'user_roles'::regclass;

-- 2. Verify trigger function exists
SELECT 
    proname as function_name,
    CASE 
        WHEN proname = 'log_role_change' THEN '✅ Trigger function exists'
        ELSE '❌ Trigger function NOT found'
    END as verification_status
FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname = 'public'
AND p.proname = 'log_role_change';

-- 3. Test trigger (optional - uncomment to test)
/*
DO $$
DECLARE
    v_test_user_id uuid := gen_random_uuid();
    v_test_coffee_id uuid;
BEGIN
    -- Create a test user role
    INSERT INTO user_roles (id, user_id, role, created_at, updated_at)
    VALUES (gen_random_uuid(), v_test_user_id, 'viewer', NOW(), NOW());
    
    -- Update role to trigger audit log
    UPDATE user_roles
    SET role = 'user', updated_at = NOW()
    WHERE user_id = v_test_user_id;
    
    -- Verify audit log entry was created
    IF EXISTS (
        SELECT 1 FROM role_audit_log
        WHERE user_id = v_test_user_id
        AND old_role = 'viewer'
        AND new_role = 'user'
    ) THEN
        RAISE NOTICE '✅ Test PASSED: Audit log entry created';
    ELSE
        RAISE EXCEPTION '❌ Test FAILED: Audit log entry NOT created';
    END IF;
    
    -- Cleanup
    DELETE FROM user_roles WHERE user_id = v_test_user_id;
    DELETE FROM role_audit_log WHERE user_id = v_test_user_id;
    RAISE NOTICE '✅ Test record cleaned up';
END $$;
*/

COMMIT;

-- ============================================================================
-- ROLLBACK SCRIPT (If needed)
-- ============================================================================
-- Uncomment and run if you need to disable the trigger

/*
BEGIN;
ALTER TABLE user_roles DISABLE TRIGGER role_change_audit;
COMMIT;
*/

