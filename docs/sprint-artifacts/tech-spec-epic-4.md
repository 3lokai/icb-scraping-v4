# Epic Technical Specification: Data Normalization & Database Storage

Date: 2025-01-XX
Author: GT
Epic ID: 4
Status: Draft

---

## Overview

Epic 4 takes the extracted enrichments from Epic 3 and stores them as normalized coffee records, variants, prices, images, and associations in the Supabase database. This epic completes the data pipeline from HTML scraping → extraction → storage, ensuring all product data is properly normalized, validated, and persisted.

**Data Flow:**
- **Epic 2:** HTML Fetching → `scrape_artifacts` table
- **Epic 3:** LLM Extraction → `enrichments` table (`applied=False`)
- **Epic 4:** Coffee Record Creation → `coffees` table
- **Epic 4:** Variant Record Creation → `variants` table
- **Epic 4:** Price Storage → `prices` table
- **Epic 4:** Image Association → `coffee_images` table
- **Epic 4:** Flavor Note Association → `coffee_flavor_notes` table

The epic covers FR7 (Data Normalization & Database Storage) and completes FR2 (Database Integration), ensuring comprehensive product data is stored in the database, ready for querying and display.

**Critical Context:**
- This epic only processes products where `is_coffee = true` (filtered in Epic 2)
- Epic 3 enrichments are stored with `applied=False` flag, applied in Story 4.2
- All data normalization uses functions from Epic 1 (weight, grind, price)
- RPC functions from Epic 1 handle conflict resolution and data integrity
- Variant conflict resolution includes application-level validation for edge cases

## Objectives and Scope

### In Scope

- **Variant Data Normalization:** Extract and normalize variant data (weight, grind, price, SKU, stock) from platform APIs using Epic 1 normalizers
- **Coffee Record Creation:** Create coffee records via `rpc_upsert_coffee()` using enrichments from Epic 3, classification from Epic 2, and availability verification
- **Variant Record Creation:** Create variant records via `rpc_upsert_variant()` with conflict resolution and edge case validation
- **Price History Storage:** Store price records via `rpc_insert_price()` for each variant, tracking price changes over time
- **Image Association:** Associate images with coffee records via `rpc_upsert_coffee_image()`, handling ImageKit CDN URLs if available
- **Flavor Note Association:** Associate flavor notes with coffee records via `rpc_upsert_coffee_flavor_note()`, using flavor notes created during Epic 3 P1 extraction
- **Enrichment Application:** Apply stored enrichments (from Epic 3) to coffee records using `apply_enrichments()` method from Story 3.4
- **Data Validation:** Validate all data before storage (required fields, data types, enum values)
- **Error Handling:** Graceful error handling with logging, continue processing on partial failures

### Out of Scope

- HTML fetching (Epic 2)
- LLM extraction (Epic 3)
- Coffee classification (Epic 2)
- Orchestration and scheduling (Epic 5)
- Monitoring dashboard (Epic 6)
- Image processing and upload to ImageKit CDN (Epic 7)
- Non-coffee product processing (filtered in Epic 2)

## System Architecture Alignment

This epic implements the data storage layer of the architecture, building on Epic 1's RPC functions, Epic 2's classification and availability verification, and Epic 3's enrichment extraction:

- **Storage Layer:** `src/orchestrator/run_manager.py` - Coffee/variant/image/flavor note creation methods
- **Normalization Layer:** `src/extractors/normalizers.py` - Variant data normalization using Epic 1 functions
- **RPC Layer:** `src/database/rpc_calls.py` - RPC function wrappers from Epic 1
- **Enrichment Layer:** `src/extractors/llm_extractor.py` - Enrichment application from Epic 3 Story 3.4
- **Integration Points:**
  - **Epic 2 Input:** `is_coffee` flag from classification (Story 2.6)
  - **Epic 2 Input:** Availability verification result (Story 2.4) - maps to `p_status` and `p_in_stock`
  - **Epic 3 Input:** Enrichments stored in `enrichments` table with `applied=False` flag
  - **Epic 3 Input:** `apply_enrichments()` method for applying enrichments to coffee records
  - **Epic 1 Input:** RPC function wrappers (`upsert_coffee`, `upsert_variant`, `insert_price`, `upsert_coffee_image`, `upsert_coffee_flavor_note`)
  - **Epic 1 Input:** Normalization functions (`normalize_weight`, `normalize_grind`, `normalize_price`)
  - **Epic 4 Output:** Coffee records, variants, prices, images, and flavor note associations stored in database

The architecture follows Epic 1's RPC function pattern, with all database operations using RPC functions for data integrity and conflict resolution. Enrichments are applied after coffee record creation using the method from Epic 3 Story 3.4.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **Variant Normalizer** | `src/extractors/normalizers.py` | Normalize variant data (weight, grind, price) | Platform variant data, platform type | Normalized variant dictionaries | Dev |
| **Coffee Record Creator** | `src/orchestrator/run_manager.py` | Create coffee records via RPC | Product data, classification, availability, enrichments | `coffee_id` (UUID) | Dev |
| **Variant Record Creator** | `src/orchestrator/run_manager.py` | Create variant records via RPC | Normalized variant data, `coffee_id`, availability | `variant_id` (UUID) | Dev |
| **Price History Storage** | `src/orchestrator/run_manager.py` | Store price records via RPC | `variant_id`, price, currency | `price_id` (UUID) | Dev |
| **Image Associator** | `src/orchestrator/run_manager.py` | Associate images with coffee records | `coffee_id`, image URLs, run_type | `image_id` (UUID) | Dev |
| **Flavor Note Associator** | `src/orchestrator/run_manager.py` | Associate flavor notes with coffee records | `coffee_id`, flavor note names | Association IDs | Dev |
| **Enrichment Applicator** | `src/extractors/llm_extractor.py` | Apply enrichments to coffee records (from Epic 3) | `coffee_id`, `artifact_id` | None (updates `enrichments.applied`) | Dev |

### Data Models and Contracts

#### Coffee Record Schema

**RPC Function: `rpc_upsert_coffee()`**

**Required Parameters:**
- `p_roaster_id`: UUID string (roaster ID)
- `p_platform_product_id`: String (platform-specific product ID)
- `p_name`: String (coffee name)
- `p_slug`: String (URL-friendly slug)
- `p_description_md`: String (markdown description)
- `p_direct_buy_url`: String (direct purchase URL)
- `p_bean_species`: Enum (`arabica`, `robusta`, `liberica`, `excelsa`)
- `p_process`: Enum (`washed`, `natural`, `honey`, `anaerobic`, etc.)
- `p_roast_level`: Enum (`light`, `medium`, `medium-dark`, `dark`)
- `p_process_raw`: String (raw process string from platform)
- `p_roast_level_raw`: String (raw roast level string from platform)
- `p_roast_style_raw`: String (raw roast style string from platform)

**Optional Parameters:**
- `p_status`: Enum (`active`, `discontinued`, `draft`) - mapped from availability verification
- `p_is_coffee`: Boolean - from classification (Story 2.6), defaults to `true` on INSERT if NULL
- `p_tags`: Array of strings - from P1 enrichments
- `p_region`: String - from P1 enrichments (auto-creates region records via Migration 005)
- `p_country`: String - from P1 enrichments
- `p_altitude`: Integer - from P2 enrichments
- `p_acidity`, `p_body`, `p_sweetness`, `p_bitterness`, `p_aftertaste`, `p_clarity`: Numbers (0-10) - from P2 sensory params
- `p_crop_year`: Integer - from P2 enrichments
- `p_source_raw`: JSON - raw product data from platform API

**Returns:** `coffee_id` (UUID string)

**Key Relationships:**
- `coffees.roaster_id` → `roasters.id`
- `coffees.platform_product_id` → Platform product ID (string)
- Enrichments applied via `artifact_id` → `scrape_artifacts.id` → `enrichments.artifact_id`

#### Variant Record Schema

**RPC Function: `rpc_upsert_variant()`**

**Required Parameters:**
- `p_coffee_id`: UUID string (coffee ID)
- `p_sku`: String (always required, use empty string `""` if platform doesn't provide)
- `p_weight_g`: Integer (normalized weight in grams)

**Optional Parameters:**
- `p_platform_variant_id`: String (can be NULL) - platform-specific variant ID
- `p_grind`: Enum (`whole_bean`, `coarse`, `medium`, `fine`, `espresso`, etc.) - normalized from platform data
- `p_pack_count`: Integer (defaults to 1 if missing)
- `p_compare_at_price`: Decimal (normalized price)
- `p_currency`: String (defaults to "INR" for Indian roasters)
- `p_in_stock`: Boolean - mapped from availability verification (Story 2.4)
- `p_stock_qty`: Integer (optional stock quantity)
- `p_subscription_available`: Boolean (optional)
- `p_source_raw`: JSON - raw variant data from platform API

**Returns:** `variant_id` (UUID string)

**Conflict Resolution:**
- If `p_platform_variant_id` is NOT NULL: Uses `ON CONFLICT (coffee_id, platform_variant_id)` to update existing variant
- If `p_platform_variant_id` IS NULL: Uses `ON CONFLICT (coffee_id, weight_g, pack_count, grind)` to update existing variant

**Edge Case Handling (Application-Level Validation):**
1. **Platform Variant ID Conflicts:** Before insert, check if `platform_variant_id` exists for different `coffee_id` - if conflict found, log ERROR and skip variant creation
2. **NULL Transition:** Before attaching `platform_variant_id` to NULL variant, check if it exists for different `coffee_id` - if conflict found, log WARNING and keep NULL
3. **Attribute Changes:** Attributes are mutable - RPC handles updates automatically via `ON CONFLICT` clause
4. **Lifecycle Management:** No lifecycle management - variants remain unchanged if they disappear from API (no `last_seen_at`, no discontinued flag)

#### Price Record Schema

**RPC Function: `rpc_insert_price()`**

**Required Parameters:**
- `p_variant_id`: UUID string (variant ID)
- `p_price`: Decimal (normalized price)
- `p_currency`: String (defaults to "INR")

**Optional Parameters:**
- `p_compare_at_price`: Decimal (optional compare-at price)
- `p_recorded_at`: Timestamp (defaults to NOW())

**Returns:** `price_id` (UUID string)

**Note:** This automatically updates `variants.price_current` via database trigger/view when prices are inserted.

#### Image Association Schema

**RPC Function: `rpc_upsert_coffee_image()`**

**Required Parameters:**
- `p_coffee_id`: UUID string (coffee ID)
- `p_url`: String (original image URL from platform)

**Optional Parameters:**
- `p_imagekit_url`: String (ImageKit CDN URL if available, from Epic 7)
- `p_alt_text`: String (alt text, can be empty string)
- `p_is_primary`: Boolean (True for first image)
- `p_sort_order`: Integer (image order, 0-based index)

**Returns:** `image_id` (UUID string)

**Note:** Image processing (upload to ImageKit) is handled in Epic 7. Story 4.5 stores image URLs and ImageKit URLs if available.

#### Flavor Note Association Schema

**RPC Function: `rpc_upsert_coffee_flavor_note()`**

**Required Parameters:**
- `p_coffee_id`: UUID string (coffee ID)
- `p_flavor_note_id`: UUID string (flavor note ID)

**Returns:** Boolean (success/failure)

**Prerequisite:** Flavor note must exist in `flavor_notes` table (created during Epic 3 P1 extraction via `rpc_upsert_flavor_note()`)

### APIs and Interfaces

#### Variant Normalizer Interface

```python
def normalize_variants(variants: List[Dict], platform: str) -> List[Dict]:
    """
    Normalize variant data from platform APIs.
    
    Uses Epic 1 normalizers:
    - normalize_weight() for weight conversion
    - normalize_grind() for grind mapping
    - normalize_price() for price conversion
    
    Args:
        variants: List of variant dictionaries from platform API
        platform: Platform type ("shopify" or "woocommerce")
    
    Returns:
        List of normalized variant dictionaries with keys:
        - weight_g: Integer (grams)
        - grind: Optional[str] (enum value or None)
        - price: Decimal (normalized price)
        - platform_variant_id: Optional[str] (can be NULL)
        - sku: String (empty string if missing)
        - pack_count: Integer (defaults to 1)
        - compare_at_price: Optional[Decimal]
        - in_stock: Boolean
        - stock_qty: Optional[Integer]
    """
    pass
```

#### Coffee Record Creator Interface

```python
async def create_coffee_record(
    product: Product,
    roaster_id: str,
    classification: Dict,
    availability: Optional[Dict] = None,
    enrichments: Dict
) -> str:
    """
    Create coffee record from normalized product data.
    
    Args:
        product: Product dataclass from platform adapter
        roaster_id: UUID string (roaster ID)
        classification: Classification result from Epic 2 (Story 2.6)
            - {"is_coffee": bool}
        availability: Optional availability verification result from Epic 2 (Story 2.4)
            - {"available": bool, "status": str, "confidence": float, "indicators": List[str]}
        enrichments: Enrichments from Epic 3 (P0/P1/P2 fields)
    
    Returns:
        coffee_id (UUID string)
    
    Process:
        1. Prepare coffee data dictionary with required and optional fields
        2. Set p_is_coffee from classification["is_coffee"]
        3. Map availability status to p_status:
           - "not_found" → "discontinued"
           - "sold_out"/"unavailable" → "active" (temporarily unavailable)
           - "available"/"unknown" → "active" (default)
        4. Call rpc_upsert_coffee() via rpc_calls.upsert_coffee()
        5. Apply enrichments using apply_enrichments() from Epic 3 Story 3.4
        6. Return coffee_id
    """
    pass
```

#### Variant Record Creator Interface

```python
async def create_variant_records(
    coffee_id: str,
    variants: List[Dict],
    availability: Optional[Dict] = None
) -> List[str]:
    """
    Create variant records for each normalized variant.
    
    Args:
        coffee_id: UUID string (coffee ID)
        variants: List of normalized variant dictionaries
        availability: Optional availability verification result from Epic 2 (Story 2.4)
    
    Returns:
        List of variant_id (UUID strings)
    
    Process:
        1. For each variant:
           a. Prepare variant data dictionary
           b. Map availability to p_in_stock:
              - availability["available"] == False → p_in_stock = False
              - availability["available"] == True → p_in_stock = True
              - If availability is None: Use platform stock status
           c. Validate platform_variant_id conflicts (application-level):
              - Check if platform_variant_id exists for different coffee_id
              - If conflict: Log ERROR, skip variant creation
           d. Call rpc_upsert_variant() via rpc_calls.upsert_variant()
           e. Collect variant_id
        2. Return list of variant_ids
    """
    pass
```

#### Price History Storage Interface

```python
async def store_price_history(
    variant_id: str,
    price: float,
    currency: str,
    compare_at_price: Optional[float] = None
) -> str:
    """
    Store price record for variant.
    
    Args:
        variant_id: UUID string (variant ID)
        price: Decimal (normalized price)
        currency: String (defaults to "INR")
        compare_at_price: Optional Decimal (compare-at price)
    
    Returns:
        price_id (UUID string)
    
    Note:
        This automatically updates variants.price_current via database trigger.
    """
    pass
```

#### Image Association Interface

```python
async def associate_images(
    coffee_id: str,
    images: List[str],
    run_type: str
) -> List[str]:
    """
    Associate images with coffee record.
    
    Args:
        coffee_id: UUID string (coffee ID)
        images: List of image URLs from platform API
        run_type: String ("full_cadence" or "price_cadence")
    
    Returns:
        List of image_id (UUID strings)
    
    Process:
        1. If run_type == "price_cadence": Skip processing (return empty list)
        2. For each image URL:
           a. Check database for existing imagekit_url (if available from Epic 7)
           b. If imagekit_url exists: Reuse existing CDN URL
           c. If not: Upload to ImageKit CDN (Epic 7, Story 7.1) - optional
           d. Prepare image data dictionary
           e. Call rpc_upsert_coffee_image() via rpc_calls.upsert_coffee_image()
           f. Collect image_id
        3. Return list of image_ids
    
    Note:
        ImageKit upload is handled in Epic 7. Story 4.5 stores URLs and ImageKit URLs if available.
    """
    pass
```

#### Flavor Note Association Interface

```python
async def associate_flavor_notes(
    coffee_id: str,
    flavor_notes: List[str]
) -> List[str]:
    """
    Associate flavor notes with coffee record.
    
    Args:
        coffee_id: UUID string (coffee ID)
        flavor_notes: List of flavor note names from P1 enrichments
    
    Returns:
        List of association IDs
    
    Process:
        1. For each flavor note:
           a. Ensure flavor note exists: Call rpc_upsert_flavor_note() (creates if doesn't exist)
           b. Get flavor_note_id from response
           c. Associate with coffee: Call rpc_upsert_coffee_flavor_note()
           d. Collect association_id
        2. Return list of association_ids
    
    Note:
        Flavor notes are auto-created during Epic 3 P1 extraction (Story 3.2).
        This method ensures they exist before associating with coffee.
    """
    pass
```

### Workflows and Sequencing

#### Complete Data Storage Flow

1. **Input Validation**
   - Verify `is_coffee = true` (filtered in Epic 2)
   - Verify product data is available from platform adapter
   - Verify classification result is available
   - Verify enrichments are available (from Epic 3)

2. **Variant Data Normalization (Story 4.1)**
   - Extract variant data from platform APIs
   - Normalize weight using `normalize_weight()` (Epic 1 Story 1.9)
   - Normalize grind using `normalize_grind()` (Epic 1 Story 1.10)
   - Normalize price using `normalize_price()` (Epic 1 Story 1.11)
   - Extract platform variant ID, SKU, pack count, stock status
   - Return normalized variant dictionaries

3. **Coffee Record Creation (Story 4.2)**
   - Prepare coffee data dictionary:
     - Required fields from product data
     - Optional fields from enrichments (P0/P1/P2)
     - `p_is_coffee` from classification (Story 2.6)
     - `p_status` from availability verification (Story 2.4)
   - Call `rpc_upsert_coffee()` via `rpc_calls.upsert_coffee()`
   - Get `coffee_id` from response
   - Apply enrichments using `apply_enrichments()` from Epic 3 Story 3.4
   - Log coffee creation

4. **Variant Record Creation (Story 4.3)**
   - For each normalized variant:
     - Prepare variant data dictionary
     - Map availability to `p_in_stock` (if availability provided)
     - **Application-Level Validation:**
       - Check if `platform_variant_id` exists for different `coffee_id`
       - If conflict: Log ERROR, skip variant creation
     - Call `rpc_upsert_variant()` via `rpc_calls.upsert_variant()`
     - Get `variant_id` from response
   - Log variant creation

5. **Price History Storage (Story 4.4)**
   - For each variant:
     - Prepare price data dictionary
     - Call `rpc_insert_price()` via `rpc_calls.insert_price()`
     - Get `price_id` from response
     - **Note:** `variants.price_current` updated automatically via database trigger
   - Log price storage

6. **Image Association (Story 4.5)**
   - Check `run_type` - if `"price_cadence"`, skip processing
   - For each image URL:
     - Check database for existing `imagekit_url` (if available)
     - If not: Upload to ImageKit CDN (Epic 7, optional)
     - Prepare image data dictionary
     - Call `rpc_upsert_coffee_image()` via `rpc_calls.upsert_coffee_image()`
     - Get `image_id` from response
   - Log image association

7. **Flavor Note Association (Story 4.6)**
   - For each flavor note from P1 enrichments:
     - Ensure flavor note exists: Call `rpc_upsert_flavor_note()` (creates if doesn't exist)
     - Get `flavor_note_id` from response
     - Associate with coffee: Call `rpc_upsert_coffee_flavor_note()`
     - Get association_id from response
   - Log flavor note association

8. **Error Handling**
   - Log errors at each step
   - Continue processing on partial failures
   - Track statistics (products processed, errors, successes)

#### Variant Conflict Resolution Workflow

**Edge Case 1: Attribute Changes (Mutable Attributes)**
- **Scenario:** Variant attributes (weight, grind, price) change over time
- **Resolution:** RPC function handles updates automatically via `ON CONFLICT` clause
- **Implementation:** No application-level handling needed

**Edge Case 2: Platform Variant ID Conflicts**
- **Scenario:** `platform_variant_id` exists for different `coffee_id`
- **Resolution:** Application-level validation before RPC call
- **Implementation:**
  1. Query `variants` table: `SELECT coffee_id FROM variants WHERE platform_variant_id = ? AND coffee_id != ?`
  2. If conflict found: Log ERROR with context, skip variant creation (don't call RPC)
  3. If no conflict: Proceed with RPC call

**Edge Case 3: NULL Transition**
- **Scenario:** Variant created without `platform_variant_id`, later wants to attach it
- **Resolution:** Application-level validation before attaching
- **Implementation:**
  1. Query `variants` table: `SELECT coffee_id FROM variants WHERE platform_variant_id = ? AND coffee_id != ?`
  2. If conflict found: Log WARNING with context, keep `platform_variant_id` as NULL
  3. If no conflict: Proceed with RPC call (RPC handles attachment via `coalesce()`)

**Edge Case 4: Lifecycle Management**
- **Scenario:** Variant disappears from API response
- **Resolution:** No lifecycle management - variants remain unchanged
- **Implementation:** No action needed (variants not marked discontinued, no `last_seen_at` tracking)

## Non-Functional Requirements

### Performance

- **Storage Time:** <5 seconds per product (including all variant/image/flavor note associations)
- **Concurrent Processing:** Support concurrent storage for multiple products (with rate limiting)
- **Database Performance:** RPC functions optimized for batch operations
- **Normalization Performance:** Normalization functions complete in <100ms per variant

### Security

- **Input Validation:** Validate all inputs (product data, classification, enrichments) before processing
- **Data Integrity:** RPC functions enforce data integrity constraints (foreign keys, enums, required fields)
- **Error Messages:** Don't expose sensitive information (database errors, internal IDs) in logs
- **SQL Injection Prevention:** RPC functions use parameterized queries (no raw SQL)

### Reliability/Availability

- **Error Handling:** Graceful degradation - log errors, continue with other products
- **Data Integrity:** RPC functions handle conflicts and updates transactionally
- **Partial Failures:** Continue processing on partial failures (one variant fails, others succeed)
- **Retry Logic:** RPC functions handle transient database errors (connection failures, timeouts)
- **Validation:** Application-level validation for edge cases (variant conflicts) before RPC calls

### Observability

- **Structured Logging:** JSON format logs with context (coffee_id, variant_id, product_name, operation)
- **Log Levels:** INFO (normal operations), WARNING (validation issues, conflicts), ERROR (RPC failures, data errors)
- **Metrics:** Track storage success rate, variant creation rate, price storage rate, image association rate
- **Error Context:** Include coffee_id, variant_id, product_name, operation in all error logs
- **Statistics Tracking:** Track products processed, variants created, prices stored, images associated, errors encountered

## Dependencies and Integrations

### Python Dependencies

- **supabase>=2.0.0** - Supabase Python client for database operations (RPC calls)
- **asyncio** - Async/await support (Python 3.11+ built-in)
- **decimal** - Decimal precision for price calculations (Python built-in)

### External Services

- **Supabase (PostgreSQL):** Database for coffee/variant/price/image/flavor note storage
  - `coffees` table: Coffee records
  - `variants` table: Variant records
  - `prices` table: Price history
  - `coffee_images` table: Image associations
  - `coffee_flavor_notes` table: Flavor note associations
  - `enrichments` table: Extracted data (from Epic 3, applied in Story 4.2)
  - `flavor_notes` table: Flavor note master data (from Epic 3 Story 3.2)
  - Connection: Via existing Supabase client singleton from Epic 1

### Epic Dependencies

- **Epic 1:** RPC function wrappers and normalization functions
  - `upsert_coffee()` - Coffee record creation
  - `upsert_variant()` - Variant record creation
  - `insert_price()` - Price history storage
  - `upsert_coffee_image()` - Image association
  - `upsert_coffee_flavor_note()` - Flavor note association
  - `normalize_weight()` - Weight conversion to grams
  - `normalize_grind()` - Grind mapping to enum values
  - `normalize_price()` - Price conversion to Decimal

- **Epic 2:** Classification and availability verification
  - `is_coffee` flag from classification (Story 2.6)
  - Availability verification result (Story 2.4) - maps to `p_status` and `p_in_stock`

- **Epic 3:** Enrichment extraction and application
  - Enrichments stored in `enrichments` table with `applied=False` flag
  - `apply_enrichments()` method from Story 3.4 for applying enrichments to coffee records
  - Flavor notes created during P1 extraction (Story 3.2)

- **Epic 7:** Image processing (optional, can be deferred)
  - ImageKit CDN upload (Story 7.1)
  - Image deduplication (Story 7.2)

### Environment Variables

**Required:**
- `SUPABASE_URL` - Supabase project URL (from Epic 1)
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key (from Epic 1)

**Optional:**
- `LOG_LEVEL` - Logging level (default: INFO)
- `IMAGEKIT_PUBLIC_KEY` - ImageKit public key (for Epic 7, optional)
- `IMAGEKIT_PRIVATE_KEY` - ImageKit private key (for Epic 7, optional)

## Acceptance Criteria (Authoritative)

1. **AC4.1:** `normalize_variants()` method extracts variant data from platform APIs, normalizes weight using `normalize_weight()`, normalizes grind using `normalize_grind()`, normalizes price using `normalize_price()`, extracts platform variant ID/SKU/pack count/stock status, returns list of normalized variant dictionaries, handles both Shopify and WooCommerce formats, validates required fields, logs normalization results

2. **AC4.2:** `create_coffee_record()` method prepares coffee data dictionary with required and optional fields, sets `p_is_coffee` from classification, maps availability status to `p_status` field, calls `rpc_upsert_coffee()` via RPC wrapper, gets `coffee_id` from response, applies enrichments using `apply_enrichments()` from Epic 3 Story 3.4, logs coffee creation, handles errors gracefully

3. **AC4.3:** `create_variant_records()` method processes each normalized variant, prepares variant data dictionary, maps availability to `p_in_stock` field, validates `platform_variant_id` conflicts before RPC call (checks if exists for different coffee_id, logs ERROR and skips if conflict), calls `rpc_upsert_variant()` via RPC wrapper, gets `variant_id` from response, handles errors gracefully, continues processing on partial failures

4. **AC4.4:** `store_price_history()` method prepares price data dictionary, calls `rpc_insert_price()` via RPC wrapper, gets `price_id` from response, stores price for each variant, handles compare-at-price correctly, uses correct currency (INR), logs price storage

5. **AC4.5:** `associate_images()` method checks `run_type` and skips processing for `price_cadence` runs, processes each image URL, checks database for existing `imagekit_url`, uploads to ImageKit CDN if needed (Epic 7, optional), prepares image data dictionary, calls `rpc_upsert_coffee_image()` via RPC wrapper, gets `image_id` from response, marks first image as primary, sets sort_order based on image order, handles errors gracefully, logs image association

6. **AC4.6:** `associate_flavor_notes()` method processes each flavor note from P1 enrichments, ensures flavor note exists via `rpc_upsert_flavor_note()` (creates if doesn't exist), gets `flavor_note_id` from response, associates flavor note with coffee via `rpc_upsert_coffee_flavor_note()`, gets association_id from response, handles errors gracefully, logs flavor note association

7. **AC4.7:** All methods only process products where `is_coffee = true` (filtered in Epic 2), skip processing for non-coffee products

8. **AC4.8:** All methods validate required fields before RPC calls, handle missing fields gracefully (log warning, use defaults), validate data types and enum values

9. **AC4.9:** All methods handle errors gracefully (log error, continue with next item), track statistics (products processed, variants created, prices stored, errors encountered)

10. **AC4.10:** Variant conflict resolution includes application-level validation for edge cases (platform_variant_id conflicts, NULL transition), logs errors/warnings with context, skips variant creation if conflict found

## Traceability Mapping

| AC | Spec Section | Component/API | Test Idea |
|----|--------------|---------------|-----------|
| AC4.1 | Variant Data Normalization | `src/extractors/normalizers.py`, `normalize_variants()` | Test weight/grind/price normalization, platform format handling, required field validation, edge cases |
| AC4.2 | Coffee Record Creation | `src/orchestrator/run_manager.py`, `create_coffee_record()` | Test coffee data preparation, classification integration, availability mapping, enrichment application, RPC call, error handling |
| AC4.3 | Variant Record Creation | `src/orchestrator/run_manager.py`, `create_variant_records()` | Test variant data preparation, availability mapping, conflict validation, RPC call, error handling, partial failures |
| AC4.4 | Price History Storage | `src/orchestrator/run_manager.py`, `store_price_history()` | Test price data preparation, RPC call, currency handling, compare-at-price, automatic price_current update |
| AC4.5 | Image Association | `src/orchestrator/run_manager.py`, `associate_images()` | Test run_type check, image URL processing, ImageKit integration, RPC call, primary image marking, sort_order, error handling |
| AC4.6 | Flavor Note Association | `src/orchestrator/run_manager.py`, `associate_flavor_notes()` | Test flavor note creation, association, RPC calls, error handling |
| AC4.7 | Coffee Filtering | `src/orchestrator/run_manager.py`, `is_coffee` check | Test filtering logic, non-coffee product skipping |
| AC4.8 | Data Validation | All methods, validation logic | Test required field validation, data type validation, enum validation, missing field handling |
| AC4.9 | Error Handling | All methods, error handling logic | Test error logging, continuation on partial failures, statistics tracking |
| AC4.10 | Variant Conflict Resolution | `src/orchestrator/run_manager.py`, conflict validation | Test platform_variant_id conflict detection, NULL transition validation, error/warning logging, skip logic |

## Risks, Assumptions, Open Questions

### Risks

1. **R1: Variant Conflict Resolution Complexity** - Risk: Application-level validation for variant conflicts may be complex or miss edge cases
   - Mitigation: Clear validation logic, comprehensive testing, thorough logging
   - Impact: Medium - May require manual corrections or additional validation

2. **R2: Enrichment Application Errors** - Risk: Enrichment application from Epic 3 may fail or produce incorrect data
   - Mitigation: Test enrichment application with sample data before Epic 4, error handling in `apply_enrichments()` method
   - Impact: Medium - May require manual corrections

3. **R3: RPC Function Parameter Mismatches** - Risk: RPC function parameters may not match expected data structure
   - Mitigation: Review RPC function signatures from Epic 1, test with sample data, validate parameters before RPC calls
   - Impact: Low - Well-defined RPC function signatures from Epic 1

4. **R4: Normalization Function Compatibility** - Risk: Normalization functions from Epic 1 may not handle all platform data formats
   - Mitigation: Test normalization functions with Epic 3 variant data before Epic 4, handle edge cases gracefully
   - Impact: Low - Normalization functions well-tested in Epic 1

5. **R5: ImageKit Integration Dependency** - Risk: ImageKit upload (Epic 7) may not be available, causing image association failures
   - Mitigation: ImageKit upload is optional, fallback to original URL if upload fails, Epic 7 can be deferred
   - Impact: Low - ImageKit integration is optional, can be deferred

### Assumptions

1. **A1:** Epic 1 RPC function wrappers are stable and available
2. **A2:** Epic 1 normalization functions handle all platform data formats correctly
3. **A3:** Epic 2 classification provides `is_coffee` flag for all products
4. **A4:** Epic 2 availability verification provides status mapping for `p_status` and `p_in_stock`
5. **A5:** Epic 3 enrichments are stored in `enrichments` table with `applied=False` flag
6. **A6:** Epic 3 `apply_enrichments()` method works correctly for applying enrichments to coffee records
7. **A7:** Epic 3 flavor notes are created during P1 extraction and exist in `flavor_notes` table
8. **A8:** Database RPC functions handle conflict resolution correctly (tested in Epic 1)
9. **A9:** ImageKit integration (Epic 7) is optional and can be deferred if needed
10. **A10:** All products processed in Epic 4 have `is_coffee = true` (filtered in Epic 2)

### Open Questions

1. **Q1:** Should image processing (ImageKit upload) be required or optional?
   - **Decision:** Optional - Story 4.5 stores image URLs and ImageKit URLs if available, but can work without ImageKit
   - **Rationale:** Allows Epic 4 to proceed without Epic 7 dependency, ImageKit can be added later

2. **Q2:** How should variant conflicts be handled at application level?
   - **Decision:** Application-level validation before RPC call - check if `platform_variant_id` exists for different `coffee_id`, log ERROR and skip if conflict
   - **Rationale:** Prevents data integrity issues, provides clear error logging, allows manual review of conflicts

3. **Q3:** Should price history be stored for every run or only when price changes?
   - **Decision:** Store price history for every run (via `rpc_insert_price()`)
   - **Rationale:** Enables price change tracking over time, database trigger handles `price_current` update automatically

4. **Q4:** Should flavor notes be validated before association?
   - **Decision:** Flavor notes are auto-created during Epic 3 P1 extraction, but Story 4.6 ensures they exist before association
   - **Rationale:** Ensures data integrity, handles edge cases where flavor notes may not exist

## Test Strategy Summary

### Test Levels

1. **Unit Tests:**
   - Variant normalization methods with mocked platform data
   - Coffee/variant/image/flavor note creation methods with mocked RPC calls
   - Conflict validation logic
   - Availability mapping logic
   - Error handling logic

2. **Integration Tests:**
   - End-to-end storage flow: Product data → Normalization → Coffee creation → Variant creation → Price storage → Image association → Flavor note association
   - RPC function integration with real Supabase database
   - Enrichment application integration
   - Conflict resolution scenarios

3. **Test Coverage:**
   - Target: 80%+ code coverage for `run_manager.py` and `normalizers.py`
   - Focus: Critical paths (coffee/variant creation, conflict validation, enrichment application)
   - Edge cases: Missing fields, variant conflicts, RPC failures, enrichment application errors

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-asyncio** - Async test support
- **pytest-mock** - Mocking RPC calls and Supabase client
- **fixtures** - Sample product data, classification results, enrichments

### Critical Test Scenarios

1. **Variant Normalization:**
   - Weight conversion (g, kg, oz, lb)
   - Grind mapping (platform values to enum)
   - Price conversion (currency symbols, formatting)
   - Missing fields handling
   - Platform format differences (Shopify vs WooCommerce)

2. **Coffee Record Creation:**
   - Required field validation
   - Classification integration (`p_is_coffee`)
   - Availability mapping (`p_status`)
   - Enrichment application
   - RPC call success/failure
   - Missing enrichment handling

3. **Variant Record Creation:**
   - Required field validation
   - Availability mapping (`p_in_stock`)
   - Platform variant ID conflict detection
   - NULL transition validation
   - RPC call success/failure
   - Partial failure handling

4. **Price History Storage:**
   - Price data preparation
   - Currency handling (INR)
   - Compare-at-price handling
   - Automatic `price_current` update (via database trigger)

5. **Image Association:**
   - Run type check (`price_cadence` skip)
   - Image URL processing
   - ImageKit integration (optional)
   - Primary image marking
   - Sort order assignment
   - Error handling (fallback to original URL)

6. **Flavor Note Association:**
   - Flavor note creation (if doesn't exist)
   - Flavor note association
   - Duplicate association handling
   - Error handling

7. **Conflict Resolution:**
   - Platform variant ID conflict detection
   - NULL transition validation
   - Error/warning logging
   - Skip logic on conflicts

8. **Error Handling:**
   - RPC failures (connection errors, timeouts)
   - Missing required fields
   - Invalid enum values
   - Partial failures (one variant fails, others succeed)

