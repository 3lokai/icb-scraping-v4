# Database Migrations

This directory contains SQL migration scripts for the ICB Scraping System database schema.

## Migration Files

### `000_initial_schema_check.sql`
**Date:** 2024-12-19  
**Status:** Pre-Migration Check  
**Purpose:** Verify that required base tables exist before applying enhancements

**Run this first** to ensure your base schema is in place. This is a read-only check that will report any missing tables or columns.

### `001_enhance_scraping_schema.sql`
**Date:** 2024-12-19  
**Status:** Ready to Apply  
**Risk:** Low (additive changes only)

**Changes:**
- Adds `run_type` enum and column to `scrape_runs` table
- Makes `scrape_artifacts.created_at` NOT NULL (required for retention policy)
- Adds `validation_warnings` column to `scrape_artifacts`
- Creates performance indexes for dashboard queries

**How to Apply:**

**Step 1: Verify Base Schema (Optional but Recommended)**
```sql
-- Run 000_initial_schema_check.sql first to verify base tables exist
```

**Step 2: Apply Migration**

1. **Via Supabase Dashboard:**
   - Go to SQL Editor
   - Copy contents of `001_enhance_scraping_schema.sql`
   - Paste and execute

2. **Via Supabase CLI:**
   ```bash
   supabase db push
   ```

3. **Via psql:**
   ```bash
   psql -h your-db-host -U postgres -d postgres -f 001_enhance_scraping_schema.sql
   ```

**Verification:**
After running the migration, execute the verification queries at the bottom of the migration file to confirm all changes were applied successfully.

**Rollback:**
If needed, use the rollback script (commented out) at the bottom of the migration file.

### `002_add_is_coffee_to_upsert_coffee.sql`
**Date:** 2024-12-19  
**Status:** Ready to Apply  
**Risk:** Low (additive parameter with default NULL, backward compatible)

**Changes:**
- Adds `p_is_coffee` optional parameter to `rpc_upsert_coffee` function
- Enables setting `is_coffee` field during coffee creation/update
- Eliminates need for separate `UPDATE` call after coffee creation
- Backward compatible: existing calls without `p_is_coffee` continue to work

**Behavior:**
- **On INSERT:** If `p_is_coffee` is `NULL`, defaults to `true` (assumes coffee unless explicitly marked as non-coffee)
- **On UPDATE:** If `p_is_coffee` is `NULL`, keeps existing value (`COALESCE(p_is_coffee, is_coffee)`)

**How to Apply:**

1. **Via Supabase Dashboard:**
   - Go to SQL Editor
   - Copy contents of `002_add_is_coffee_to_upsert_coffee.sql`
   - Paste and execute

2. **Via Supabase CLI:**
   ```bash
   supabase db push
   ```

3. **Via psql:**
   ```bash
   psql -h your-db-host -U postgres -d postgres -f 002_add_is_coffee_to_upsert_coffee.sql
   ```

**Verification:**
After running the migration, execute the verification queries at the bottom of the migration file to confirm the function was updated successfully.

**Rollback:**
If needed, use the rollback script (commented out) at the bottom of the migration file.

### `003_consolidate_grind_enum.sql`
**Date:** 2024-12-20  
**Status:** Ready to Apply  
**Risk:** Medium (enum modification with data migration required)

**Changes:**
- Consolidates overlapping `grind_enum` values to remove duplicates
- Reduces enum from 20 values to 15 values
- Updates existing data in `variants` and `coffees` tables

**Consolidations:**
- `moka` → `moka pot` (use more specific name)
- `cold brew` → `cold_brew` (normalize to underscore for consistency)
- `home espresso` → `espresso` (same grind size, distinction is machine not grind)
- `commercial espresso` → `espresso` (same grind size, distinction is machine not grind)
- `inverted aeropress` → `aeropress` (same grind size, technique difference not grind)

**Final Enum Values (15):**
`whole`, `filter`, `espresso`, `omni`, `other`, `turkish`, `moka pot`, `cold_brew`, `aeropress`, `channi`, `coffee filter`, `french press`, `south indian filter`, `pour over`, `syphon`

**How to Apply:**

1. **Via Supabase Dashboard:**
   - Go to SQL Editor
   - Copy contents of `003_consolidate_grind_enum.sql`
   - Paste and execute
   - Review the NOTICE messages to see how many records were updated

2. **Via Supabase CLI:**
   ```bash
   supabase db push
   ```

3. **Via psql:**
   ```bash
   psql -h your-db-host -U postgres -d postgres -f 003_consolidate_grind_enum.sql
   ```

**Verification:**
After running the migration, the script will:
- Show NOTICE messages with counts of updated records
- Display final enum values
- Show distribution of grind values in variants table

**Important Notes:**
- **Backup your database** before running this migration
- The migration updates existing data automatically
- After migration, regenerate TypeScript types (`supabase gen types typescript`)
- Update normalization logic to map old values to new consolidated values

**Rollback:**
Rollback is complex and requires restoring from backup. See commented rollback script in migration file (not recommended - restore from backup instead).

---

## Migration Guidelines

1. **Always backup** your database before running migrations
2. **Test migrations** on a staging environment first
3. **Review SQL** before executing
4. **Verify changes** using the verification queries
5. **Document** any manual steps or data migrations required

---

## Future Migrations

When adding new migrations:
- Number them sequentially: `002_*.sql`, `003_*.sql`, etc.
- Include date, description, and risk assessment in comments
- Add verification queries
- Include rollback script (commented)
- Update this README with migration details

