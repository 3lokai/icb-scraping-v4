# Epic Technical Specification: Orchestration & Scheduling

Date: 2025-01-XX
Author: SM Agent (BMAD BMM)
Epic ID: 5
Status: Draft

---

## Overview

Epic 5 orchestrates the complete scraping workflow, manages run lifecycle, and schedules automated cadences. This epic enables automated scraping runs on schedule (monthly full cadence, weekly price cadence) and manual triggers for specific roasters. The orchestrator coordinates all components from Epic 1-4 (adapters, scrapers, extractors, database) into a unified workflow.

**Workflow Flow:**
- **Epic 1:** Platform adapters, database RPC functions, normalizers
- **Epic 2:** HTML fetching, coffee classification, availability verification
- **Epic 3:** LLM extraction for P0/P1/P2 fields
- **Epic 4:** Coffee/variant/price/image/flavor note storage
- **Epic 5:** Orchestration layer that coordinates all above components
- **Epic 5:** APScheduler for automated cadences
- **Epic 5:** Manual run triggers for on-demand execution
- **Epic 5:** Concurrency control for efficient resource usage

The epic covers FR8 (Automated Scheduling) and FR9 (Manual Run Triggering), enabling the system to run scraping automatically on schedule and manually trigger runs for specific roasters.

**Critical Context:**
- Orchestrator coordinates all components but doesn't implement logic itself - it orchestrates calls to existing functions
- Run types: `"full_cadence"`, `"price_cadence"`, `"single_roaster"`, `"manual"`
- Price cadence runs skip expensive operations (HTML fetching, classification, LLM extraction, image processing)
- Missing products in price cadence are ignored (not marked discontinued) - lifecycle changes only in full cadence
- Concurrency control respects platform-specific limits (Shopify: 2 concurrent, WooCommerce: 1 concurrent)
- Scheduler runs continuously as daemon process, handles errors gracefully without crashing

## Objectives and Scope

### In Scope

- **Scraping Orchestrator:** Core orchestration logic that manages complete scraping workflow (product discovery, classification, HTML fetching, LLM extraction, data storage)
- **APScheduler Integration:** Automated scheduling for monthly full cadence (1st of month at 2 AM) and weekly price cadence (Monday at 3 AM)
- **Price Cadence Optimization:** Optimized path for price-only runs that skips HTML fetching, classification, LLM extraction, and image processing
- **Manual Run Trigger:** Function to manually trigger runs for specific roasters (called from dashboard in Epic 6)
- **Concurrency Control:** Configurable concurrency limits with platform-specific constraints (Shopify: 2, WooCommerce: 1, default: 3)
- **Run Lifecycle Management:** Start/finish run tracking via RPC functions, statistics collection, status determination
- **Error Handling:** Graceful error handling at each step, continue processing on partial failures, log errors, update stats
- **Statistics Tracking:** Track products found, coffee products, non-coffee filtered, price updates, errors

### Out of Scope

- HTML fetching (Epic 2)
- LLM extraction (Epic 3)
- Data storage (Epic 4)
- Monitoring dashboard UI (Epic 6)
- Image processing and ImageKit upload (Epic 7)
- Product lifecycle management in price cadence (only full cadence handles discontinued/new products)

## System Architecture Alignment

This epic implements the orchestration and scheduling layer of the architecture, building on Epic 1-4's components:

- **Orchestration Layer:** `src/orchestrator/scraping_orchestrator.py` - Main orchestration logic that coordinates all components
- **Run Management Layer:** `src/orchestrator/run_manager.py` - Run lifecycle management, coffee/variant/price/image/flavor note creation (from Epic 4)
- **Scheduler Layer:** `src/scheduler/scraper_scheduler.py` - APScheduler setup and cadence job execution
- **Integration Points:**
  - **Epic 1 Input:** Platform adapters (`ShopifyAdapter`, `WooCommerceAdapter`), RPC functions (`start_scrape_run`, `finish_scrape_run`), normalizers
  - **Epic 2 Input:** Coffee classification (`classify_coffee_product`), HTML fetching (`Crawl4aiClient`), availability verification (`HTMLVerifier`), artifact storage (`ArtifactStorage`)
  - **Epic 3 Input:** LLM extraction (`extract_p0_fields_fallback`, `extract_p1_fields_fallback`, `extract_p2_fields_fallback`), enrichment application (`apply_enrichments`)
  - **Epic 4 Input:** Coffee/variant/price/image/flavor note creation functions (`create_coffee_record`, `create_variant_records_with_prices`, `associate_images`, `associate_flavor_notes`)
  - **Epic 5 Output:** Run records in `scrape_runs` table, orchestrated scraping workflow execution, scheduled cadence runs
  - **Epic 6 Output:** Run data for dashboard display, manual trigger function for dashboard integration

The architecture follows Epic 1's RPC function pattern for run lifecycle management, with orchestrator coordinating all components without implementing logic itself. Scheduler uses APScheduler's `AsyncIOScheduler` for async support and cron triggers for cadence scheduling.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **Scraping Orchestrator** | `src/orchestrator/scraping_orchestrator.py` | Orchestrate complete scraping workflow | `source_id`, `run_type` | Run summary dictionary with `run_id`, `status`, `stats` | Dev |
| **Run Manager** | `src/orchestrator/run_manager.py` | Run lifecycle management, data storage functions | Product data, classification, availability, enrichments | `coffee_id`, `variant_id`, `price_id`, `image_id` | Dev |
| **Scraper Scheduler** | `src/scheduler/scraper_scheduler.py` | APScheduler setup and cadence job execution | None (scheduler runs continuously) | Scheduled job execution logs | Dev |
| **Manual Run Trigger** | `src/orchestrator/run_manager.py` | Manual run triggering for specific roasters | `roaster_id` | `run_id` (returns immediately, run executes asynchronously) | Dev |

### Data Models and Contracts

#### Run Record Schema

**RPC Function: `rpc_scrape_run_start()`**

**Required Parameters:**
- `p_source_id`: UUID string (product source ID that references `product_sources.id`)

**Returns:** `run_id` (UUID string)

**RPC Function: `rpc_scrape_run_finish()`**

**Required Parameters:**
- `p_run_id`: UUID string (run ID)
- `p_status`: Enum (`"ok"`, `"partial"`, `"fail"`)
- `p_stats`: JSON object with statistics:
  ```json
  {
    "products_found": 50,
    "coffee_products": 45,
    "non_coffee_filtered": 5,
    "price_updates": 0,
    "errors": 0
  }
  ```

**Returns:** None (updates run record)

**Key Relationships:**
- `scrape_runs.source_id` → `product_sources.id`
- `scrape_runs.run_type` → Enum (`"full_cadence"`, `"price_cadence"`, `"single_roaster"`, `"manual"`)
- `scrape_runs.status` → Enum (`"ok"`, `"partial"`, `"fail"`)

#### Product Source Schema

**Table: `product_sources`**

**Key Fields:**
- `id`: UUID (source ID, used in orchestrator)
- `roaster_id`: UUID (foreign key to `roasters.id`)
- `base_url`: String (base URL for platform API)
- `products_endpoint`: String (endpoint path for products API)
- `platform`: Enum (`"shopify"`, `"woocommerce"`)

**Query Pattern:**
```python
# Get product source by source_id
response = supabase.table("product_sources").select("*").eq("id", source_id).execute()
source = response.data[0] if response.data else None
roaster_id = source["roaster_id"]
base_url = source["base_url"]
products_endpoint = source["products_endpoint"]
platform = source["platform"]
```

#### Run Type Enum

**Valid Run Types:**
- `"full_cadence"`: Full processing (classification, HTML, LLM, storage, images) - used for monthly scheduled runs
- `"price_cadence"`: Price-only processing (skip HTML, classification, LLM, images) - used for weekly scheduled runs
- `"single_roaster"`: Full processing for single roaster - used for manual triggers
- `"manual"`: Full processing triggered manually - legacy run type (use `"single_roaster"` instead)

**Run Type Behavior:**
- **Full Cadence:** Complete workflow (discovery → classification → HTML → LLM → storage → images)
- **Price Cadence:** Optimized path (discovery → price extraction → price update only, skip HTML/classification/LLM/images)
- **Single Roaster:** Same as full cadence but for single roaster (manual trigger)
- **Manual:** Same as full cadence (legacy, use `"single_roaster"` instead)

### Orchestration Workflow

#### Full Cadence Workflow

**Sequence:**
1. **Start Run:** Call `start_scrape_run(source_id)` to create run record
2. **Get Product Source:** Query `product_sources` table for `source_id`, get `roaster_id`, `base_url`, `products_endpoint`, `platform`
3. **Initialize Adapter:** Create appropriate adapter (`ShopifyAdapter` or `WooCommerceAdapter`) based on `platform`
4. **Discover Products:** Call `adapter.discover_products(base_url, products_endpoint)` to get product list
5. **For Each Product:**
   a. **Classify as Coffee/Non-Coffee:** Call `classify_coffee_product(product)` using API data (name, description) - happens BEFORE HTML fetching
   b. **If Non-Coffee (`is_coffee = false`):**
      - Store classification result via `store_classification_result()`
      - Skip HTML fetching, LLM extraction, and data storage
      - Increment `non_coffee_filtered` stat
   c. **If Coffee (`is_coffee = true`):**
      - Fetch HTML via `crawl4ai_client.fetch_html(product_url)`
      - Store artifact in Supabase Storage via `artifact_storage.store_artifact()`
      - Verify availability via `html_verifier.verify_availability()`
      - Extract P0/P1/P2 fields via LLM (`extract_p0_fields_fallback`, `extract_p1_fields_fallback`, `extract_p2_fields_fallback`)
      - Normalize variant data via `normalize_variants()`
      - Create coffee record via `create_coffee_record()`
      - Create variant records via `create_variant_records_with_prices()`
      - Associate images via `associate_images()` (only for full cadence, skipped for price-only)
      - Associate flavor notes via `associate_flavor_notes()`
      - Increment `coffee_products` stat
6. **Finish Run:** Call `finish_scrape_run(run_id, stats, status)` with:
   - `stats`: `{"products_found": count, "coffee_products": count, "non_coffee_filtered": count, "errors": count}`
   - `status`: `"ok"` (all success), `"partial"` (some errors), `"fail"` (critical failure)

**Error Handling:**
- Log errors at each step
- Continue with next product on partial failures
- Update error count in stats
- Set status to `"partial"` if any errors occur (but not critical failure)
- Set status to `"fail"` only on critical failures (e.g., database connection lost, adapter initialization failed)

#### Price Cadence Workflow

**Sequence:**
1. **Start Run:** Call `start_scrape_run(source_id)` with `run_type="price_cadence"`
2. **Get Product Source:** Query `product_sources` table for `source_id`
3. **Initialize Adapter:** Create appropriate adapter
4. **Discover Products:** Call `adapter.discover_products()` to get product list
5. **For Each Product:**
   - **Skip:** HTML fetching, classification, LLM extraction, image processing
   - **Only:** Extract price data from API response
   - **Only Update Prices:** For products that still exist (missing products are ignored, not marked discontinued)
   - **Update Price History:** Call `insert_price()` for existing products only
   - **Update `variants.price_current`:** Automatically updated via database trigger
   - **Log Price Changes:** `{"variant_id": variant_id, "old_price": old_price, "new_price": new_price}`
   - **Log Missing Products:** `{"missing_products": count}` (for tracking, but not processed)
6. **Finish Run:** Call `finish_scrape_run(run_id, stats, status)` with price-only stats

**Critical Constraints:**
- **Missing Products:** Products not in API response are ignored (not marked discontinued)
- **Product Lifecycle:** Discontinued/new products handled in full cadence only, not price cadence
- **Performance Target:** Complete in <2 hours for all roasters
- **Image Processing:** Skipped entirely (no ImageKit calls, no image association)

### Scheduler Design

#### APScheduler Configuration

**Class: `ScraperScheduler`**

**Initialization:**
- Use `AsyncIOScheduler` from APScheduler for async support
- Timezone: UTC (default) or system timezone (configurable)
- Initialize orchestrator instance

**Method: `setup_cadences()`**
- **Monthly Full Cadence:** `CronTrigger(day=1, hour=2, minute=0)` - Runs 1st of month at 2 AM
- **Weekly Price Cadence:** `CronTrigger(day_of_week="mon", hour=3, minute=0)` - Runs Monday at 3 AM
- Schedule jobs with `scheduler.add_job()`:
  - `full_cadence_job`: Calls orchestrator for all active `product_sources` with `run_type="full_cadence"`
  - `price_cadence_job`: Calls orchestrator for all active `product_sources` with `run_type="price_cadence"`
- Use `replace_existing=True` to allow re-scheduling

**Method: `start()`**
- Start scheduler: `scheduler.start()`
- Scheduler runs continuously (daemon process)
- Log scheduler start with job count

**Method: `stop()`**
- Stop scheduler gracefully: `scheduler.shutdown(wait=True)`
- Wait for running jobs to complete before shutting down

**Job Execution:**
- `full_cadence_job()`: Async function that queries active sources and triggers full cadence runs
- `price_cadence_job()`: Async function that queries active sources and triggers price cadence runs
- Handle errors gracefully: Log errors, continue with next source, don't crash scheduler
- Log job execution: `{"job": job_name, "started_at": timestamp, "status": status}`

**Error Handling:**
- Job errors don't crash scheduler
- Log errors with context (job name, source_id, error message)
- Continue processing remaining sources even if one fails
- Set job status: `"ok"` (all success), `"partial"` (some errors), `"fail"` (all failed)

### Manual Run Trigger Design

#### Function: `trigger_manual_run(roaster_id: str) -> str`

**Location:** `src/orchestrator/run_manager.py`

**Flow:**
1. Query `product_sources` table for `roaster_id` to get `source_id`
2. Validate `source_id` exists (raise error if not found)
3. Call orchestrator with `source_id` and `run_type="single_roaster"`
4. Return `run_id` immediately (run executes asynchronously)
5. Log manual trigger: `{"roaster_id": roaster_id, "run_id": run_id, "triggered_by": user_id}`

**Implementation:**
- Use `asyncio.create_task()` for fire-and-forget execution
- Don't await orchestrator call (returns immediately)
- Run is tracked in `scrape_runs` table with `run_type="single_roaster"`
- Status tracking: Run status visible in dashboard (Epic 6)

**Error Handling:**
- Handle errors gracefully (log error, return error message)
- Don't block on orchestrator execution
- Return `run_id` even if orchestrator call fails (run record created, status will be `"fail"`)

### Concurrency Control Design

#### Concurrency Strategy

**Default Concurrency:** 3 concurrent roasters (configurable via `config.yaml`)

**Platform-Specific Limits:**
- **Shopify:** 2 concurrent requests max
- **WooCommerce:** 1 concurrent request max

**Implementation:**
- Use `asyncio.Semaphore(3)` for limiting concurrent roasters
- Use `asyncio.gather()` or `asyncio.Semaphore` for concurrency control
- Queue roasters if concurrency limit reached (FIFO queue)
- Log concurrency: `{"concurrent_roasters": count, "queued_roasters": count}`

**Configuration:**
- `config.yaml` with `concurrency` settings:
  ```yaml
  concurrency:
    default: 3
    shopify: 2
    woocommerce: 1
  ```

**Queue Processing:**
- Use asyncio queue or simple list for queuing roasters
- Process queue in FIFO order (fair processing)
- Don't overload system with too many concurrent requests

## Integration Points

### Epic 1 Integration

**Platform Adapters:**
- `ShopifyAdapter.discover_products(base_url, products_endpoint)` - Discover products from Shopify API
- `WooCommerceAdapter.discover_products(base_url, products_endpoint)` - Discover products from WooCommerce API
- Adapters return `List[Product]` dataclass instances

**RPC Functions:**
- `start_scrape_run(source_id)` - Create run record, returns `run_id`
- `finish_scrape_run(run_id, stats, status)` - Update run record with stats and status
- `insert_price(price_data)` - Insert price record (used in price cadence)

**Normalizers:**
- `normalize_variants(variants, platform)` - Normalize variant data (weight, grind, price)

### Epic 2 Integration

**Coffee Classification:**
- `classify_coffee_product(product)` - Classify product as coffee/non-coffee using API data (name, description)
- Classification happens BEFORE HTML fetching (optimization)
- Returns `{"is_coffee": bool, "confidence": float}`

**HTML Fetching:**
- `Crawl4aiClient.fetch_html(url)` - Fetch HTML content via Crawl4ai
- Only called for products where `is_coffee = true`

**Availability Verification:**
- `HTMLVerifier.verify_availability(html_content)` - Verify product availability
- Returns `{"available": bool, "status": str}`

**Artifact Storage:**
- `ArtifactStorage.store_artifact(run_id, product_id, html_content)` - Store HTML artifact in Supabase Storage
- Returns artifact metadata with storage URL

**Classification Storage:**
- `store_classification_result(run_id, product_id, classification)` - Store classification result for non-coffee products

### Epic 3 Integration

**LLM Extraction:**
- `extract_p0_fields_fallback(html_content)` - Extract P0 fields (roast level, process, bean species)
- `extract_p1_fields_fallback(html_content)` - Extract P1 fields (flavor notes, regions, tags, roast style)
- `extract_p2_fields_fallback(html_content)` - Extract P2 fields (crop year, sensory params, brew methods, estates, altitude)
- Results stored in `enrichments` table with `applied=False` flag

**Enrichment Application:**
- `apply_enrichments(coffee_id, artifact_id)` - Apply enrichments to coffee record
- Updates `enrichments.applied=True` after successful application

### Epic 4 Integration

**Coffee Record Creation:**
- `create_coffee_record(product, roaster_id, classification, availability, enrichments)` - Create coffee record
- Returns `coffee_id` (UUID string)

**Variant Record Creation:**
- `create_variant_records_with_prices(coffee_id, variants, availability)` - Create variant records with prices
- Returns `List[variant_id]` (UUID strings)

**Image Association:**
- `associate_images(coffee_id, images, run_type)` - Associate images with coffee record
- Skips processing if `run_type="price_cadence"`
- Returns `List[image_id]` (UUID strings)

**Flavor Note Association:**
- `associate_flavor_notes(coffee_id, flavor_note_names)` - Associate flavor notes with coffee record
- Returns `List[association_id]` (UUID strings)

### Epic 6 Integration

**Manual Run Trigger:**
- `trigger_manual_run(roaster_id)` - Called from dashboard to trigger manual runs
- Returns `run_id` immediately (run executes asynchronously)
- Run status visible in dashboard

**Run Data:**
- Dashboard queries `scrape_runs` table for run history
- Displays run status, statistics, errors, warnings

## Error Handling

### Orchestrator Error Handling

**Error Categories:**
1. **Critical Errors:** Database connection lost, adapter initialization failed, invalid run_type
2. **Partial Errors:** Product processing failed, LLM extraction failed, classification failed
3. **Non-Critical Errors:** Missing optional fields, low confidence classifications

**Error Handling Strategy:**
- **Critical Errors:** Log error, set status to `"fail"`, raise exception (don't continue)
- **Partial Errors:** Log error, increment error count, continue with next product, set status to `"partial"`
- **Non-Critical Errors:** Log warning, continue processing, don't increment error count

**Error Logging:**
- Log errors with context: `{"run_id": run_id, "source_id": source_id, "product_id": product_id, "error": error_message}`
- Include stack trace for debugging
- Log at appropriate level: ERROR for critical/partial errors, WARNING for non-critical errors

### Scheduler Error Handling

**Job Error Handling:**
- Job errors don't crash scheduler
- Log errors with context: `{"job": job_name, "source_id": source_id, "error": error_message}`
- Continue processing remaining sources even if one fails
- Set job status: `"ok"` (all success), `"partial"` (some errors), `"fail"` (all failed)

**Scheduler Error Handling:**
- Scheduler initialization errors: Raise `RuntimeError`, don't start scheduler
- Scheduler start errors: Raise `RuntimeError`, log error
- Scheduler stop errors: Log error, don't raise (best-effort shutdown)

### Manual Run Trigger Error Handling

**Error Handling:**
- Handle errors gracefully (log error, return error message)
- Don't block on orchestrator execution
- Return `run_id` even if orchestrator call fails (run record created, status will be `"fail"`)

## Performance Considerations

### Full Cadence Performance

**Target Metrics:**
- Complete in <24 hours for all roasters (monthly cadence)
- Process ~50 products per roaster
- Handle ~20 roasters concurrently (with concurrency control)

**Optimization Strategies:**
- Early classification (before HTML fetching) to skip non-coffee products
- Concurrent roaster processing (configurable, default 3)
- Platform-specific concurrency limits (Shopify: 2, WooCommerce: 1)
- Skip image processing for price cadence runs

### Price Cadence Performance

**Target Metrics:**
- Complete in <2 hours for all roasters (weekly cadence)
- Skip expensive operations (HTML fetching, classification, LLM extraction, image processing)
- Only update prices for existing products (missing products ignored)

**Optimization Strategies:**
- Skip HTML fetching entirely (no Crawl4ai calls)
- Skip classification (assume all products are coffee)
- Skip LLM extraction (no field extraction)
- Skip image processing entirely (no ImageKit calls, no image association)
- Only process prices from API response for existing products

### Concurrency Performance

**Concurrency Limits:**
- Default: 3 concurrent roasters
- Shopify: 2 concurrent requests max
- WooCommerce: 1 concurrent request max

**Queue Management:**
- FIFO queue for fair processing
- Don't overload system with too many concurrent requests
- Log concurrency metrics for monitoring

## Dependencies

### Prerequisites

**Epic 1:**
- Platform adapters (`ShopifyAdapter`, `WooCommerceAdapter`)
- RPC function wrappers (`start_scrape_run`, `finish_scrape_run`, `insert_price`)
- Data normalizers (`normalize_variants`)

**Epic 2:**
- Coffee classification (`classify_coffee_product`)
- HTML fetching (`Crawl4aiClient`)
- Availability verification (`HTMLVerifier`)
- Artifact storage (`ArtifactStorage`)
- Classification storage (`store_classification_result`)

**Epic 3:**
- LLM extraction (`extract_p0_fields_fallback`, `extract_p1_fields_fallback`, `extract_p2_fields_fallback`)
- Enrichment application (`apply_enrichments`)

**Epic 4:**
- Coffee record creation (`create_coffee_record`)
- Variant record creation (`create_variant_records_with_prices`)
- Image association (`associate_images`)
- Flavor note association (`associate_flavor_notes`)

### External Dependencies

**APScheduler:**
- Version: 4.0.0+
- Package: `apscheduler`
- Usage: `AsyncIOScheduler` for async support, `CronTrigger` for cron scheduling

**Python asyncio:**
- Built-in library (Python 3.11+)
- Usage: `asyncio.create_task()`, `asyncio.gather()`, `asyncio.Semaphore()`

## Out of Scope

- HTML fetching implementation (Epic 2)
- LLM extraction implementation (Epic 3)
- Data storage implementation (Epic 4)
- Monitoring dashboard UI (Epic 6)
- Image processing and ImageKit upload (Epic 7)
- Product lifecycle management in price cadence (only full cadence handles discontinued/new products)
- Scheduler persistence across cold starts (handled in deployment, not in code)
- Run retry logic (handled in dashboard, not in orchestrator)

## Acceptance Criteria (Authoritative)

1. **AC5.1:** Scraping orchestrator manages complete scraping workflow (product discovery, classification, HTML fetching, LLM extraction, data storage), coordinates all Epic 1-4 components, handles errors gracefully (continue on partial failures, log errors, update stats), validates run_type before starting run, tracks statistics (products found, coffee products, non-coffee filtered, errors), determines status (`"ok"`, `"partial"`, `"fail"`), returns run summary dictionary with `run_id`, `status`, `stats`

2. **AC5.2:** APScheduler integration uses `AsyncIOScheduler` for async support, schedules monthly full cadence (1st of month at 2 AM) and weekly price cadence (Monday at 3 AM) using `CronTrigger`, executes jobs as async functions that query active sources and trigger orchestrator runs, handles job errors gracefully (don't crash scheduler, continue with next source), logs job execution with timestamps and status, scheduler runs continuously as daemon process

3. **AC5.3:** Price cadence optimization skips HTML fetching, classification, LLM extraction, and image processing, only updates prices for existing products (missing products ignored, not marked discontinued), completes in <2 hours for all roasters, logs price changes and missing products for tracking, uses optimized path that only processes price data from API response

4. **AC5.4:** Manual run trigger function `trigger_manual_run(roaster_id: str) -> str` queries `product_sources` table for `roaster_id` to get `source_id`, validates `source_id` exists (raises error if not found), calls orchestrator with `source_id` and `run_type="single_roaster"`, returns `run_id` immediately (run executes asynchronously), uses `asyncio.create_task()` for fire-and-forget execution, logs manual trigger with context, handles errors gracefully (log error, return error message)

5. **AC5.5:** Concurrency control uses configurable concurrency limits (default: 3 concurrent roasters), respects platform-specific limits (Shopify: 2, WooCommerce: 1), uses `asyncio.Semaphore()` for concurrency control, provides FIFO queue ordering for roasters waiting when limit reached, logs concurrency metrics for monitoring, integrated into both full cadence and price cadence jobs

6. **AC5.6:** Run lifecycle management calls `start_scrape_run(source_id)` to create run record, calls `finish_scrape_run(run_id, stats, status)` with validated status and stats dictionary, tracks run statistics (products found, coffee products, non-coffee filtered, price updates, errors), determines run status based on error count and severity, logs run start and finish with context

7. **AC5.7:** Error handling categorizes errors (critical, partial, non-critical), handles critical errors (log error, set status to `"fail"`, raise exception), handles partial errors (log error, increment error count, continue with next product, set status to `"partial"`), handles non-critical errors (log warning, continue processing), logs errors with context (run_id, source_id, product_id, error_message)

8. **AC5.8:** Full cadence workflow executes complete sequence (start run → get product source → initialize adapter → discover products → classify → fetch HTML → extract LLM → store data → finish run), processes all products with full pipeline, handles errors at each step gracefully, tracks statistics throughout workflow

9. **AC5.9:** Price cadence workflow executes optimized sequence (start run → get product source → initialize adapter → discover products → extract prices → update prices → finish run), skips expensive operations (HTML, classification, LLM, images), only processes existing products, ignores missing products (not marked discontinued), completes in <2 hours

10. **AC5.10:** Scheduler error handling prevents job errors from crashing scheduler, logs errors with context (job name, source_id, error_message), continues processing remaining sources even if one fails, sets job status (`"ok"`, `"partial"`, `"fail"`), handles scheduler initialization errors (raise RuntimeError, don't start scheduler)

## Traceability Mapping

| AC | Spec Section | Component/API | Test Idea |
|----|--------------|---------------|-----------|
| AC5.1 | Scraping Orchestrator | `src/orchestrator/scraping_orchestrator.py`, `orchestrate_scraping()` | Test complete workflow orchestration, component coordination, error handling, statistics tracking, status determination |
| AC5.2 | APScheduler Integration | `src/scheduler/scraper_scheduler.py`, `ScraperScheduler` class | Test scheduler initialization, cron trigger setup, job execution, error handling, daemon process behavior |
| AC5.3 | Price Cadence Optimization | `src/orchestrator/scraping_orchestrator.py`, price cadence workflow | Test optimized path execution, skipped operations, price-only processing, performance target, missing product handling |
| AC5.4 | Manual Run Trigger | `src/orchestrator/run_manager.py`, `trigger_manual_run()` | Test roaster_id lookup, source_id validation, orchestrator call, async execution, error handling, logging |
| AC5.5 | Concurrency Control | `src/orchestrator/scraping_orchestrator.py`, concurrency logic | Test semaphore limits, platform-specific constraints, FIFO queue ordering, concurrency metrics logging |
| AC5.6 | Run Lifecycle Management | `src/orchestrator/run_manager.py`, `start_scrape_run()`, `finish_scrape_run()` | Test run record creation, statistics tracking, status determination, RPC function calls |
| AC5.7 | Error Handling | `src/orchestrator/scraping_orchestrator.py`, error handling logic | Test error categorization, critical/partial/non-critical error handling, error logging, status updates |
| AC5.8 | Full Cadence Workflow | `src/orchestrator/scraping_orchestrator.py`, full cadence sequence | Test complete workflow execution, all components called in correct order, error handling at each step |
| AC5.9 | Price Cadence Workflow | `src/orchestrator/scraping_orchestrator.py`, price cadence sequence | Test optimized workflow execution, skipped operations, price-only processing, missing product handling |
| AC5.10 | Scheduler Error Handling | `src/scheduler/scraper_scheduler.py`, job error handling | Test job error isolation, scheduler stability, error logging, job status tracking |

## Risks, Assumptions, Open Questions

### Risks

1. **R1: Scheduler Stability** - Risk: Scheduler crashes or stops running, causing missed cadence runs
   - Mitigation: Implement health checks, monitoring, automatic restart on failure, log scheduler status
   - Impact: High - Would cause missed scheduled runs

2. **R2: Concurrency Overload** - Risk: Too many concurrent roasters cause system overload or API rate limit violations
   - Mitigation: Configurable concurrency limits, platform-specific constraints, queue management, monitoring
   - Impact: Medium - Could cause API bans or system instability

3. **R3: Price Cadence Data Integrity** - Risk: Price cadence misses products or incorrectly updates prices
   - Mitigation: Comprehensive testing, logging price changes, validation before updates, monitoring
   - Impact: Medium - Could cause incorrect price data

4. **R4: Manual Run Trigger Failures** - Risk: Manual run triggers fail silently or don't execute
   - Mitigation: Error handling, logging, return run_id even on failure, status tracking in dashboard
   - Impact: Low - Users can retry, status visible in dashboard

5. **R5: Run Lifecycle Tracking** - Risk: Run records not created or finished correctly, causing tracking gaps
   - Mitigation: Transaction safety in RPC functions, error handling, validation, monitoring
   - Impact: Medium - Could cause tracking and monitoring issues

### Assumptions

1. **A1:** Epic 1-4 components are stable and available for orchestration
2. **A2:** APScheduler library remains stable and compatible with async/await patterns
3. **A3:** Database RPC functions (`start_scrape_run`, `finish_scrape_run`) are stable and available
4. **A4:** Product sources table contains valid, active sources for scheduling
5. **A5:** System has sufficient resources to handle concurrent roaster processing
6. **A6:** Network connectivity is reliable (retry logic handles transient failures)
7. **A7:** Scheduler process runs continuously without interruption (handled by deployment)
8. **A8:** Manual run triggers are called from authenticated dashboard (Epic 6)
9. **A9:** Price cadence optimization correctly identifies existing products for price updates
10. **A10:** Concurrency limits are appropriate for system capacity and API rate limits

### Open Questions

1. **Q1:** Should scheduler persist job state across restarts?
   - **Decision:** No - Scheduler state not persisted, jobs rescheduled on restart (handled in deployment)
   - **Rationale:** Simpler implementation, deployment handles process management

2. **Q2:** How should we handle overlapping scheduled runs?
   - **Decision:** Allow overlapping runs (concurrency control handles resource management)
   - **Rationale:** Better throughput, concurrency control prevents overload

3. **Q3:** Should price cadence runs mark products as discontinued if missing?
   - **Decision:** No - Only full cadence handles lifecycle changes, price cadence ignores missing products
   - **Rationale:** Price cadence is optimized for speed, lifecycle changes require full processing

4. **Q4:** How should we handle manual run triggers for roasters already running?
   - **Decision:** Allow concurrent runs (concurrency control handles resource management)
   - **Rationale:** User may want to trigger run even if scheduled run is in progress

## Test Strategy Summary

### Test Levels

1. **Unit Tests:**
   - Orchestrator methods (workflow coordination, error handling, statistics tracking)
   - Scheduler methods (job scheduling, cron trigger setup, error handling)
   - Manual run trigger function (roaster lookup, validation, async execution)
   - Concurrency control logic (semaphore limits, queue management)
   - Run lifecycle management (start/finish run, statistics tracking)

2. **Integration Tests:**
   - End-to-end full cadence workflow (all components integrated)
   - End-to-end price cadence workflow (optimized path)
   - Scheduler job execution with real orchestrator
   - Manual run trigger with real orchestrator
   - Concurrency control with multiple roasters

3. **Test Coverage:**
   - Target: 80%+ code coverage for orchestrator and scheduler modules
   - Focus: Critical paths (workflow execution, error handling, concurrency control)
   - Edge cases: Overlapping runs, concurrent roasters, scheduler failures, manual trigger failures

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-asyncio** - Async test support
- **pytest-mock** - Mocking Epic 1-4 components, database, scheduler
- **fixtures** - Sample product data, run data, scheduler configurations

### Critical Test Scenarios

1. **Full Cadence Workflow:**
   - Complete workflow execution (all steps in sequence)
   - Error handling at each step (continue on partial failures)
   - Statistics tracking throughout workflow
   - Status determination (ok/partial/fail)
   - Multiple roasters processed concurrently

2. **Price Cadence Workflow:**
   - Optimized path execution (skipped operations)
   - Price-only processing for existing products
   - Missing product handling (ignored, not marked discontinued)
   - Performance target (<2 hours)
   - Price change logging

3. **Scheduler:**
   - Job scheduling (monthly full cadence, weekly price cadence)
   - Job execution (async functions, error handling)
   - Scheduler stability (errors don't crash scheduler)
   - Job status tracking
   - Scheduler restart behavior

4. **Manual Run Trigger:**
   - Roaster lookup and validation
   - Orchestrator call with correct parameters
   - Async execution (fire-and-forget)
   - Error handling (graceful failures)
   - Run ID return

5. **Concurrency Control:**
   - Semaphore limits (default and platform-specific)
   - FIFO queue ordering
   - Platform-specific constraints (Shopify: 2, WooCommerce: 1)
   - Concurrent roaster processing
   - Queue management

6. **Error Handling:**
   - Critical errors (fail fast, set status to "fail")
   - Partial errors (continue processing, set status to "partial")
   - Non-critical errors (log warning, continue processing)
   - Error logging with context
   - Scheduler error isolation

## Implementation Notes

### Story 5.1: Scraping Orchestrator - Core Logic

**Status:** ✅ Done

**Key Implementation Details:**
- Orchestrator coordinates all components but doesn't implement logic itself
- Error handling: Continue on partial failures, log errors, update stats
- Run type validation: Validate `run_type` before starting run
- Statistics tracking: Track products found, coffee products, non-coffee filtered, errors
- Status determination: `"ok"` (all success), `"partial"` (some errors), `"fail"` (critical failure)

### Story 5.2: APScheduler Integration

**Status:** ✅ Done

**Key Implementation Details:**
- Use `AsyncIOScheduler` from APScheduler for async support
- Cron triggers: Monthly (1st at 2 AM), Weekly (Monday at 3 AM)
- Job execution: Async functions that query active sources and trigger orchestrator runs
- Error handling: Job errors don't crash scheduler, continue with next source
- Logging: Log job execution with timestamps and status

### Story 5.3: Price Cadence Optimization

**Status:** ⏳ Drafted

**Key Implementation Details:**
- Skip HTML fetching, classification, LLM extraction, image processing
- Only update prices for existing products (missing products ignored)
- Performance target: <2 hours for all roasters
- Log price changes and missing products for tracking

### Story 5.4: Manual Run Trigger

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Function: `trigger_manual_run(roaster_id: str) -> str`
- Query `product_sources` for `roaster_id` to get `source_id`
- Call orchestrator with `run_type="single_roaster"`
- Return `run_id` immediately (run executes asynchronously)
- Use `asyncio.create_task()` for fire-and-forget execution

### Story 5.5: Concurrency Control

**Status:** ✅ Done

**Key Implementation Details:**
- Default concurrency: 3 concurrent roasters (configurable)
- Platform-specific limits: Shopify (2), WooCommerce (1)
- Use `asyncio.Semaphore()` for concurrency control
- Semaphore provides FIFO queue ordering for roasters waiting when limit reached
- Log concurrency metrics for monitoring
- Integrated into both full cadence and price cadence jobs

## Reference Documents

- **Epic 4 Tech Spec:** `docs/sprint-artifacts/tech-spec-epic-4.md` (format reference)
- **Epic 4 Retrospective:** `docs/sprint-artifacts/epic-4-retro-2025-11-22.md` (preparation tasks)
- **Epics Document:** `docs/epics.md` (Epic 5 story definitions)
- **Architecture:** `docs/architecture.md` (orchestration workflow, scheduler configuration)
- **RPC Functions:** `docs/db/rpc.md` (RPC function signatures)
- **Database Tables:** `docs/db/tables.md` (table schemas, especially `scrape_runs` and `product_sources`)

