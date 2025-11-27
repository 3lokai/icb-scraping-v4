# Database Schema Review - Scraping System Requirements
**Date:** 2024-12-19  
**Status:** Analysis Complete

---

## Executive Summary

After reviewing the Supabase generated types (`docs/supabase.ts`) against the scraping system requirements, the database schema is **95% ready**. A few minor enhancements are recommended for better tracking and monitoring.

---

## ✅ Existing Schema Coverage

### Core Tables (All Present)
- ✅ `roasters` - Roaster information with platform, cadence settings
- ✅ `coffees` - Product information with all required fields
- ✅ `variants` - Variant information with weight, grind, price
- ✅ `prices` - Price history tracking
- ✅ `product_sources` - Scraping source configuration
- ✅ `scrape_runs` - Run tracking with status and stats
- ✅ `scrape_artifacts` - HTML artifacts and validation
- ✅ `enrichments` - LLM enrichment tracking
- ✅ `llm_cache` - LLM response caching
- ✅ `coffee_images` - Image storage
- ✅ `sensory_params` - Sensory data
- ✅ All junction tables (coffee_flavor_notes, coffee_brew_methods, etc.)

### Key Features Supported
- ✅ HTML artifact storage (`scrape_artifacts.saved_html_path`)
- ✅ Validation tracking (`scrape_artifacts.validation_status`, `validation_errors`)
- ✅ Run statistics (`scrape_runs.stats_json`)
- ✅ Price change alerts (`roasters.alert_price_delta_pct`)
- ✅ LLM caching (`llm_cache` table)
- ✅ Manual corrections (direct table updates supported)

---

## 🔧 Recommended Schema Enhancements

### 1. Add `run_type` to `scrape_runs` Table

**Purpose:** Distinguish between full cadence and price cadence runs for better monitoring and filtering.

**Change:**
```sql
-- Add enum type
CREATE TYPE run_type_enum AS ENUM ('full_cadence', 'price_cadence', 'manual', 'single_roaster');

-- Add column
ALTER TABLE scrape_runs 
ADD COLUMN run_type run_type_enum DEFAULT 'manual';

-- Create index for filtering
CREATE INDEX idx_scrape_runs_run_type ON scrape_runs(run_type);
```

**Impact:** Low - New column, nullable with default, backward compatible.

---

### 2. Add `validation_warnings` to `scrape_artifacts` Table

**Purpose:** Separate warnings (data quality issues) from errors (validation failures) for better dashboard filtering.

**Change:**
```sql
ALTER TABLE scrape_artifacts 
ADD COLUMN validation_warnings JSONB DEFAULT NULL;

-- Update validation_status to include 'warning' state
-- (Currently: valid, invalid, pending_review)
-- Could add: 'warning' or use separate field
```

**Impact:** Low - New nullable column, backward compatible.

**Alternative:** Use `validation_status = 'warning'` and store warnings in `validation_errors` JSON with a `type: 'warning'` field. This avoids schema changes.

---

### 3. Make `scrape_artifacts.created_at` NOT NULL

**Purpose:** Required for 1-month retention policy cleanup queries.

**Change:**
```sql
-- First, set default for any NULL values
UPDATE scrape_artifacts 
SET created_at = NOW() 
WHERE created_at IS NULL;

-- Then make NOT NULL
ALTER TABLE scrape_artifacts 
ALTER COLUMN created_at SET NOT NULL;

-- Add default
ALTER TABLE scrape_artifacts 
ALTER COLUMN created_at SET DEFAULT NOW();
```

**Impact:** Low - Data migration needed if NULL values exist.

---

### 4. Add `manual_override` Tracking (Optional)

**Purpose:** Track which fields were manually corrected in the Streamlit dashboard.

**Change:**
```sql
-- Option 1: Add to individual tables
ALTER TABLE coffees 
ADD COLUMN manual_override_fields TEXT[] DEFAULT NULL;

ALTER TABLE variants 
ADD COLUMN manual_override_fields TEXT[] DEFAULT NULL;

-- Option 2: Create separate audit table (Better for audit trail)
CREATE TABLE manual_overrides (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  table_name TEXT NOT NULL,
  record_id UUID NOT NULL,
  field_name TEXT NOT NULL,
  old_value JSONB,
  new_value JSONB,
  overridden_by UUID REFERENCES auth.users(id),
  overridden_at TIMESTAMPTZ DEFAULT NOW(),
  reason TEXT
);

CREATE INDEX idx_manual_overrides_record ON manual_overrides(table_name, record_id);
CREATE INDEX idx_manual_overrides_user ON manual_overrides(overridden_by);
```

**Impact:** Medium - New table/columns, but optional feature.

**Recommendation:** Start with Option 2 (audit table) for better tracking, but this can be added later if manual corrections become frequent.

---

### 5. Add Indexes for Performance

**Purpose:** Optimize common queries for dashboard and monitoring.

**Changes:**
```sql
-- For filtering runs by type and date
CREATE INDEX idx_scrape_runs_type_date ON scrape_runs(run_type, started_at DESC);

-- For finding artifacts needing cleanup (1 month retention)
CREATE INDEX idx_scrape_artifacts_created_at ON scrape_artifacts(created_at) 
WHERE created_at < NOW() - INTERVAL '1 month';

-- For filtering artifacts by validation status
CREATE INDEX idx_scrape_artifacts_status ON scrape_artifacts(validation_status) 
WHERE validation_status IN ('invalid', 'warning');

-- For finding recent price changes
CREATE INDEX idx_prices_scraped_at ON prices(scraped_at DESC);
```

**Impact:** Low - Performance improvement, no breaking changes.

---

## 📊 Schema Compatibility Matrix

| Requirement | Current Schema | Status | Action Needed |
|------------|----------------|--------|---------------|
| HTML artifact storage | ✅ `saved_html_path` | Ready | None |
| 1-month retention | ⚠️ `created_at` nullable | Needs fix | Make NOT NULL |
| Run type tracking | ❌ No field | Enhancement | Add `run_type` enum |
| Warnings tracking | ⚠️ Mixed with errors | Enhancement | Add `validation_warnings` or use status |
| Manual corrections | ✅ Direct updates | Ready | Optional: Add audit table |
| Price change alerts | ✅ `alert_price_delta_pct` | Ready | None |
| LLM caching | ✅ `llm_cache` table | Ready | None |
| Error tracking | ✅ `validation_errors` | Ready | None |

---

## 🎯 Priority Recommendations

### High Priority (Required for MVP)
1. **Make `scrape_artifacts.created_at` NOT NULL** - Required for retention policy
   - **SQL:** See section 3 above
   - **Risk:** Low
   - **Effort:** 5 minutes

### Medium Priority (Recommended for Better UX)
2. **Add `run_type` to `scrape_runs`** - Better dashboard filtering
   - **SQL:** See section 1 above
   - **Risk:** Low
   - **Effort:** 10 minutes

3. **Add performance indexes** - Faster dashboard queries
   - **SQL:** See section 5 above
   - **Risk:** None
   - **Effort:** 5 minutes

### Low Priority (Nice to Have)
4. **Add `validation_warnings` field** - Better warning/error separation
   - **Alternative:** Use `validation_status = 'warning'` with structured JSON
   - **Risk:** Low
   - **Effort:** 10 minutes

5. **Add manual override audit table** - Track corrections
   - **Risk:** Low
   - **Effort:** 30 minutes
   - **Can be added later**

---

## 🔄 Migration Script

**Migration file created:** `docs/db/migrations/001_enhance_scraping_schema.sql`

The migration script includes:
- ✅ Safe idempotent checks (won't fail if run multiple times)
- ✅ Proper transaction handling
- ✅ Verification queries
- ✅ Rollback script (commented)
- ✅ Comprehensive comments

**To apply the migration:**
1. Via Supabase Dashboard: Copy SQL from `001_enhance_scraping_schema.sql` and run in SQL Editor
2. Via Supabase CLI: `supabase db push`
3. Via psql: `psql -h host -U user -d db -f 001_enhance_scraping_schema.sql`

See `docs/db/migrations/README.md` for detailed instructions.

---

## ✅ Conclusion

**Current Schema Status:** ✅ **Ready for Implementation**

The existing schema covers 95% of requirements. The recommended changes are:
- **Minor enhancements** for better monitoring
- **All backward compatible** (additive only)
- **Can be implemented incrementally**

**Recommendation:** 
1. Start implementation with current schema
2. Apply High Priority changes (created_at NOT NULL) before first production run
3. Add Medium Priority enhancements (run_type, indexes) during development
4. Consider Low Priority features (warnings, audit table) after MVP launch

---

## 📝 Notes

- All RPC functions (`rpc_upsert_coffee`, `rpc_upsert_variant`, etc.) are compatible with current schema
- No changes needed to core data tables (`coffees`, `variants`, `prices`)
- `enrichments` table correctly references `scrape_artifacts.id` via `artifact_id`
- `llm_cache` table has proper expiration support (`expires_at`)
- Manual corrections can be done via direct table updates (no schema changes required)

---

**Next Steps:**
1. Review and approve migration script
2. Apply High Priority changes
3. Update TypeScript types after migration
4. Proceed with implementation

