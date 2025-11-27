# Product Requirements Document (PRD)
**Project:** ICB Scraping System v4  
**Author:** PM Agent (BMAD BMM)  
**Date:** 2024-12-19  
**Status:** Draft - Ready for Architecture Review  
**Version:** 1.0

---

## Executive Summary

The ICB Scraping System v4 is a multi-platform web scraping and data extraction system designed to automatically collect, normalize, and store product data from 120-150 Indian specialty coffee roaster websites. The system supports Shopify and WooCommerce platforms, uses LLM-based extraction for unstructured data, and provides comprehensive monitoring and manual correction capabilities.

**Key Value Propositions:**
- **Automated Data Collection:** Eliminates manual data entry for 120-150 roasters
- **Structured Data Extraction:** Uses LLM to extract complex product attributes from unstructured HTML
- **Price Monitoring:** Weekly cadence runs track price changes automatically
- **Operational Visibility:** Streamlit dashboard provides real-time monitoring and manual correction tools
- **Scalable Architecture:** Designed to handle growth from 120 to 200+ roasters

**Success Metrics:**
- 95%+ data accuracy for P0 fields (name, price, variants, status)
- <5% error rate per scraping run
- Full cadence completes in <24 hours
- 80%+ products have all P0 fields extracted
- System handles 120-150 roasters reliably

---

## 1. Product Vision & Goals

### 1.1 Vision Statement

To create a reliable, scalable, and maintainable scraping system that automatically collects and normalizes product data from Indian specialty coffee roaster websites, enabling the Indian Coffee Beans directory to maintain accurate, up-to-date product information without manual intervention.

### 1.2 Business Goals

1. **Reduce Manual Effort:** Eliminate manual data entry for 120-150 roasters
2. **Improve Data Accuracy:** Achieve 95%+ accuracy for critical product fields
3. **Enable Price Monitoring:** Track price changes weekly for competitive analysis
4. **Scale Efficiently:** Support growth from 120 to 200+ roasters without major refactoring
5. **Operational Excellence:** Provide visibility and control through monitoring dashboard

### 1.3 User Goals

**Primary Users:**
- **Data Team:** Needs accurate, up-to-date product data with minimal manual intervention
- **Operations Team:** Needs visibility into scraping runs, errors, and system health
- **Product Team:** Needs ability to manually correct data when automated extraction fails

**User Needs:**
- Automated scraping runs on schedule (monthly full cadence, weekly price cadence)
- Real-time visibility into scraping status and errors
- Ability to manually trigger runs for specific roasters
- Manual data correction capabilities for edge cases
- Historical tracking of price changes and product status changes

---

## 2. Problem Statement

### 2.1 Current State

The Indian Coffee Beans directory currently requires manual data entry and updates for 120-150 roaster websites. This process is:
- **Time-consuming:** Manual data entry takes hours per roaster
- **Error-prone:** Human errors in data entry and normalization
- **Not scalable:** Cannot keep up with frequent product updates and price changes
- **Inconsistent:** Different data formats and structures across roasters

### 2.2 Desired State

An automated system that:
- Discovers products automatically via public APIs
- Extracts structured data from HTML pages using LLM
- Normalizes data to consistent schema
- Tracks price changes and product status automatically
- Provides monitoring and manual correction tools

### 2.3 Success Criteria

**MVP Success Criteria:**
- ✅ Can discover products from Shopify/WooCommerce APIs
- ✅ Can classify products as coffee vs non-coffee with 98%+ accuracy
- ✅ Can filter out non-coffee products (merchandise, gift hampers, accessories)
- ✅ Can verify product availability via HTML scraping
- ✅ Can extract P0 fields (name, price, variants, status) with 95%+ accuracy
- ✅ Can store data in Supabase database
- ✅ Can run manual scraping runs
- ✅ Basic dashboard shows runs and errors

**Full System Success Criteria:**
- ✅ All 120-150 roasters integrated and working
- ✅ Monthly full cadence runs complete successfully
- ✅ Weekly price cadence runs track price changes
- ✅ LLM extraction for P1/P2 fields operational
- ✅ Complete Streamlit dashboard with all features
- ✅ Error alerts via Slack working
- ✅ <5% error rate per run
- ✅ Full cadence completes in <24 hours

---

## 3. Product Scope

### 3.1 In Scope

**Core Features:**
1. **Platform Adapters:** Shopify and WooCommerce API adapters
2. **Product Discovery:** Automatic product discovery via public APIs
3. **HTML Verification:** Crawl4ai-based HTML scraping and verification
4. **LLM Extraction:** DeepSeek LLM integration for unstructured data extraction
5. **Data Normalization:** Weight, grind, price, and enum normalization
6. **Database Integration:** Supabase RPC functions for data upserts
7. **Image Handling:** ImageKit CDN upload with URL-based deduplication
8. **Scheduling:** APScheduler for monthly/weekly cadence runs
9. **Monitoring Dashboard:** Streamlit dashboard for operations
10. **Error Handling:** Comprehensive error tracking and Slack alerts
11. **Manual Corrections:** Dashboard-based manual data correction

**Data Fields (Priority-Based):**
- **P0 (Critical):** Product name, slug, description, platform IDs, variants (weight, grind, price), status, images, **is_coffee classification**
- **P1 (Important):** Roast level, process, bean species, tags, regions, flavor notes
- **P2 (Optional):** Crop year, harvest window, sensory params, brew methods, estates, altitude

**Product Filtering:**
- System must classify products as coffee vs non-coffee (merchandise, gift hampers, accessories, equipment)
- Non-coffee products should be marked with `is_coffee = false` and excluded from coffee directory
- Classification uses LLM analysis of product name, description, type, and category

**Platforms Supported:**
- Shopify (60-70% of roasters)
- WooCommerce (30-40% of roasters)

### 3.2 Out of Scope (v4)

- Other e-commerce platforms (Magento, BigCommerce, etc.)
- Authentication-required APIs
- Real-time scraping (only scheduled cadences)
- Mobile app for monitoring
- Multi-language support (English only)
- Product image download/storage (ImageKit CDN URLs stored, original URLs as fallback)
- Customer reviews scraping
- Inventory forecasting
- Competitive pricing analysis (data collection only)

### 3.3 Future Considerations (v5+)

- Additional platform support (Magento, custom APIs)
- Real-time webhook-based updates
- Advanced analytics and reporting
- Machine learning for data quality improvement
- Automated anomaly detection

---

## 4. User Stories & Requirements

### 4.1 Epic 1: Foundation - Platform Adapters & Database Integration

**User Story 1.1: Shopify Product Discovery**
- **As a** data team member
- **I want** the system to automatically discover all products from Shopify roasters
- **So that** I don't have to manually track product additions/removals
- **Acceptance Criteria:**
  - System can fetch products from `/products.json` endpoint
  - Handles pagination for roasters with >250 products
  - Extracts product ID, name, handle, description, variants, images
  - Maps Shopify data structure to our database schema

**User Story 1.2: WooCommerce Product Discovery**
- **As a** data team member
- **I want** the system to automatically discover all products from WooCommerce roasters
- **So that** I can support WooCommerce-based roasters
- **Acceptance Criteria:**
  - System can fetch products from `/wp-json/wc/v3/products` endpoint
  - Handles pagination and variable products
  - Fetches variation details for variable products
  - Converts paise prices to INR correctly

**User Story 1.3: Database Integration**
- **As a** system administrator
- **I want** scraped data to be stored in Supabase using RPC functions
- **So that** data is properly normalized and validated
- **Acceptance Criteria:**
  - **Run Management:**
    - `rpc_scrape_run_start(p_source_id)` - Start run (takes `product_sources.id`, not roaster_id)
    - `rpc_scrape_run_finish(run_id, stats, status)` - Finish run with status (`ok`/`partial`/`fail`)
  - **Data Operations:**
    - `rpc_upsert_coffee` for coffee records
    - `rpc_upsert_variant` for variant records (supports NULL `p_platform_variant_id` - uses different conflict resolution when NULL)
    - `rpc_upsert_coffee_image` for image records (supports `p_imagekit_url` parameter for CDN URLs)
    - `rpc_insert_price` for price history (updates `variants.price_current` via trigger/view)
    - `rpc_upsert_coffee_flavor_note` for flavor note associations (requires flavor note exists via `rpc_upsert_flavor_note` first)
  - **Artifact Storage:**
    - `rpc_record_artifact` stores artifacts with `p_run_id` (stored as `scrape_run_id` column in `scrape_artifacts` table)
    - `p_saved_json` parameter stored as `artifact_data` JSON field
  - **Schema Understanding:**
    - Runs linked to roasters via `product_sources` table (not directly)
    - `scrape_artifacts.scrape_run_id` column name (not `run_id`)
    - `scrape_artifacts.validation_warnings` already exists as separate JSON field
  - SKU field handled: Use empty string `""` if SKU not available (field is required, non-nullable)
  - Platform variant ID: Can be NULL - when NULL, uses conflict resolution on `(coffee_id, weight_g, pack_count, grind)`; when NOT NULL, uses `(coffee_id, platform_variant_id)`. If `platform_variant_id` arrives later for existing variant, it will be attached automatically
  - Data validation occurs before database writes
  - Errors are logged and tracked
  - Duplicate products/variants are handled via upsert logic

### 4.2 Epic 2: HTML Verification & Scraping

**User Story 2.1: HTML Page Fetching**
- **As a** system administrator
- **I want** the system to fetch HTML pages for each product
- **So that** I can verify product availability and extract additional data
- **Acceptance Criteria:**
  - Only processes products where `is_coffee = true` (filtered in Story 2.3)
  - Non-coffee products skip this step entirely
  - Crawl4ai integration fetches HTML successfully
  - HTML artifacts are uploaded to Supabase Storage bucket
  - Storage path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
  - Supabase Storage URL stored in database via `rpc_record_artifact()`:
    - `p_saved_json`: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}`
  - Artifact records stored in `scrape_artifacts` table with:
    - `scrape_run_id` column (references `scrape_runs.id` - note: column name is `scrape_run_id`, not `run_id`)
    - `url`, `http_status`, `body_len` fields
    - `artifact_data` JSON field (stores Supabase Storage URL metadata from `p_saved_json` parameter)
  - Handle Supabase Storage upload errors gracefully (retry with exponential backoff)
  - Retry logic handles transient failures
  - Rate limiting respects platform limits

**User Story 2.2: Product Availability Verification**
- **As a** data team member
- **I want** the system to verify if products are still available
- **So that** discontinued products are marked correctly
- **Acceptance Criteria:**
  - System detects "Sold Out", "Unavailable", "Out of Stock" indicators
  - Product status is updated based on HTML verification
  - Confidence scores are assigned to verification results

**User Story 2.3: Coffee Product Classification (Early Stage - API Data)**
- **As a** data team member
- **I want** the system to classify products as coffee vs non-coffee using API data (title, description) before HTML fetching
- **So that** non-coffee products are filtered before expensive HTML scraping and LLM extraction
- **Acceptance Criteria:**
  - Classification occurs immediately after product discovery (Epic 1), BEFORE HTML fetching
  - Uses product name and description from API response (no HTML needed)
  - LLM analyzes product name and description to determine `is_coffee`
  - Products marked with `is_coffee = false` skip HTML fetching entirely
  - Classification results stored in memory/context for later use
  - Classification accuracy is 98%+ (coffee products correctly identified)
  - Classification results stored in `coffees.is_coffee` field (via direct table update or RPC enhancement)
  - Statistics track filtered products (count of non-coffee items)
  - **Note:** Classification uses API data to filter non-coffee products early, reducing HTML scraping costs

### 4.3 Epic 3: LLM-Based Data Extraction

**Note:** Coffee classification (User Story 2.3) occurs immediately after product discovery using API data, BEFORE HTML fetching. Only products where `is_coffee = true` proceed to HTML fetching and LLM extraction. This early filtering reduces costs by avoiding HTML scraping and LLM processing for non-coffee products.

**User Story 3.1: LLM Extraction for P0 Fields**
- **As a** data team member
- **I want** the system to extract P0 fields (roast level, process, bean species) using LLM
- **So that** critical product attributes are captured accurately
- **Acceptance Criteria:**
  - DeepSeek LLM integration extracts P0 fields from HTML
  - Only processes products where `is_coffee = true` (filtered in Epic 2)
  - Extraction results are cached to reduce costs (check `llm_cache` table before API call)
  - Enrichments are stored in `enrichments` table with structure:
    - `artifact_id` - Links to `scrape_artifacts.id`
    - `enrichment_id` - Unique enrichment identifier
    - `field` - Field being enriched (e.g., "roast_level", "process")
    - `llm_result` - JSON with extracted data
    - `confidence_score` - Confidence score (0-1)
    - `applied` - Boolean indicating if enrichment was applied
  - Extraction accuracy is 95%+ for P0 fields

**User Story 3.2: LLM Extraction for P1/P2 Fields**
- **As a** data team member
- **I want** the system to extract optional fields (flavor notes, regions, sensory params) using LLM
- **So that** comprehensive product data is available
- **Acceptance Criteria:**
  - Only processes products where `is_coffee = true` (filtered in Epic 2)
  - P1 fields extracted with 80%+ accuracy
  - P2 fields extracted when available
  - LLM cache reduces duplicate API calls
  - Cost per product is <$0.01

### 4.4 Epic 4: Data Normalization & Validation

**User Story 4.1: Product Filtering & Validation**
- **As a** data team member
- **I want** non-coffee products to be filtered out before expensive processing
- **So that** only coffee products proceed through the pipeline
- **Acceptance Criteria:**
  - Products classified as non-coffee (`is_coffee = false`) in Epic 2 are skipped
  - Filtering occurs immediately after classification (Epic 2, Story 2.3), BEFORE HTML fetching
  - Non-coffee products do not proceed to HTML fetching, LLM extraction (Epic 3), or data storage
  - Statistics track filtered products (count of non-coffee items per run)
  - Manual override available in dashboard if classification is incorrect

**User Story 4.2: Weight & Grind Normalization**
- **As a** data team member
- **I want** weight and grind data to be normalized consistently
- **So that** products can be compared and filtered accurately
- **Acceptance Criteria:**
  - Weight converted to grams (handles kg, oz, lb)
  - Grind mapped to `grind_enum` values
  - Handles edge cases (missing data, non-standard formats)
  - Validation errors are logged

**User Story 4.3: Price Normalization**
- **As a** data team member
- **I want** prices to be normalized to INR consistently
- **So that** price comparisons are accurate
- **Acceptance Criteria:**
  - Shopify prices (string) converted to float
  - WooCommerce prices (paise) divided by 100
  - Compare-at-price handled correctly
  - Sale price detection works

### 4.5 Epic 5: Orchestration & Scheduling

**User Story 5.1: Monthly Full Cadence Run**
- **As a** system administrator
- **I want** the system to run a full cadence monthly
- **So that** all products are discovered and updated
- **Acceptance Criteria:**
  - Runs on 1st of month at 2 AM
  - Processes all active roasters (via `product_sources` table)
  - For each `product_sources` record: Start run via `rpc_scrape_run_start(p_source_id)` with `run_type = 'full_cadence'`
  - Completes in <24 hours
  - Tracks run status (`ok`/`partial`/`fail`) and statistics in `scrape_runs` table

**User Story 5.2: Weekly Price Cadence Run**
- **As a** data team member
- **I want** the system to check prices weekly
- **So that** price changes are tracked
- **Acceptance Criteria:**
  - Runs every Monday at 3 AM
  - For each `product_sources` record: Start run via `rpc_scrape_run_start(p_source_id)` with `run_type = 'price_cadence'`
  - Only checks prices (no HTML scraping, no image processing)
  - Only updates prices for products that still exist (missing products are ignored, not marked discontinued)
  - Product lifecycle changes (discontinued, new products) are NOT handled in price cadence
  - Updates `prices` table with new price records
  - Updates `variants.price_current` via database trigger/view
  - Skips image upload and processing entirely (guarded by run type check)
  - Alerts on significant price changes

**User Story 5.3: Manual Run Trigger**
- **As a** operations team member
- **I want** to manually trigger runs for specific roasters
- **So that** I can test or update specific roasters on demand
- **Acceptance Criteria:**
  - Dashboard has "Trigger Run" button
  - Can select roaster from dropdown (maps to `product_sources` via `roaster_id`)
  - Run executes immediately via `rpc_scrape_run_start(p_source_id)` with `run_type = 'single_roaster'`
  - Status updates in real-time
  - Run tracked in `scrape_runs` table with `run_type = 'single_roaster'`

### 4.6 Epic 6: Monitoring & Operations

**User Story 6.1: Dashboard Overview**
- **As a** operations team member
- **I want** to see system overview metrics
- **So that** I can monitor system health
- **Acceptance Criteria:**
  - Shows total roasters (active/inactive)
  - Shows total products (active/discontinued)
  - Shows last run dates and statuses
  - Shows error rate and pending runs

**User Story 6.2: Run History & Details**
- **As a** operations team member
- **I want** to view run history and details
- **So that** I can troubleshoot issues
- **Acceptance Criteria:**
  - Table shows all runs with filters
  - Expandable details show statistics
  - Errors and warnings are visible
  - Can filter by date, status, roaster

**User Story 6.3: Error Tracking & Alerts**
- **As a** operations team member
- **I want** to be alerted when errors occur
- **So that** I can fix issues quickly
- **Acceptance Criteria:**
  - Errors logged in `scrape_artifacts.validation_errors` (JSON field for blocking issues)
  - Warnings logged in `scrape_artifacts.validation_warnings` (JSON field for non-blocking data quality issues)
  - Validation status tracked in `scrape_artifacts.validation_status` (`valid`, `invalid`, `pending_review`, `warning`)
  - Artifact data stored in `scrape_artifacts.artifact_data` (JSON field from `p_saved_json`)
  - Slack alerts sent for critical errors
  - Dashboard shows error log with filters
  - Error details include context and traceback

**User Story 6.4: Manual Data Correction**
- **As a** product team member
- **I want** to manually correct product data
- **So that** I can fix extraction errors
- **Acceptance Criteria:**
  - Dashboard allows editing coffee/variant fields
  - Changes are saved to database
  - **REQUIRED:** Audit trail always tracks manual corrections in `coffees.notes_raw` JSON field
  - Audit trail format: `{"manual_correction": {"timestamp": "ISO8601", "user": "user_id", "changes": {"field": "old_value -> new_value"}}}`
  - Changes persist across scraping runs

### 4.7 Epic 7: Image Handling & ImageKit Integration

**User Story 7.1: ImageKit Upload Integration**
- **As a** data team member
- **I want** product images uploaded to ImageKit CDN
- **So that** images are served from a reliable CDN with better performance
- **Acceptance Criteria:**
  - Images uploaded to ImageKit during full cadence runs only
  - `imagekit_url` stored in `coffee_images.imagekit_url` field via `rpc_upsert_coffee_image(p_imagekit_url=...)`
  - URL-based deduplication: Check if `imagekit_url` already exists for `(coffee_id, url)` before uploading
  - If `imagekit_url` exists: Skip upload, reuse existing CDN URL
  - If `imagekit_url` doesn't exist: Upload to ImageKit, then upsert with `imagekit_url`
  - Fallback to original `url` if ImageKit upload fails (don't block scraping)
  - Retry logic with exponential backoff for transient failures (3 attempts)
  - Error handling: Log errors, continue processing other images

**User Story 7.2: Price-Only Runs Skip Image Processing**
- **As a** system administrator
- **I want** price-only runs to skip image processing entirely
- **So that** price cadence runs complete quickly without unnecessary API calls
- **Acceptance Criteria:**
  - Price-only runs (`run_type = 'price_cadence'`) skip image association entirely
  - Code guards prevent image upload calls during `price_cadence` runs
  - Check `scrape_runs.run_type == 'price_cadence'` before image processing
  - Logs indicate images skipped for price-only runs: `"Skipping image processing for price-only run"`
  - Test asserts image upload function not called during price-only run

---

## 5. Technical Requirements

### 5.1 Technology Stack

- **Language:** Python 3.11+
- **Database:** Supabase (PostgreSQL)
- **LLM Provider:** DeepSeek API
- **HTML Scraping:** Crawl4ai
- **Image CDN:** ImageKit
- **Scheduler:** APScheduler
- **Monitoring:** Streamlit
- **Notifications:** Slack Webhook
- **Storage:** Supabase Storage (HTML artifacts, 1-month retention via lifecycle policies)

### 5.2 Architecture Requirements

**System Architecture:**
- Modular design with platform adapters
- Separation of concerns (adapters, extractors, scrapers, database, orchestrator)
- Async/await support for concurrent processing
- Error handling and retry logic at each layer
- Configuration-driven (YAML config file)

**Scraping Workflow Sequence:**
1. **Run Start** (Epic 5) - Start run via `rpc_scrape_run_start(p_source_id)` where `source_id` references `product_sources.id` (which links to roaster via `product_sources.roaster_id`)
2. **Product Discovery** (Epic 1) - Fetch products from APIs using `product_sources.base_url` and `product_sources.products_endpoint`
3. **Coffee Classification** (Epic 2) - Classify products as coffee vs non-coffee using LLM analysis of API data (name, description) - happens BEFORE HTML fetching
4. **Product Filtering** (Epic 2) - Filter out non-coffee products (`is_coffee = false`) - only coffee products proceed
5. **HTML Fetching** (Epic 2) - Fetch HTML pages using Crawl4ai (only for `is_coffee = true`), upload to Supabase Storage, store Storage URL via `rpc_record_artifact(p_run_id, ...)` - stored in `scrape_artifacts` table with `scrape_run_id` column
6. **HTML Verification** (Epic 2) - Verify product availability, update `scrape_artifacts.validation_status` and `validation_errors`/`validation_warnings`
7. **LLM Extraction** (Epic 3) - Extract structured data using LLM (only for `is_coffee = true`), store in `enrichments` table linked to `artifact_id`
8. **Data Normalization** (Epic 4) - Normalize and validate data
9. **Database Upsert** (Epic 4) - Store data using RPC functions (`rpc_upsert_coffee`, `rpc_upsert_variant`, `rpc_upsert_coffee_image`, `rpc_insert_price`)
10. **Image Upload** (Epic 7) - Upload images to ImageKit CDN, store `imagekit_url` (only for full cadence runs, skipped for price-only runs)
11. **Run Completion** (Epic 5) - Finish run via `rpc_scrape_run_finish(run_id, stats, status)` with status `ok`/`partial`/`fail`

**Critical Path:** Classification must occur in Epic 2 (using API data) BEFORE HTML fetching to avoid processing non-coffee products and reduce costs. Only products where `is_coffee = true` proceed to HTML fetching and LLM extraction.

**Database Requirements:**
- Use Supabase RPC functions for all data operations
- Proper indexing for dashboard queries
- Support for 1-month HTML artifact retention (via Supabase Storage lifecycle policies)
- Audit trail for manual corrections (REQUIRED - always track in `coffees.notes_raw`)

**Performance Requirements:**
- Full cadence completes in <24 hours
- Support concurrent processing (configurable per platform)
- Rate limiting respects platform limits
- LLM caching reduces API costs

**Reliability Requirements:**
- <5% error rate per run
- Retry logic with exponential backoff
- Graceful degradation (continue on partial failures)
- Comprehensive error logging

### 5.3 Data Requirements

**Data Sources:**
- Shopify: `/products.json` endpoint (public API)
- WooCommerce: `/wp-json/wc/v3/products` endpoint (public API)
- HTML pages: Product pages for verification and extraction (stored in Supabase Storage, not database)

**Artifact Storage:**
- HTML artifacts stored in Supabase Storage (not database JSON)
- Supabase Storage bucket configured via environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
- Storage path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- Supabase Storage URL stored in `scrape_artifacts.artifact_data` JSON field: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}`
- 1-month retention handled via Supabase Storage lifecycle policies or scheduled cleanup job
- Uses existing Supabase client (no additional dependencies)

**Data Normalization:**
- Weight: Convert to grams (handles kg, oz, lb)
- Grind: Map to `grind_enum` values
- Price: Normalize to INR (handle Shopify string format, WooCommerce paise)
- Roast Level: Map to `roast_level_enum`
- Process: Map to `process_enum`

**Data Validation:**
- Required fields (P0) must be present
- `is_coffee` field must be set (true/false) in Epic 2 before LLM extraction
- Non-coffee products (`is_coffee = false`) are excluded from coffee directory
- Data types must match schema
- Enum values must be valid
- Price must be positive number
- Weight must be positive integer
- **SKU Handling:** `rpc_upsert_variant` requires `p_sku: string` (non-nullable). Use empty string `""` if SKU is not available from platform
- **Platform Variant ID:** `rpc_upsert_variant` accepts `p_platform_variant_id` as NULL (verified against actual RPC function definition). When NULL:
  - Conflict resolution uses `ON CONFLICT (coffee_id, weight_g, pack_count, grind)` 
  - When NOT NULL: Conflict resolution uses `ON CONFLICT (coffee_id, platform_variant_id)`
  - If `platform_variant_id` arrives later for a variant that was created without it, the function will attach it via `coalesce(variants.platform_variant_id, excluded.platform_variant_id)`
  - **Note:** TypeScript types in `supabase.ts` incorrectly show this as required - types need regeneration to reflect `p_platform_variant_id?: string | null`

### 5.4 Integration Requirements

**Supabase Integration:**
- Use RPC functions for data operations:
  - `rpc_scrape_run_start` - Start scrape run (takes `p_source_id` referencing `product_sources.id`, not roaster_id)
  - `rpc_scrape_run_finish` - Finish scrape run (takes `p_run_id`, `p_stats`, `p_status`)
  - `rpc_record_artifact` - Store HTML artifacts (Epic 2) - takes `p_run_id` (stored as `scrape_run_id` column)
  - `rpc_upsert_coffee` - Upsert coffee records (Epic 4)
  - `rpc_upsert_variant` - Upsert variant records (Epic 4)
  - `rpc_upsert_coffee_image` - Upsert coffee images (Epic 4)
  - `rpc_insert_price` - Insert price history records (Epic 4)
  - `rpc_upsert_coffee_flavor_note` - Associate flavor notes (Epic 4)
  - `rpc_upsert_roaster` - Upsert roaster records
  - `rpc_upsert_flavor_note` - Upsert flavor note definitions (required before associating with coffee)
  - `cleanup_expired_llm_cache` - Clean up expired LLM cache entries
- Handle errors and retries
- Track run status in `scrape_runs` table
- Store artifacts using `rpc_record_artifact` function

**Critical Schema Understanding (Verified against `supabase.ts`):**
- **product_sources table**: Links roasters to scraping endpoints (base_url, products_endpoint). Runs are started with `p_source_id` referencing `product_sources.id`, not directly to roasters.
- **scrape_runs.source_id**: Foreign key to `product_sources.id` (not directly to roasters) - Type: `string | null` (nullable)
- **scrape_artifacts.scrape_run_id**: Column name is `scrape_run_id` (not `run_id`) - references `scrape_runs.id` - Type: `string | null` (nullable)
- **scrape_artifacts.artifact_data**: JSON field storing `p_saved_json` from `rpc_record_artifact` - Type: `Json | null` (nullable)
- **scrape_artifacts.validation_warnings**: Separate JSON field for non-blocking data quality warnings - Type: `Json | null` (nullable)
- **scrape_artifacts.validation_errors**: JSON field for blocking validation errors - Type: `Json | null` (nullable)
- **scrape_artifacts.validation_status**: Validation status string - Type: `string | null` (nullable)
- **scrape_runs.status**: Enum values are `ok`, `partial`, `fail` - Type: `run_status_enum | null` (nullable)
- **scrape_runs.run_type**: Enum values are `full_cadence`, `price_cadence`, `manual`, `single_roaster` - Type: `run_type_enum | null` (nullable)
- **scrape_runs.stats_json**: Run statistics JSON - Type: `Json` (non-nullable, required)
- **scrape_runs.started_at**: Run start timestamp - Type: `string` (non-nullable, required)
- **scrape_runs.finished_at**: Run finish timestamp - Type: `string | null` (nullable)
- **enrichments table**: Stores LLM extraction results - All fields non-nullable except `created_at: string | null`
  - `artifact_id: string` (required)
  - `enrichment_id: string` (required)
  - `field: string` (required)
  - `llm_result: Json` (required)
  - `confidence_score: number` (required)
  - `applied: boolean` (required)

**Note on `is_coffee` Field:**
- The `is_coffee` field exists in the `coffees` table but is not currently in the `rpc_upsert_coffee` function signature
- Classification results must be stored via direct table update after coffee creation, or the RPC function should be enhanced to accept `p_is_coffee` parameter
- This is a known limitation that may require RPC function enhancement or direct table update

**DeepSeek LLM Integration:**
- API key from environment variable
- Prompt engineering for extraction accuracy
- Response caching in `llm_cache` table
- Error handling and retries

**Crawl4ai Integration:**
- Fetch HTML pages (only for `is_coffee = true` products)
- Handle rate limiting
- Upload HTML content to Supabase Storage bucket
- Store Supabase Storage URL in database via `rpc_record_artifact`
- Retry on failures

**Supabase Storage Integration:**
- Client: Supabase Python client (`supabase-py`) - already installed and configured
- Authentication: Uses existing Supabase client (service role key)
- Bucket: Environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
- Upload: HTML content uploaded via `supabase.storage.from_(bucket_name).upload(path, file_content)`
- Path Format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- URL Retrieval: Get public URL via `supabase.storage.from_(bucket_name).get_public_url(path)`
- Storage URL stored in database `scrape_artifacts.artifact_data` JSON field
- Retention: 1-month retention handled via Supabase Storage lifecycle policies or scheduled cleanup job
- Error handling: Retry on transient failures (3 attempts, exponential backoff)
- Fallback: Log error and continue (don't fail entire run)
- **Benefits:** No additional dependencies, uses existing Supabase connection, integrated with Supabase platform

**ImageKit Integration:**
- API credentials from environment variables (`IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`)
- Upload images to ImageKit CDN during full cadence runs
- URL-based deduplication: Check existing `imagekit_url` before uploading
- Fallback to original URL if upload fails
- Retry logic with exponential backoff (3 attempts)
- Skip image processing entirely for price-only runs

**Slack Integration:**
- Webhook URL from environment variable
- Send alerts for critical errors
- Format messages with context

---

## 6. Non-Functional Requirements

### 6.1 Performance

- **Full Cadence:** Complete in <24 hours for 120-150 roasters
- **Price Cadence:** Complete in <2 hours for all roasters
- **API Response Time:** <5 seconds per product discovery
- **HTML Fetch Time:** <10 seconds per page
- **LLM Extraction Time:** <30 seconds per product

### 6.2 Scalability

- Support 120-150 roasters initially
- Designed to scale to 200+ roasters without major refactoring
- Concurrent processing configurable per platform
- Database queries optimized with indexes

### 6.3 Reliability

- **Error Rate:** <5% per scraping run
- **Uptime:** 99%+ (excluding scheduled maintenance)
- **Data Accuracy:** 95%+ for P0 fields
- **Retry Logic:** 3 attempts with exponential backoff

### 6.4 Security

- API keys stored in environment variables (not in code)
- No authentication required (public APIs only)
- HTML artifacts stored in Supabase Storage (private bucket), Storage URLs in database
- Database access via Supabase service role key

### 6.5 Maintainability

- Modular code structure
- Comprehensive error logging
- Configuration-driven (easy to update)
- Documentation for all components
- Unit tests for critical functions

### 6.6 Cost

- **LLM Costs:** <$0.01 per product (with caching)
- **Infrastructure:** Minimal (Python script + Supabase)
- **Storage:** HTML artifacts stored in Supabase Storage, retained for 1 month via Supabase Storage lifecycle policies

---

## 7. User Experience Requirements

### 7.1 Streamlit Dashboard

**Overview Page:**
- Key metrics cards (roasters, products, runs)
- Quick action buttons (trigger runs)
- Recent runs table
- System status indicators

**Runs Page:**
- Filterable run history table
- Expandable run details
- Statistics and metrics
- Error/warning summaries

**Roasters Page:**
- Roaster list with status
- Configuration editing
- Manual run triggers
- Product counts

**Errors Page:**
- Error log with filters
- Error details and context
- Retry functionality
- Error grouping by type

**Warnings Page:**
- Warning log with filters
- Data quality warnings
- Extraction confidence warnings
- Missing data warnings

**Logs Page:**
- Real-time log viewer
- Filter by level, roaster, run
- Search functionality
- Export capability

### 7.2 Manual Correction Workflow

1. User navigates to roaster/product in dashboard
2. User clicks "Edit" button
3. Form displays current values
4. User modifies fields
5. User clicks "Save"
6. Changes saved to database
7. Success message displayed
8. Changes persist across scraping runs

---

## 8. Constraints & Assumptions

### 8.1 Constraints

- **Public APIs Only:** No authentication-required APIs
- **Rate Limits:** Must respect platform rate limits
- **HTML Availability:** Product pages must be publicly accessible
- **LLM Costs:** Must keep costs reasonable (<$0.01 per product)
- **Storage:** HTML artifacts stored in Supabase Storage, retained for 1 month via Supabase Storage lifecycle policies
- **Platform Support:** Shopify and WooCommerce only (v4)

### 8.2 Assumptions

- Roasters use standard Shopify/WooCommerce product structures
- Product pages are publicly accessible (no login required)
- HTML structure is relatively consistent across roasters
- LLM extraction accuracy improves with prompt engineering
- Database schema is stable (no major changes during v4)
- Supabase RPC functions handle concurrency correctly
- **Roaster websites sell both coffee products and non-coffee items (merchandise, gift hampers, accessories)** - system must filter these out
- **LLM classification can accurately distinguish coffee from non-coffee products** (98%+ accuracy expected)

### 8.3 Risks & Mitigations

**Risk 1: LLM Extraction Accuracy**
- **Mitigation:** Start with P0 fields only, iterate on prompts, use caching

**Risk 2: Platform API Changes**
- **Mitigation:** Version adapters, monitor for breaking changes, test regularly

**Risk 3: Rate Limiting Issues**
- **Mitigation:** Implement delays, respect robots.txt, monitor rate limits

**Risk 4: HTML Structure Variations**
- **Mitigation:** Robust HTML parsing, LLM extraction for edge cases, manual corrections

**Risk 5: Cost Overruns**
- **Mitigation:** LLM caching, batch processing, monitor costs closely

**Risk 6: Incorrect Coffee Classification**
- **Mitigation:** LLM prompt engineering, manual override in dashboard, track classification accuracy metrics

---

## 9. Success Metrics & KPIs

### 9.1 Technical Metrics

- **Data Accuracy:** 95%+ for P0 fields
- **Coffee Classification Accuracy:** 98%+ (coffee products correctly identified)
- **Non-Coffee Filter Rate:** Track percentage of products filtered out as non-coffee
- **Error Rate:** <5% per scraping run
- **Performance:** Full cadence <24 hours
- **Coverage:** 100% of active roasters processed
- **LLM Cost:** <$0.01 per product

### 9.2 Business Metrics

- **Time Saved:** Eliminate manual data entry (estimate: 40+ hours/month)
- **Data Freshness:** Weekly price updates, monthly full updates
- **Roaster Coverage:** 120-150 roasters supported
- **Product Coverage:** 100% of coffee products discovered and tracked
- **Filtering Accuracy:** Non-coffee products correctly excluded (gift hampers, merchandise, accessories)

### 9.3 Operational Metrics

- **Dashboard Usage:** Operations team uses dashboard daily
- **Manual Corrections:** <10% of products require manual correction
- **Error Resolution:** Critical errors resolved within 24 hours
- **System Uptime:** 99%+ availability

---

## 10. Implementation Phases

### Phase 1: Foundation (Weeks 1-2)
**Goal:** Build core adapters and database integration

**Deliverables:**
- Platform adapters (Shopify, WooCommerce)
- Database integration (Supabase RPC calls)
- Basic error handling and logging
- Data normalizers (weight, grind, price)

**Success Criteria:**
- Can discover products from APIs
- Can store data in database
- Basic error handling works

### Phase 2: HTML Verification (Weeks 2-3)
**Goal:** Add HTML scraping and verification

**Deliverables:**
- Crawl4ai integration
- HTML page fetching
- Product availability verification
- Artifact storage

**Success Criteria:**
- HTML scraping works
- Product verification functional
- Artifacts stored correctly

### Phase 3: LLM Extraction (Weeks 3-4)
**Goal:** Extract unstructured data using DeepSeek

**Deliverables:**
- DeepSeek LLM integration
- Extraction prompts
- LLM caching
- Enrichment storage

**Success Criteria:**
- LLM extraction works
- Caching reduces costs
- Enrichments stored

### Phase 4: Data Pipeline (Weeks 4-5)
**Goal:** Complete data processing pipeline

**Deliverables:**
- Unit conversion utilities
- Enum mapping functions
- Data validation layer
- Complete RPC function calls

**Success Criteria:**
- Full data pipeline operational
- Data normalized and validated

### Phase 5: Orchestration (Weeks 5-6)
**Goal:** Build main orchestration system

**Deliverables:**
- Scraping orchestrator
- APScheduler integration
- Roaster queue manager
- Concurrency control

**Success Criteria:**
- Orchestrator functional
- Scheduler running
- Can process multiple roasters

### Phase 6: Monitoring (Weeks 6-7)
**Goal:** Build Streamlit dashboard

**Deliverables:**
- Streamlit app structure
- Overview metrics
- Runs history view
- Error/warning loggers
- Manual trigger functionality

**Success Criteria:**
- Dashboard operational
- Monitoring and alerts working

### Phase 7: Testing & Optimization (Weeks 7-8)
**Goal:** Test and optimize system

**Deliverables:**
- Test with sample roasters (5-10)
- Optimize LLM extraction
- Fine-tune error handling
- Performance testing (120-150 roasters)
- Documentation completion

**Success Criteria:**
- System tested and optimized
- Ready for production

---

## 11. Dependencies & Prerequisites

### 11.1 External Dependencies

- **Supabase:** Database and RPC functions (already set up)
- **DeepSeek API:** LLM provider (API key required)
- **Crawl4ai:** HTML scraping library (Python package)
- **Slack:** Webhook URL for notifications (optional)

### 11.2 Internal Dependencies

- **Database Schema:** Must be complete and migrated
- **RPC Functions:** Must be created in Supabase
- **Configuration:** YAML config file with roaster settings
- **Environment Variables:** API keys and credentials

### 11.3 Prerequisites

- Python 3.11+ installed
- Supabase project set up
- Database migrations applied
- RPC functions created
- Sample roaster data for testing

---

## 12. Open Questions & Decisions Needed

### 12.1 Technical Decisions

1. **LLM Provider:** ✅ **DECIDED** - DeepSeek (from technical specs)
2. **HTML Scraping:** ✅ **DECIDED** - Crawl4ai (from technical specs)
3. **Scheduler:** ✅ **DECIDED** - APScheduler (from technical specs)
4. **Error Notification:** ✅ **DECIDED** - Slack webhook (from technical specs)
5. **Artifact Storage:** ✅ **DECIDED** - Supabase Storage for HTML artifacts (store Storage URLs in database), 1-month retention via Supabase Storage lifecycle policies

### 12.2 Product Decisions

1. **Manual Correction Audit Trail:** ✅ **REQUIRED** - Always track manual corrections in `coffees.notes_raw` JSON field with format: `{"manual_correction": {"timestamp": "ISO8601", "user": "user_id", "changes": {"field": "old_value -> new_value"}}}`
2. **Warning vs Error Separation:** ✅ **RESOLVED** - Schema already has separate fields: `validation_errors` (JSON) for blocking issues and `validation_warnings` (JSON) for non-blocking data quality issues, plus `validation_status` enum (`valid`, `invalid`, `pending_review`, `warning`)
3. **Run Type Tracking:** ✅ **RESOLVED** - Schema already has `run_type` enum (`full_cadence`, `price_cadence`, `manual`, `single_roaster`) in `scrape_runs` table
4. **product_sources Table:** ✅ **CONFIRMED** - Critical table exists linking roasters to scraping endpoints. Runs must use `p_source_id` referencing `product_sources.id`, not directly to roasters.

### 12.3 Business Decisions

1. **Cost Budget:** What is the monthly budget for LLM costs? (TBD)
2. **Error SLA:** What is the acceptable error resolution time? (Recommend: 24 hours)
3. **Data Retention:** ✅ **CONFIRMED** - 1-month HTML artifact retention via Supabase Storage lifecycle policies

---

## 13. Appendix

### 13.1 Related Documents

- **Technical Specifications:** `docs/sprint-artifacts/technical-specifications.md`
- **Scraping System Analysis:** `docs/sprint-artifacts/scraping-system-analysis.md`
- **API Structure Analysis:** `docs/sprint-artifacts/api-structure-analysis.md`
- **Database Schema Review:** `docs/sprint-artifacts/database-schema-review.md`
- **Fresh Start Assessment:** `docs/sprint-artifacts/fresh-start-assessment.md`

### 13.2 Glossary

- **P0 Fields:** Critical fields that must be extracted (name, price, variants, status, is_coffee)
- **P1 Fields:** Important fields that should be extracted (roast level, process, tags)
- **P2 Fields:** Optional fields that are nice to have (sensory params, brew methods)
- **Full Cadence:** Monthly run that processes all products and extracts all data
- **Price Cadence:** Weekly run that only checks prices for existing products
- **Artifact:** HTML page content stored in Supabase Storage for verification and LLM extraction (Storage URL stored in database)
- **Enrichment:** LLM-extracted data stored in `enrichments` table
- **is_coffee:** Boolean field indicating whether product is coffee (true) or non-coffee merchandise/accessories (false)
- **Product Filtering:** Process of classifying and excluding non-coffee products (gift hampers, merchandise, equipment) from the coffee directory

### 13.3 Epic Breakdown Summary

1. **Epic 1: Foundation** - Platform adapters, database integration, normalizers
2. **Epic 2: HTML Verification** - Crawl4ai integration, HTML scraping, verification
3. **Epic 3: LLM Extraction** - DeepSeek integration, extraction prompts, caching
4. **Epic 4: Data Pipeline** - Validation, normalization, RPC calls, variants
5. **Epic 5: Orchestration** - Orchestrator, scheduler, queue manager, concurrency
6. **Epic 6: Monitoring** - Streamlit dashboard, metrics, error tracking, manual corrections
7. **Epic 7: Image Handling** - ImageKit CDN upload, URL-based deduplication, price-only skip

---

## Document Status

**Status:** ✅ **Complete - Ready for Architecture Review**

**Next Steps:**
1. Review PRD with stakeholders
2. Proceed to Architecture workflow
3. Create epics and stories after architecture approval
4. Begin implementation planning

**Approvals Needed:**
- [ ] Product Owner approval
- [ ] Technical Lead approval
- [ ] Architecture review

---

**Document Version History:**
- v1.0 (2024-12-19): Initial PRD created from technical specifications
- v1.1 (2024-12-19): Updated based on party mode review decisions:
  - Classification moved to before HTML fetching (using API data)
  - HTML artifacts storage changed from database JSON to Supabase Storage
  - Price cadence behavior clarified (only updates existing products)
  - Manual correction audit trail made required (not optional)

