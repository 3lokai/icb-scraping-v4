# Database Table Usage Analysis

**Date:** 2024-12-19  
**Purpose:** Identify which database tables are actively used vs. unused in the scraping system

## Summary

- **Total Tables:** 22
- **Actively Used:** 15 (68%)
- **Partially Used:** 3 (14%)
- **Unused:** 4 (18%) - **Note:** Brew methods should be populated via `rpc_upsert_variant` but currently aren't

---

## ✅ Actively Used Tables

### Core Product Tables
1. **`coffees`** - ✅ Used via `rpc_upsert_coffee`
2. **`roasters`** - ✅ Used via `rpc_upsert_roaster`
3. **`variants`** - ✅ Used via `rpc_upsert_variant`
4. **`prices`** - ✅ Used via `rpc_insert_price`

### Scraping System Tables
5. **`scrape_runs`** - ✅ Used via `rpc_scrape_run_start`, `rpc_scrape_run_finish`
6. **`scrape_artifacts`** - ✅ Used via `rpc_record_artifact`
7. **`product_sources`** - ✅ Referenced by `scrape_runs` (via `source_id`)

### Media & Enrichment Tables
8. **`coffee_images`** - ✅ Used via `rpc_upsert_coffee_image`
9. **`flavor_notes`** - ✅ Used via `rpc_upsert_flavor_note`
10. **`coffee_flavor_notes`** - ✅ Used via `rpc_upsert_coffee_flavor_note`

### Sensory Data Tables
11. **`sensory_params`** - ✅ **FULLY IMPLEMENTED** via `rpc_upsert_coffee` (handles all 6 sensory parameters)
   - **Implementation:** 
     - Initial: Lines 150-179 in `002_add_is_coffee_to_upsert_coffee.sql` (acidity, body)
     - Complete: Migration `006_add_complete_sensory_params_to_upsert_coffee.sql` (all 6 parameters)
   - **Parameters:** `p_acidity`, `p_body`, `p_sweetness`, `p_bitterness`, `p_aftertaste`, `p_clarity`
   - **Status:** All sensory fields can now be populated via `rpc_upsert_coffee`

### Authentication Tables
12. **`user_roles`** - ✅ Used via:
   - `assign_user_role`
   - `get_user_role`
   - `get_users_with_roles`
   - `has_permission`

---

## ⚠️ Partially Used Tables

### Geographic Tables (Migration 005 Ready - Needs Application)
13. **`regions`** - ⚠️ **MIGRATION READY** (Migration 005)
   - **Status:** Migration `005_add_geographic_tables_to_upsert_coffee.sql` includes implementation
   - **Implementation:** Helper function `get_or_create_region()` + logic in `rpc_upsert_coffee`
   - **Action Required:** Apply migration 005 to enable geographic data handling

14. **`estates`** - ⚠️ **MIGRATION READY** (Migration 005)
   - **Status:** Migration 005 includes `get_or_create_estate()` helper function
   - **Implementation:** Automatically creates/links estates when `p_altitude` provided
   - **Action Required:** Apply migration 005 to enable estate handling

15. **`coffee_regions`** - ⚠️ **MIGRATION READY** (Migration 005)
   - **Status:** Migration 005 includes junction table population logic
   - **Implementation:** Automatically populated in `rpc_upsert_coffee` when `p_region`/`p_country` provided
   - **Action Required:** Apply migration 005

16. **`coffee_estates`** - ⚠️ **MIGRATION READY** (Migration 005)
   - **Status:** Migration 005 includes junction table population logic
   - **Implementation:** Automatically populated when `p_altitude` provided
   - **Action Required:** Apply migration 005

### Cache Tables
17. **`llm_cache`** - ✅ **READY FOR EPIC 2 & 3** (LLM Caching)
   - **Status:** Table exists and ready for Epic 2/3 implementation
   - **Epic Alignment:** 
     - Epic 2, Story 2.6 (Classification Caching)
     - Epic 3, Stories 3.1-3.3 (Extraction Caching)
   - **Usage:** Direct Supabase client calls from Python code (not RPC)
   - **Current:** Has `cleanup_expired_llm_cache()` RPC for maintenance
   - **Recommendation:** ✅ No action needed - ready for Epic 2/3. See `ENRICHMENTS_LLM_CACHE_ALIGNMENT.md`

### Audit Tables
18. **`role_audit_log`** - ⚠️ **TRIGGER-BASED (ASSUMED)**
   - **Status:** No direct RPC function found
   - **Likely Usage:** Populated via database triggers when `user_roles` changes
   - **Action Required:** Verify trigger exists or implement manual logging

---

## ❌ Unused Tables (Migrations Ready - Need Application)

19. **`brew_methods`** - ⚠️ **MIGRATION READY** (Migration 004)
   - **Status:** Migration `004_add_brew_methods_to_upsert_variant.sql` includes implementation
   - **Implementation:** Helper function `format_brew_method_label()` + logic in `rpc_upsert_variant`
   - **Behavior:** Automatically creates `brew_methods` records when variant is upserted with `p_grind`
   - **Action Required:** Apply migration 004 to enable brew method handling

20. **`coffee_brew_methods`** - ⚠️ **MIGRATION READY** (Migration 004)
   - **Status:** Migration 004 includes junction table population logic
   - **Implementation:** Automatically populated in `rpc_upsert_variant` when `p_grind` provided
   - **Action Required:** Apply migration 004

21. **`enrichments`** - ✅ **READY FOR EPIC 3** (LLM Extraction)
   - **Status:** Table exists and ready for Epic 3 implementation
   - **Epic Alignment:** Epic 3, Stories 3.1-3.3 (LLM Extraction for P0/P1/P2 fields)
   - **Usage:** Direct Supabase client calls from `src/extractors/llm_extractor.py` (not RPC)
   - **Recommendation:** ✅ No action needed - ready for Epic 3. See `ENRICHMENTS_LLM_CACHE_ALIGNMENT.md`

---

## Implementation Details

### How `rpc_upsert_coffee` Handles Related Tables

The `rpc_upsert_coffee` function (defined in `002_add_is_coffee_to_upsert_coffee.sql`) handles multiple related tables:

#### ✅ Implemented:
- **`sensory_params`**: Lines 150-179
  - Inserts/updates when `p_acidity` or `p_body` provided
  - Only populates `acidity` and `body` fields
  - Other sensory fields remain NULL

#### ⚠️ Placeholder (Not Implemented):
- **Geographic data** (lines 142-148):
  ```sql
  -- Handle Epic C.5: Geographic data in coffee_regions table
  IF p_region IS NOT NULL OR p_country IS NOT NULL THEN
      -- This would require additional logic to find/create region records
      -- For now, we'll store this in source_raw or create a separate function
      -- This is a placeholder for the geographic data handling
      NULL;
  END IF;
  ```

#### ❌ Not Handled:
- **`brew_methods`** / **`coffee_brew_methods`**: Should be handled in `rpc_upsert_variant` based on `p_grind` parameter
- **`enrichments`**: No parameters or logic

---

## Recommendations

### High Priority
1. **Implement Brew Methods in `rpc_upsert_variant`** ⚠️ **CRITICAL**
   - **Current State:** Brew methods are not being populated, but they should be derived from variant grind types
   - **Implementation:**
     - When `rpc_upsert_variant` is called with `p_grind` parameter:
       1. Lookup or create `brew_methods` record where `key = p_grind` (grind enum values are brew method names)
       2. If `brew_methods` record doesn't exist, create it with `key = p_grind` and `label = <formatted_label>`
       3. Insert/update `coffee_brew_methods` junction table linking `coffee_id` to the `brew_method_id`
   - **Rationale:** Different variants (grinds) have different recommended brew methods:
     - `grind = 'espresso'` → brew method `'espresso'`
     - `grind = 'whole'` → brew method `'whole'` (works with multiple methods)
     - `grind = 'aeropress'` → brew method `'aeropress'`
     - `grind = 'moka pot'` → brew method `'moka pot'`
   - **Note:** The `grind_enum` values ARE brew method names, so there's a 1:1 mapping

2. **Implement Geographic Tables** (`regions`, `estates`, `coffee_regions`, `coffee_estates`)
   - Add region/estate lookup logic to `rpc_upsert_coffee`
   - Create helper functions to find/create region/estate records
   - Populate junction tables when `p_region`/`p_country`/`p_altitude` provided

### Medium Priority
3. ~~**Complete Sensory Params Implementation**~~ ✅ **COMPLETED**
   - Migration `006_add_complete_sensory_params_to_upsert_coffee.sql` adds all 6 sensory parameters
   - All fields (`acidity`, `body`, `sweetness`, `bitterness`, `aftertaste`, `clarity`) can now be populated

4. **Document or Implement `enrichments` Table**
   - If reserved for future use, add documentation
   - If needed now, implement RPC functions

5. **Verify `role_audit_log` Trigger**
   - Check if database trigger exists
   - If not, implement trigger or manual logging in `assign_user_role`

### Low Priority
6. **Document `llm_cache` Usage**
   - Clarify if this is for future AI features
   - Or implement insert/read RPC functions if needed now

---

## Migration Path

### For Geographic Tables:
```sql
-- Add to rpc_upsert_coffee:
-- 1. Lookup or create region record from p_country/p_region
-- 2. Lookup or create estate record if p_altitude provided
-- 3. Insert/update coffee_regions junction table
-- 4. Insert/update coffee_estates junction table if estate exists
```

### For Brew Methods (in `rpc_upsert_variant`):
```sql
-- Add to rpc_upsert_variant function:
-- 1. After variant is upserted, check if p_grind is provided
-- 2. Lookup or create brew_methods record:
--    - SELECT id FROM brew_methods WHERE key = p_grind
--    - If not found: INSERT INTO brew_methods (id, key, label) 
--      VALUES (gen_random_uuid(), p_grind, format_brew_method_label(p_grind))
-- 3. Insert/update coffee_brew_methods junction table:
--    - INSERT INTO coffee_brew_methods (coffee_id, brew_method_id)
--      VALUES (v_coffee_id, v_brew_method_id)
--      ON CONFLICT (coffee_id, brew_method_id) DO NOTHING
-- 
-- Note: p_grind comes from variant data, and grind_enum values are brew method names
```

---

## Verification Queries

Run these queries to verify table usage:

```sql
-- Check for empty tables
SELECT 
    'regions' as table_name, 
    COUNT(*) as row_count 
FROM regions
UNION ALL
SELECT 'estates', COUNT(*) FROM estates
UNION ALL
SELECT 'coffee_regions', COUNT(*) FROM coffee_regions
UNION ALL
SELECT 'coffee_estates', COUNT(*) FROM coffee_estates
UNION ALL
SELECT 'brew_methods', COUNT(*) FROM brew_methods
UNION ALL
SELECT 'coffee_brew_methods', COUNT(*) FROM coffee_brew_methods
UNION ALL
SELECT 'enrichments', COUNT(*) FROM enrichments;

-- Check sensory_params usage
SELECT 
    COUNT(*) as total_records,
    COUNT(acidity) as has_acidity,
    COUNT(body) as has_body,
    COUNT(sweetness) as has_sweetness,
    COUNT(bitterness) as has_bitterness
FROM sensory_params;
```

---

## Conclusion

**Current State:**
- Core scraping functionality uses 15 tables effectively
- 3 tables have placeholder implementations (geographic data)
- 4 tables are completely unused (brew methods, enrichments)

**Next Steps:**
1. ✅ **Migration 004:** Apply brew method population in `rpc_upsert_variant` (READY)
2. ✅ **Migration 005:** Apply geographic table population in `rpc_upsert_coffee` (READY)
3. ✅ **Migration 006:** Apply complete sensory params migration (READY - adds all 6 parameters)
4. **After migrations applied:** Verify all tables are being populated correctly
5. **Future work:** Document or implement `enrichments` table (if needed)
6. **Future work:** Verify `role_audit_log` trigger exists (or implement if missing)
7. **Future work:** Document `llm_cache` usage or implement insert/read RPC functions

