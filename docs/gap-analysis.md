# Gap Analysis - ICB Scraping System v4

**Author:** Analysis Agent
**Date:** 2025-01-19
**Status:** Ready for Review
**Purpose:** Identify and resolve gaps between Product Brief, PRD, Architecture, and Epic breakdown before implementation

---

## Executive Summary

This document identifies **12 critical gaps** and inconsistencies across the project documentation (Product Brief, PRD, Architecture, and Epics). Each gap is mapped to specific stories that need clarification or modification before implementation begins.

**Impact Level:**
- 🔴 **Critical:** Blocks implementation or causes runtime errors (5 gaps)
- 🟡 **High:** Causes confusion or technical debt (4 gaps)
- 🟢 **Medium:** Affects quality but not blocking (3 gaps)

**Recommendation:** Resolve all Critical and High gaps before Phase 1 implementation.

---

## Gap Summary Table

| # | Gap | Impact | Epic | Story | Resolution Status |
|---|-----|--------|------|-------|-------------------|
| 1 | `is_coffee` RPC Parameter Status | 🔴 Critical | Epic 2, Epic 4 | 2.6, 4.2 | ✅ Resolved (Migration 002 applied) |
| 2 | Price Cadence Missing Product Behavior | 🔴 Critical | Epic 5 | 5.3 | ⏳ Pending |
| 3 | Manual Correction Audit Trail Implementation | 🔴 Critical | Epic 6 | 6.6 | ⏳ Pending |
| 4 | Variant Conflict Resolution Edge Cases | 🟡 High | Epic 4 | 4.3 | ✅ Resolved (Decisions made 2025-01-XX) |
| 5 | LLM Cache Key Strategy Inconsistency | 🟡 High | Epic 2, Epic 3 | 2.5, 3.1 | ✅ Resolved (Story 2.5 done) |
| 6 | Flavor Note Creation Workflow Undefined | 🟡 High | Epic 3 | 3.2 | ✅ Resolved (Story 3.2 done) |
| 7 | Run Statistics Schema Undefined | 🔴 Critical | Epic 1, Epic 5 | 1.6, 5.1 | ⏳ Pending |
| 8 | Concurrency Control Implementation Incomplete | 🟡 High | Epic 5 | 5.5 | ⏳ Pending |
| 9 | HTML Verification Confidence Scores Vague | 🟢 Medium | Epic 2 | 2.4 | ⏳ Pending |
| 10 | Supabase Storage Lifecycle Setup Missing | 🟢 Medium | Epic 2 | 2.2 | ⏳ Pending |
| 11 | Testing Strategy Undefined | 🟢 Medium | All Epics | N/A | ⏳ Pending |
| 12 | Error vs Warning Criteria Unclear | 🔴 Critical | Epic 2, Epic 6 | 2.4, 6.4, 6.5 | ⏳ Pending |

---

## Detailed Gap Analysis

### 🔴 Gap 1: `is_coffee` RPC Parameter Status

**Issue:** Conflicting documentation about whether `rpc_upsert_coffee` supports the `p_is_coffee` parameter.

**Conflict:**
- **PRD (Section 5.4, line 567-568):** States that `is_coffee` field exists but is **not in RPC function signature**, requiring direct table update
- **Architecture (line 653):** Shows `p_is_coffee: Optional[bool]` as **NEW parameter** after migration 002
- **Architecture (line 660):** References migration file: `docs/db/migrations/002_add_is_coffee_to_upsert_coffee.sql`

**Impact:** 🔴 **Critical** - Developers won't know how to store classification results, potentially causing data integrity issues.

**Affected Stories:**
- **Story 2.6: Store Classification Results** - ✅ **RESOLVED** - Uses `p_is_coffee` parameter
- **Story 4.2: Coffee Record Creation** - ✅ **RESOLVED** - Can use `p_is_coffee` parameter

**Resolution Status:** ✅ **RESOLVED** (Migration 002 applied, verified 2025-01-XX)

**Verification Results:**
1. ✅ Migration 002 has been applied to Supabase database
2. ✅ RPC function signature includes `p_is_coffee boolean DEFAULT NULL::boolean`
3. ✅ Default value: If `p_is_coffee` is NULL on INSERT, defaults to `true` (per Architecture documentation)
4. ✅ Parameter is backward compatible (optional, existing calls continue to work)

**Implementation:**
- `rpc_upsert_coffee` function signature includes: `p_is_coffee boolean DEFAULT NULL::boolean`
- Story 2.6 and Story 4.2 can use `p_is_coffee` parameter directly
- No direct table UPDATE needed - use RPC parameter instead

**Questions to Resolve (Original):**
1. ✅ Has migration 002 been applied to the Supabase database? **YES - VERIFIED**
2. ✅ Does the current RPC function signature include `p_is_coffee`? **YES - VERIFIED**
3. ✅ What is the default value if `p_is_coffee` is NULL? **Defaults to `true` on INSERT (per Architecture)**

**Recommended Resolution:**
1. Verify migration 002 status by checking Supabase RPC function definition
2. If migration applied: Update PRD section 5.4 to reflect new parameter
3. If migration NOT applied: Apply migration or use direct table update as interim solution
4. Update Story 2.6 acceptance criteria to specify exact storage method

**Story Modifications Needed:**

**Story 2.6:** Add to acceptance criteria:
```
**Given** LLM classification completes for a product
**When** storing classification result
**Then** use rpc_upsert_coffee with p_is_coffee parameter (after migration 002)
**Or** use direct table UPDATE if migration not yet applied (temporary)
**And** log which method was used for audit purposes
```

**Story 4.2:** Add to acceptance criteria:
```
**And** coffee record includes is_coffee flag from classification (Story 2.3)
**And** is_coffee defaults to true if classification not yet performed
```

---

### 🔴 Gap 2: Price Cadence Missing Product Behavior

**Issue:** Unclear what happens when a product exists in database but is missing from API response during price cadence run.

**Conflicting Statements:**
- **PRD Story 5.2 (line 339):** "Only updates prices for products that still exist (missing products are ignored, not marked discontinued)"
- **PRD Story 5.2 (line 340):** "Product lifecycle changes (discontinued, new products) are NOT handled in price cadence"
- **Architecture (line 831):** "Only updates prices for products that still exist in API response; missing products (not in API response) are ignored"

**Impact:** 🔴 **Critical** - Ambiguous behavior could lead to stale data or incorrect product status.

**Affected Stories:**
- **Story 5.3: Price Cadence Optimization** - Behavior not explicitly defined

**Questions to Resolve:**
1. If product exists in DB but not in API response, what happens?
   - Is variant record left unchanged? ✅ (seems implied)
   - Is any timestamp updated (e.g., `last_seen_at`)?
   - Is there any flag to indicate "hasn't appeared in last N price cadence runs"?
2. How do we distinguish between:
   - Product temporarily out of stock (should appear in next API call)
   - Product permanently discontinued (never appears again)
3. Should there be a threshold (e.g., "missing from 3 consecutive price cadence runs → flag for review")?

**Recommended Resolution:**
1. Define explicit behavior: "Price cadence ONLY updates prices for products in API response. Products not in API response are completely ignored (no DB writes, no status changes)."
2. Add optional enhancement: Track `last_seen_at` timestamp when product appears in API response
3. Document that product lifecycle changes (discontinued detection) are handled ONLY in full cadence runs

**Story Modifications Needed:**

**Story 5.3:** Update acceptance criteria:
```
**Given** a price cadence run is executing
**When** processing products from API response
**Then** ONLY process products that exist in current API response
**And** products in database but NOT in API response are completely ignored (no DB operations)
**And** no status changes are made (product status remains unchanged)
**And** no "discontinued" or "missing" flags are set
**And** lifecycle changes are deferred to full cadence run
```

**Optional Enhancement (Future Story):**
```
### Story 5.3.1: Track Last Seen Timestamp (Optional)

**Given** a product appears in API response during price or full cadence
**When** updating product data
**Then** update variants.last_seen_at timestamp to current run timestamp
**And** this allows future monitoring of products missing from API
```

---

### 🔴 Gap 3: Manual Correction Audit Trail Implementation

**Issue:** PRD requires audit trail for manual corrections, but implementation details are incomplete.

**What's Specified:**
- **PRD (line 399):** "REQUIRED: Audit trail always tracks manual corrections in `coffees.notes_raw` JSON field"
- **PRD (line 400):** Format: `{"manual_correction": {"timestamp": "ISO8601", "user": "user_id", "changes": {"field": "old_value -> new_value"}}}`
- **Architecture (line 652):** Shows `p_notes_raw: Optional[Json]` parameter

**Impact:** 🔴 **Critical** - Without proper implementation, audit trail won't work correctly.

**Affected Stories:**
- **Story 6.6: Manual Data Correction** - Implementation details missing

**Gaps in Specification:**
1. **User Identification:** How is `user_id` determined?
   - PRD states "Dashboard: No authentication required (internal tool)" (line 637)
   - If no auth, how do we identify who made the correction?
   - Use IP address? Hostname? Manual username input field?

2. **Multiple Corrections Tracking:** How are multiple corrections stored?
   - Single object (overwrite previous)? ❌ (loses history)
   - Array of correction objects? ✅ (preserves full history)
   - Example needed:
     ```json
     {
       "manual_corrections": [
         {"timestamp": "2024-12-19T10:30:00Z", "user": "alice", "changes": {"roast_level": "light -> medium"}},
         {"timestamp": "2024-12-20T14:15:00Z", "user": "bob", "changes": {"process": "washed -> natural"}}
       ]
     }
     ```

3. **Conflict Resolution:** What happens when scraper overwrites manual corrections?
   - PRD says "Changes persist across scraping runs" (line 401)
   - How is this enforced?
   - Should manual corrections take precedence over scraped data?
   - Should there be a `manually_overridden` flag per field?

**Questions to Resolve:**
1. User identification mechanism: Manual input field vs system-generated identifier?
2. JSON structure: Single object vs array of corrections?
3. Conflict resolution: Manual corrections always win vs conditional precedence?
4. Which fields can be manually corrected? All fields or specific subset?

**Recommended Resolution:**
1. **User Identification:** Add username input field in correction form (simple text input, honor system for internal tool)
2. **Multiple Corrections:** Use array structure in `notes_raw`:
   ```json
   {
     "manual_corrections": [
       {
         "timestamp": "ISO8601",
         "user": "username",
         "changes": {"field_name": {"old": "old_value", "new": "new_value"}}
       }
     ]
   }
   ```
3. **Conflict Resolution:** Add `manual_override_fields` JSON field to track which fields should not be overwritten by scraper
4. **Persistence:** Modify scraper logic to skip fields listed in `manual_override_fields`

**Story Modifications Needed:**

**Story 6.6:** Update acceptance criteria:
```
**Given** a user wants to manually correct product data
**When** accessing the manual correction form
**Then** form includes username input field (required, text input)
**And** form shows current values for all editable fields
**And** user can modify fields: name, roast_level, process, bean_species, flavor_notes, regions
**And** user clicks "Save"

**When** saving manual correction
**Then** system:
  1. Reads current coffees.notes_raw JSON
  2. Appends new correction object to manual_corrections array:
     {
       "timestamp": "current ISO8601 timestamp",
       "user": "username from form",
       "changes": {
         "field_name": {"old": "previous_value", "new": "new_value"}
       }
     }
  3. Updates coffees.manual_override_fields JSON array with corrected field names: ["roast_level", "process"]
  4. Updates actual field values
  5. Calls rpc_upsert_coffee with updated notes_raw and field values
  6. Displays success message with timestamp and username

**And** future scraping runs SKIP fields listed in manual_override_fields
**And** full audit history is preserved in notes_raw.manual_corrections array
**And** username is recorded for accountability (honor system, no authentication)
```

**New Story 5.1.1: Respect Manual Overrides During Scraping**
```
**Given** a coffee record has manual_override_fields: ["roast_level"]
**When** scraping runs and discovers new roast_level value
**Then** scraper SKIPS updating roast_level (keeps manual value)
**And** logs: "Skipping roast_level update - manual override active"
**And** other non-overridden fields are updated normally
```

---

### 🟡 Gap 4: Variant Conflict Resolution Edge Cases

**Issue:** Architecture explains variant conflict resolution for `platform_variant_id`, but edge cases are not documented.

**What's Documented:**
- **Architecture (line 697-702):** Conflict resolution uses different strategies based on `platform_variant_id` NULL status:
  - If `platform_variant_id` NOT NULL: `ON CONFLICT (coffee_id, platform_variant_id)`
  - If `platform_variant_id` IS NULL: `ON CONFLICT (coffee_id, weight_g, pack_count, grind)`
- **Architecture (line 701-702):** Late attachment: If variant created without `platform_variant_id`, subsequent call can attach it

**Impact:** 🟡 **High** - Edge cases could cause duplicate variants or data loss.

**Affected Stories:**
- **Story 4.3: Variant Record Creation** - Edge cases not covered

**Undocumented Edge Cases:**
1. **Attribute Changes:** What happens if variant attributes change for existing `platform_variant_id`?
   - Example: Variant ID 12345 changes from 250g → 500g
   - Does update happen? Or is it blocked by ON CONFLICT?
   - ✅ **RESOLVED:** Attributes are mutable - RPC function updates existing variant via ON CONFLICT

2. **Duplicate Variants:** What happens if two variants have same `(coffee_id, weight_g, pack_count, grind)` but different `platform_variant_id`?
   - Example: Platform changed variant ID but kept same attributes
   - Note: Conflict resolution uses `(coffee_id, platform_variant_id)` when platform_variant_id is NOT NULL
   - Since coffee_id is unique per coffee (unique per roaster), conflicts are scoped to same coffee
   - ✅ **RESOLVED:** Validate before insert - if `platform_variant_id` already exists for different variant (different coffee_id), log error and skip

3. **NULL Transition:** What happens when `platform_variant_id` transitions from NULL → value?
   - Architecture says it's attached via COALESCE
   - But what if another variant already has that `platform_variant_id`?
   - ✅ **RESOLVED:** Check for existing `platform_variant_id` before attaching - if conflict (exists for different coffee_id), log warning and keep NULL

4. **Soft Deletion:** What happens when variant disappears from API response?
   - Is it marked as discontinued?
   - Is it hard-deleted?
   - Is there a `last_seen_at` timestamp?
   - ✅ **RESOLVED:** Variants remain in database unchanged - no lifecycle management needed (no last_seen_at, no discontinued flag)

**Resolution Status:** ✅ **RESOLVED** (Decisions made 2025-01-XX)

**Decisions Made:**
1. ✅ **Attribute Changes:** Attributes are mutable - RPC function handles updates via ON CONFLICT
2. ✅ **Duplicate Prevention:** Validate before insert - check if `platform_variant_id` exists for different coffee_id, log error and skip if conflict
3. ✅ **NULL Transition:** Check for existing `platform_variant_id` before attaching - if exists for different coffee_id, log warning and keep NULL
4. ✅ **Lifecycle:** No lifecycle management - variants remain in database unchanged if they disappear from API response

**Questions to Resolve (Original):**
1. ✅ Should variant attributes be mutable for existing `platform_variant_id`? **YES - Attributes are mutable**
2. ✅ How to handle platform_variant_id conflicts when attaching to NULL variant? **Validate before attach, log warning if conflict, keep NULL**
3. ✅ What's the lifecycle for variants no longer in API response? **No lifecycle management - variants remain unchanged**
4. ✅ Should there be validation to prevent duplicate attributes? **Yes - validate platform_variant_id conflicts before insert**

**Story Modifications Needed:**

**Story 4.3:** Add edge case handling to acceptance criteria:
```
**Edge Case 1: Variant Attribute Changes**
**Given** variant with platform_variant_id=12345 exists with weight_g=250 for coffee_id=ABC
**When** API response shows same platform_variant_id=12345 with weight_g=500 for same coffee_id=ABC
**Then** variant record is UPDATED with new weight_g value via RPC function ON CONFLICT
**And** old weight is NOT preserved (attributes are mutable)
**Note:** RPC function handles this automatically via ON CONFLICT (coffee_id, platform_variant_id)

**Edge Case 2: Platform Variant ID Conflicts (Different Coffee)**
**Given** variant with platform_variant_id=12345 exists for coffee_id=ABC
**And** attempting to create variant with platform_variant_id=12345 for coffee_id=XYZ
**When** validating before insert (application-level validation, before RPC call)
**Then** query variants table to check if platform_variant_id=12345 exists for different coffee_id
**And** if conflict found: log ERROR and skip variant creation
**And** error message: "platform_variant_id 12345 already exists for coffee_id=ABC, cannot create duplicate for coffee_id=XYZ"
**Note:** RPC function conflict resolution uses (coffee_id, platform_variant_id), so database allows same platform_variant_id for different coffees. Application validation prevents this as a business rule.

**Edge Case 3: NULL Transition with Conflict**
**Given** variant created with platform_variant_id=NULL, weight_g=250 for coffee_id=ABC
**And** another variant already has platform_variant_id=12345 for coffee_id=XYZ
**When** attempting to attach platform_variant_id=12345 to NULL variant (coffee_id=ABC)
**Then** validate before RPC call: check if platform_variant_id=12345 exists for different coffee_id
**And** if conflict found: log WARNING: "platform_variant_id 12345 already exists for coffee_id=XYZ, keeping NULL for coffee_id=ABC"
**And** do not call RPC with platform_variant_id (keep NULL, prevents conflicts)
**Note:** RPC function uses COALESCE for late attachment, but application validation should happen before RPC call to prevent cross-coffee platform_variant_id conflicts

**Edge Case 4: Variant Lifecycle (No Management)**
**Given** variant exists in database
**When** variant disappears from API response
**Then** variant remains in database unchanged
**And** no last_seen_at timestamp update
**And** no discontinued flag
**And** variant data remains as-is (no lifecycle management)
```

---

### 🟡 Gap 5: LLM Cache Key Strategy Inconsistency

**Issue:** Cache key generation differs between classification and extraction without clear rationale.

**What's Documented:**
- **Architecture (line 807-811):**
  - Classification cache key: `md5(f"{name}{description[:500]}".encode()).hexdigest()` (API data only, truncated description)
  - Extraction cache key: MD5 hash of HTML + API data (full description)

**Impact:** 🟡 **High** - Inconsistent cache keys could cause unnecessary cache misses or incorrect cache hits.

**Affected Stories:**
- **Story 2.5: Coffee Product Classification - Cache Integration** - Uses API data cache
- **Story 3.1: LLM Extraction for P0 Fields** - Uses HTML + API data cache

**Questions to Resolve:**
1. **Why truncate description to 500 chars for classification but not extraction?**
   - Is it to improve cache hit rate for products with minor description changes?
   - Is it a performance optimization?

2. **What happens if:**
   - Product description changes from 400 chars → 600 chars (classification cache still hits, extraction misses)
   - HTML stays same but description changes (classification misses, extraction might hit if HTML unchanged)

3. **Cache Invalidation:**
   - How are caches invalidated when product data changes significantly?
   - Should there be a TTL for classification cache separate from extraction cache?

4. **Edge Cases:**
   - What if product name changes but description stays same?
   - What if HTML changes but API data stays same?

**Recommended Resolution:**
1. **Standardize Approach:** Use consistent cache key strategy:
   - **Option A (Recommended):** Both use full API data (name + full description) + HTML (if applicable)
   - **Option B:** Classification uses truncated (500 chars) for better hit rate, extraction uses full
2. **Document Rationale:** Add clear explanation why different strategies are used (if Option B)
3. **Cache TTL:** Set 30-day TTL for both (already documented, confirm implementation)

**Story Modifications Needed:**

**Story 2.5:** Clarify cache key generation:
```
**Given** a product with name and description
**When** generating cache key for classification
**Then** use MD5 hash of: f"{name}{description[:500]}".encode()
**And** truncate description to 500 chars for better cache hit rate
**Rationale:** Product descriptions often have minor changes (typos, formatting) that don't affect classification
**And** truncation reduces false cache misses while maintaining classification accuracy
```

**Story 3.1:** Clarify cache key generation:
```
**Given** a product with HTML content and API data
**When** generating cache key for extraction
**Then** use MD5 hash of: f"{html_content}{name}{description}".encode()
**And** use FULL description (no truncation) because extraction is sensitive to all details
**And** include HTML content because extraction depends on HTML structure
**Rationale:** Extraction requires complete context for accurate field extraction
```

**Add Cache Invalidation Logic (Optional Enhancement):**
```
### Story 3.5: LLM Cache Invalidation (Optional)

**Given** a cached LLM result exists
**When** 30 days have passed since cache creation (TTL)
**Then** cache entry is expired and removed
**And** next request generates fresh LLM call
**And** cleanup_expired_llm_cache RPC function handles automatic removal
```

---

### 🟡 Gap 6: Flavor Note Creation Workflow Undefined

**Issue:** PRD states flavor notes must exist before association, but creation workflow is unclear.

**What's Documented:**
- **PRD (line 193):** "rpc_upsert_coffee_flavor_note - Associate flavor notes (requires flavor note exists via rpc_upsert_flavor_note first)"
- **Architecture (line 232):** Lists both `rpc_upsert_flavor_note` and `rpc_upsert_coffee_flavor_note`

**Impact:** 🟡 **High** - Unclear workflow could cause runtime errors when associating non-existent flavor notes.

**Affected Stories:**
- **Story 3.2: LLM Extraction for P1 Fields** - ✅ **RESOLVED** - Implements auto-creation workflow
- **Story 4.6: Flavor Note Association** - Uses flavor notes created in Story 3.2

**Resolution Status:** ✅ **RESOLVED** (Story 3.2 completed)

**Implementation (Story 3.2):**
- **Auto-Creation Approach:** Story 3.2 implements `_validate_and_upsert_flavor_notes()` function that:
  - Checks if flavor note exists in `flavor_notes` table (queries by normalized key and label)
  - If not found: Auto-creates flavor note via `rpc_upsert_flavor_note()`
  - Normalizes input (lowercase, trim whitespace, replace spaces/dashes with underscores for key)
  - Handles creation failures gracefully (logs warning, continues extraction)
  - Called during P1 field extraction (lines 2732, 2999 in `llm_extractor.py`)

**Approach Used:** Simple auto-create (Option A from gap analysis)
- ✅ Flavor notes are automatically created during extraction if they don't exist
- ✅ No manual seeding required
- ⚠️ No `needs_review` flag (can be added in Epic 6 if quality control needed)
- ⚠️ No fuzzy matching (can be added in Epic 6 if typo prevention needed)

**Future Enhancements (Optional - Epic 6):**
- Consider adding `needs_review` flag for quality control
- Consider adding fuzzy matching for common typos
- Add dashboard section for reviewing auto-created flavor notes

**Questions to Resolve (Original):**
1. **How are new flavor notes discovered?**
   - LLM extraction returns flavor notes like "chocolate", "nutty"
   - Are these auto-created if not in `flavor_notes` table?
   - Or must they be manually seeded first?

2. **Auto-Creation vs Manual Seeding:**
   - **Option A (Auto-Create):** If LLM extracts "caramel" and it doesn't exist, create it automatically
   - **Option B (Manual Seed):** Maintain predefined list of valid flavor notes, skip if not in list
   - **Option C (Hybrid):** Auto-create with `needs_review` flag, manual approval later

3. **Same Question for:**
   - Regions (`rpc_upsert_region`?)
   - Estates (`rpc_upsert_estate`?)
   - Brew Methods (`rpc_upsert_brew_method`?)

4. **Data Quality:**
   - How to prevent LLM from creating typos or invalid flavor notes (e.g., "chocolatte" instead of "chocolate")?
   - Should there be normalization/fuzzy matching against predefined list?

**Recommended Resolution:**
1. **Use Hybrid Approach:**
   - Maintain predefined list of common flavor notes (50-100 entries)
   - LLM extracted flavor notes are normalized/fuzzy matched against predefined list
   - If no match found: Auto-create with `needs_review=true` flag
   - Dashboard allows approval/rejection of new flavor notes

2. **Implementation:**
   - Seed `flavor_notes` table with common coffee flavor notes
   - Add `flavor_notes.needs_review` boolean field
   - Add fuzzy matching logic (Levenshtein distance < 2 = match)

**Story Modifications Needed:**

**Story 4.6:** Update to include auto-creation logic:
```
**Given** LLM extraction returns flavor notes for a coffee product
**When** associating flavor notes with coffee record
**Then** for each extracted flavor note:
  1. Normalize flavor note (lowercase, trim whitespace)
  2. Check if flavor note exists in flavor_notes table
  3. If exists: Associate via rpc_upsert_coffee_flavor_note
  4. If NOT exists: Check fuzzy match against existing flavor notes (Levenshtein distance < 2)
     - If fuzzy match found: Use matched flavor note
     - If no match: Create new flavor note via rpc_upsert_flavor_note with needs_review=true
  5. Associate with coffee via rpc_upsert_coffee_flavor_note
  6. Log auto-created flavor notes for review

**And** dashboard shows "Flavor Notes Pending Review" section
**And** admin can approve (sets needs_review=false) or reject (deletes and removes associations)
```

**New Story 4.6.1: Seed Flavor Notes Table**
```
### Story 4.6.1: Seed Flavor Notes Table

**Given** a fresh database installation
**When** initializing flavor notes
**Then** insert predefined list of 50-100 common coffee flavor notes:
  - Chocolate, Caramel, Nutty, Fruity, Floral, Citrus, Berry, etc.
**And** all seeded flavor notes have needs_review=false
**And** flavor notes are normalized (lowercase, singular form)
```

**Same Pattern for Regions, Estates, Brew Methods:**
- Apply same hybrid approach to all reference data tables
- Predefined seed data + auto-creation with review flag

---

### 🔴 Gap 7: Run Statistics Schema Undefined

**Issue:** Multiple references to run statistics (`stats_json`), but JSON structure is never defined.

**References:**
- **PRD (line 186):** `rpc_scrape_run_finish(run_id, stats, status)` - `stats` parameter
- **Architecture (line 554):** `scrape_runs.stats_json: Run statistics JSON - Type: Json (non-nullable, required)`
- **PRD (line 329-330):** "Tracks run status and statistics in `scrape_runs` table"

**Impact:** 🔴 **Critical** - Developers won't know what statistics to collect or how to structure the JSON.

**Affected Stories:**
- **Story 1.6: RPC Function Wrappers - Run Management** - Must call `rpc_scrape_run_finish` with stats
- **Story 5.1: Scraping Orchestrator - Core Logic** - Must aggregate statistics during run

**Questions to Resolve:**
1. What fields are in `stats_json`?
2. Are statistics updated incrementally during run or only at completion?
3. How are errors/warnings aggregated in statistics?

**Recommended Resolution:**

Define `stats_json` schema:
```json
{
  "products_total": 150,
  "products_discovered": 145,
  "products_classified_coffee": 120,
  "products_classified_non_coffee": 25,
  "products_processed": 118,
  "products_failed": 2,
  "variants_created": 340,
  "variants_updated": 15,
  "prices_inserted": 340,
  "images_uploaded": 480,
  "images_skipped": 20,
  "llm_calls_made": 90,
  "llm_cache_hits": 30,
  "errors_count": 2,
  "warnings_count": 8,
  "duration_seconds": 3620,
  "started_at": "2024-12-19T02:00:00Z",
  "finished_at": "2024-12-19T03:00:20Z"
}
```

**Story Modifications Needed:**

**Story 1.6:** Add stats_json schema to acceptance criteria:
```
**When** finishing a scrape run via rpc_scrape_run_finish
**Then** stats parameter must be dict with structure:
  {
    "products_total": int,           # Total products from API
    "products_discovered": int,      # Successfully parsed products
    "products_classified_coffee": int,
    "products_classified_non_coffee": int,
    "products_processed": int,       # Successfully processed coffee products
    "products_failed": int,          # Failed processing
    "variants_created": int,
    "variants_updated": int,
    "prices_inserted": int,
    "images_uploaded": int,
    "images_skipped": int,
    "llm_calls_made": int,
    "llm_cache_hits": int,
    "errors_count": int,
    "warnings_count": int,
    "duration_seconds": float,
    "started_at": "ISO8601 timestamp",
    "finished_at": "ISO8601 timestamp"
  }
**And** all fields are required (set to 0 if not applicable)
```

**Story 5.1:** Add statistics aggregation:
```
**Given** orchestrator is processing products
**When** each product is processed
**Then** orchestrator maintains running statistics dict
**And** increments counters for each operation:
  - products_total += 1 (from API response)
  - products_classified_coffee += 1 (if is_coffee=true)
  - variants_created += len(created_variants)
  - llm_cache_hits += 1 (if cache hit)
  - errors_count += 1 (if error occurs)
**And** calculates duration_seconds at run completion
**And** passes complete stats dict to rpc_scrape_run_finish
```

---

### 🟡 Gap 8: Concurrency Control Implementation Incomplete

**Issue:** Architecture mentions concurrency limits but implementation details are vague.

**What's Documented:**
- **Architecture (line 792-796):** "Global semaphore limits concurrent roasters (default: 3)" + platform-specific delays
- **Architecture (line 798-801):** Mentions `asyncio.gather()` but no semaphore implementation

**Impact:** 🟡 **High** - Without proper implementation, rate limits could be violated or performance degraded.

**Affected Stories:**
- **Story 5.5: Concurrency Control** - Implementation pattern not specified

**Questions to Resolve:**
1. **Where is concurrency limit configured?**
   - Environment variable? `MAX_CONCURRENT_ROASTERS=3`
   - YAML config? `concurrency: {max_roasters: 3}`
   - Hardcoded constant?

2. **How is semaphore implemented?**
   - `asyncio.Semaphore(3)` for global limit?
   - Separate semaphores per platform?

3. **Platform-specific delays:**
   - How are delays enforced? (Sleep after each request?)
   - Shopify: 0.5s delay (2 req/sec)
   - WooCommerce: 1s delay (1 req/sec)

4. **Rate limit handling:**
   - What happens when rate limit is hit?
   - Exponential backoff? Fixed retry delay?

**Recommended Resolution:**

**Implementation Pattern:**
```python
# Global semaphore for concurrent roasters
MAX_CONCURRENT_ROASTERS = int(os.getenv("MAX_CONCURRENT_ROASTERS", "3"))
roaster_semaphore = asyncio.Semaphore(MAX_CONCURRENT_ROASTERS)

# Platform-specific delays (in seconds)
PLATFORM_DELAYS = {
    "shopify": 0.5,  # 2 req/sec max
    "woocommerce": 1.0  # 1 req/sec max
}

async def process_roaster(roaster):
    async with roaster_semaphore:
        # Only 3 roasters processed concurrently
        platform = roaster["platform"]
        delay = PLATFORM_DELAYS.get(platform, 1.0)

        # Process products with delay between requests
        for product in products:
            await process_product(product)
            await asyncio.sleep(delay)
```

**Story Modifications Needed:**

**Story 5.5:** Update acceptance criteria with implementation details:
```
**Given** orchestrator is processing multiple roasters
**When** executing scraping runs
**Then** concurrency is controlled via:
  1. Global semaphore limiting concurrent roasters:
     - Default: 3 concurrent roasters
     - Configurable via MAX_CONCURRENT_ROASTERS env var
     - Implemented using asyncio.Semaphore

  2. Platform-specific delays between requests:
     - Shopify: 0.5 second delay (2 req/sec max)
     - WooCommerce: 1.0 second delay (1 req/sec max)
     - Delays enforced via asyncio.sleep after each API request

  3. Rate limit handling:
     - If HTTP 429 (Too Many Requests) received:
       - Wait for Retry-After header duration (if present)
       - Otherwise: Exponential backoff (1s, 2s, 4s, 8s)
       - Max 5 retries before failing
     - Log rate limit events with roaster_id and timestamp

**And** config/config.yaml includes concurrency settings:
  concurrency:
    max_concurrent_roasters: 3
    platform_delays:
      shopify: 0.5
      woocommerce: 1.0
    rate_limit_retries: 5
```

---

### 🟢 Gap 9: HTML Verification Confidence Scores Vague

**Issue:** PRD mentions confidence scores for verification, but calculation and storage are undefined.

**Reference:**
- **PRD Story 2.2 (line 236):** "Confidence scores are assigned to verification results"

**Impact:** 🟢 **Medium** - Affects data quality tracking but not blocking for MVP.

**Affected Stories:**
- **Story 2.4: Product Availability Verification** - Confidence score calculation not defined

**Questions to Resolve:**
1. How is confidence score calculated?
   - Rule-based scoring? (e.g., exact match "Sold Out" = 1.0, fuzzy match = 0.7)
   - LLM-based scoring?
2. What confidence threshold triggers warning vs error?
3. Where are confidence scores stored?
   - `scrape_artifacts.validation_status`?
   - New field `scrape_artifacts.confidence_score`?

**Recommended Resolution:**

**Simple Rule-Based Scoring (MVP):**
```python
confidence_scores = {
    "exact_match_sold_out": 1.0,       # Exact string match "Sold Out"
    "exact_match_unavailable": 1.0,    # Exact string match "Unavailable"
    "fuzzy_match": 0.7,                 # Partial match (e.g., "Currently Unavailable")
    "no_add_to_cart_button": 0.5,      # Missing add-to-cart button
    "no_indicators_found": 0.0          # No availability indicators
}

# Threshold for warnings
if confidence < 0.5:
    log_warning("Low confidence product verification")
```

**Story Modifications Needed:**

**Story 2.4:** Add confidence score calculation:
```
**Given** HTML content for a product page
**When** verifying product availability
**Then** calculate confidence score based on detected indicators:

  High Confidence (1.0):
  - Exact string match: "Sold Out", "Out of Stock", "Unavailable"
  - Product status class: "product-unavailable", "sold-out"

  Medium Confidence (0.7):
  - Fuzzy string match: "Currently Unavailable", "Temporarily Out of Stock"
  - Disabled add-to-cart button with out-of-stock class

  Low Confidence (0.5):
  - Missing add-to-cart button (no other indicators)
  - Price missing or "N/A"

  No Confidence (0.0):
  - No availability indicators found
  - Assume product is available (default)

**And** store confidence score in scrape_artifacts.artifact_data JSON:
  {"verification": {"status": "sold_out", "confidence": 1.0, "indicator": "exact_match"}}

**And** if confidence < 0.5:
  - Add warning to scrape_artifacts.validation_warnings
  - Log: "Low confidence verification for product {product_id}: {confidence}"

**And** confidence score displayed in dashboard for manual review
```

---

### 🟢 Gap 10: Supabase Storage Lifecycle Setup Missing

**Issue:** Multiple mentions of 1-month retention via Supabase Storage lifecycle policies, but no setup instructions.

**References:**
- **Architecture (line 261, 500, 1006):** "1-month retention handled via Supabase Storage lifecycle policies or scheduled cleanup job"
- **Architecture (line 1006):** Listed in Fly.io deployment checklist

**Impact:** 🟢 **Medium** - Affects operational cleanup but not blocking for MVP.

**Affected Stories:**
- **Story 2.2: HTML Artifact Storage - Supabase Storage** - Lifecycle policy setup not documented

**Questions to Resolve:**
1. How are lifecycle policies configured in Supabase?
   - Via Supabase Dashboard UI?
   - Via SQL migration?
   - Via Supabase Management API?
2. What's the fallback if lifecycle policies aren't available?
   - Scheduled cleanup job?
   - Manual cleanup script?
3. Is cleanup job implementation defined anywhere?

**Recommended Resolution:**

**Option A: Supabase Storage Lifecycle Policies (Preferred)**
- Configure via Supabase Dashboard: Storage → Buckets → scrape-artifacts → Settings → Lifecycle
- Set rule: Delete objects older than 30 days

**Option B: Scheduled Cleanup Job (Fallback)**
- Create cleanup script in `scripts/cleanup_artifacts.py`
- Schedule via APScheduler to run daily
- Delete artifacts older than 30 days

**Story Modifications Needed:**

**Story 2.2:** Add lifecycle setup to acceptance criteria:
```
**Deployment Setup (One-time):**

**Option A: Supabase Storage Lifecycle Policy (Recommended)**
**Given** Supabase Storage bucket "scrape-artifacts" is created
**When** configuring retention policy
**Then** via Supabase Dashboard:
  1. Navigate to Storage → Buckets → scrape-artifacts
  2. Go to Settings → Lifecycle Rules
  3. Add rule: "Delete objects older than 30 days"
  4. Set path prefix: "artifacts/" (applies to all HTML artifacts)
  5. Save rule

**Option B: Scheduled Cleanup Job (Fallback if lifecycle not available)**
**Given** Supabase Storage lifecycle policies are not available
**When** deploying application
**Then** use scheduled cleanup job:
  1. Create scripts/cleanup_artifacts.py
  2. Job runs daily at 4 AM via APScheduler
  3. Queries scrape_runs table for runs older than 30 days
  4. Deletes corresponding artifacts from Supabase Storage
  5. Logs deletion count and freed space
```

**New Script: scripts/cleanup_artifacts.py**
```python
# Cleanup artifacts older than 30 days
# Usage: python scripts/cleanup_artifacts.py [--dry-run]

import asyncio
from datetime import datetime, timedelta
from src.database.supabase_client import get_client

async def cleanup_old_artifacts(dry_run=False):
    """Delete Supabase Storage artifacts older than 30 days"""
    client = get_client()
    cutoff_date = datetime.utcnow() - timedelta(days=30)

    # Query old runs
    old_runs = client.table("scrape_runs")\
        .select("id")\
        .lt("finished_at", cutoff_date.isoformat())\
        .execute()

    deleted_count = 0
    for run in old_runs.data:
        # Delete artifacts for this run
        artifacts_path = f"artifacts/{run['id']}/"
        if not dry_run:
            client.storage.from_("scrape-artifacts").remove([artifacts_path])
        deleted_count += 1

    print(f"{'[DRY RUN] Would delete' if dry_run else 'Deleted'} {deleted_count} artifact folders")

if __name__ == "__main__":
    import sys
    dry_run = "--dry-run" in sys.argv
    asyncio.run(cleanup_old_artifacts(dry_run))
```

---

### 🟢 Gap 11: Testing Strategy Undefined

**Issue:** Architecture shows test directory structure but no testing strategy or coverage requirements.

**What's Documented:**
- **Architecture (line 136-150):** Test directory structure with unit/integration/fixtures
- **Architecture (line 313-314):** "Tests mirror source structure"

**Impact:** 🟢 **Medium** - Affects code quality but not blocking for initial implementation.

**Affected Stories:**
- **All Stories** - No testing requirements in acceptance criteria

**Questions to Resolve:**
1. What test coverage target? (80%? 90%?)
2. Which components require unit tests vs integration tests?
3. Are there E2E tests for full scraping runs?
4. How are mocks/fixtures handled for external APIs?

**Recommended Resolution:**

**Testing Strategy:**
1. **Unit Tests:**
   - All adapters (Shopify, WooCommerce) - mock API responses
   - All normalizers (weight, grind, price) - test edge cases
   - All validators - test validation logic
   - Coverage target: 90%+

2. **Integration Tests:**
   - Database RPC calls - use test database or mocks
   - Orchestrator - test full workflow with fixtures
   - Coverage target: 70%+

3. **E2E Tests (Optional):**
   - Full scraping run with sample roasters
   - Manual testing for MVP, automated later

4. **Mocking Strategy:**
   - Mock external APIs (Shopify, WooCommerce, DeepSeek) using `responses` library
   - Use sample JSON fixtures from `tests/fixtures/`
   - Mock Supabase RPC calls for unit tests, use test database for integration

**Story Modifications Needed:**

**Add to ALL Stories:**
```
**Testing Requirements:**
- Unit tests created in tests/unit/test_*.py
- Test coverage ≥ 90% for this component
- All edge cases covered (error handling, empty inputs, invalid data)
- Mocks used for external dependencies (APIs, database)
```

**New Story: 1.13 - Testing Infrastructure Setup**
```
### Story 1.13: Testing Infrastructure Setup

**Given** project structure is set up
**When** configuring testing infrastructure
**Then** install test dependencies:
  - pytest>=7.0.0
  - pytest-asyncio>=0.21.0
  - pytest-cov>=4.0.0
  - responses>=0.23.0 (HTTP mock)
  - pytest-mock>=3.10.0

**And** create pytest.ini configuration:
  [pytest]
  asyncio_mode = auto
  testpaths = tests
  python_files = test_*.py
  python_classes = Test*
  python_functions = test_*
  addopts = --cov=src --cov-report=html --cov-report=term

**And** create sample fixtures in tests/fixtures/:
  - shopify_sample.json (sample Shopify API response)
  - woocommerce_sample.json (sample WooCommerce API response)
  - deepseek_sample.json (sample DeepSeek LLM response)

**And** run tests via: pytest tests/
**And** coverage report generated in htmlcov/index.html
```

---

### 🔴 Gap 12: Error vs Warning Criteria Unclear

**Issue:** PRD defines separate fields for errors and warnings, but usage criteria are vague.

**What's Documented:**
- **PRD (line 384-387):** Separate fields: `validation_errors` (blocking) and `validation_warnings` (non-blocking)
- **PRD (line 386):** `validation_status` enum includes: `valid`, `invalid`, `pending_review`, `warning`

**Impact:** 🔴 **Critical** - Developers won't know when to log errors vs warnings, affecting data quality tracking.

**Affected Stories:**
- **Story 2.4: Product Availability Verification** - When to log warning vs error?
- **Story 6.4: Error Tracking Page** - What errors to display?
- **Story 6.5: Warning Tracking Page** - What warnings to display?

**Questions to Resolve:**
1. **What constitutes a "blocking" (error) vs "non-blocking" (warning) issue?**
2. **Examples needed:**
   - Missing flavor note → Error or Warning?
   - Missing price → Error or Warning?
   - Invalid grind value → Error or Warning?
   - Low LLM extraction confidence → Error or Warning?
   - Missing image → Error or Warning?

3. **How do warnings affect run status?**
   - Does run status = `ok` if warnings exist but no errors?
   - Or does run status = `partial` if warnings > threshold?

**Recommended Resolution:**

**Define Clear Criteria:**

**🔴 Errors (Blocking Issues):**
- Missing P0 fields: name, price, platform_product_id
- Invalid data types (price not a number, weight not an integer)
- Database constraint violations
- API failures (HTTP 500, network timeout after retries)
- LLM extraction failures (API error, timeout)
- Artifact storage failures (Supabase Storage upload fails after retries)
- **Result:** Product processing stops, error logged, run status = `fail` or `partial`

**🟡 Warnings (Non-Blocking Issues):**
- Missing P1 fields: roast_level, process, flavor_notes
- Missing P2 fields: crop_year, sensory_params
- Low confidence LLM extraction (confidence < 0.7)
- Missing images (images_count = 0)
- Invalid enum values (fallback to NULL or default)
- Non-coffee product classified (expected behavior, informational)
- **Result:** Product processing continues, warning logged, run status = `ok` or `partial` (based on error count)

**Run Status Logic:**
- **`ok`:** No errors, warnings allowed
- **`partial`:** 1-10% products have errors (most succeeded)
- **`fail`:** >10% products have errors (run failed)

**Story Modifications Needed:**

**Story 2.4, 6.4, 6.5:** Add error vs warning criteria to all stories:
```
**Error vs Warning Criteria:**

**Log ERROR when:**
- Missing P0 fields: name, price, platform_product_id, platform_variant_id (if available)
- Invalid data types: price not numeric, weight not integer
- Database constraint violations (duplicate key, foreign key violation)
- API failures after retries: HTTP 500, network timeout (3 attempts exhausted)
- LLM extraction API failures: DeepSeek API error, timeout
- Artifact storage failures: Supabase Storage upload fails after 3 retries
- Required RPC function calls fail (rpc_upsert_coffee, rpc_upsert_variant)

**Log WARNING when:**
- Missing P1 fields: roast_level, process, bean_species
- Missing P2 fields: flavor_notes, regions, crop_year, sensory_params
- Low confidence LLM extraction: confidence_score < 0.7
- Missing images: images_count = 0 (product has no images)
- Invalid enum values: roast_level not in enum, fallback to NULL
- Non-coffee product classified: is_coffee = false (informational)
- HTML verification low confidence: confidence < 0.5
- Flavor note auto-creation: new flavor note created with needs_review=true

**Run Status Determination:**
- Count: total_errors = sum of all products with errors
- Error rate = total_errors / products_total
- If error_rate = 0%: status = 'ok'
- If error_rate 1-10%: status = 'partial'
- If error_rate > 10%: status = 'fail'
- Warnings do NOT affect run status (informational only)
```

---

## Resolution Priority & Timeline

### Phase 1: Pre-Implementation (Before Epic 1)
**Must Resolve Before Coding Begins:**
1. ✅ Gap 7: Run Statistics Schema (affects Story 1.6, 5.1)
2. ✅ Gap 12: Error vs Warning Criteria (affects all error handling)
3. ✅ Gap 1: `is_coffee` RPC Parameter Status (affects Story 2.6, 4.2) - **RESOLVED** (Migration 002 applied, verified 2025-01-XX)

### Phase 2: During Epic 1-2 Implementation
**Resolve During Foundation & HTML Verification:**
4. ✅ Gap 8: Concurrency Control (Story 5.5)
5. ✅ Gap 5: LLM Cache Key Strategy (Story 2.5, 3.1)
6. ✅ Gap 10: Supabase Storage Lifecycle (Story 2.2)

### Phase 3: During Epic 3-4 Implementation
**Resolve During Extraction & Storage:**
7. ✅ Gap 6: Flavor Note Creation Workflow (Story 3.2) - **RESOLVED**
8. ✅ Gap 4: Variant Conflict Resolution (Story 4.3) - **RESOLVED** (Decisions made 2025-01-XX)
9. ✅ Gap 9: HTML Verification Confidence (Story 2.4)

### Phase 4: During Epic 5-6 Implementation
**Resolve During Orchestration & Monitoring:**
10. ✅ Gap 2: Price Cadence Behavior (Story 5.3)
11. ✅ Gap 3: Manual Correction Audit Trail (Story 6.6)

### Phase 5: Post-MVP (Optional Enhancement)
**Nice to Have, Not Blocking:**
12. ✅ Gap 11: Testing Strategy (ongoing throughout development)

---

## Epic-Story Mapping Summary

| Gap | Epic | Stories Affected | Resolution Needed Before Story |
|-----|------|------------------|--------------------------------|
| Gap 1 | Epic 2, 4 | 2.6, 4.2 | ✅ Resolved (Migration 002 applied) |
| Gap 2 | Epic 5 | 5.3 | ✅ Before Story 5.3 |
| Gap 3 | Epic 6 | 6.6 | ✅ Before Story 6.6 |
| Gap 4 | Epic 4 | 4.3 | ✅ Resolved (Decisions made 2025-01-XX) |
| Gap 5 | Epic 2, 3 | 2.5, 3.1 | ✅ Before Story 2.5 |
| Gap 6 | Epic 3 | 3.2 | ✅ Resolved (Story 3.2 done) |
| Gap 7 | Epic 1, 5 | 1.6, 5.1 | ✅ Before Story 1.6 |
| Gap 8 | Epic 5 | 5.5 | ✅ Before Story 5.5 |
| Gap 9 | Epic 2 | 2.4 | ⚠️ Optional for MVP |
| Gap 10 | Epic 2 | 2.2 | ⚠️ Can defer to deployment |
| Gap 11 | All | All | ⚠️ Implement incrementally |
| Gap 12 | Epic 2, 6 | 2.4, 6.4, 6.5 | ✅ Before Story 2.4 |

---

## Next Steps

1. **Review Gaps:** Product Owner and Technical Lead review all 12 gaps
2. **Make Decisions:** Resolve questions for each gap (see recommended resolutions)
3. **Update Documents:** Update PRD, Architecture, and Epics with resolutions
4. **Update Stories:** Modify affected story acceptance criteria
5. **Implementation Readiness:** Re-run implementation readiness check
6. **Begin Development:** Start Epic 1 with confidence

---

## Appendix: Quick Reference

### Critical Gaps Requiring Immediate Resolution
- Gap 1: `is_coffee` RPC parameter (verify migration 002 status)
- Gap 2: Price cadence missing product behavior (define explicit behavior)
- Gap 3: Manual correction audit trail (implement user tracking + conflict resolution)
- Gap 7: Run statistics schema (define JSON structure)
- Gap 12: Error vs warning criteria (define clear rules)

### High Priority Gaps (Resolve During Implementation)
- Gap 4: Variant conflict edge cases
- ✅ Gap 5: LLM cache key strategy - **RESOLVED** (Story 2.5)
- ✅ Gap 6: Flavor note creation workflow - **RESOLVED** (Story 3.2)
- Gap 8: Concurrency control implementation

### Medium Priority Gaps (Can Defer)
- Gap 9: HTML verification confidence scores
- Gap 10: Supabase Storage lifecycle setup
- Gap 11: Testing strategy

---

_Generated: 2025-01-19_
_Status: Ready for Review_
_Next: Product Owner & Technical Lead Decision Meeting_
