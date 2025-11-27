# Epic Technical Specification: LLM-Based Data Extraction

Date: 2025-01-XX
Author: GT
Epic ID: 3
Status: Draft

---

## Overview

Epic 3 provides **fallback LLM extraction** to fill gaps in structured data extraction from HTML content. This epic builds on Epic 2's primary extraction (via Crawl4ai's `LLMExtractionStrategy` during HTML fetch), using direct DeepSeek LLM calls only when fields are missing or incomplete.

**Extraction Strategy (Verified Implementation):**
- **Primary Extraction:** Epic 2 Story 2.1 uses Crawl4ai's `LLMExtractionStrategy` to extract P0/P1/P2 fields **during HTML fetch** (single-step, efficient)
- **Fallback Extraction:** Epic 3 uses direct DeepSeek LLM calls to **fill gaps** for any missing fields (cost-effective, targeted)

The epic covers FR6 (LLM-Based Data Extraction), ensuring comprehensive product data extraction by filling any gaps left by primary extraction. After completion, the system has complete structured product data from HTML content, storing enrichments for later application to coffee records in Epic 4.

**Critical Context:** 
- This epic only processes products where `is_coffee = true` (filtered in Epic 2)
- Epic 2 performs primary extraction during HTML fetch using Crawl4ai's built-in extraction
- Epic 3 checks for existing extraction and only calls LLM for missing fields
- Non-coffee products are excluded from LLM extraction, reducing costs by 30-50% through early classification filtering

## Objectives and Scope

### In Scope

- **P0 Field Fallback Extraction:** Check existing extraction from Epic 2, fill gaps for missing critical fields (roast level, process, bean species) with 95%+ accuracy
- **P1 Field Fallback Extraction:** Check existing extraction, fill gaps for missing important fields (flavor notes, regions, tags, roast style) with 80%+ accuracy
- **P2 Field Fallback Extraction:** Check existing extraction, fill gaps for missing optional fields (crop year, sensory params, brew methods, estates, altitude) when available
- **Existing Extraction Check:** Query `enrichments` table for existing extraction results from Epic 2 before calling LLM
- **Gap-Filling Logic:** Identify missing fields from existing extraction, only extract missing fields via direct LLM calls
- **LLM Integration:** DeepSeek API integration with structured prompts and JSON response parsing (fallback only)
- **Enrichment Storage:** Store fallback extraction results in `enrichments` table linked to `artifact_id` (complements Epic 2 extraction)
- **Caching:** LLM response caching in `llm_cache` table to reduce API costs (<$0.01 per product with caching)
- **Enum Validation:** Validate extracted values against database enums (roast_level_enum, process_enum, species_enum)
- **Enrichment Application:** Apply stored enrichments (from Epic 2 + Epic 3) to coffee records via RPC functions (Story 3.4)
- **Error Handling:** Retry logic with exponential backoff for API failures
- **Markdown Usage:** Use markdown content from Epic 2 (not raw HTML) to reduce token costs by 40-60%

### Out of Scope

- HTML fetching (Epic 2)
- Coffee classification (Epic 2)
- Data normalization and database storage (Epic 4)
- Image processing (Epic 7)
- Orchestration and scheduling (Epic 5)
- Monitoring dashboard (Epic 6)
- Non-coffee product processing (filtered in Epic 2)

## System Architecture Alignment

This epic implements the LLM extraction layer of the architecture, building on Epic 2's HTML fetching and classification:

- **Extraction Layer:** `src/extractors/llm_extractor.py` - DeepSeek LLM integration for P0/P1/P2 field extraction
- **Storage Layer:** Direct Supabase client calls to `enrichments` table (not RPC functions, by design)
- **Cache Layer:** Direct Supabase client calls to `llm_cache` table for response caching
- **Integration Points:**
  - **Epic 2 Input:** Markdown content from Crawl4ai (token-efficient, 40-60% cost reduction vs. HTML)
  - **Epic 2 Input:** `artifact_id` from `scrape_artifacts` table (links enrichments to HTML artifacts)
  - **Epic 2 Input:** `is_coffee` flag (only processes coffee products)
  - **Epic 2 Input:** Existing extraction results from `enrichments` table (primary extraction via Crawl4ai)
  - **Epic 2 Output:** Epic 2 Story 2.1 stores primary extraction in `enrichments` table using Crawl4ai's `LLMExtractionStrategy`
  - **Epic 3 Output:** Epic 3 stores fallback extraction results in `enrichments` table (fills gaps)
  - **Epic 4 Output:** Enrichments (from Epic 2 + Epic 3) stored with `applied=False` flag, applied in Epic 4

The architecture follows Epic 2's async/await pattern, with all LLM extraction operations using `async def` for non-blocking I/O. Enrichments are stored using direct Supabase client calls (not RPC functions) as they're internal operations called from Python code.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **LLM Extractor** | `src/extractors/llm_extractor.py` | P0/P1/P2 field fallback extraction via DeepSeek LLM (fills gaps from Epic 2) | `markdown`, `product_name`, `product_description`, `artifact_id`, `existing_extraction` | `Dict` with extracted fields and confidence | Dev |
| **Extraction Checker** | `src/extractors/llm_extractor.py` | Check existing extraction from Epic 2 in `enrichments` table | `artifact_id`, `field_type` | Existing extraction data or None | Dev |
| **Enrichment Storage** | `src/extractors/llm_extractor.py` | Store enrichments in `enrichments` table | Extracted data, `artifact_id` | `enrichment_id` (UUID) | Dev |
| **Cache Manager** | `src/extractors/llm_extractor.py` | Check/store LLM cache in `llm_cache` table | Cache key (MD5 hash) | Cached response or None | Dev |
| **Enum Validator** | `src/extractors/llm_extractor.py` | Validate extracted values against enums | Extracted field value, enum type | Validated enum value or None | Dev |
| **Enrichment Applicator** | `src/extractors/llm_extractor.py` | Apply enrichments to coffee records | `coffee_id`, `artifact_id` | None (updates `enrichments.applied`) | Dev |

### Data Models and Contracts

#### Enrichments Table Schema

```sql
CREATE TABLE enrichments (
    artifact_id UUID NOT NULL REFERENCES scrape_artifacts(id),
    enrichment_id UUID NOT NULL PRIMARY KEY,
    field TEXT NOT NULL,  -- "p0_fields", "p1_fields", "p2_fields", or specific field name
    llm_result JSON NOT NULL,  -- Extracted data as JSON
    confidence_score NUMERIC NOT NULL,  -- 0.0-1.0
    applied BOOLEAN NOT NULL DEFAULT FALSE,  -- Set to true after application in Epic 4
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

**Key Relationships:**
- `enrichments.artifact_id` → `scrape_artifacts.id` (links enrichment to HTML artifact)
- `scrape_artifacts.scrape_run_id` → `scrape_runs.id` (links artifact to scraping run)
- Enrichments applied to coffee records via `artifact_id` → `scrape_artifacts.url` → coffee record matching

#### LLM Cache Table Schema

```sql
CREATE TABLE llm_cache (
    key TEXT PRIMARY KEY,  -- MD5 hash of input content
    value JSON NOT NULL,  -- Cached LLM response
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,  -- 30-day TTL
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

**Cache Key Strategy:**
- **Extraction Cache:** `md5(f"{markdown[:2000]}{product_name}{product_description[:500]}".encode()).hexdigest()`
- **Note:** Uses markdown (not HTML) for token efficiency
- **Note:** Includes HTML content (first 2000 chars) for detailed extraction context
- **TTL:** 30 days (handled by `cleanup_expired_llm_cache()` RPC function)

#### Extraction Response Format

**P0 Fields:**
```json
{
    "roast_level": "medium",  // enum value or null
    "process": "washed",      // enum value or null
    "bean_species": "arabica", // enum value or null
    "confidence": 0.95        // 0.0-1.0, average of field confidences
}
```

**P1 Fields:**
```json
{
    "flavor_notes": ["chocolate", "nutty", "caramel"],  // List of strings
    "regions": ["Karnataka", "Kerala"],                 // List of strings
    "tags": ["single-origin", "organic"],               // List of strings
    "roast_style": "medium-dark",                       // Optional string
    "confidence": 0.85                                   // 0.0-1.0
}
```

**P2 Fields:**
```json
{
    "crop_year": 2024,                                  // Integer or null
    "harvest_window": "January-March",                  // String or null
    "sensory_params": {                                 // Dict or null
        "acidity": 0.7,   // 0.0-1.0
        "body": 0.6,      // 0.0-1.0
        "flavor": 0.8     // 0.0-1.0
    },
    "brew_methods": ["espresso", "pour-over"],          // List of strings or null
    "estates": ["Estate Name"],                         // List of strings or null
    "altitude": 1200,                                   // Integer (meters) or null
    "confidence": 0.75                                  // 0.0-1.0
}
```

### APIs and Interfaces

#### LLM Extractor Interface

```python
class LLMExtractor:
    async def extract_p0_fields_fallback(
        self,
        markdown: str,
        product_name: str,
        product_description: str,
        artifact_id: str,
        existing_extraction: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Extract P0 fields (roast_level, process, bean_species) - fallback for missing fields.
        
        Checks existing extraction from Epic 2 (Crawl4ai), only extracts missing fields via direct LLM call.
        
        Args:
            markdown: Markdown content from Epic 2 Crawl4ai (token-efficient)
            product_name: Product name from API
            product_description: Product description from API
            artifact_id: UUID linking to scrape_artifacts.id
            existing_extraction: Optional existing extraction from Epic 2 (from enrichments table)
        
        Returns:
            Dict with keys: roast_level, process, bean_species, confidence, raw_response
            (Only missing fields extracted, existing fields preserved)
        """
        pass
    
    def check_existing_extraction(
        self,
        artifact_id: str,
        field_type: str  # "p0_fields", "p1_fields", "p2_fields"
    ) -> Optional[Dict]:
        """
        Check enrichments table for existing extraction from Epic 2.
        
        Returns:
            Existing extraction data or None if not found
        """
        pass
    
    async def extract_p1_fields(
        self,
        markdown: str,
        product_name: str,
        product_description: str,
        artifact_id: str
    ) -> Dict[str, Any]:
        """
        Extract P1 fields (flavor_notes, regions, tags, roast_style) from markdown.
        
        Returns:
            Dict with extracted P1 fields and confidence score
        """
        pass
    
    async def extract_p2_fields(
        self,
        markdown: str,
        product_name: str,
        product_description: str,
        artifact_id: str
    ) -> Dict[str, Any]:
        """
        Extract P2 fields (crop_year, sensory_params, brew_methods, etc.) from markdown.
        
        Returns:
            Dict with extracted P2 fields (many may be None) and confidence score
        """
        pass
    
    def apply_enrichments(
        self,
        coffee_id: str,
        artifact_id: str
    ) -> None:
        """
        Apply stored enrichments to coffee record via RPC functions.
        
        Args:
            coffee_id: UUID of coffee record
            artifact_id: UUID linking to scrape_artifacts.id
        
        Updates:
            - Coffee record via rpc_upsert_coffee() for P0/P2 fields
            - Flavor notes via rpc_upsert_flavor_note() + rpc_upsert_coffee_flavor_note()
            - enrichments.applied = True after successful application
        """
        pass
```

#### DeepSeek LLM API

**Request Format:**
```python
{
    "model": "deepseek-chat",
    "messages": [
        {
            "role": "system",
            "content": "You are a coffee product data extraction expert. Extract structured data from product descriptions and return valid JSON."
        },
        {
            "role": "user",
            "content": f"""
Extract P0 fields from the following product information:

Product Name: {product_name}
Product Description: {product_description}
Product Page Content (Markdown): {markdown[:2000]}

Instructions:
- Extract roast_level (must be one of: light, medium, medium-dark, dark)
- Extract process (must be one of: washed, natural, honey, anaerobic, etc.)
- Extract bean_species (must be one of: arabica, robusta, liberica, excelsa)
- Return JSON with these fields and a confidence score (0.0-1.0)
- Return null for fields that cannot be determined

Return only valid JSON, no additional text.
"""
        }
    ],
    "temperature": 0.1,  # Low temperature for consistent extraction
    "max_tokens": 2000
}
```

**Response Format:**
```json
{
    "choices": [
        {
            "message": {
                "content": "{\"roast_level\": \"medium\", \"process\": \"washed\", \"bean_species\": \"arabica\", \"confidence\": 0.95}"
            }
        }
    ],
    "usage": {
        "prompt_tokens": 850,
        "completion_tokens": 45,
        "total_tokens": 895
    }
}
```

#### Direct Supabase Client Usage (Not RPC)

**Enrichment Storage:**
```python
from src.database.supabase_client import get_client

supabase = get_client()

# Store enrichment
enrichment_data = {
    "artifact_id": artifact_id,
    "enrichment_id": str(uuid.uuid4()),
    "field": "p0_fields",
    "llm_result": extracted_data_json,
    "confidence_score": confidence,
    "applied": False
}

result = supabase.table("enrichments").insert(enrichment_data).execute()
```

**Cache Check:**
```python
# Check cache before API call
cache_key = hashlib.md5(
    f"{markdown[:2000]}{product_name}{product_description[:500]}".encode()
).hexdigest()

cache_result = supabase.table("llm_cache").select("value").eq(
    "key", cache_key
).gt("expires_at", "now()").execute()

if cache_result.data:
    cached_response = json.loads(cache_result.data[0]["value"])
    return cached_response

# Store cache after API call
supabase.table("llm_cache").upsert({
    "key": cache_key,
    "value": json.dumps(llm_response),
    "expires_at": (datetime.now() + timedelta(days=30)).isoformat()
}).execute()
```

### Workflows and Sequencing

#### P0 Field Extraction Flow (Fallback Pattern)

1. **Input Validation**
   - Verify `is_coffee = true` (filtered in Epic 2)
   - Verify `artifact_id` exists in `scrape_artifacts` table
   - Verify markdown content is available (from Epic 2)

2. **Check Existing Extraction (Epic 2)**
   - Query `enrichments` table for existing P0 extraction: `field = "p0_fields"` and `artifact_id = artifact_id`
   - If existing extraction found:
     - Parse `llm_result` JSON to get existing fields
     - Identify missing fields: `["roast_level", "process", "bean_species"]` where value is None
     - If all fields present: Return existing extraction, skip LLM call
     - If some fields missing: Proceed to step 3 (extract only missing fields)

3. **Cache Check (for missing fields only)**
   - Generate cache key: `md5(f"{markdown[:2000]}{product_name}{product_description[:500]}".encode())`
   - Query `llm_cache` table for existing cache entry
   - If cache hit and not expired: Merge cached response with existing extraction, return combined result

4. **LLM Extraction (Fallback - only for missing fields)**
   - Construct DeepSeek API request with P0 extraction prompt
   - Include markdown content (first 2000 chars), product name, description
   - **If existing extraction:** Prompt LLM to extract only missing fields (e.g., "Extract only roast_level if missing")
   - Call DeepSeek API with retry logic (3 attempts, exponential backoff)
   - Parse JSON response, extract only missing P0 fields
   - Merge with existing extraction (preserve existing fields, add missing ones)

5. **Enum Validation**
   - Validate `roast_level` against `roast_level_enum` values
   - Validate `process` against `process_enum` values
   - Validate `bean_species` against `species_enum` values
   - Log warnings for invalid enum values (don't fail extraction)

6. **Enrichment Storage**
   - If new extraction (no existing): Store new enrichment in `enrichments` table
   - If gap-filling (existing found): Update existing enrichment or store additional enrichment for missing fields
   - Enrichment structure:
     - `artifact_id`: Links to `scrape_artifacts.id`
     - `enrichment_id`: Unique UUID
     - `field`: `"p0_fields"` (or separate entries per field)
     - `llm_result`: JSON with extracted data (merged if gap-filling)
     - `confidence_score`: Average confidence (0.0-1.0)
     - `applied`: `False` (applied in Epic 4)

7. **Cache Storage**
   - Store LLM response in `llm_cache` table with 30-day TTL
   - Cache key: Same as step 3

8. **Logging**
   - Log extraction results: `{"artifact_id": artifact_id, "roast_level": roast_level, "process": process, "confidence": confidence, "source": "fallback" or "existing"}`

#### P1/P2 Field Extraction Flow (Fallback Pattern)

**Similar to P0 flow, with differences:**
- **P1:** Checks existing extraction, fills gaps for flavor_notes, regions, tags, roast_style
- **P1:** Validates flavor notes against `flavor_notes` table (creates if doesn't exist via `rpc_upsert_flavor_note`)
- **P2:** Checks existing extraction, fills gaps for optional fields (many may be None)
- **P2:** Lower priority, can be deferred if cost concerns
- **Both:** Follow same fallback pattern: Check existing → Identify gaps → Extract only missing fields

#### Enrichment Application Flow (Story 3.4)

1. **Query Enrichments**
   - Query `enrichments` table for all enrichments linked to `artifact_id`
   - Filter by `applied = False` (only unapplied enrichments)

2. **Field Mapping**
   - **P0 Fields:** `roast_level`, `process`, `bean_species` → Direct mapping to `rpc_upsert_coffee()` parameters
   - **P1 Fields:** `flavor_notes` → Use `rpc_upsert_flavor_note()` first, then `rpc_upsert_coffee_flavor_note()`
   - **P2 Fields:** `crop_year`, `altitude`, `sensory_params` → Direct mapping if supported by `rpc_upsert_coffee()`

3. **Data Validation**
   - Validate enum values before applying
   - Validate data types (integers, floats, strings)
   - Log warnings for invalid data (don't fail application)

4. **Apply Enrichments**
   - For each enrichment:
     - Extract field values from `llm_result` JSON
     - Apply to coffee record via appropriate RPC function
     - Update `enrichments.applied = True` after successful application

5. **Error Handling**
   - Log errors for failed applications
   - Continue with other enrichments (don't fail entire operation)
   - Track application success rate

## Non-Functional Requirements

### Performance

- **Extraction Time:** <30 seconds per product (including API call, validation, storage)
- **Cache Hit Rate:** Target 50%+ cache hit rate (reduces API calls by 50%+)
- **Concurrent Processing:** Support concurrent extraction for multiple products (with rate limiting)
- **API Rate Limits:** Respect DeepSeek API rate limits (wait and retry if rate limited)
- **Cost Target:** <$0.01 per product (with caching, markdown usage reduces token costs by 40-60%)

### Security

- **API Keys:** Store `DEEPSEEK_API_KEY` in environment variables (never commit to repository)
- **Input Validation:** Validate all inputs (markdown, product_name, artifact_id) before processing
- **Enum Validation:** Validate extracted values against database enums to prevent injection
- **Error Messages:** Don't expose sensitive information (API keys, internal errors) in logs

### Reliability/Availability

- **Retry Logic:** 3 attempts with exponential backoff (1s, 2s, 4s) for API failures
- **Error Handling:** Graceful degradation - log errors, continue with other products
- **Cache Reliability:** Cache failures don't block extraction (fallback to API call)
- **Data Integrity:** Enrichments stored transactionally (all or nothing per enrichment)
- **Accuracy Targets:**
  - P0 fields: 95%+ accuracy
  - P1 fields: 80%+ accuracy
  - P2 fields: Extract when available (no accuracy target, optional fields)

### Observability

- **Structured Logging:** JSON format logs with context (artifact_id, product_name, confidence, extraction_type)
- **Log Levels:** INFO (normal extraction), WARNING (invalid enum values, low confidence), ERROR (API failures, validation errors)
- **Metrics:** Track extraction success rate, cache hit rate, API call counts, cost per product
- **Error Context:** Include artifact_id, product_name, field_type in all error logs
- **Cost Tracking:** Log token usage per extraction (from DeepSeek API response)

## Dependencies and Integrations

### Python Dependencies

- **supabase>=2.0.0** - Supabase Python client for database operations (enrichments, cache)
- **requests>=2.31.0** - HTTP client for DeepSeek API calls (or official SDK if available)
- **pydantic>=2.0.0** - Data validation for extraction responses (optional, for type safety)
- **asyncio** - Async/await support (Python 3.11+ built-in)

### External Services

- **DeepSeek API:** LLM provider for extraction
  - Endpoint: `https://api.deepseek.com/v1/chat/completions`
  - Model: `"deepseek-chat"`
  - Authentication: `DEEPSEEK_API_KEY` from environment variable
  - Cost: ~$0.01 per product (with caching, markdown usage)

- **Supabase (PostgreSQL):** Database for enrichments and cache storage
  - `enrichments` table: Stores extraction results
  - `llm_cache` table: Caches LLM responses (30-day TTL)
  - Direct client calls (not RPC functions, by design)
  - Connection: Via existing Supabase client singleton

### Epic Dependencies

- **Epic 2:** HTML fetching and markdown generation (Crawl4ai)
  - Input: Markdown content from `Crawl4aiClient.fetch_html()`
  - Input: `artifact_id` from `scrape_artifacts` table
  - Input: `is_coffee` flag (only processes coffee products)

- **Epic 1:** Database RPC functions (for enrichment application)
  - `rpc_upsert_coffee()` - Apply P0/P2 fields to coffee records
  - `rpc_upsert_flavor_note()` - Create flavor note definitions
  - `rpc_upsert_coffee_flavor_note()` - Associate flavor notes with coffee

### Environment Variables

**Required:**
- `DEEPSEEK_API_KEY` - DeepSeek API key for LLM extraction
- `SUPABASE_URL` - Supabase project URL (from Epic 1)
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key (from Epic 1)

**Optional:**
- `LOG_LEVEL` - Logging level (default: INFO)
- `LLM_CACHE_TTL_DAYS` - Cache TTL in days (default: 30)

## Acceptance Criteria (Authoritative)

1. **AC3.1:** `extract_p0_fields_fallback()` method checks existing extraction from Epic 2 in enrichments table, identifies missing fields, extracts only missing fields via direct LLM call (or returns existing if complete), validates against enums, stores/updates enrichments table, checks cache before API call, handles API errors with retries, logs extraction results, achieves 95%+ accuracy for P0 fields

2. **AC3.2:** `extract_p1_fields_fallback()` method checks existing extraction from Epic 2, identifies missing fields, extracts only missing fields via direct LLM call, validates flavor notes against database (creates if doesn't exist), stores/updates enrichments table, checks cache before API call, handles API errors with retries, logs extraction results, achieves 80%+ accuracy for P1 fields

3. **AC3.3:** `extract_p2_fields_fallback()` method checks existing extraction from Epic 2, identifies missing fields, extracts only missing fields via direct LLM call when available, stores/updates enrichments table (many fields may be None), checks cache before API call, handles API errors with retries, logs extraction results

4. **AC3.4:** `apply_enrichments()` method queries enrichments table for artifact_id, maps P0/P1/P2 fields to RPC function parameters, validates data before applying, applies enrichments to coffee records via RPC functions, updates `enrichments.applied = True` after success, handles errors gracefully (logs, continues with other enrichments)

5. **AC3.5:** Cache manager checks `llm_cache` table before API call using cache key `md5(f"{markdown[:2000]}{product_name}{product_description[:500]}".encode())`, stores cache after API call with 30-day TTL, handles cache failures gracefully (fallback to API call)

6. **AC3.6:** Enum validator validates extracted values against `roast_level_enum`, `process_enum`, `species_enum` from database, logs warnings for invalid enum values (doesn't fail extraction), returns None for invalid values

7. **AC3.7:** All extraction methods only process products where `is_coffee = true` (filtered in Epic 2), skip extraction for non-coffee products

8. **AC3.8:** All extraction methods use markdown content (not raw HTML) from Epic 2 to reduce token costs by 40-60%

9. **AC3.9:** Cost per product is <$0.01 (with caching, markdown usage)

10. **AC3.10:** Enrichments (from Epic 2 primary extraction + Epic 3 fallback) are stored with `applied = False` initially, applied in Epic 4 via `apply_enrichments()` method

11. **AC3.11:** `check_existing_extraction()` method queries enrichments table for existing extraction by artifact_id and field_type, returns existing extraction data or None if not found

## Traceability Mapping

| AC | Spec Section | Component/API | Test Idea |
|----|--------------|---------------|-----------|
| AC3.1 | P0 Field Fallback Extraction | `src/extractors/llm_extractor.py`, `extract_p0_fields_fallback()` | Test existing extraction check, gap identification, fallback extraction, enum validation, enrichment storage/update, cache check, error handling, accuracy |
| AC3.2 | P1 Field Fallback Extraction | `src/extractors/llm_extractor.py`, `extract_p1_fields_fallback()` | Test existing extraction check, gap identification, fallback extraction, flavor note validation, enrichment storage/update, cache check, error handling, accuracy |
| AC3.3 | P2 Field Fallback Extraction | `src/extractors/llm_extractor.py`, `extract_p2_fields_fallback()` | Test existing extraction check, gap identification, fallback extraction (optional fields), enrichment storage/update, cache check, error handling |
| AC3.11 | Existing Extraction Check | `src/extractors/llm_extractor.py`, `check_existing_extraction()` | Test enrichments table query, existing extraction retrieval, None handling |
| AC3.4 | Enrichment Application | `src/extractors/llm_extractor.py`, `apply_enrichments()` | Test enrichment query, field mapping, RPC calls, applied flag update, error handling |
| AC3.5 | Cache Manager | `src/extractors/llm_extractor.py`, cache check/store | Test cache key generation, cache hit/miss, TTL handling, cache failure fallback |
| AC3.6 | Enum Validator | `src/extractors/llm_extractor.py`, enum validation | Test enum validation, invalid value handling, warning logging |
| AC3.7 | Coffee Filtering | `src/extractors/llm_extractor.py`, `is_coffee` check | Test filtering logic, non-coffee product skipping |
| AC3.8 | Markdown Usage | `src/extractors/llm_extractor.py`, markdown input | Test markdown content usage (not HTML), token cost reduction |
| AC3.9 | Cost Target | DeepSeek API, caching | Test cost per product, cache hit rate impact on cost |
| AC3.10 | Enrichment Storage | `enrichments` table, `applied` flag | Test enrichment storage, applied flag initialization, Epic 4 integration |

## Risks, Assumptions, Open Questions

### Risks

1. **R1: LLM Extraction Accuracy** - Risk: Extraction accuracy below 95% for P0 fields
   - Mitigation: Prompt engineering, enum validation, confidence scoring, manual review for low-confidence extractions
   - Impact: Medium - May require manual corrections

2. **R2: API Rate Limiting** - Risk: DeepSeek API rate limits cause extraction delays
   - Mitigation: Implement rate limiting, wait and retry logic, cache to reduce API calls
   - Impact: Medium - Could delay extraction completion

3. **R3: Cost Overruns** - Risk: LLM costs exceed $0.01 per product target
   - Mitigation: Use markdown (40-60% token reduction), aggressive caching (50%+ hit rate), monitor costs closely
   - Impact: Medium - Could impact budget

4. **R4: Enum Validation Failures** - Risk: Extracted values don't match database enums
   - Mitigation: Comprehensive enum validation, warning logging, fallback to None for invalid values
   - Impact: Low - Handled gracefully with warnings

5. **R5: Enrichment Application Complexity** - Risk: Complex field mapping between enrichments and coffee records
   - Mitigation: Clear field mapping documentation, comprehensive testing, error handling
   - Impact: Low - Well-defined in RPC function signatures

### Assumptions

1. **A1:** Epic 2 Story 2.1 performs primary extraction using Crawl4ai's `LLMExtractionStrategy` during HTML fetch
2. **A2:** Epic 2 stores primary extraction results in `enrichments` table before Epic 3 processing
3. **A3:** Epic 2 provides markdown content (not raw HTML) for token efficiency
4. **A4:** Epic 2 filters non-coffee products (`is_coffee = true`) before Epic 3 processing
5. **A5:** DeepSeek API remains stable and available during Epic 3 implementation
6. **A6:** Database enums (`roast_level_enum`, `process_enum`, `species_enum`) are stable
7. **A7:** `enrichments` table schema is stable (no changes during Epic 3)
8. **A8:** Cache hit rate of 50%+ is achievable (reduces API costs by 50%+)
9. **A9:** Markdown content from Epic 2 contains sufficient information for extraction
10. **A10:** Primary extraction (Epic 2) covers most fields, Epic 3 fallback only needed for gaps (cost-effective)

### Open Questions

1. **Q1:** Should we extract P0/P1/P2 in separate API calls or combined?
   - **Decision:** Separate calls for better control and cost optimization (can skip P2 if needed)
   - **Rationale:** Allows progressive enrichment, better error handling, cost control

2. **Q2:** Should we use Crawl4ai's built-in extraction or direct LLM calls?
   - **Decision:** Hybrid approach - Crawl4ai's `LLMExtractionStrategy` in Epic 2 (primary), direct LLM calls in Epic 3 (fallback)
   - **Rationale:** Best of both worlds - primary extraction during fetch (efficient), fallback for gaps (cost-effective, targeted)
   - **Implementation:** Epic 2 Story 2.1 uses Crawl4ai extraction, Epic 3 checks existing and fills gaps

3. **Q3:** How should we handle flavor notes that don't exist in database?
   - **Decision:** Create flavor note via `rpc_upsert_flavor_note()` before associating with coffee
   - **Rationale:** Ensures flavor notes exist before association, maintains data integrity

4. **Q4:** Should enrichment application happen in Epic 3 or Epic 4?
   - **Decision:** Story 3.4 applies enrichments in Epic 3, but can be deferred to Epic 4 if needed
   - **Rationale:** Epic 3 stores enrichments, Epic 4 applies them to coffee records (clear separation)

## Test Strategy Summary

### Test Levels

1. **Unit Tests:**
   - LLM extraction methods (P0/P1/P2) with mocked DeepSeek API
   - Enum validation logic
   - Cache check/store logic
   - Enrichment storage logic
   - Enrichment application logic

2. **Integration Tests:**
   - End-to-end extraction flow: Markdown → LLM → Enrichment Storage
   - Cache hit/miss scenarios
   - Enrichment application to coffee records
   - Error handling and retry logic

3. **Test Coverage:**
   - Target: 80%+ code coverage for `llm_extractor.py`
   - Focus: Critical paths (extraction, validation, storage, application)
   - Edge cases: Invalid enum values, missing fields, API failures, cache failures

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-asyncio** - Async test support
- **pytest-mock** - Mocking DeepSeek API and Supabase client
- **fixtures** - Sample markdown content, extraction responses

### Critical Test Scenarios

1. **Extraction (Fallback Pattern):**
   - Check existing extraction from Epic 2 (enrichments table query)
   - Identify missing fields from existing extraction
   - Extract only missing fields via direct LLM call
   - Merge fallback extraction with existing extraction
   - Enum validation (valid/invalid values)
   - Missing fields (None values)
   - Low confidence scores
   - Complete extraction (all fields present, skip LLM call)

2. **Caching:**
   - Cache hit (return cached response)
   - Cache miss (call API, store cache)
   - Cache expiration (TTL handling)
   - Cache failure (fallback to API)

3. **Enrichment Storage:**
   - Store new enrichment (no existing extraction)
   - Update existing enrichment (gap-filling scenario)
   - Handle duplicate enrichments
   - Link to artifact_id

4. **Enrichment Application:**
   - Apply P0 fields to coffee record
   - Apply P1 fields (flavor notes association)
   - Apply P2 fields (optional fields)
   - Update `applied` flag
   - Error handling (partial failures)

5. **Error Handling:**
   - API failures (retry logic)
   - Invalid JSON responses
   - Database errors
   - Enum validation failures

