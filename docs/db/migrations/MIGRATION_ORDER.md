# Migration Order and Dependencies

**Date:** 2024-12-19  
**Purpose:** Document the correct order for applying migrations 004, 005, and 006

## Migration Dependencies

These migrations must be applied in order due to dependencies:

1. **Migration 004** - Brew Methods (`004_add_brew_methods_to_upsert_variant.sql`)
   - **Dependencies:** None
   - **Creates:** `format_brew_method_label()` helper function
   - **Modifies:** `rpc_upsert_variant` function
   - **Can be applied independently**

2. **Migration 005** - Geographic Tables (`005_add_geographic_tables_to_upsert_coffee.sql`)
   - **Dependencies:** None
   - **Creates:** `get_or_create_region()`, `get_or_create_estate()` helper functions
   - **Modifies:** `rpc_upsert_coffee` function
   - **Can be applied independently**

3. **Migration 006** - Complete Sensory Parameters (`006_add_complete_sensory_params_to_upsert_coffee.sql`)
   - **Dependencies:** Migration 005 (for geographic helper functions)
   - **Modifies:** `rpc_upsert_coffee` function
   - **Includes:** All parameters from migrations 002, 005, and 006
   - **Includes:** Geographic handling logic from migration 005
   - **Note:** If migration 005 hasn't been applied, geographic handling will be skipped with a notice

## Recommended Application Order

### Option 1: Apply All Migrations (Recommended)
```sql
-- Step 1: Apply migration 004 (brew methods)
\i docs/db/migrations/004_add_brew_methods_to_upsert_variant.sql

-- Step 2: Apply migration 005 (geographic tables)
\i docs/db/migrations/005_add_geographic_tables_to_upsert_coffee.sql

-- Step 3: Apply migration 006 (complete sensory params)
\i docs/db/migrations/006_add_complete_sensory_params_to_upsert_coffee.sql
```

### Option 2: Apply Only Specific Migrations
- **Brew methods only:** Apply migration 004
- **Geographic data only:** Apply migration 005
- **Sensory params only:** Apply migration 006 (but geographic handling will be skipped if 005 not applied)

## Important Notes

### Function Dropping
All migrations use `DROP FUNCTION ... CASCADE` before `CREATE OR REPLACE FUNCTION` to prevent:
- Function overloading issues (PostgreSQL treats functions with different signatures as different functions)
- Duplicate function creation in Supabase

### Complete Function Signatures

**After all migrations are applied, `rpc_upsert_coffee` will have:**
- All 12 required parameters
- All optional parameters from migrations 002, 005, and 006
- Complete sensory parameters: `p_acidity`, `p_body`, `p_sweetness`, `p_bitterness`, `p_aftertaste`, `p_clarity`
- Geographic parameters: `p_region`, `p_country`, `p_altitude`
- Coffee classification: `p_is_coffee`

**After migration 004 is applied, `rpc_upsert_variant` will have:**
- All existing parameters
- Automatic brew method handling based on `p_grind`

## Verification

After applying migrations, verify functions exist:

```sql
-- Check rpc_upsert_coffee has all parameters
SELECT 
    proname,
    pg_get_function_arguments(oid) as arguments
FROM pg_proc
WHERE proname = 'rpc_upsert_coffee';

-- Check rpc_upsert_variant exists
SELECT 
    proname,
    pg_get_function_arguments(oid) as arguments
FROM pg_proc
WHERE proname = 'rpc_upsert_variant';

-- Check helper functions exist
SELECT proname FROM pg_proc 
WHERE proname IN (
    'format_brew_method_label',
    'get_or_create_region',
    'get_or_create_estate'
);
```

## Rollback

If you need to rollback:

1. **Migration 006:** Drop function and recreate without new sensory params
2. **Migration 005:** Drop function and helper functions
3. **Migration 004:** Drop function and helper function

Each migration includes rollback scripts in comments at the bottom.

