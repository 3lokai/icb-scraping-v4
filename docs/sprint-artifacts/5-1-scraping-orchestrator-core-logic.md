# Story 5.1: Scraping Orchestrator - Core Logic

Status: done

## Dev Agent Record

### Context Reference
- docs/sprint-artifacts/5-1-scraping-orchestrator-core-logic.context.xml

## Story

As a **system administrator**,  
I want **a scraping orchestrator that manages the complete scraping workflow**,  
So that **products are discovered, verified, extracted, and stored automatically**.

## Acceptance Criteria

1. **AC1:** Given a roaster source_id is provided, when I run the orchestrator, then `src/orchestrator/scraping_orchestrator.py` contains:
   - **Class: `ScrapingOrchestrator`**
   - **Method: `async def run_scrape(source_id: str, run_type: str) -> Dict`** that:
     - **Step 1: Start Run:** Calls `start_scrape_run(source_id)` from `src.database.rpc_calls` to create run record
       - Gets `run_id` from RPC response
       - Validates `run_id` is not None or empty (raises error if invalid)
       - Logs run start: `{"source_id": source_id, "run_id": run_id, "run_type": run_type}`
     - **Step 2: Get Product Source:** Queries `product_sources` table for `source_id`
       - Gets `roaster_id`, `base_url`, `products_endpoint`, `platform` from query result
       - Validates all required fields are present (raises error if missing)
       - Logs product source retrieval: `{"source_id": source_id, "roaster_id": roaster_id, "platform": platform}`
     - **Step 3: Discover Products:** Uses appropriate adapter (Shopify/WooCommerce) to discover products
       - Instantiates adapter based on `platform` field:
         - `"shopify"` → `ShopifyAdapter()` from `src.adapters.shopify`
         - `"woocommerce"` → `WooCommerceAdapter()` from `src.adapters.woocommerce`
       - Calls `adapter.discover_products(base_url, products_endpoint)`
       - Gets list of `Product` dataclass instances
       - Logs product discovery: `{"products_found": len(products), "source_id": source_id}`
     - **Step 4: For Each Product:**
       - **Step 4a: Classify as coffee/non-coffee** using API data (name, description) - happens BEFORE HTML fetching
         - Calls classification function from `src.extractors.classifier` (Story 2.3)
         - Gets classification result: `{"is_coffee": bool, "confidence": float}`
         - Logs classification: `{"product_id": product.platform_product_id, "is_coffee": is_coffee, "confidence": confidence}`
       - **Step 4b: If non-coffee (`is_coffee = false`):**
         - Skip HTML fetching, LLM extraction, and data storage
         - Store classification result only (via Story 2.6)
         - Increment `non_coffee_filtered` counter
         - Log skip: `{"product_id": product.platform_product_id, "action": "skipped_non_coffee"}`
         - Continue to next product
       - **Step 4c: If coffee (`is_coffee = true`) AND NOT price-only run:**
         - Fetch HTML via Crawl4ai (Story 2.1)
         - Store artifact in Supabase Storage (Story 2.2)
         - Verify availability (Story 2.4)
         - Extract P0/P1/P2 fields via LLM (Stories 3.1, 3.2, 3.3)
         - Normalize variant data (Story 4.1)
         - Create coffee record (Story 4.2)
         - Create variant records (Story 4.3)
         - Store price history (Story 4.4)
         - Associate images (Story 4.5) - only for full cadence runs, skipped for price-only
         - Associate flavor notes (Story 4.6)
         - Increment `coffee_products` counter
         - Log coffee processing: `{"product_id": product.platform_product_id, "coffee_id": coffee_id, "variants_created": len(variant_ids)}`
       - **Step 4d: If price-only run (`run_type = 'price_cadence'`):**
         - Skip HTML fetching, classification, LLM extraction, and image processing
         - Only process prices from API response for existing products
         - Extract price data from product variants
         - Update price history via `insert_price()` (Story 4.4)
         - Missing products are ignored (not marked discontinued)
         - Increment `price_updates` counter
         - Log price update: `{"product_id": product.platform_product_id, "variants_updated": count}`
     - **Step 5: Finish Run:** Calls `finish_scrape_run(run_id, stats, status)` from `src.database.rpc_calls`
       - Builds `stats` dictionary: `{"products_found": count, "coffee_products": count, "non_coffee_filtered": count, "price_updates": count (if price-only), "errors": count}`
       - Determines `status`:
         - `"ok"` - all success (no errors)
         - `"partial"` - some errors but run completed
         - `"fail"` - critical failure (run couldn't complete)
       - Logs run completion: `{"run_id": run_id, "status": status, "stats": stats}`
     - Returns run summary dictionary: `{"run_id": run_id, "status": status, "stats": stats}`
     - Handles errors gracefully: Logs errors, continues with next product, updates stats
     - Uses structured logging with `get_logger(__name__)` from `src.utils.logging`

2. **AC2:** Given the orchestrator processes products, when I handle errors, then:
   - Errors at any step are caught and logged with context
   - Errors don't stop processing of other products (continue with next product)
   - Error counter is incremented in stats
   - Critical errors (e.g., database connection failure) set status to `"fail"`
   - Non-critical errors (e.g., single product processing failure) set status to `"partial"`
   - Error logs include: `{"error": error_message, "product_id": product_id, "step": step_name, "run_id": run_id}`

3. **AC3:** Given the orchestrator tracks statistics, when I track statistics, then:
   - Tracks `products_found`: Total products discovered from API
   - Tracks `coffee_products`: Products classified as coffee and processed
   - Tracks `non_coffee_filtered`: Products filtered out as non-coffee
   - Tracks `price_updates`: Price updates for price-only runs
   - Tracks `errors`: Number of errors encountered during processing
   - Statistics are accumulated throughout the run
   - Statistics are included in run summary and logged

4. **AC4:** Given the orchestrator handles run types, when I process different run types, then:
   - `"full_cadence"`: Full processing (classification, HTML fetching, LLM extraction, data storage, images)
   - `"price_cadence"`: Price-only processing (skip HTML, classification, LLM, images; only update prices)
   - `"single_roaster"`: Full processing for single roaster (same as full_cadence)
   - `"manual"`: Full processing triggered manually (same as full_cadence)
   - Run type is validated (raises ValueError if invalid)
   - Run type is logged at run start
   - Run type affects which steps are executed (price_cadence skips expensive operations)

5. **AC5:** Given the orchestrator queries product sources, when I get product source information, then:
   - Queries `product_sources` table using `source_id`
   - Gets required fields: `roaster_id`, `base_url`, `products_endpoint`, `platform`
   - Validates `platform` is one of: `"shopify"`, `"woocommerce"` (raises ValueError if invalid)
   - Handles missing product source: Raises ValueError with context
   - Logs product source retrieval with all fields

6. **AC6:** Given the orchestrator uses adapters, when I discover products, then:
   - Instantiates correct adapter based on `platform` field:
     - `"shopify"` → `ShopifyAdapter()` from `src.adapters.shopify`
     - `"woocommerce"` → `WooCommerceAdapter()` from `src.adapters.woocommerce`
   - Calls `adapter.discover_products(base_url, products_endpoint)`
   - Handles adapter errors: Logs error, sets status to `"fail"`, returns early
   - Returns list of `Product` dataclass instances
   - Logs product discovery with count

7. **AC7:** Given the orchestrator coordinates workflow steps, when I process coffee products, then:
   - Follows workflow sequence from Architecture document:
     1. Classification (Story 2.3) - BEFORE HTML fetching
     2. HTML fetching (Story 2.1) - only for coffee products
     3. Artifact storage (Story 2.2)
     4. Availability verification (Story 2.4)
     5. LLM extraction (Stories 3.1, 3.2, 3.3)
     6. Variant normalization (Story 4.1)
     7. Coffee record creation (Story 4.2)
     8. Variant record creation (Story 4.3)
     9. Price history storage (Story 4.4)
     10. Image association (Story 4.5) - only for full cadence
     11. Flavor note association (Story 4.6)
   - Each step is executed in sequence
   - Errors at any step are caught and logged (continue with next product)
   - Coffee ID is passed between steps that require it

8. **AC8:** Given the orchestrator handles price-only runs, when I process price cadence runs, then:
   - Skips HTML fetching (no Crawl4ai calls)
   - Skips classification (assumes all products are coffee)
   - Skips LLM extraction (no field extraction)
   - Skips image processing entirely (no ImageKit calls, no image association)
   - Only:
     - Discovers products from API
     - Extracts price data from API response
     - Updates prices for products that still exist (missing products are ignored, not marked discontinued)
     - Updates price history via `insert_price()` for existing products only
   - Logs price-only run: `{"run_type": "price_cadence", "action": "price_only_processing"}`
   - Missing products are not processed (not marked discontinued)

## Tasks / Subtasks

- [x] Task 1: Create ScrapingOrchestrator class structure (AC: #1)
  - [x] Create `src/orchestrator/scraping_orchestrator.py` file
  - [x] Create `ScrapingOrchestrator` class
  - [x] Add `async def run_scrape(source_id: str, run_type: str) -> Dict` method signature
  - [x] Add comprehensive docstring with purpose, parameters, return type, examples
  - [x] Add type hints: `from typing import Dict, Optional, List, Any`
  - [x] Import required modules:
    - `from src.database.rpc_calls import start_scrape_run, finish_scrape_run`
    - `from src.database.supabase_client import get_client`
    - `from src.adapters.shopify import ShopifyAdapter`
    - `from src.adapters.woocommerce import WooCommerceAdapter`
    - `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`

- [x] Task 2: Implement run start and product source retrieval (AC: #1, #5)
  - [x] Implement Step 1: Start run
    - [x] Call `start_scrape_run(source_id)` from `src.database.rpc_calls`
    - [x] Get `run_id` from RPC response
    - [x] Validate `run_id` is not None or empty (raises error if invalid)
    - [x] Log run start with context
  - [x] Implement Step 2: Get product source
    - [x] Query `product_sources` table using Supabase client
    - [x] Get `roaster_id`, `base_url`, `products_endpoint`, `platform` from query result
    - [x] Validate all required fields are present (raises ValueError if missing)
    - [x] Validate `platform` is one of: `"shopify"`, `"woocommerce"` (raises ValueError if invalid)
    - [x] Log product source retrieval with all fields

- [x] Task 3: Implement product discovery (AC: #1, #6)
  - [x] Implement Step 3: Discover products
    - [x] Instantiate adapter based on `platform` field:
      - `"shopify"` → `ShopifyAdapter()`
      - `"woocommerce"` → `WooCommerceAdapter()`
    - [x] Call `adapter.discover_products(base_url, products_endpoint)`
    - [x] Get list of `Product` dataclass instances
    - [x] Handle adapter errors: Log error, set status to `"fail"`, return early
    - [x] Log product discovery with count

- [x] Task 4: Implement product processing loop (AC: #1, #4, #7, #8)
  - [x] Implement Step 4: For each product loop
  - [x] Implement Step 4a: Classification (only for non-price-only runs)
    - [x] Call classification function from `src.extractors.classifier` (Story 2.3)
    - [x] Get classification result: `{"is_coffee": bool, "confidence": float}`
    - [x] Log classification with context
  - [x] Implement Step 4b: Non-coffee handling
    - [x] Check `is_coffee = false`
    - [x] Skip HTML fetching, LLM extraction, and data storage
    - [x] Store classification result only (via Story 2.6)
    - [x] Increment `non_coffee_filtered` counter
    - [x] Log skip with context
    - [x] Continue to next product
  - [x] Implement Step 4c: Coffee processing (full cadence)
    - [x] Check `is_coffee = true` AND `run_type != "price_cadence"`
    - [x] Execute workflow sequence:
      1. Fetch HTML via Crawl4ai (Story 2.1)
      2. Store artifact in Supabase Storage (Story 2.2)
      3. Verify availability (Story 2.4)
      4. Extract P0/P1/P2 fields via LLM (Stories 3.1, 3.2, 3.3)
      5. Normalize variant data (Story 4.1)
      6. Create coffee record (Story 4.2)
      7. Create variant records (Story 4.3)
      8. Store price history (Story 4.4)
      9. Associate images (Story 4.5) - only for full cadence
      10. Associate flavor notes (Story 4.6)
    - [x] Increment `coffee_products` counter
    - [x] Log coffee processing with context
  - [x] Implement Step 4d: Price-only processing
    - [x] Check `run_type = "price_cadence"`
    - [x] Skip HTML fetching, classification, LLM extraction, and image processing
    - [x] Extract price data from product variants
    - [x] Update price history via `insert_price()` (Story 4.4) for existing products only
    - [x] Missing products are ignored (not marked discontinued)
    - [x] Increment `price_updates` counter
    - [x] Log price update with context

- [x] Task 5: Implement run finish and statistics tracking (AC: #1, #3)
  - [x] Implement Step 5: Finish run
    - [x] Build `stats` dictionary with all counters
    - [x] Determine `status` based on error count:
      - `"ok"` - no errors
      - `"partial"` - some errors but run completed
      - `"fail"` - critical failure
    - [x] Call `finish_scrape_run(run_id, stats, status)` from `src.database.rpc_calls`
    - [x] Log run completion with context
  - [x] Implement statistics tracking
    - [x] Initialize counters: `products_found`, `coffee_products`, `non_coffee_filtered`, `price_updates`, `errors`
    - [x] Increment counters throughout processing
    - [x] Include statistics in run summary

- [x] Task 6: Implement error handling (AC: #2)
  - [x] Wrap each step in try-except blocks
  - [x] Catch errors and log with context: `{"error": error_message, "product_id": product_id, "step": step_name, "run_id": run_id}`
  - [x] Increment error counter
  - [x] Continue with next product (don't stop processing)
  - [x] Set status to `"fail"` for critical errors (e.g., database connection failure)
  - [x] Set status to `"partial"` for non-critical errors (e.g., single product processing failure)

- [x] Task 7: Implement run type validation and handling (AC: #4)
  - [x] Validate `run_type` is one of: `"full_cadence"`, `"price_cadence"`, `"single_roaster"`, `"manual"` (raises ValueError if invalid)
  - [x] Log run type at run start
  - [x] Use run type to determine which steps to execute
  - [x] Skip expensive operations for `"price_cadence"` runs

- [x] Task 8: Implement structured logging (AC: #1, #2, #3, #4, #5, #6, #7, #8)
  - [x] Import logging: `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`
  - [x] Log run start with context: `{"source_id": source_id, "run_id": run_id, "run_type": run_type}`
  - [x] Log product source retrieval with all fields
  - [x] Log product discovery with count
  - [x] Log classification results
  - [x] Log coffee processing with coffee_id and variant counts
  - [x] Log price updates for price-only runs
  - [x] Log run completion with status and stats
  - [x] Use structured JSON logging format throughout

- [x] Task 9: Create comprehensive test suite (AC: #1, #2, #3, #4, #5, #6, #7, #8)
  - [x] Create `tests/unit/test_scraping_orchestrator.py` file
  - [x] Test run start and product source retrieval
  - [x] Test product discovery with both adapters
  - [x] Test classification and non-coffee filtering
  - [x] Test coffee processing workflow sequence
  - [x] Test price-only run processing
  - [x] Test error handling (errors don't stop processing)
  - [x] Test statistics tracking
  - [x] Test run type validation
  - [x] Test run finish with different status values
  - [x] Use pytest for testing
  - [x] Use pytest-asyncio for async test support
  - [x] Use mocking for RPC calls, adapters, and all workflow steps

## Prerequisites

- **Epic 1:** All foundation stories complete (adapters, database integration, RPC wrappers, normalizers)
- **Epic 2:** All HTML verification and classification stories complete (Crawl4ai, artifact storage, classification, availability verification)
- **Epic 3:** All LLM extraction stories complete (P0/P1/P2 extraction, enrichment application)
- **Epic 4:** All data normalization and storage stories complete (variant normalization, coffee/variant/image/flavor note creation, price storage)

## Technical Notes

- **Orchestrator Coordination:** The orchestrator coordinates all components: adapters, scrapers, extractors, database. It doesn't implement the logic itself, but orchestrates calls to existing functions.
- **Workflow Sequence:** Reference Architecture document section 5.2 for complete workflow sequence. The orchestrator must follow this sequence exactly.
- **Run Types:**
  - `"full_cadence"`: Monthly full cadence runs - complete processing
  - `"price_cadence"`: Weekly price cadence runs - price-only processing (optimized)
  - `"single_roaster"`: Manual single roaster runs - full processing
  - `"manual"`: Manual trigger runs - full processing
- **Error Handling:** Continue on partial failures, log errors, update stats. Don't stop processing for single product failures. Only set status to `"fail"` for critical failures (e.g., database connection failure, adapter initialization failure).
- **Statistics Tracking:** Track all counters throughout the run. Include in run summary and logs.
- **Price-Only Runs:** Critical optimization - skip expensive operations (HTML fetching, classification, LLM extraction, image processing). Only update prices for existing products. Missing products are ignored (not marked discontinued).
- **Product Source Query:** Query `product_sources` table using `source_id`. Get `roaster_id`, `base_url`, `products_endpoint`, `platform`. Validate `platform` is one of: `"shopify"`, `"woocommerce"`.
- **Adapter Instantiation:** Instantiate correct adapter based on `platform` field. Use `ShopifyAdapter()` for `"shopify"`, `WooCommerceAdapter()` for `"woocommerce"`.
- **Classification Timing:** Classification happens BEFORE HTML fetching (Story 2.3). This is critical for performance - we don't fetch HTML for non-coffee products.
- **Reference Stories:**
  - Story 1.6: RPC function wrappers for run management (`start_scrape_run`, `finish_scrape_run`)
  - Story 2.1: Crawl4ai integration for HTML fetching
  - Story 2.2: HTML artifact storage in Supabase Storage
  - Story 2.3: Coffee product classification (API data, before HTML)
  - Story 2.4: Product availability verification
  - Story 2.6: Store classification results
  - Stories 3.1, 3.2, 3.3: LLM extraction for P0/P1/P2 fields
  - Story 4.1: Variant data extraction and normalization
  - Story 4.2: Coffee record creation
  - Story 4.3: Variant record creation
  - Story 4.4: Price history storage
  - Story 4.5: Image association
  - Story 4.6: Flavor note association

## Dependencies

### Epic Dependencies

- **Epic 1:** Foundation (adapters, database integration, RPC wrappers, normalizers)
- **Epic 2:** HTML Verification & Classification (Crawl4ai, artifact storage, classification, availability verification)
- **Epic 3:** LLM Extraction (P0/P1/P2 extraction, enrichment application)
- **Epic 4:** Data Normalization & Storage (variant normalization, coffee/variant/image/flavor note creation, price storage)

### Python Dependencies

- **supabase>=2.0.0** - Supabase Python client for database operations (RPC calls, table queries)
- **asyncio** - Python standard library for async/await support
- **typing** - Python standard library for type hints

### Module Dependencies

- `src.database.rpc_calls` - RPC function wrappers (`start_scrape_run`, `finish_scrape_run`)
- `src.database.supabase_client` - Supabase client singleton (`get_client`)
- `src.adapters.shopify` - Shopify adapter (`ShopifyAdapter`)
- `src.adapters.woocommerce` - WooCommerce adapter (`WooCommerceAdapter`)
- `src.extractors.classifier` - Coffee classification (Story 2.3)
- `src.scrapers.crawl4ai` - HTML fetching (Story 2.1)
- `src.storage.artifact_storage` - Artifact storage (Story 2.2)
- `src.extractors.availability` - Availability verification (Story 2.4)
- `src.extractors.llm_extractor` - LLM extraction (Stories 3.1, 3.2, 3.3)
- `src.orchestrator.run_manager` - Run manager functions (Stories 4.1, 4.2, 4.3, 4.4, 4.5, 4.6)
- `src.utils.logging` - Structured logging (`get_logger`)

## Implementation Notes

- **File Location:** `src/orchestrator/scraping_orchestrator.py`
- **Class Name:** `ScrapingOrchestrator`
- **Main Method:** `async def run_scrape(source_id: str, run_type: str) -> Dict`
- **Return Type:** Dictionary with `{"run_id": str, "status": str, "stats": Dict}`
- **Error Handling:** Continue on partial failures, log errors, update stats. Don't stop processing for single product failures.
- **Logging:** Use structured JSON logging throughout. Include context fields: `source_id`, `run_id`, `roaster_id`, `product_id`, `coffee_id`, etc.
- **Testing:** Comprehensive test suite with mocking for all dependencies. Test all run types, error scenarios, and workflow sequences.

