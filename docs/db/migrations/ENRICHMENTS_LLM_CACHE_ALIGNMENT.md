# Enrichments & LLM Cache Table Alignment with Epics

**Date:** 2024-12-19  
**Purpose:** Document how `enrichments` and `llm_cache` tables align with Epic 2 and Epic 3 stories

## Summary

Both tables are **part of future epics** (Epic 2 and Epic 3) and are designed to be used via **direct Supabase client calls** (not RPC functions). This is intentional because they're called from Python code in the scraping system, not from external clients.

---

## `llm_cache` Table

### Epic Alignment

**Epic 2: HTML Verification & Coffee Classification**
- **Story 2.6:** LLM Classification Caching
  - Caches classification results to reduce API costs
  - Cache key: MD5 hash of `product_name + product_description[:500]`
  - TTL: 30 days
  - Usage: Direct Supabase client `.table("llm_cache")` calls

**Epic 3: LLM-Based Data Extraction**
- **Story 3.1:** LLM Extraction for P0 Fields
  - Caches P0 field extraction results
  - Cache key: MD5 hash of `html_content[:2000] + product_name + product_description[:500]`
- **Story 3.2:** LLM Extraction for P1 Fields
  - Caches P1 field extraction results
- **Story 3.3:** LLM Extraction for P2 Fields
  - Caches P2 field extraction results

### Implementation Pattern

**Direct Supabase Client Usage (Not RPC):**
```python
# From Story 2.6 and Story 3.1 specifications
# Check cache before API call
result = supabase.table('llm_cache').select('value').eq('key', cache_key).gt('expires_at', 'now()').execute()

# Store cache after API call
supabase.table('llm_cache').upsert({
    'key': cache_key,
    'value': json.dumps(result),
    'expires_at': (datetime.now() + timedelta(days=30)).isoformat()
}).execute()
```

### Why No RPC Functions?

1. **Called from Python code** - Not from external clients
2. **Simple operations** - Direct table access is sufficient
3. **Performance** - No need for function overhead
4. **Already has cleanup** - `cleanup_expired_llm_cache()` RPC exists for maintenance

### Current Status

- ✅ Table exists
- ✅ Cleanup function exists: `cleanup_expired_llm_cache()`
- ✅ Ready for Epic 2 and Epic 3 implementation
- ❌ No insert/read RPC functions (by design - uses direct client)

**Recommendation:** ✅ **No action needed** - Table is ready for Epic 2/3 implementation

---

## `enrichments` Table

### Epic Alignment

**Epic 3: LLM-Based Data Extraction**
- **Story 3.1:** LLM Extraction for P0 Fields
  - Stores P0 field enrichments (roast_level, process, bean_species)
  - Links to `scrape_artifacts.id` via `artifact_id`
  - Field: `"p0_fields"` or separate entries per field
  - `applied`: `false` initially, applied in Epic 4 (Data Normalization)

- **Story 3.2:** LLM Extraction for P1 Fields
  - Stores P1 field enrichments (flavor_notes, regions, tags)
  - Field: `"p1_fields"` or separate entries per field

- **Story 3.3:** LLM Extraction for P2 Fields
  - Stores P2 field enrichments (sensory params, varieties, etc.)
  - Field: `"p2_fields"` or separate entries per field

### Implementation Pattern

**Direct Supabase Client Usage (Not RPC):**
```python
# From Story 3.1 specification
# Store enrichment after LLM extraction
supabase.table("enrichments").insert({
    "artifact_id": artifact_id,
    "enrichment_id": str(uuid.uuid4()),
    "field": "p0_fields",
    "llm_result": extracted_data_json,
    "confidence_score": confidence,
    "applied": False  # Applied later in Epic 4
}).execute()
```

### Why No RPC Functions?

1. **Called from Python code** - Part of `src/extractors/llm_extractor.py`
2. **Simple insert operations** - Direct table access is sufficient
3. **Batch operations** - May insert multiple enrichments per artifact
4. **Epic 4 will read** - Data normalization will read enrichments and apply them

### Current Status

- ✅ Table exists
- ✅ Schema matches Epic 3 requirements
- ✅ Ready for Epic 3 implementation
- ❌ No RPC functions (by design - uses direct client)

**Recommendation:** ✅ **No action needed** - Table is ready for Epic 3 implementation

---

## Epic Dependencies

### Current Sprint Status
- ✅ **Epic 1:** Foundation - COMPLETED (Sprint 1)
- ⏳ **Epic 2:** HTML Verification & Classification - NOT STARTED
- ⏳ **Epic 3:** LLM Extraction - NOT STARTED
- ⏳ **Epic 4:** Data Normalization - IN PROGRESS (partial)

### When Tables Will Be Used

**`llm_cache`:**
- First used in **Epic 2, Story 2.6** (Classification Caching)
- Heavily used in **Epic 3** (Extraction Caching)

**`enrichments`:**
- First used in **Epic 3, Story 3.1** (P0 Field Extraction)
- Continued use in **Epic 3, Story 3.2** and **3.3**
- Read in **Epic 4** (Data Normalization) to apply enrichments to coffee records

---

## Conclusion

### ✅ Both Tables Are Ready

1. **Schema is correct** - Matches Epic 2/3 requirements
2. **Usage pattern is clear** - Direct Supabase client calls (not RPC)
3. **No RPC functions needed** - By design, these are internal operations
4. **Cleanup exists** - `llm_cache` has cleanup function for maintenance

### 📋 Action Items

**None required** - Tables are ready for Epic 2 and Epic 3 implementation.

When implementing Epic 2/3:
- Use direct Supabase client `.table()` calls (as specified in stories)
- No need to create RPC functions
- Tables are already in place and ready to use

### 📝 Documentation Note

These tables should be documented as:
- **`llm_cache`**: "Used by Epic 2 (Story 2.6) and Epic 3 for caching LLM API responses. Accessed via direct Supabase client calls from Python code."
- **`enrichments`**: "Used by Epic 3 (Stories 3.1, 3.2, 3.3) to store LLM extraction results before applying to coffee records. Accessed via direct Supabase client calls from Python code."

