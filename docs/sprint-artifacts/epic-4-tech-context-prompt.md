 # Epic 4 Tech Context Creation Prompt

Use this prompt in a new chat to create the Epic 4 technical context document.

---

## Prompt

Create the Epic 4 technical context document (`docs/sprint-artifacts/tech-spec-epic-4.md`) following the same format as `tech-spec-epic-3.md`.

### Context Summary

**Epic 4: Data Normalization & Database Storage**

Epic 4 takes the extracted enrichments from Epic 3 and stores them as normalized coffee records, variants, prices, images, and associations in the Supabase database. This epic completes the data pipeline from HTML scraping → extraction → storage.

**Status:**
- Epic 1: ✅ Complete (Foundation - Project Setup & Platform Adapters)
- Epic 2: ✅ Complete (HTML Verification & Coffee Classification)
- Epic 3: ✅ Complete (LLM-Based Data Extraction)
- Epic 4: ⏳ Backlog (ready to start - all gaps resolved)

### Key Information to Include

#### 1. Epic Overview
- **Epic Goal:** Store extracted enrichments as normalized coffee records, variants, prices, images, and associations in Supabase database
- **User Value:** Complete product data stored in database, ready for querying and display
- **FRs Covered:** FR7 (Data Normalization & Database Storage)
- **Stories:** 6 stories (4.1 through 4.6)

#### 2. Completed Prerequisites

**Epic 1 (Foundation):**
- ✅ Platform adapters (Shopify, WooCommerce)
- ✅ Supabase database client
- ✅ RPC function wrappers (run management, data operations, artifact storage)
- ✅ Data normalizers (weight conversion, grind mapping, price conversion)
- ✅ Error handling utilities

**Epic 2 (HTML Verification & Classification):**
- ✅ Crawl4ai integration for HTML fetching
- ✅ HTML artifact storage in Supabase Storage
- ✅ Coffee product classification (is_coffee flag)
- ✅ Product availability verification
- ✅ Classification caching
- ✅ Filter non-coffee products

**Epic 3 (LLM Extraction):**
- ✅ P0 field extraction (roast level, process, bean species)
- ✅ P1 field extraction (flavor notes, regions, tags, roast style)
- ✅ P2 field extraction (crop year, sensory params, brew methods, estates, altitude)
- ✅ Enrichment application to coffee records (Story 3.4)
- ✅ Enrichments stored in `enrichments` table with `applied=False` flag

#### 3. Gap Resolutions (All Resolved)

**Gap 1: `is_coffee` RPC Parameter** ✅ RESOLVED
- Migration 002 applied and verified
- `p_is_coffee` parameter available in `rpc_upsert_coffee`
- Defaults to `true` on INSERT if NULL
- Use `p_is_coffee` parameter during coffee creation (Story 4.2)

**Gap 4: Variant Conflict Resolution** ✅ RESOLVED
- **Edge Case 1:** Attributes are mutable - RPC handles updates via `ON CONFLICT (coffee_id, platform_variant_id)`
- **Edge Case 2:** Application-level validation - Check if `platform_variant_id` exists for different `coffee_id` before insert, log ERROR and skip if conflict
- **Edge Case 3:** NULL transition validation - Check if `platform_variant_id` exists for different `coffee_id` before attaching, log WARNING and keep NULL if conflict
- **Edge Case 4:** No lifecycle management - Variants remain unchanged if they disappear from API (no last_seen_at, no discontinued flag)

**Gap 5: LLM Cache Key Strategy** ✅ RESOLVED (Story 2.5)
**Gap 6: Flavor Note Creation Workflow** ✅ RESOLVED (Story 3.2)
- Flavor notes auto-created during P1 extraction if they don't exist
- `_validate_and_upsert_flavor_notes()` handles creation via `rpc_upsert_flavor_note()`

#### 4. Epic 4 Stories

**Story 4.1: Variant Data Extraction & Normalization**
- Extract variant data from platform APIs (weight, grind, pack_count, SKU, prices, stock)
- Normalize weight using `normalize_weight()` from Epic 1
- Normalize grind using `normalize_grind()` from Epic 1
- Normalize prices using `normalize_price()` from Epic 1
- Handle platform-specific variant structures (Shopify vs WooCommerce)

**Story 4.2: Coffee Record Creation**
- Create coffee records via `rpc_upsert_coffee()` using enrichments from Epic 3
- Use `p_is_coffee` parameter (from classification in Epic 2)
- Apply P0 fields (roast_level, process, bean_species) from enrichments
- Apply P1 fields (tags, regions, roast_style) from enrichments
- Apply P2 fields (crop_year, sensory_params, brew_methods, estates, altitude) from enrichments
- Store raw data in `p_source_raw` JSON field
- Link to roaster via `p_roaster_id`

**Story 4.3: Variant Record Creation**
- Create variant records via `rpc_upsert_variant()` using normalized data from Story 4.1
- Handle conflict resolution:
  - If `platform_variant_id` NOT NULL: Uses `ON CONFLICT (coffee_id, platform_variant_id)`
  - If `platform_variant_id` IS NULL: Uses `ON CONFLICT (coffee_id, weight_g, pack_count, grind)`
- **Edge Case Handling:**
  - Validate `platform_variant_id` conflicts before insert (check if exists for different coffee_id)
  - Log ERROR and skip if conflict found
  - For NULL transition: Validate before attaching, log WARNING if conflict, keep NULL
- Attributes are mutable (RPC handles updates automatically)

**Story 4.4: Price History Storage**
- Store price records via `rpc_insert_price()` for each variant
- Track price changes over time (price history)
- Update `variants.price_current` automatically via database trigger
- Handle currency conversion if needed

**Story 4.5: Image Association**
- Associate images with coffee records via `rpc_upsert_coffee_image()`
- Extract image URLs from platform APIs
- Store image metadata (URL, alt text, sort order)
- Handle ImageKit CDN URLs if available

**Story 4.6: Flavor Note Association**
- Associate flavor notes with coffee records via `rpc_upsert_coffee_flavor_note()`
- Use flavor notes created during P1 extraction (Story 3.2)
- Flavor notes already exist in `flavor_notes` table (auto-created if needed)

#### 5. Technical Architecture

**Data Flow:**
```
Epic 2: HTML Fetching → scrape_artifacts table
    ↓
Epic 3: LLM Extraction → enrichments table (applied=False)
    ↓
Epic 4 Story 4.2: Coffee Record Creation → coffees table
    ↓
Epic 4 Story 4.1: Variant Data Extraction → Normalized variant data
    ↓
Epic 4 Story 4.3: Variant Record Creation → variants table
    ↓
Epic 4 Story 4.4: Price Storage → prices table
    ↓
Epic 4 Story 4.5: Image Association → coffee_images table
    ↓
Epic 4 Story 4.6: Flavor Note Association → coffee_flavor_notes table
```

**Key Modules:**
- `src/database/rpc_calls.py` - RPC function wrappers (from Epic 1)
- `src/extractors/normalizers.py` - Data normalizers (from Epic 1)
- `src/extractors/llm_extractor.py` - Enrichment application (from Epic 3 Story 3.4)
- `src/adapters/base.py` - Platform adapter interface (from Epic 1)
- `src/adapters/shopify.py` - Shopify adapter (from Epic 1)
- `src/adapters/woocommerce.py` - WooCommerce adapter (from Epic 1)

**Database Tables:**
- `coffees` - Coffee records (created in Story 4.2)
- `variants` - Variant records (created in Story 4.3)
- `prices` - Price history (created in Story 4.4)
- `coffee_images` - Image associations (created in Story 4.5)
- `coffee_flavor_notes` - Flavor note associations (created in Story 4.6)
- `enrichments` - Extracted data (from Epic 3, applied in Story 4.2)
- `scrape_artifacts` - HTML artifacts (from Epic 2)
- `flavor_notes` - Flavor note master data (from Epic 3 Story 3.2)

#### 6. RPC Functions to Use

**From Epic 1 Story 1.7:**
- `upsert_coffee(coffee_data: Dict) -> str` - Create/update coffee record
  - Use `p_is_coffee` parameter (from classification)
  - Use `p_*` parameters for P0/P1/P2 fields from enrichments
- `upsert_variant(variant_data: Dict) -> str` - Create/update variant record
  - Conflict resolution handled automatically by RPC
  - Application-level validation needed for edge cases (Story 4.3)
- `insert_price(price_data: Dict) -> str` - Insert price record
- `upsert_coffee_image(image_data: Dict) -> str` - Associate image with coffee
- `upsert_coffee_flavor_note(coffee_id: str, flavor_note_id: str) -> bool` - Associate flavor note

**From Epic 3 Story 3.4:**
- `apply_enrichments(coffee_id: str, artifact_id: str) -> Dict` - Apply enrichments to coffee record
  - Already implemented in `llm_extractor.py`
  - Can be called after coffee record creation

#### 7. Normalization Functions (From Epic 1)

**Story 1.9: Weight Conversion**
- `normalize_weight(weight_value: Union[str, int, float], unit: str) -> int`
- Converts to grams (integer)
- Handles: g, kg, oz, lb, lbs, and variations

**Story 1.10: Grind Mapping**
- `normalize_grind(grind_value: Optional[str]) -> Optional[str]`
- Maps platform brewing method values to `grind_enum`
- Handles multiple methods separated by "/" (takes first method)

**Story 1.11: Price Conversion**
- `normalize_price(price_value: Union[str, int, float], currency: str) -> Decimal`
- Converts to Decimal for precision
- Handles currency symbols and formatting

#### 8. Enrichment Application (From Epic 3 Story 3.4)

**Method: `apply_enrichments(coffee_id: str, artifact_id: str) -> Dict`**
- Queries `enrichments` table for enrichments linked to `artifact_id` where `applied=False`
- Applies P0/P1/P2 fields to coffee record via RPC functions
- Updates `enrichments.applied=True` after successful application
- Returns application results dictionary

**Enrichment Structure:**
- `enrichments.field` = "p0_fields", "p1_fields", or "p2_fields"
- `enrichments.llm_result` = JSON with extracted field values
- `enrichments.artifact_id` = Links to `scrape_artifacts.id`
- `enrichments.applied` = Boolean flag (set to True after application)

#### 9. Edge Cases and Validation

**Variant Conflict Resolution (Story 4.3):**
1. **Attribute Changes:** Attributes are mutable - RPC handles updates automatically
2. **Platform Variant ID Conflicts:** Validate before insert - check if `platform_variant_id` exists for different `coffee_id`, log ERROR and skip if conflict
3. **NULL Transition:** Validate before attaching - check if `platform_variant_id` exists for different `coffee_id`, log WARNING and keep NULL if conflict
4. **Lifecycle:** No lifecycle management - variants remain unchanged if they disappear from API

**Implementation Notes:**
- Application-level validation happens BEFORE RPC call
- Query `variants` table to check for existing `platform_variant_id`
- Log errors/warnings with context (coffee_id, platform_variant_id)
- Skip variant creation if conflict found (don't call RPC)

#### 10. Preparation Tasks (From Epic 3 Retrospective)

**Critical (Must Complete Before Epic 4):**
- ✅ Story 3.3 completion verified
- ⏳ Test normalization functions with Epic 3 data (2 hours) - Elena + Charlie
- ⏳ Review RPC function usage patterns (1 hour) - Elena + Charlie

**Parallel (Can Happen During Early Stories):**
- ⏳ Test enrichment application with sample data (2-3 hours) - Dana
- ⏳ Analyze field coverage from Epic 3 extraction (2-3 hours) - Dana + Alice

#### 11. Dependencies

**Prerequisites:**
- Epic 1: RPC wrappers, normalizers, error handling
- Epic 2: HTML artifacts, classification results, `is_coffee` flag
- Epic 3: Enrichments stored in `enrichments` table with `applied=False`
- Story 3.4: Enrichment application method available

**Integration Points:**
- Epic 2 → Epic 4: `scrape_artifacts` table, `is_coffee` flag
- Epic 3 → Epic 4: `enrichments` table, enrichment application method
- Epic 1 → Epic 4: RPC wrappers, normalization functions

#### 12. Out of Scope

- HTML fetching (Epic 2)
- LLM extraction (Epic 3)
- Orchestration and scheduling (Epic 5)
- Monitoring dashboard (Epic 6)
- Image processing (Epic 7)

### Reference Documents

- **Epic 3 Tech Spec:** `docs/sprint-artifacts/tech-spec-epic-3.md` (format reference)
- **Epic 3 Retrospective:** `docs/sprint-artifacts/epic-3-retro-2025-01-XX.md` (preparation tasks)
- **Gap Analysis:** `docs/gap-analysis.md` (resolved gaps)
- **Epics Document:** `docs/epics.md` (Epic 4 story definitions)
- **Architecture:** `docs/architecture.md` (database schema, RPC functions)
- **RPC Functions:** `docs/db/rpc.md` (RPC function signatures)
- **Database Tables:** `docs/db/tables.md` (table schemas)

### Instructions

1. Create `docs/sprint-artifacts/tech-spec-epic-4.md` following the format of `tech-spec-epic-3.md`
2. Include all sections: Overview, Objectives and Scope, System Architecture Alignment, Detailed Design, Data Models, Integration Points, etc.
3. Reference the resolved gaps and edge case handling decisions
4. Document the data flow from Epic 3 enrichments to Epic 4 database storage
5. Include validation logic for variant conflict resolution edge cases
6. Reference Epic 1 normalizers and RPC functions
7. Document the enrichment application workflow

---

**Use this prompt in a new chat with the architect agent to create the Epic 4 technical context document.**

