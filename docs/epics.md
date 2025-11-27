# ICB Scraping System v4 - Epic Breakdown

**Author:** GT
**Date:** 2024-12-19
**Project Level:** Greenfield
**Target Scale:** 120-150 roasters initially, scaling to 200+

---

## Overview

This document provides the complete epic and story breakdown for ICB Scraping System v4, decomposing the requirements from the [PRD](./prd.md) into implementable stories.

**Living Document Notice:** This is the initial version. It will be updated after UX Design and Architecture workflows add interaction and technical details to stories.

---

## Functional Requirements Inventory

The PRD defines capabilities organized into 6 epics. Below is the complete inventory of functional requirements:

**FR1: Platform Product Discovery**
- Discover products from Shopify roasters via `/products.json` endpoint
- Discover products from WooCommerce roasters via `/wp-json/wc/v3/products` endpoint
- Handle pagination for large product catalogs
- Extract product metadata (ID, name, handle, description, variants, images)

**FR2: Database Integration**
- Store scraped data using Supabase RPC functions
- Manage scraping runs (start/finish with status tracking)
- Upsert coffee records, variants, images, prices
- Store HTML artifacts with metadata
- Handle data validation and error tracking

**FR3: HTML Page Fetching**
- Fetch HTML pages for products using Crawl4ai
- Store HTML artifacts locally and in database
- Handle retries and rate limiting
- Track HTTP status and response metadata

**FR4: Product Availability Verification**
- Verify product availability from HTML content
- Detect sold out/unavailable indicators
- Update product status based on verification
- Assign confidence scores to verification results

**FR5: Coffee Product Classification**
- Classify products as coffee vs non-coffee using LLM
- Filter out non-coffee products (merchandise, gift hampers, accessories)
- Store classification results in database
- Track filtering statistics

**FR6: LLM-Based Data Extraction**
- Extract P0 fields (roast level, process, bean species) using DeepSeek LLM
- Extract P1/P2 fields (flavor notes, regions, sensory params)
- Cache LLM responses to reduce costs
- Store enrichments in database with confidence scores

**FR7: Data Normalization**
- Normalize weights to grams (handle kg, oz, lb)
- Normalize grind types to enum values
- Normalize prices to INR (handle Shopify strings, WooCommerce paise)
- Handle edge cases and validation errors

**FR8: Automated Scheduling**
- Run monthly full cadence (1st of month at 2 AM)
- Run weekly price cadence (Monday at 3 AM)
- Process all active roasters automatically
- Track run status and statistics

**FR9: Manual Run Triggering**
- Trigger runs for specific roasters on demand
- Execute runs immediately via dashboard
- Track manual runs separately

**FR10: Monitoring Dashboard**
- Display system overview metrics
- Show run history with filters
- Display error and warning logs
- Enable manual data correction

**FR11: Error Tracking & Alerts**
- Log errors and warnings in database
- Send Slack alerts for critical errors
- Track validation status and issues
- Provide error context and traceback

**FR12: Manual Data Correction**
- Edit coffee and variant fields via dashboard
- Save corrections to database
- Persist changes across scraping runs
- Track manual corrections (REQUIRED audit trail in `coffees.notes_raw`)

---

## FR Coverage Map

**Epic 1: Foundation** - Covers FR1, FR2 (platform adapters, database integration)
**Epic 2: HTML Verification & Classification** - Covers FR3, FR4, FR5 (HTML fetching, verification, classification)
**Epic 3: LLM Extraction** - Covers FR6 (LLM-based data extraction)
**Epic 4: Data Normalization** - Covers FR7 (weight, grind, price normalization)
**Epic 5: Orchestration & Scheduling** - Covers FR8, FR9 (automated scheduling, manual triggers)
**Epic 6: Monitoring & Operations** - Covers FR10, FR11, FR12 (dashboard, error tracking, manual corrections)
**Epic 7: Image Handling** - Covers image upload to ImageKit CDN with deduplication

---

## Epic 1: Foundation - Project Setup & Platform Adapters

**Goal:** Establish project foundation and enable product discovery from Shopify and WooCommerce platforms. This epic delivers the core infrastructure and platform adapters that enable automated product discovery, eliminating manual product tracking.

**User Value:** After this epic, the system can automatically discover products from roaster websites, eliminating the need to manually track product additions and removals.

**FRs Covered:** FR1 (Platform Product Discovery), FR2 (Database Integration - partial)

### Story 1.1: Project Setup & Infrastructure

As a **developer**,  
I want **a properly structured Python project with dependencies and configuration**,  
So that **all subsequent development can proceed efficiently**.

**Acceptance Criteria:**

**Given** a greenfield project directory  
**When** I initialize the project  
**Then** the following structure is created:
- `src/` directory with subdirectories: `adapters/`, `extractors/`, `scrapers/`, `database/`, `scheduler/`, `orchestrator/`, `notifications/`, `utils/`
- `dashboard/` directory with `pages/` and `components/` subdirectories
- `storage/artifacts/` directory for HTML storage
- `config/` directory with `config.yaml` and `.env.example`
- `tests/` directory with `unit/`, `integration/`, and `fixtures/` subdirectories
- `scripts/` directory for utility scripts
- `requirements.txt` with core dependencies: supabase>=2.0.0, crawl4ai>=0.3.0, apscheduler>=4.0.0, streamlit>=1.28.0, requests>=2.31.0, beautifulsoup4>=4.12.0, python-dotenv>=1.0.0, pyyaml>=6.0.0
- `pyproject.toml` with Python 3.11+ configuration
- `.gitignore` excluding venv, `.env`, `__pycache__`, `*.pyc`, `storage/artifacts/*`
- `README.md` with setup instructions

**And** virtual environment can be created with `python3.11 -m venv venv`  
**And** dependencies install successfully with `pip install -r requirements.txt`  
**And** Crawl4ai browser dependencies install via `crawl4ai-setup`  
**And** environment variables template (`.env.example`) includes: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `DEEPSEEK_API_KEY`, `SLACK_WEBHOOK_URL` (optional), `LOG_LEVEL` (optional)

**Prerequisites:** None (first story)

**Technical Notes:**
- Use Python 3.11+ for native async/await support
- Follow project structure from Architecture document
- Ensure all `__init__.py` files are created for proper package structure
- Configure logging in `src/utils/logging.py` with structured JSON format

---

### Story 1.2: Base Adapter Interface

As a **developer**,  
I want **a base adapter interface that defines common platform adapter methods**,  
So that **all platform adapters follow a consistent interface**.

**Acceptance Criteria:**

**Given** the project structure is set up  
**When** I create the base adapter  
**Then** `src/adapters/base.py` contains:
- Abstract base class `BaseAdapter` using `abc.ABC`
- Abstract method `discover_products(base_url: str, products_endpoint: str) -> List[Product]` that returns list of Product dataclasses
- Abstract method `get_product_html_url(product: Product, base_url: str) -> str` that constructs product page URL
- Abstract method `normalize_variant(variant_data: Dict) -> Dict` that normalizes platform-specific variant data
- Product dataclass defined with fields: `platform_product_id`, `name`, `handle`, `description`, `variants`, `images`, `url`
- Proper type hints using `typing` module
- Docstrings for all methods explaining purpose and return types

**And** the base adapter can be imported: `from src.adapters.base import BaseAdapter`  
**And** attempting to instantiate `BaseAdapter()` directly raises `TypeError`  
**And** subclasses must implement all abstract methods or raise `TypeError`

**Prerequisites:** Story 1.1

**Technical Notes:**
- Use Python's `abc` module for abstract base classes
- Define Product dataclass using `@dataclass` decorator
- Import types: `List`, `Dict`, `Optional` from `typing`
- Follow naming conventions: classes `PascalCase`, methods `snake_case`

---

### Story 1.3: Shopify Adapter Implementation

As a **data team member**,  
I want **the system to automatically discover all products from Shopify roasters**,  
So that **I don't have to manually track product additions/removals**.

**Acceptance Criteria:**

**Given** a Shopify roaster with `base_url` and `products_endpoint = "/products.json"`  
**When** the Shopify adapter discovers products  
**Then** it:
- Makes HTTP GET request to `{base_url}/products.json`
- Handles pagination automatically (Shopify limits to 250 products per page, uses `page` query parameter)
- Extracts all products from all pages until no more products returned
- Parses JSON response and extracts: `id`, `title`, `handle`, `body_html`, `variants`, `images`
- Maps Shopify `id` to `platform_product_id` (as string)
- Maps Shopify `title` to `name`
- Maps Shopify `handle` to `handle`
- Maps Shopify `body_html` to `description` (preserve HTML)
- Maps Shopify `variants` array to `variants` list (preserve raw variant data)
- Maps Shopify `images` array to `images` list (extract `src` URLs)
- Returns list of `Product` dataclass instances
- Handles HTTP errors (404, 500, etc.) with retry logic (3 attempts, exponential backoff)
- Respects rate limits (2 requests/second max)
- Logs discovery progress (products found per page, total products)

**And** for products with >250 variants, all variants are included  
**And** empty product lists return empty list (not error)  
**And** network timeouts retry up to 3 times with exponential backoff (1s, 2s, 4s delays)  
**And** invalid JSON responses log error and raise `AdapterError` exception

**Prerequisites:** Story 1.2

**Technical Notes:**
- Implement `ShopifyAdapter(BaseAdapter)` in `src/adapters/shopify.py`
- Use `requests` library for HTTP calls (synchronous for now, async in later story)
- Handle pagination: `?page=1`, `?page=2`, etc. until response is empty or has <250 products
- Create custom exception `AdapterError` in `src/utils/errors.py`
- Use structured logging: `logger.info("Products discovered", extra={"roaster_id": roaster_id, "product_count": len(products)})`
- Test with sample Shopify JSON from `samples/shopify/` directory

---

### Story 1.4: WooCommerce Adapter Implementation

As a **data team member**,  
I want **the system to automatically discover all products from WooCommerce roasters**,  
So that **I can support WooCommerce-based roasters**.

**Acceptance Criteria:**

**Given** a WooCommerce roaster with `base_url` and `products_endpoint = "/wp-json/wc/v3/products"`  
**When** the WooCommerce adapter discovers products  
**Then** it:
- Makes HTTP GET request to `{base_url}/wp-json/wc/v3/products`
- Handles pagination automatically (WooCommerce uses `page` query parameter, default 10 per page, increase to 100 via `per_page=100`)
- Extracts all products from all pages until empty array returned
- For each product, checks if `type == "variable"`:
  - If variable: Makes additional request to `/wp-json/wc/v3/products/{id}/variations` to fetch all variations
  - Merges variation data into product variants array
- Parses JSON response and extracts: `id`, `name`, `slug`, `description`, `variations` (or `variants`), `images`
- Maps WooCommerce `id` to `platform_product_id` (as string)
- Maps WooCommerce `name` to `name`
- Maps WooCommerce `slug` to `handle`
- Maps WooCommerce `description` to `description` (preserve HTML)
- Maps WooCommerce `variations` array to `variants` list (include variation `id`, `price`, `attributes`)
- Maps WooCommerce `images` array to `images` list (extract `src` URLs from image objects)
- Converts prices from paise to INR: `price_inr = float(price) / 100.0` (WooCommerce stores prices in paise)
- Returns list of `Product` dataclass instances
- Handles HTTP errors with retry logic (3 attempts, exponential backoff)
- Respects rate limits (1 request/second max for WooCommerce)
- Logs discovery progress

**And** variable products include all variations in variants list  
**And** prices are correctly converted from paise to INR  
**And** empty product lists return empty list  
**And** network timeouts retry up to 3 times  
**And** invalid JSON responses log error and raise `AdapterError`

**Prerequisites:** Story 1.2

**Technical Notes:**
- Implement `WooCommerceAdapter(BaseAdapter)` in `src/adapters/woocommerce.py`
- Handle variable products: Check `type` field, if "variable", fetch variations endpoint
- Price conversion: WooCommerce API returns prices in paise (smallest currency unit), divide by 100
- Use `per_page=100` parameter to minimize API calls
- Test with sample WooCommerce JSON from `samples/woocommerce/` directory
- Handle both simple and variable product types

---

### Story 1.5: Supabase Database Client

As a **system administrator**,  
I want **a singleton Supabase client that manages database connections**,  
So that **all database operations use a single, properly configured connection**.

**Acceptance Criteria:**

**Given** environment variables `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are set  
**When** the Supabase client is initialized  
**Then** `src/database/supabase_client.py` contains:
- Singleton pattern implementation (only one instance created)
- `get_client()` function that returns Supabase client instance
- Client created using `create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)` from `supabase` library
- Environment variables loaded from `.env` file using `python-dotenv`
- Error handling if environment variables missing (raises `DatabaseError` with clear message)
- Client instance cached after first creation (subsequent calls return same instance)
- Proper logging when client initialized

**And** importing `from src.database.supabase_client import get_client` works  
**And** calling `get_client()` multiple times returns the same instance  
**And** missing environment variables raise `DatabaseError` with message: "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY"  
**And** invalid credentials raise `DatabaseError` with connection error details

**Prerequisites:** Story 1.1

**Technical Notes:**
- Use singleton pattern: module-level variable `_client = None`, check if None before creating
- Load `.env` file in `__init__` or via `load_dotenv()` call
- Create custom exception `DatabaseError` in `src/utils/errors.py`
- Use `supabase-py` library: `from supabase import create_client`
- Test connection on initialization (optional health check)

---

### Story 1.6: RPC Function Wrappers - Run Management

As a **system administrator**,  
I want **RPC function wrappers for run management operations**,  
So that **scraping runs can be started and finished with proper status tracking**.

**Acceptance Criteria:**

**Given** Supabase client is configured  
**When** I use the RPC wrappers for run management  
**Then** `src/database/rpc_calls.py` contains:

**Function: `start_scrape_run(source_id: str) -> str`**
- Calls `rpc_scrape_run_start(p_source_id=source_id)` where `source_id` references `product_sources.id`
- Returns `run_id` (UUID string) from response
- Handles errors: raises `DatabaseError` if RPC call fails
- Logs run start with context: `{"source_id": source_id, "run_id": run_id}`

**Function: `finish_scrape_run(run_id: str, stats: Dict, status: str) -> None`**
- Calls `rpc_scrape_run_finish(p_run_id=run_id, p_stats=stats, p_status=status)`
- Validates `status` is one of: `"ok"`, `"partial"`, `"fail"` (raises `ValueError` if invalid)
- Validates `stats` is a dictionary (raises `TypeError` if not)
- Handles errors: raises `DatabaseError` if RPC call fails
- Logs run completion with context: `{"run_id": run_id, "status": status, "stats": stats}`

**And** both functions use `get_client()` from `supabase_client`  
**And** RPC calls use `.rpc()` method: `client.rpc("function_name", {"param": value})`  
**And** errors include context (run_id, source_id) in exception messages  
**And** return values are properly typed (return type hints)

**Prerequisites:** Story 1.5

**Technical Notes:**
- RPC function signature: `rpc_scrape_run_start(p_source_id)` takes `product_sources.id`, not roaster_id directly
- Response format: Supabase RPC returns data array, extract first element for run_id
- Status enum values: `"ok"` (success), `"partial"` (completed with some issues), `"fail"` (failed)
- Stats format: JSON object with keys like `{"products_found": 50, "products_processed": 48, "errors": 2}`
- Use type hints: `-> str` for run_id return, `-> None` for finish

---

### Story 1.7: RPC Function Wrappers - Data Operations

As a **system administrator**,  
I want **RPC function wrappers for coffee and variant data operations**,  
So that **scraped product data can be stored in the database**.

**Acceptance Criteria:**

**Given** Supabase client is configured  
**When** I use the RPC wrappers for data operations  
**Then** `src/database/rpc_calls.py` contains:

**Function: `upsert_coffee(coffee_data: Dict) -> str`**
- Calls `rpc_upsert_coffee(**coffee_data)` with all required and optional parameters
- Required parameters: `p_roaster_id`, `p_platform_product_id`, `p_name`, `p_slug`, `p_description_md`, `p_direct_buy_url`, `p_bean_species`, `p_process`, `p_roast_level`, `p_process_raw`, `p_roast_level_raw`, `p_roast_style_raw`
- Optional parameters: `p_status`, `p_is_limited`, `p_decaf`, `p_vendor_sku`, `p_tags`, `p_varieties`, `p_region`, `p_country`, `p_altitude`, `p_acidity`, `p_body`, `p_flavors`, `p_default_grind`, `p_description_cleaned`, `p_title_cleaned`, `p_content_hash`, `p_raw_hash`, `p_source_raw`, `p_notes_raw`, `p_is_coffee`
- Returns `coffee_id` (UUID string) from response
- Handles errors: raises `DatabaseError` if RPC call fails
- **Note:** `p_is_coffee` parameter is now supported (see migration 002). If `NULL`, defaults to `true` on INSERT, keeps existing value on UPDATE.

**Function: `upsert_variant(variant_data: Dict) -> str`**
- Calls `rpc_upsert_variant(**variant_data)`
- Required parameters: `p_coffee_id`, `p_sku` (use empty string `""` if not available), `p_weight_g`
- Optional parameters: `p_platform_variant_id` (can be NULL), `p_grind`, `p_pack_count`, `p_compare_at_price`, `p_currency`, `p_in_stock`, `p_stock_qty`, `p_subscription_available`, `p_source_raw`
- **Conflict Resolution:** If `p_platform_variant_id` is NULL, uses `(coffee_id, weight_g, pack_count, grind)`; if NOT NULL, uses `(coffee_id, platform_variant_id)`
- Returns `variant_id` (UUID string) from response
- Handles errors: raises `DatabaseError` if RPC call fails

**Function: `upsert_coffee_image(image_data: Dict) -> str`**
- Calls `rpc_upsert_coffee_image(**image_data)`
- Required parameters: `p_coffee_id`, `p_image_url`, `p_alt_text` (optional, can be empty string)
- Optional parameters: `p_is_primary`, `p_sort_order`
- Returns `image_id` (UUID string) from response
- Handles errors: raises `DatabaseError` if RPC call fails

**Function: `insert_price(price_data: Dict) -> str`**
- Calls `rpc_insert_price(**price_data)`
- Required parameters: `p_variant_id`, `p_price`, `p_currency`
- Optional parameters: `p_compare_at_price`, `p_recorded_at`
- Returns `price_id` (UUID string) from response
- **Note:** This updates `variants.price_current` via database trigger/view automatically
- Handles errors: raises `DatabaseError` if RPC call fails

**And** all functions validate required parameters (raise `ValueError` if missing)  
**And** all functions use proper type hints  
**And** errors include context (coffee_id, variant_id) in exception messages  
**And** SKU field always provided (empty string if not available from platform)

**Prerequisites:** Story 1.5

**Technical Notes:**
- Platform variant ID handling: Can be NULL initially, attached later if arrives - function handles this via `coalesce()`
- Price storage: Prices stored separately via `rpc_insert_price`, `variants.price_current` updated via trigger
- SKU requirement: Field is non-nullable, always provide empty string `""` if platform doesn't have SKU
- `p_is_coffee` parameter: Now supported in RPC function (migration 002). Use this parameter to set coffee classification during upsert.
- Use `**kwargs` pattern for flexible parameter passing
- Reference Architecture document section 5.3 for complete RPC function signatures

---

### Story 1.8: RPC Function Wrappers - Artifact Storage

As a **system administrator**,  
I want **RPC function wrapper for artifact storage**,  
So that **HTML artifacts can be stored with proper metadata**.

**Acceptance Criteria:**

**Given** Supabase client is configured  
**When** I store an HTML artifact  
**Then** `src/database/rpc_calls.py` contains:

**Function: `record_artifact(artifact_data: Dict) -> str`**
- Calls `rpc_record_artifact(**artifact_data)`
- Required parameters: `p_body_len` (int), `p_http_status` (int), `p_run_id` (str, references `scrape_runs.id`), `p_url` (str)
- Optional parameters: `p_saved_html_path` (str, local file path), `p_saved_json` (Dict, stored as JSON in `artifact_data` column)
- Returns `artifact_id` (UUID string) from response
- **Critical:** Parameter is `p_run_id` but stored in `scrape_artifacts.scrape_run_id` column (not `run_id`)
- **Critical:** `p_saved_json` parameter stored as `artifact_data` JSON field in `scrape_artifacts` table
- Handles errors: raises `DatabaseError` if RPC call fails
- Logs artifact storage with context: `{"run_id": run_id, "url": url, "artifact_id": artifact_id}`

**And** function validates required parameters  
**And** `p_saved_json` is serialized to JSON before RPC call (if dict provided)  
**And** errors include context (run_id, url) in exception messages  
**And** return value is properly typed

**Prerequisites:** Story 1.5

**Technical Notes:**
- Column name mismatch: RPC parameter `p_run_id` maps to `scrape_artifacts.scrape_run_id` column (not `run_id`)
- JSON storage: `p_saved_json` Dict is stored in `scrape_artifacts.artifact_data` JSON column
- Artifact linking: Artifacts created before coffee records exist, link via URL matching or enrichments table
- Reference Architecture document section 5.3 for RPC function signature details

---

### Story 1.9: Data Normalizers - Weight Conversion

As a **data team member**,  
I want **weight data to be normalized to grams consistently**,  
So that **products can be compared and filtered accurately**.

**Acceptance Criteria:**

**Given** product weight data from platform APIs  
**When** I normalize the weight  
**Then** `src/extractors/normalizers.py` contains:

**Function: `normalize_weight(weight_value: Union[str, int, float], unit: str) -> int`**
- Converts weight to grams (integer)
- Handles units: `"g"`, `"kg"`, `"oz"`, `"lb"`, `"lbs"`, `"gram"`, `"grams"`, `"kilogram"`, `"kilograms"`, `"ounce"`, `"ounces"`, `"pound"`, `"pounds"`
- Conversion rates:
  - `kg` → grams: `value * 1000`
  - `oz` → grams: `value * 28.3495` (rounded to nearest integer)
  - `lb` → grams: `value * 453.592` (rounded to nearest integer)
  - `g` → grams: `value` (no conversion)
- Handles string inputs: `"250g"`, `"1.5kg"`, `"12 oz"` (extracts number and unit)
- Handles numeric inputs: `250, "g"` (separate value and unit)
- Returns integer grams (rounded)
- Raises `ValueError` if unit not recognized
- Raises `ValueError` if weight_value is negative or zero
- Logs warnings for unrecognized units (but doesn't fail)

**And** function handles edge cases: missing unit (assumes grams), whitespace in strings  
**And** function handles decimal values correctly (rounds to nearest integer)  
**And** function validates input types  
**And** function has proper type hints: `-> int`

**Prerequisites:** Story 1.1

**Technical Notes:**
- Use regex or string parsing to extract number and unit from strings like `"250g"`, `"1.5 kg"`
- Case-insensitive unit matching
- Round to nearest integer for non-gram units
- Create custom exception `NormalizationError` in `src/utils/errors.py` if needed
- Test with various formats: `"250g"`, `"1.5kg"`, `"12 oz"`, `250, "g"`, `1.5, "kg"`

---

### Story 1.10: Data Normalizers - Grind Mapping

As a **data team member**,  
I want **brewing method data (stored as grind at variant level) to be mapped to enum values consistently**,  
So that **products can be filtered and compared by grind/brewing method type**.

**Acceptance Criteria:**

**Given** brewing method/grind data from platform variant APIs  
**When** I normalize the grind value  
**Then** `src/extractors/normalizers.py` contains:

**Note:** Grind data is actually brewing method data stored at the variant level:
- **Shopify:** Stored in `variant.option2` field (e.g., `"Whole Beans"`, `"Espresso"`, `"Mokapot"`, `"Inverted Aeropress / Pourover"`)
- **WooCommerce:** Stored in `variant.attributes[]` array where `name == "Grind Size"` and `value` is kebab-case (e.g., `"aero-press"`, `"cold-brew"`, `"french-press"`, `"mocha-pot"`)
- **Multiple methods:** Some platforms combine multiple methods with "/" separator (e.g., `"Cold Brew / Channi / French Press"`) - normalize to first method or handle as list

**Function: `normalize_grind(grind_value: Optional[str]) -> Optional[str]`**
- Maps platform brewing method/grind values to `grind_enum` values
- Enum values: `"whole"`, `"filter"`, `"espresso"`, `"omni"`, `"other"`, `"turkish"`, `"moka"`, `"cold_brew"`, `"aeropress"`, `"channi"`, `"coffee filter"`, `"cold brew"`, `"french press"`, `"home espresso"`, `"commercial espresso"`, `"inverted aeropress"`, `"south indian filter"`, `"moka pot"`, `"pour over"`, `"syphon"`
- Handles multiple methods separated by "/": If input contains "/", split and take first method (e.g., `"Cold Brew / Channi / French Press"` → `"cold_brew"`, `"Inverted Aeropress / Pourover"` → `"aeropress"`)
- Handles Shopify format (title case, spaces):
  - `"Whole Beans"`, `"whole bean"`, `"whole-bean"`, `"wholebean"` → `"whole"`
  - `"Espresso"`, `"espresso"` → `"espresso"`
  - `"Mokapot"`, `"Moka Pot"`, `"moka pot"` → `"moka pot"`
  - `"Inverted Aeropress / Pourover"` → `"aeropress"` (take first method)
  - `"South Indian Filter"`, `"south indian filter"` → `"south indian filter"`
  - `"Chemex"` → `"pour over"` (Chemex is a pour over method)
  - `"Aeropress"`, `"aeropress"` → `"aeropress"`
  - `"Drip Machine"`, `"drip"` → `"filter"`
  - `"Cold Brew / Channi / French Press"` → `"cold_brew"` (take first method)
- Handles WooCommerce format (kebab-case):
  - `"aero-press"` → `"aeropress"`
  - `"cold-brew"` → `"cold_brew"`
  - `"espresso"` → `"espresso"`
  - `"french-press"` → `"french press"`
  - `"mocha-pot"` → `"moka pot"`
- Handles common variations:
  - `"filter"`, `"filter grind"`, `"drip"`, `"drip grind"` → `"filter"`
  - `"coffee filter"`, `"coffee filter grind"` → `"coffee filter"` (prefer when input contains "coffee filter")
  - `"home espresso"`, `"commercial espresso"` → `"espresso"` (all espresso variants map to single value)
  - `"omni"`, `"omni grind"`, `"universal"`, `"multi-purpose"` → `"omni"`
  - `"turkish"`, `"turkish grind"`, `"turksh"` (typo) → `"turkish"`
  - `"pour over"`, `"pour over grind"`, `"pourover"`, `"v60"`, `"chemex"` → `"pour over"`
  - `"syphon"`, `"syphon grind"`, `"siphon"`, `"vacuum"` → `"syphon"`
  - `"channi"`, `"channi grind"` → `"channi"`
  - `"other"`, `"custom"`, `"specialty"` → `"other"`
- Case-insensitive matching
- Handles `None` input: returns `None`
- Handles empty string: returns `None`
- Returns normalized enum value (string) or `None`
- Logs warnings for unrecognized grind values (but returns `None` instead of failing)

**And** function handles whitespace and punctuation variations  
**And** function has proper type hints: `-> Optional[str]`  
**And** function validates input is string or None  
**And** unrecognized values don't cause errors (graceful degradation)

**Prerequisites:** Story 1.1

**Technical Notes:**
- **Data Source:** Grind/brewing method data comes from variant-level fields:
  - Shopify: `variant.option2` (e.g., `"Whole Beans"`, `"Espresso"`, `"Mokapot"`)
  - WooCommerce: `variant.attributes[]` where `name == "Grind Size"` and `value` is kebab-case (e.g., `"aero-press"`, `"cold-brew"`)
- **Multiple Methods:** Some platforms combine methods with "/" separator:
  - Split by "/" and take first method (e.g., `"Cold Brew / Channi / French Press"` → normalize `"Cold Brew"` → `"cold_brew"`)
  - Log warning when multiple methods detected (for future enhancement to handle all methods)
- **Normalization Strategy:**
  - Use case-insensitive string matching with normalization (lowercase, strip whitespace)
  - Handle common variations: hyphens, spaces, different capitalizations
  - Convert kebab-case to appropriate format (e.g., `"aero-press"` → `"aeropress"`, `"cold-brew"` → `"cold_brew"`)
  - Handle title case from Shopify (e.g., `"Whole Beans"` → `"whole"`)
- **Mapping Rules:**
  - Reference `grind_enum` from database schema (see `docs/db/enums.md`)
  - Create mapping dictionary for common variations to exact enum values
  - **Important:** Map to exact enum values as they appear in the database (e.g., `"whole"` not `"whole_bean"`, `"turkish"` not `"turksh"`)
  - **Brewing Method Mapping:** Some brewing methods map to same grind (e.g., `"Chemex"` → `"pour over"`, `"Drip Machine"` → `"filter"`)
  - **Consolidation:** All espresso variants → `"espresso"`, all aeropress variants → `"aeropress"`, all moka variants → `"moka pot"`, all cold brew variants → `"cold_brew"`
- **Testing:** Test with actual sample data from `samples/shopify/` and `samples/woocommerce/` directories

---

### Story 1.11: Data Normalizers - Price Conversion

As a **data team member**,  
I want **prices to be normalized to INR consistently**,  
So that **price comparisons are accurate**.

**Acceptance Criteria:**

**Given** product price data from platform APIs  
**When** I normalize the price  
**Then** `src/extractors/normalizers.py` contains:

**Function: `normalize_price(price_value: Union[str, int, float], platform: str) -> float`**
- Converts price to INR (float)
- Handles Shopify: prices are strings like `"599.00"`, convert to float
- Handles WooCommerce: prices are in paise (integer), divide by 100 to get INR
- Platform parameter: `"shopify"` or `"woocommerce"`
- For Shopify: `float(price_value)` (handles string like `"599.00"`)
- For WooCommerce: `float(price_value) / 100.0` (converts paise to INR)
- Returns float (INR)
- Raises `ValueError` if price_value is negative
- Raises `ValueError` if platform not recognized
- Handles compare-at-price: same normalization logic
- Detects sale prices: if `compare_at_price > price`, product is on sale

**Function: `detect_sale_price(price: float, compare_at_price: Optional[float]) -> bool`**
- Returns `True` if `compare_at_price` exists and `compare_at_price > price`
- Returns `False` otherwise
- Handles `None` compare_at_price (returns `False`)

**And** function handles edge cases: zero prices (valid), very large prices  
**And** function validates input types  
**And** function has proper type hints: `-> float`  
**And** WooCommerce paise conversion is accurate (test with sample data)

**Prerequisites:** Story 1.1

**Technical Notes:**
- Shopify prices: String format like `"599.00"`, use `float()` conversion
- WooCommerce prices: Integer in paise, divide by 100 (e.g., `59900` paise = `599.00` INR)
- Test with sample data from `samples/shopify/` and `samples/woocommerce/` directories
- Handle decimal precision (2 decimal places for INR)

---

### Story 1.12: Error Handling Utilities

As a **developer**,  
I want **standard error handling utilities with retry logic and backoff strategies**,  
So that **all components handle errors consistently**.

**Acceptance Criteria:**

**Given** the project structure is set up  
**When** I create error handling utilities  
**Then** `src/utils/error_handler.py` contains:

**Function: `retry_with_backoff(func: Callable, max_attempts: int = 3, initial_delay: float = 1.0) -> Any`**
- Retries function call up to `max_attempts` times (default: 3)
- Exponential backoff delays: 1s, 2s, 4s (doubles each attempt)
- Handles exceptions: Retries on transient errors, raises on permanent errors
- Returns function result on success
- Raises exception after all retries exhausted
- Logs retry attempts: `{"attempt": attempt_num, "delay": delay, "error": error_message}`

**Function: `handle_network_error(error: Exception, context: Dict) -> Dict`**
- Handles network-related errors (ConnectionError, TimeoutError, etc.)
- Returns error dictionary: `{"type": "network_error", "message": str, "retryable": bool, "context": context}`
- Determines if error is retryable (transient vs permanent)
- Logs error with context: `{"error_type": "network_error", "context": context, "retryable": retryable}`

**Function: `handle_database_error(error: Exception, context: Dict) -> Dict`**
- Handles database-related errors (DatabaseError, connection failures, etc.)
- Returns error dictionary: `{"type": "database_error", "message": str, "retryable": bool, "context": context}`
- Determines if error is retryable
- Logs error with context

**Function: `handle_api_error(error: Exception, context: Dict) -> Dict`**
- Handles API-related errors (HTTP errors, rate limits, etc.)
- Returns error dictionary: `{"type": "api_error", "message": str, "retryable": bool, "status_code": int, "context": context}`
- Handles rate limit errors specially (longer backoff)
- Logs error with context

**And** all error handlers use structured logging with context  
**And** error handlers return error dicts (don't raise exceptions)  
**And** error handlers document error handling patterns in code comments  
**And** retry logic uses exponential backoff (1s, 2s, 4s delays)  
**And** error handlers are reusable across all components

**Prerequisites:** Story 1.1

**Technical Notes:**
- Create `src/utils/error_handler.py` with standard error handling utilities
- Use `asyncio.sleep()` for async backoff delays
- Error handlers return dicts for consistent error handling (don't raise exceptions)
- Structured logging: Include context (roaster_id, product_id, run_id) in all error logs
- Document error handling patterns in code comments
- Reference Architecture document for error handling patterns
- All components should use these utilities for consistent error handling

---

**Epic 1 Summary:**
- **Stories:** 12 stories covering project setup, platform adapters, database integration, data normalizers, and error handling utilities
- **FRs Covered:** FR1 (Platform Product Discovery), FR2 (Database Integration - partial)
- **User Value:** System can discover products from Shopify and WooCommerce platforms and store basic data
- **Prerequisites for Epic 2:** All foundation components must be complete

---

## Epic 2: HTML Verification & Coffee Classification

**Goal:** Fetch HTML pages for products, verify availability, and classify products as coffee vs non-coffee. This epic enables product verification and early filtering of non-coffee products, preventing expensive LLM processing of irrelevant items.

**User Value:** After this epic, the system can verify product availability and automatically filter out non-coffee products (merchandise, gift hampers, accessories), ensuring only coffee products proceed through expensive LLM extraction.

**FRs Covered:** FR3 (HTML Page Fetching), FR4 (Product Availability Verification), FR5 (Coffee Product Classification)

### Story 2.1: Crawl4ai Integration

As a **system administrator**,  
I want **Crawl4ai integration for fetching HTML pages**,  
So that **product pages can be scraped for verification and extraction**.

**Acceptance Criteria:**

**Given** Crawl4ai is installed and configured  
**When** I fetch an HTML page  
**Then** `src/scrapers/crawl4ai_client.py` contains:

**Class: `Crawl4aiClient`**
- Initializes `AsyncWebCrawler` from `crawl4ai` library
- Method: `async fetch_html(url: str) -> Dict` that:
  - Uses `AsyncWebCrawler` to fetch HTML content
  - Configures `BrowserConfig` with headless mode enabled
  - Configures `CrawlerRunConfig` with appropriate settings
  - Returns dictionary with keys: `html` (string), `markdown` (optional), `status_code` (int), `success` (bool), `error` (optional string)
  - Handles network errors: retries up to 3 times with exponential backoff (1s, 2s, 4s)
  - Handles timeouts: 30 second timeout per request
  - Respects rate limits: 1 request per second (configurable)
  - Logs fetch attempts with context: `{"url": url, "status_code": status_code, "success": success}`
- **Critical:** Only processes products where `is_coffee = true` (filtered in Story 2.3)
- Non-coffee products skip this step entirely

**And** class uses async/await pattern (`async def`)  
**And** errors are caught and returned in response dict (don't raise exceptions)  
**And** HTML content is returned as string  
**And** status codes are tracked (200, 404, 500, etc.)  
**And** failed requests are logged with error details  
**And** only coffee products (`is_coffee = true`) proceed to HTML fetching

**Prerequisites:** Story 1.1, Story 2.3 (classification must complete first)

**Technical Notes:**
- Use `crawl4ai.AsyncWebCrawler` for async HTML fetching
- Configure browser: `BrowserConfig(headless=True)` for server environments
- Use `CrawlerRunConfig` for crawl settings
- **Critical:** HTML fetching only happens for products where `is_coffee = true` (classification happens before HTML fetching)
- Handle both success and error cases gracefully
- Reference Architecture document for Crawl4ai integration details

---

### Story 2.2: HTML Artifact Storage - Supabase Storage

As a **system administrator**,  
I want **HTML artifacts to be stored in Supabase Storage**,  
So that **HTML content is available for verification and LLM extraction**.

**Acceptance Criteria:**

**Given** HTML content is fetched and run_id is available  
**When** I store an HTML artifact  
**Then** `src/storage/artifact_storage.py` contains:

**Class: `ArtifactStorage`**
- Method: `async store_artifact(html_content: str, url: str, run_id: str, roaster_id: str, product_id: str, http_status: int) -> str` that:
  - Uploads HTML content to Supabase Storage bucket:
    - Bucket: Environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
    - Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
    - Uses `supabase.storage.from_(bucket_name).upload(path, file_content)` 
    - Gets public URL via `supabase.storage.from_(bucket_name).get_public_url(path)`
  - Calls `rpc_record_artifact()` from `rpc_calls` module with:
    - `p_body_len`: `len(html_content)` (integer)
    - `p_http_status`: `http_status` (integer)
    - `p_run_id`: `run_id` (string, references `scrape_runs.id`)
    - `p_url`: `url` (string)
    - `p_saved_html_path`: `NULL` (not used in production)
    - `p_saved_json`: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}` (stored as JSON in `artifact_data` column)
  - Returns `artifact_id` (UUID string) from RPC call
  - Handles Supabase Storage upload errors: retries up to 3 times with exponential backoff (1s, 2s, 4s)
  - Handles database errors: raises `DatabaseError` if RPC call fails
  - Falls back gracefully: If Storage upload fails, still stores artifact record (logs error, continues)
  - Logs artifact storage: `{"run_id": run_id, "url": url, "artifact_id": artifact_id, "storage_url": storage_url}`

**And** HTML content is uploaded to Supabase Storage successfully  
**And** Storage URL is stored in database `artifact_data` JSON field  
**And** upload errors are handled gracefully (retry with exponential backoff)  
**And** errors don't block scraping (fallback to continue without Storage URL)  
**And** artifact metadata includes Storage URL and path information

**Prerequisites:** Story 1.8, Story 2.1, Story 2.3 (classification must complete first)

**Technical Notes:**
- Use Supabase Storage: `supabase.storage.from_(bucket_name).upload(path, file_content)`
- Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- Storage URL format: `https://...supabase.co/storage/v1/object/public/{bucket}/{path}`
- Store Storage URL in `p_saved_json` parameter (stored as `artifact_data` JSON field)
- Error handling: Retry with exponential backoff, don't fail entire run if Storage upload fails
- Local development: Can optionally save to filesystem for debugging, but production uses Supabase Storage
- Reference Architecture document ADR-004 for Supabase Storage details
- Handle 1-month retention via Supabase Storage lifecycle policies or cleanup job

---

### Story 2.3: Coffee Product Classification - Early (API Data)

As a **data team member**,  
I want **products to be classified as coffee vs non-coffee using API data (name, description) BEFORE HTML fetching**,  
So that **non-coffee products are filtered before expensive HTML scraping and LLM extraction**.

**Acceptance Criteria:**

**Given** product data is discovered from platform API (Epic 1)  
**When** I classify a product  
**Then** `src/extractors/llm_extractor.py` contains:

**Method: `async classify_coffee_product(product_name: str, product_description: str) -> Dict`**
- **Critical:** Classification happens immediately after product discovery (Epic 1), BEFORE HTML fetching
- Uses product name and description from API response (no HTML needed)
- Calls DeepSeek LLM API with classification prompt
- Prompt includes:
  - Product name
  - Product description (first 500 chars from API)
  - Instructions: "Classify this product as coffee or non-coffee. Non-coffee includes: merchandise, gift hampers, accessories, equipment, mugs, t-shirts, etc."
- LLM returns JSON: `{"is_coffee": true/false, "confidence": 0.0-1.0, "reason": "explanation"}`
- Returns dictionary with keys:
  - `is_coffee`: boolean
  - `confidence`: float (0.0-1.0)
  - `reason`: string (LLM explanation)
- Stores classification result in memory/context for later use
- Handles API errors: retries up to 3 times with exponential backoff
- Handles rate limits: waits and retries if rate limited
- Logs classification results: `{"product_name": name, "is_coffee": is_coffee, "confidence": confidence}`
- **Note:** Classification uses API data to filter non-coffee products early, reducing HTML scraping costs

**And** function uses async/await pattern  
**And** function handles API authentication (DEEPSEEK_API_KEY from env)  
**And** function handles invalid JSON responses gracefully  
**And** confidence scores are validated (0.0-1.0 range)  
**And** function has proper error handling (returns error dict, doesn't raise)  
**And** classification happens BEFORE HTML fetching (no HTML content needed)

**Prerequisites:** Story 1.3 (Shopify) or Story 1.4 (WooCommerce)

**Technical Notes:**
- **Critical:** Classification happens BEFORE HTML fetching using API data only
- Use DeepSeek API: `https://api.deepseek.com/v1/chat/completions`
- Model: `"deepseek-chat"`
- Request format: JSON with `messages` array (system + user prompts)
- Response format: JSON with `choices[0].message.content` containing JSON string
- Parse JSON response: `json.loads(response["choices"][0]["message"]["content"])`
- Cost target: <$0.01 per classification (with caching in next story)
- Classification accuracy target: 98%+ (coffee products correctly identified)
- Reference Architecture document for DeepSeek integration details
- Reference PRD section 4.2 User Story 2.3 for classification requirements

---

### Story 2.4: Product Availability Verification

As a **data team member**,  
I want **the system to verify if products are still available**,  
So that **discontinued products are marked correctly**.

**Acceptance Criteria:**

**Given** HTML content is fetched for a product  
**When** I verify product availability  
**Then** `src/scrapers/html_verifier.py` contains:

**Class: `HTMLVerifier`**
- Method: `verify_availability(html_content: str) -> Dict` that:
  - Parses HTML using BeautifulSoup4
  - Searches for availability indicators:
    - "Sold Out" (case-insensitive)
    - "Unavailable" (case-insensitive)
    - "Out of Stock" (case-insensitive)
    - "Currently unavailable" (case-insensitive)
    - "Not available" (case-insensitive)
    - HTML classes/IDs containing: `sold-out`, `unavailable`, `out-of-stock`, `outofstock`
    - Button text: "Add to Cart" vs "Notify Me" or "Pre-order"
  - Returns dictionary with keys:
    - `available`: boolean (True if available, False if sold out/unavailable)
    - `confidence`: float (0.0-1.0, confidence score)
    - `indicators`: list of strings (found indicators)
    - `status`: string (`"available"`, `"sold_out"`, `"unavailable"`, `"unknown"`)
  - Confidence scoring:
    - High confidence (0.9+): Multiple indicators found, clear "Sold Out" text
    - Medium confidence (0.6-0.9): Single indicator found
    - Low confidence (0.3-0.6): Ambiguous indicators
    - Unknown (0.0-0.3): No clear indicators found
- Handles edge cases: missing HTML, malformed HTML, no availability indicators
- Logs verification results: `{"url": url, "available": available, "confidence": confidence, "status": status}`

**And** function handles BeautifulSoup parsing errors gracefully  
**And** function returns structured data (dict) not exceptions  
**And** confidence scores are reasonable (0.0-1.0 range)  
**And** multiple indicators increase confidence score  
**And** function has proper type hints

**Prerequisites:** Story 2.1, Story 2.2, Story 2.3 (classification must complete first)

**Technical Notes:**
- Use BeautifulSoup4 for HTML parsing: `from bs4 import BeautifulSoup`
- Search in text content, HTML attributes (class, id), and button text
- Confidence scoring: More indicators = higher confidence
- Handle both positive ("Add to Cart") and negative ("Sold Out") indicators
- Return structured dict for easy integration with database updates
- Test with various HTML structures from different roasters

---

### Story 2.5: Coffee Product Classification - Cache Integration

As a **system administrator**,  
I want **LLM classification results to be cached**,  
So that **duplicate API calls are avoided and costs are reduced**.

**Acceptance Criteria:**

**Given** LLM classification is implemented  
**When** I classify a product  
**Then** classification process:
- Checks `llm_cache` table before API call:
  - Creates cache key: MD5 hash of `product_name + product_description[:500]` (API data only, no HTML)
  - Cache key: `md5(f"{name}{description[:500]}".encode()).hexdigest()`
  - Queries: `SELECT * FROM llm_cache WHERE cache_key = ? AND expires_at > NOW()`
  - If cache hit: Returns cached result (don't call API)
  - If cache miss: Calls API, stores result in cache
- Stores cache entry:
  - `cache_key`: MD5 hash string (based on API data only)
  - `llm_result`: JSON with classification result
  - `expires_at`: NOW() + 30 days (TTL)
  - `created_at`: NOW()
- Updates `src/extractors/llm_extractor.py`:
  - Method checks cache before API call
  - Method stores result in cache after API call
  - Uses Supabase client to query/insert cache table

**And** cache lookup is fast (<100ms)  
**And** cache storage doesn't block classification (async)  
**And** expired cache entries are cleaned up (separate cleanup script)  
**And** cache key generation is consistent (same input = same key)  
**And** cache reduces API calls significantly (>50% cache hit rate expected)  
**And** cache key uses API data only (name + description), not HTML content

**Prerequisites:** Story 2.3

**Technical Notes:**
- **Critical:** Cache key uses API data only (name + description), not HTML content
- Cache key: Use `hashlib.md5()` to create hash: `md5(f"{name}{description[:500]}".encode()).hexdigest()`
- Cache TTL: 30 days (configurable)
- Query cache: Use Supabase client `.table("llm_cache").select("*").eq("cache_key", key).gt("expires_at", "now()").execute()`
- Store cache: Use Supabase client `.table("llm_cache").insert({...}).execute()`
- Handle cache errors gracefully (if cache fails, still call API)
- Reference Architecture document for cache strategy

---

### Story 2.6: Store Classification Results

As a **data team member**,  
I want **classification results to be stored in the database**,  
So that **non-coffee products can be filtered and tracked**.

**Acceptance Criteria:**

**Given** classification result is available (`is_coffee` boolean)  
**When** I store the classification  
**Then** classification is stored:
- **Store classification in memory/context for later use:**
  - Classification result stored in product context: `{"is_coffee": is_coffee, "classification_confidence": confidence, "classified_at": timestamp}`
  - Classification will be applied when coffee record is created via `rpc_upsert_coffee(p_is_coffee=is_coffee)` (Story 4.2)
- **If coffee record already exists (rare case):** Update via `rpc_upsert_coffee()` with `p_is_coffee` parameter
  - Use `upsert_coffee()` wrapper with `p_is_coffee` parameter (no separate UPDATE needed)
- Track classification statistics:
  - Update run statistics: `{"coffee_products": count, "non_coffee_products": count, "classification_accuracy": accuracy}`
- Log classification storage: `{"product_id": product_id, "is_coffee": is_coffee, "confidence": confidence}`

**And** classification is stored before LLM extraction (Epic 3)  
**And** non-coffee products (`is_coffee = false`) are marked correctly  
**And** classification statistics are tracked per run  
**And** errors are handled gracefully (log error, continue processing)

**Prerequisites:** Story 2.4, Story 2.5

**Technical Notes:**
- **Classification Storage:** Store classification result in product context/memory for later use when creating coffee record
- **Coffee Creation:** Classification will be applied via `p_is_coffee` parameter in `rpc_upsert_coffee()` (see Story 4.2)
- **Migration 002:** `rpc_upsert_coffee` now supports `p_is_coffee` parameter - use this instead of separate UPDATE
- Classification happens BEFORE LLM extraction (Epic 3) to avoid processing non-coffee products
- Reference PRD section 4.2 User Story 2.3 for classification requirements

---

### Story 2.7: Filter Non-Coffee Products

As a **data team member**,  
I want **non-coffee products to be filtered out before expensive processing**,  
So that **only coffee products proceed through the pipeline**.

**Acceptance Criteria:**

**Given** classification results are available  
**When** I process products  
**Then** filtering logic:
- Checks `is_coffee` flag for each product
- **If `is_coffee = false`:** Skip product for:
  - LLM extraction (Epic 3) - don't process
  - Data normalization (Epic 4) - don't process
  - Database upsert (Epic 4) - don't create coffee record
- **If `is_coffee = true`:** Continue normal processing
- Track filtering statistics:
  - Count filtered products per run
  - Log: `{"run_id": run_id, "filtered_count": count, "coffee_count": count}`
- Update run statistics: `{"products_discovered": total, "coffee_products": coffee_count, "non_coffee_filtered": filtered_count}`

**And** filtering occurs immediately after classification (before Epic 3)  
**And** filtered products are logged but not processed  
**And** statistics are tracked accurately  
**And** manual override available in dashboard (Epic 6) if classification incorrect

**Prerequisites:** Story 2.6

**Technical Notes:**
- Filtering happens immediately after classification (Story 2.3), BEFORE HTML fetching
- Non-coffee products (`is_coffee = false`) skip HTML fetching entirely
- Filtering occurs in orchestrator (Epic 5) after classification completes
- Non-coffee products: Still store classification result, but skip HTML fetching, LLM extraction, and data storage
- Statistics: Track in `scrape_runs.stats_json` field
- Reference PRD section 4.4 User Story 4.1 for filtering requirements

---

**Epic 2 Summary:**
- **Stories:** 7 stories covering coffee classification (API data, before HTML), HTML fetching (coffee products only), artifact storage (Supabase Storage), availability verification, and filtering
- **FRs Covered:** FR3, FR4, FR5
- **User Value:** System can classify products early using API data, filter out non-coffee products before expensive HTML scraping, and verify product availability
- **Prerequisites for Epic 3:** Classification must complete before LLM extraction begins
- **Critical Path:** Classification happens BEFORE HTML fetching using API data (name, description) to reduce costs

---

## Epic 3: LLM-Based Data Extraction

**Goal:** Extract structured product data (P0/P1/P2 fields) using DeepSeek LLM. This epic enables extraction of complex product attributes from unstructured HTML, providing comprehensive product data for the directory.

**User Value:** After this epic, the system can automatically extract detailed product attributes (roast level, process, flavor notes, etc.) from HTML content, eliminating manual data entry for these fields.

**FRs Covered:** FR6 (LLM-Based Data Extraction)

**Note:** Only processes products where `is_coffee = true` (filtered in Epic 2).

### Story 3.1: LLM Extraction for P0 Fields

As a **data team member**,  
I want **the system to extract P0 fields (roast level, process, bean species) using LLM**,  
So that **critical product attributes are captured accurately**.

**Acceptance Criteria:**

**Given** HTML content and product metadata are available for a coffee product (`is_coffee = true`)  
**When** I extract P0 fields  
**Then** `src/extractors/llm_extractor.py` contains:

**Method: `async extract_p0_fields(html_content: str, product_name: str, product_description: str, artifact_id: str) -> Dict`**
- Calls DeepSeek LLM API with P0 extraction prompt
- Prompt includes:
  - Product name
  - Product description (full text)
  - HTML content (cleaned, first 2000 chars)
  - Instructions: "Extract P0 fields: roast_level, process, bean_species. Return JSON with these fields and confidence scores."
- LLM returns JSON: `{"roast_level": "medium", "process": "washed", "bean_species": "arabica", "confidence": 0.95}`
- Validates extracted values against enums:
  - `roast_level`: Must be one of `roast_level_enum` values
  - `process`: Must be one of `process_enum` values
  - `bean_species`: Must be one of `species_enum` values
- Returns dictionary with keys:
  - `roast_level`: string (enum value) or None
  - `process`: string (enum value) or None
  - `bean_species`: string (enum value) or None
  - `confidence`: float (0.0-1.0, average of field confidences)
  - `raw_response`: string (LLM raw JSON response)
- Stores enrichment in `enrichments` table:
  - `artifact_id`: Links to `scrape_artifacts.id`
  - `enrichment_id`: Unique UUID
  - `field`: `"p0_fields"` (or separate entries per field)
  - `llm_result`: JSON with extracted data
  - `confidence_score`: float (0.0-1.0)
  - `applied`: boolean (False initially, applied in Epic 4)
- Checks LLM cache before API call (same cache key strategy as classification)
- Handles API errors: retries up to 3 times with exponential backoff
- Logs extraction results: `{"artifact_id": artifact_id, "roast_level": roast_level, "process": process, "confidence": confidence}`

**And** function only processes products where `is_coffee = true`  
**And** function validates enum values (raises warning if invalid, doesn't fail)  
**And** function uses cache to reduce API calls  
**And** enrichments are stored before data normalization (Epic 4)  
**And** extraction accuracy target: 95%+ for P0 fields

**Prerequisites:** Story 2.4, Story 2.5, Story 2.7 (classification and filtering must complete first)

**Technical Notes:**
- P0 fields: `roast_level`, `process`, `bean_species` (critical fields)
- Store enrichments: Use Supabase client `.table("enrichments").insert({...}).execute()`
- Enum validation: Reference `docs/db/enums.md` for valid enum values
- Cache key: MD5 hash of `html_content[:2000] + product_name + product_description[:500]`
- Cost target: <$0.01 per product (with caching)
- Reference Architecture document for DeepSeek integration details

---

### Story 3.2: LLM Extraction for P1 Fields

As a **data team member**,  
I want **the system to extract P1 fields (flavor notes, regions, tags) using LLM**,  
So that **important product attributes are captured**.

**Acceptance Criteria:**

**Given** HTML content and product metadata are available for a coffee product  
**When** I extract P1 fields  
**Then** `src/extractors/llm_extractor.py` contains:

**Method: `async extract_p1_fields(html_content: str, product_name: str, product_description: str, artifact_id: str) -> Dict`**
- Calls DeepSeek LLM API with P1 extraction prompt
- Prompt includes product info and instructions for P1 fields
- Extracts P1 fields:
  - `flavor_notes`: List of strings (e.g., `["chocolate", "nutty", "caramel"]`)
  - `regions`: List of strings (e.g., `["Karnataka", "Kerala"]`)
  - `tags`: List of strings (e.g., `["single-origin", "organic"]`)
  - `roast_style`: string (optional, additional roast info)
- Validates flavor notes: Check if they exist in `flavor_notes` table (via `rpc_upsert_flavor_note` if needed)
- Returns dictionary with extracted fields and confidence scores
- Stores enrichments in `enrichments` table (same structure as P0)
- Checks LLM cache before API call
- Handles API errors with retries
- Logs extraction results

**And** function only processes coffee products  
**And** flavor notes are validated against database (create if doesn't exist)  
**And** extraction accuracy target: 80%+ for P1 fields  
**And** enrichments stored before data normalization

**Prerequisites:** Story 3.1

**Technical Notes:**
- P1 fields: `flavor_notes`, `regions`, `tags`, `roast_style` (important but not critical)
- Flavor notes: Must exist in `flavor_notes` table before associating with coffee (use `rpc_upsert_flavor_note`)
- Store as separate enrichment entries or combined JSON
- Reference Architecture document for enrichment storage

---

### Story 3.3: LLM Extraction for P2 Fields

As a **data team member**,  
I want **the system to extract P2 fields (crop year, sensory params, brew methods) using LLM**,  
So that **optional product attributes are captured when available**.

**Acceptance Criteria:**

**Given** HTML content and product metadata are available for a coffee product  
**When** I extract P2 fields  
**Then** `src/extractors/llm_extractor.py` contains:

**Method: `async extract_p2_fields(html_content: str, product_name: str, product_description: str, artifact_id: str) -> Dict`**
- Calls DeepSeek LLM API with P2 extraction prompt (optional, lower priority)
- Extracts P2 fields when available:
  - `crop_year`: integer (e.g., `2024`)
  - `harvest_window`: string (e.g., `"January-March"`)
  - `sensory_params`: Dict with `acidity`, `body`, `flavor` scores (0.0-1.0)
  - `brew_methods`: List of strings (e.g., `["espresso", "pour-over"]`)
  - `estates`: List of strings (coffee estate names)
  - `altitude`: integer (meters above sea level)
- Returns dictionary with extracted fields (many may be None)
- Stores enrichments in `enrichments` table
- Checks LLM cache before API call
- Handles API errors with retries
- Logs extraction results

**And** function only processes coffee products  
**And** P2 fields are optional (None is acceptable)  
**And** extraction happens after P0/P1 (lower priority)  
**And** enrichments stored for later application

**Prerequisites:** Story 3.2

**Technical Notes:**
- P2 fields: Optional fields, extract when available
- Lower priority: Can skip if cost concerns or time constraints
- Store enrichments for manual review if needed
- Reference Architecture document for P2 field definitions

---

### Story 3.4: Apply Enrichments to Coffee Records

As a **data team member**,  
I want **LLM-extracted enrichments to be applied to coffee records**,  
So that **extracted data is stored in the database**.

**Acceptance Criteria:**

**Given** enrichments are stored in `enrichments` table  
**When** I apply enrichments to coffee record  
**Then** `src/extractors/llm_extractor.py` contains:

**Method: `apply_enrichments(coffee_id: str, artifact_id: str) -> None`**
- Queries `enrichments` table for all enrichments linked to `artifact_id`
- For each enrichment:
  - Extracts field values from `llm_result` JSON
  - Applies to coffee record via `rpc_upsert_coffee` (if field supported)
  - Updates `enrichments.applied = true` after successful application
- Handles field mapping:
  - P0 fields: `roast_level`, `process`, `bean_species` → direct mapping
  - P1 fields: `flavor_notes` → use `rpc_upsert_coffee_flavor_note` (requires flavor note exists)
  - P2 fields: `crop_year`, `altitude`, `sensory_params` → direct mapping if supported
- Validates data before applying (enum values, data types)
- Logs application results: `{"coffee_id": coffee_id, "enrichments_applied": count}`

**And** function validates data before applying  
**And** function updates `applied` flag after success  
**And** function handles errors gracefully (log error, continue with other enrichments)  
**And** flavor notes are associated correctly (requires flavor note to exist first)

**Prerequisites:** Story 3.1, Story 3.2, Story 1.7

**Technical Notes:**
- Apply enrichments after coffee record is created (Epic 4)
- Link enrichments to coffee via `artifact_id` → `scrape_artifacts` → product URL → coffee record
- Flavor notes: Must call `rpc_upsert_flavor_note` before `rpc_upsert_coffee_flavor_note`
- Update `applied` flag to track which enrichments have been used
- Reference Architecture document for enrichment application flow

---

**Epic 3 Summary:**
- **Stories:** 4 stories covering P0/P1/P2 field extraction and enrichment application
- **FRs Covered:** FR6
- **User Value:** System can extract detailed product attributes automatically from HTML
- **Prerequisites for Epic 4:** Enrichments must be stored before data normalization

---

## Epic 4: Data Normalization & Database Storage

**Goal:** Normalize and validate scraped data, then store in database using RPC functions. This epic completes the data pipeline by ensuring all data is properly normalized and stored.

**User Value:** After this epic, scraped product data is normalized, validated, and stored in the database, ready for use in the directory.

**FRs Covered:** FR7 (Data Normalization), FR2 (Database Integration - complete)

**Note:** Only processes products where `is_coffee = true` (filtered in Epic 2).

### Story 4.1: Variant Data Extraction & Normalization

As a **data team member**,  
I want **variant data to be extracted and normalized from platform APIs**,  
So that **product variants are stored correctly**.

**Acceptance Criteria:**

**Given** product data from platform adapter includes variants  
**When** I normalize variant data  
**Then** `src/extractors/normalizers.py` contains:

**Function: `normalize_variants(variants: List[Dict], platform: str) -> List[Dict]`**
- Processes each variant from platform data
- For each variant:
  - Extracts weight: Uses `normalize_weight()` (Story 1.9)
  - Extracts grind: Uses `normalize_grind()` (Story 1.10)
  - Extracts price: Uses `normalize_price()` (Story 1.11)
  - Extracts platform variant ID: `variant_id` or `id` from platform data
  - Extracts SKU: `sku` from platform data (use empty string if missing)
  - Extracts pack count: `pack_count` or `quantity` (defaults to 1 if missing)
  - Extracts compare-at-price: Normalized using `normalize_price()`
  - Extracts stock status: `in_stock` or `available` boolean
  - Extracts stock quantity: `stock_qty` or `inventory_quantity` (optional)
- Returns list of normalized variant dictionaries
- Handles missing fields gracefully (use defaults or None)
- Validates required fields: `weight_g`, `sku` (empty string if missing)
- Logs normalization results: `{"variants_normalized": count, "platform": platform}`

**And** function handles both Shopify and WooCommerce variant formats  
**And** function uses existing normalizer functions (weight, grind, price)  
**And** function validates data types  
**And** function handles edge cases: missing variants, empty variant lists

**Prerequisites:** Story 1.9, Story 1.10, Story 1.11

**Technical Notes:**
- Variant extraction: Platform-specific logic in adapters, normalization here
- SKU requirement: Always provide (empty string if platform doesn't have)
- Platform variant ID: Can be NULL (handled by RPC function conflict resolution)
- Reference Architecture document for variant data structure

---

### Story 4.2: Coffee Record Creation

As a **data team member**,  
I want **coffee records to be created from normalized product data**,  
So that **products are stored in the database**.

**Acceptance Criteria:**

**Given** normalized product data and classification result are available  
**When** I create a coffee record  
**Then** `src/orchestrator/run_manager.py` contains:

**Method: `async create_coffee_record(product: Product, roaster_id: str, classification: Dict, availability: Optional[Dict] = None, enrichments: Dict) -> str`**
- Prepares coffee data dictionary:
  - Required fields: `p_roaster_id`, `p_platform_product_id`, `p_name`, `p_slug`, `p_description_md`, `p_direct_buy_url`, `p_bean_species`, `p_process`, `p_roast_level`, `p_process_raw`, `p_roast_level_raw`, `p_roast_style_raw`
  - Optional fields: `p_status`, `p_is_limited`, `p_decaf`, `p_vendor_sku`, `p_tags`, `p_varieties`, `p_region`, `p_country`, `p_altitude`, `p_acidity`, `p_body`, `p_flavors`, `p_default_grind`, `p_description_cleaned`, `p_title_cleaned`, `p_content_hash`, `p_raw_hash`, `p_source_raw`, `p_notes_raw`, `p_is_coffee`
- **Includes classification:** Sets `p_is_coffee` from `classification["is_coffee"]` in coffee data dictionary
- **Includes availability verification:** Maps availability status to `p_status` field:
  - If `availability` is provided:
    - `availability["status"] == "not_found"` → `p_status = "discontinued"` (product page doesn't exist, product removed)
    - `availability["status"] == "sold_out"` or `"unavailable"` → `p_status = "active"` (product exists but temporarily unavailable)
    - `availability["status"] == "available"` → `p_status = "active"` (product is available)
    - `availability["status"] == "unknown"` → `p_status = "active"` (default to active if uncertain)
  - If `availability` is `None` or not provided: `p_status = "active"` (default)
- Calls `rpc_upsert_coffee()` from `rpc_calls` module with `p_is_coffee` and `p_status` parameters included
- Gets `coffee_id` from response
- Applies enrichments (Story 3.4) if available
- Logs coffee creation: `{"coffee_id": coffee_id, "product_name": product.name, "is_coffee": classification["is_coffee"], "status": p_status, "availability_status": availability.get("status") if availability else None}`

**And** function only creates records for coffee products (`is_coffee = true`)  
**And** function handles missing required fields gracefully (log warning, use defaults)  
**And** function includes `p_is_coffee` parameter in RPC call (no separate UPDATE needed)  
**And** function maps availability verification result to `p_status` field (if availability provided)  
**And** function applies enrichments after coffee creation  
**And** errors are handled gracefully (log error, continue with next product)

**Prerequisites:** Story 1.7, Story 2.4, Story 2.6, Story 3.4

**Technical Notes:**
- **Migration 002:** `rpc_upsert_coffee` now supports `p_is_coffee` parameter - use this directly instead of separate UPDATE
- **Classification Integration:** Include `p_is_coffee` from classification result in coffee data dictionary before calling RPC
- **Availability Integration:** Include `availability` parameter from Story 2.4 verification result - maps to `p_status` field
- **Status Mapping:** 
  - `"not_found"` → `"discontinued"` (product removed, page doesn't exist)
  - `"sold_out"` or `"unavailable"` → `"active"` (temporarily unavailable, product still exists)
  - `"available"` or `"unknown"` → `"active"` (default)
- **Behavior:** If `p_is_coffee` is `NULL`, defaults to `true` on INSERT, keeps existing value on UPDATE
- **Behavior:** If `p_status` is `NULL`, defaults to `"active"` on INSERT, keeps existing value on UPDATE
- Apply enrichments after coffee record exists (needs `coffee_id`)
- Reference Architecture document section 5.3 for complete RPC function signature
- Reference Story 2.4 for availability verification result structure: `{"available": bool, "status": str, "confidence": float, "indicators": List[str]}`

---

### Story 4.3: Variant Record Creation

As a **data team member**,  
I want **variant records to be created for each product variant**,  
So that **product variants are stored correctly**.

**Acceptance Criteria:**

**Given** normalized variant data and coffee_id are available  
**When** I create variant records  
**Then** `src/orchestrator/run_manager.py` contains:

**Method: `async create_variant_records(coffee_id: str, variants: List[Dict], availability: Optional[Dict] = None) -> List[str]`**
- Processes each normalized variant
- For each variant:
  - Prepares variant data dictionary:
    - Required: `p_coffee_id`, `p_sku` (empty string if missing), `p_weight_g`
    - Optional: `p_platform_variant_id` (can be NULL), `p_grind`, `p_pack_count`, `p_compare_at_price`, `p_currency`, `p_in_stock`, `p_stock_qty`, `p_subscription_available`, `p_source_raw`
  - **Includes availability verification:** Sets `p_in_stock` from availability result:
    - If `availability` is provided:
      - `availability["available"] == False` → `p_in_stock = False` (product is sold out/unavailable/not found)
      - `availability["available"] == True` → `p_in_stock = True` (product is available)
    - If `availability` is `None` or not provided: Uses `p_in_stock` from variant data (platform-provided stock status)
    - **Note:** Availability verification overrides platform stock status for accuracy
  - Calls `rpc_upsert_variant()` from `rpc_calls` module
  - Gets `variant_id` from response
  - Collects variant_ids in list
- Returns list of variant_ids
- Handles errors gracefully (log error, continue with next variant)
- Logs variant creation: `{"coffee_id": coffee_id, "variants_created": count, "availability_applied": availability is not None}`

**And** function handles NULL `platform_variant_id` correctly  
**And** function always provides SKU (empty string if missing)  
**And** function maps availability verification result to `p_in_stock` field (if availability provided)  
**And** function handles conflict resolution (RPC function handles this)  
**And** errors don't stop processing of other variants

**Prerequisites:** Story 1.7, Story 2.4, Story 4.1, Story 4.2

**Technical Notes:**
- Platform variant ID: Can be NULL, RPC function handles conflict resolution
- SKU: Always required (non-nullable), use empty string if platform doesn't provide
- **Availability Integration:** Include `availability` parameter from Story 2.4 verification result - maps to `p_in_stock` field
- **Stock Status Mapping:** 
  - `availability["available"] == False` → `p_in_stock = False` (sold out, unavailable, or not found)
  - `availability["available"] == True` → `p_in_stock = True` (available)
  - If `availability` is `None`: Use platform-provided stock status from variant data
- **Priority:** Availability verification result overrides platform stock status for accuracy
- Conflict resolution: RPC function handles based on `platform_variant_id` presence
- Reference Architecture document for variant RPC function details
- Reference Story 2.4 for availability verification result structure: `{"available": bool, "status": str, "confidence": float, "indicators": List[str]}`

---

### Story 4.4: Price History Storage

As a **data team member**,  
I want **price history to be stored for each variant**,  
So that **price changes can be tracked over time**.

**Acceptance Criteria:**

**Given** variant_id and price data are available  
**When** I store price history  
**Then** `src/orchestrator/run_manager.py` contains:

**Method: `async store_price_history(variant_id: str, price: float, currency: str, compare_at_price: Optional[float] = None) -> str`**
- Prepares price data dictionary:
  - Required: `p_variant_id`, `p_price`, `p_currency`
  - Optional: `p_compare_at_price`, `p_recorded_at` (defaults to NOW())
- Calls `rpc_insert_price()` from `rpc_calls` module
- Gets `price_id` from response
- **Note:** This automatically updates `variants.price_current` via database trigger/view
- Logs price storage: `{"variant_id": variant_id, "price": price, "currency": currency}`

**And** function stores price for each variant  
**And** function handles compare-at-price correctly  
**And** function uses correct currency (INR for Indian roasters)  
**And** price_current is updated automatically via database trigger

**Prerequisites:** Story 1.7, Story 4.3

**Technical Notes:**
- Price storage: Separate table (`prices`) for history tracking
- `variants.price_current`: Updated automatically via database trigger/view when prices inserted
- Currency: Default to "INR" for Indian roasters
- Reference Architecture document for price storage details

---

### Story 4.5: Image Association

As a **data team member**,  
I want **product images to be associated with coffee records**,  
So that **product images are stored correctly**.

**Acceptance Criteria:**

**Given** coffee_id and image URLs are available  
**When** I associate images  
**Then** `src/orchestrator/run_manager.py` contains:

**Method: `async associate_images(coffee_id: str, images: List[str], run_type: str) -> List[str]`**
- Checks `run_type` - if `"price_cadence"`, skips processing entirely (returns empty list, logs skip message)
- Processes each image URL from product data (only for full cadence runs)
- For each image:
  - Checks database for existing `imagekit_url`: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
  - If `imagekit_url` exists: Reuse existing CDN URL
  - If not: Uploads to ImageKit CDN via `ImageKitClient.upload_image_from_url()` (Epic 7, Story 7.1)
  - Prepares image data dictionary:
    - Required: `p_coffee_id`, `p_url` (original URL)
    - Optional: `p_imagekit_url` (CDN URL if upload succeeded, None if failed), `p_alt_text` (empty string if missing), `p_is_primary` (True for first image), `p_sort_order` (index)
  - Calls `rpc_upsert_coffee_image()` from `rpc_calls` module with both `p_url` and `p_imagekit_url`
  - Gets `image_id` from response
  - Collects image_ids in list
- Returns list of image_ids
- Handles errors gracefully (log error, continue with next image, fallback to original URL)
- Logs image association: `{"coffee_id": coffee_id, "images_associated": count, "imagekit_uploads": count}`

**And** function handles empty image lists gracefully  
**And** function marks first image as primary  
**And** function sets sort_order based on image order  
**And** errors don't stop processing of other images

**Prerequisites:** Story 1.7, Story 4.2

**Technical Notes:**
- Image storage: URLs only (not downloading images locally)
- ImageKit upload: Uploads to ImageKit CDN, stores `imagekit_url` (Epic 7)
- Deduplication: Check database before uploading (URL-based, no hash computation)
- Fallback: Always store original `url` even if ImageKit upload fails
- Primary image: First image in list marked as `is_primary = true`
- Sort order: Use index (0, 1, 2, ...) for `sort_order`
- Run type guard: Skip image processing for `price_cadence` runs (Epic 7, Story 7.2)
- Reference Architecture document for image RPC function details
- Reference Epic F document for simplified image handling approach

---

### Story 4.6: Flavor Note Association

As a **data team member**,  
I want **flavor notes to be associated with coffee records**,  
So that **flavor profiles are stored correctly**.

**Acceptance Criteria:**

**Given** coffee_id and flavor notes from enrichments are available  
**When** I associate flavor notes  
**Then** `src/orchestrator/run_manager.py` contains:

**Method: `async associate_flavor_notes(coffee_id: str, flavor_notes: List[str]) -> List[str]`**
- Processes each flavor note from enrichments
- For each flavor note:
  - **First:** Ensures flavor note exists in `flavor_notes` table:
    - Calls `rpc_upsert_flavor_note()` with flavor note name
    - Gets or creates flavor note record
  - **Then:** Associates flavor note with coffee:
    - Calls `rpc_upsert_coffee_flavor_note()` with `p_coffee_id` and `p_flavor_note_id`
    - Gets association_id from response
- Returns list of association_ids
- Handles errors gracefully (log error, continue with next flavor note)
- Logs flavor note association: `{"coffee_id": coffee_id, "flavor_notes_associated": count}`

**And** function ensures flavor note exists before associating  
**And** function handles duplicate associations gracefully  
**And** function validates flavor note names  
**And** errors don't stop processing of other flavor notes

**Prerequisites:** Story 1.7, Story 3.4, Story 4.2

**Technical Notes:**
- **Critical:** Flavor note must exist before associating with coffee
- Two-step process: Create flavor note, then associate with coffee
- Use `rpc_upsert_flavor_note` first, then `rpc_upsert_coffee_flavor_note`
- Reference Architecture document for flavor note RPC functions

---

**Epic 4 Summary:**
- **Stories:** 6 stories covering variant normalization, coffee/variant/image/flavor note creation, and price storage
- **FRs Covered:** FR7, FR2 (complete)
- **User Value:** Scraped product data is normalized, validated, and stored in database
- **Prerequisites for Epic 5:** All data storage components must be complete

---

## Epic 5: Orchestration & Scheduling

**Goal:** Orchestrate scraping runs, manage run lifecycle, and schedule automated cadences. This epic enables automated scraping runs on schedule and manual triggers.

**User Value:** After this epic, the system can run scraping automatically on schedule (monthly full cadence, weekly price cadence) and manually trigger runs for specific roasters.

**FRs Covered:** FR8 (Automated Scheduling), FR9 (Manual Run Triggering)

### Story 5.1: Scraping Orchestrator - Core Logic

As a **system administrator**,  
I want **a scraping orchestrator that manages the complete scraping workflow**,  
So that **products are discovered, verified, extracted, and stored automatically**.

**Acceptance Criteria:**

**Given** a roaster source_id is provided  
**When** I run the orchestrator  
**Then** `src/orchestrator/scraping_orchestrator.py` contains:

**Class: `ScrapingOrchestrator`**
- Method: `async run_scrape(source_id: str, run_type: str) -> Dict` that:
  1. **Start Run:** Calls `start_scrape_run(source_id)` to create run record
  2. **Get Product Source:** Queries `product_sources` table for `source_id`, gets `roaster_id`, `base_url`, `products_endpoint`, `platform`
  3. **Discover Products:** Uses appropriate adapter (Shopify/WooCommerce) to discover products
  4. **For Each Product:**
     - **Classify as coffee/non-coffee** using API data (name, description) - happens BEFORE HTML fetching
     - **If non-coffee (`is_coffee = false`):**
       - Skip HTML fetching, LLM extraction, and data storage
       - Store classification result only
     - **If coffee (`is_coffee = true`):**
       - Fetch HTML via Crawl4ai (only for coffee products)
       - Store artifact in Supabase Storage
       - Verify availability
       - Extract P0/P1/P2 fields via LLM
       - Normalize variant data
       - Create coffee record
       - Create variant records
       - Store price history
       - Associate images (only for full cadence runs, skipped for price-only)
       - Associate flavor notes
     - **If price-only run (`run_type = 'price_cadence'`):**
       - Skip HTML fetching, classification, LLM extraction, and image processing
       - Only process prices from API response for existing products
       - Missing products are ignored (not marked discontinued)
  5. **Finish Run:** Calls `finish_scrape_run(run_id, stats, status)` with:
     - `stats`: `{"products_found": count, "coffee_products": count, "non_coffee_filtered": count, "errors": count}`
     - `status`: `"ok"` (all success), `"partial"` (some errors), `"fail"` (critical failure)
- Handles errors gracefully: Logs errors, continues with next product, updates stats
- Returns run summary dictionary

**And** orchestrator follows the workflow sequence from Architecture document  
**And** orchestrator handles errors at each step gracefully  
**And** orchestrator tracks statistics accurately  
**And** orchestrator only processes coffee products after classification

**Prerequisites:** All Epic 1-4 stories complete

**Technical Notes:**
- Orchestrator coordinates all components: adapters, scrapers, extractors, database
- Error handling: Continue on partial failures, log errors, update stats
- Run type: `"full_cadence"`, `"price_cadence"`, `"single_roaster"`, `"manual"`
- Reference Architecture document section 5.2 for workflow sequence

---

### Story 5.2: APScheduler Integration

As a **system administrator**,  
I want **APScheduler to run scraping cadences automatically**,  
So that **products are updated on schedule without manual intervention**.

**Acceptance Criteria:**

**Given** APScheduler is installed  
**When** I configure the scheduler  
**Then** `src/scheduler/scraper_scheduler.py` contains:

**Class: `ScraperScheduler`**
- Initializes APScheduler with `AsyncIOScheduler`
- Method: `setup_cadences()` that:
  - **Monthly Full Cadence:** `CronTrigger(day=1, hour=2, minute=0)` - Runs 1st of month at 2 AM
  - **Weekly Price Cadence:** `CronTrigger(day_of_week="mon", hour=3, minute=0)` - Runs Monday at 3 AM
- Schedules jobs:
  - `full_cadence_job`: Calls orchestrator for all active `product_sources` with `run_type="full_cadence"`
  - `price_cadence_job`: Calls orchestrator for all active `product_sources` with `run_type="price_cadence"` (skips HTML scraping, only checks prices)
- Starts scheduler: `scheduler.start()`
- Handles job errors: Logs errors, doesn't crash scheduler
- Logs job execution: `{"job": job_name, "started_at": timestamp, "status": status}`

**And** scheduler runs continuously (daemon process)  
**And** scheduler handles timezone correctly (use system timezone or UTC)  
**And** scheduler logs job starts and completions  
**And** scheduler continues running even if jobs fail

**Prerequisites:** Story 5.1

**Technical Notes:**
- Use `AsyncIOScheduler` from APScheduler for async support
- CronTrigger: `from apscheduler.triggers.cron import CronTrigger`
- Timezone: Use UTC or system timezone consistently
- Job execution: Use async executor for non-blocking execution
- Reference Architecture document for scheduler configuration

---

### Story 5.3: Price Cadence Optimization

As a **data team member**,  
I want **price cadence runs to be optimized for speed**,  
So that **price checks complete quickly**.

**Acceptance Criteria:**

**Given** price cadence run is triggered  
**When** I run price cadence  
**Then** orchestrator:
- Skips HTML fetching (no Crawl4ai calls)
- Skips classification (assumes all products are coffee)
- Skips LLM extraction (no field extraction)
- Skips image processing entirely (no ImageKit calls, no image association)
- Only:
  - Discovers products from API
  - Extracts price data from API response
  - **Only updates prices for products that still exist** (missing products are ignored, not marked discontinued)
  - Updates price history via `rpc_insert_price` for existing products only
  - Updates `variants.price_current` automatically via trigger
- **Product lifecycle changes** (discontinued, new products) are NOT handled in price cadence
- Completes in <2 hours for all roasters (target)
- Logs price changes: `{"variant_id": variant_id, "old_price": old_price, "new_price": new_price}`
- Logs image skip: `"Skipping image processing for price-only run"`
- Logs missing products: `{"missing_products": count}` (for tracking, but not processed)

**And** price cadence is much faster than full cadence  
**And** price cadence only updates prices for existing products (missing products ignored)  
**And** price changes are tracked accurately  
**And** run statistics reflect price-only processing  
**And** missing products are not marked as discontinued (only full cadence handles lifecycle)

**Prerequisites:** Story 5.1, Story 5.2

**Technical Notes:**
- Price cadence: Optimized path, skip expensive operations
- Price extraction: From API response directly (no HTML scraping)
- Price comparison: Compare new price with `variants.price_current`
- **Critical:** Missing products (not in API response) are ignored - prices only updated for existing products
- Product lifecycle: Discontinued/new products handled in full cadence only, not price cadence
- Alert on significant changes: >10% price change (optional, Epic 6)

---

### Story 5.4: Manual Run Trigger

As a **operations team member**,  
I want **to manually trigger runs for specific roasters**,  
So that **I can test or update specific roasters on demand**.

**Acceptance Criteria:**

**Given** dashboard has manual trigger functionality  
**When** I trigger a manual run  
**Then** `src/orchestrator/run_manager.py` contains:

**Method: `async trigger_manual_run(roaster_id: str) -> str`**
- Queries `product_sources` table for `roaster_id` to get `source_id`
- Calls orchestrator with `source_id` and `run_type="single_roaster"`
- Returns `run_id` immediately (run executes asynchronously)
- Logs manual trigger: `{"roaster_id": roaster_id, "run_id": run_id, "triggered_by": user_id}`

**And** function executes run asynchronously (doesn't block)  
**And** function returns run_id immediately  
**And** function handles errors gracefully  
**And** run is tracked in `scrape_runs` table with `run_type="single_roaster"`

**Prerequisites:** Story 5.1

**Technical Notes:**
- Manual trigger: Called from dashboard (Epic 6)
- Run type: `"single_roaster"` for manual triggers
- Async execution: Use `asyncio.create_task()` for fire-and-forget execution
- Status tracking: Run status visible in dashboard

---

### Story 5.5: Concurrency Control

As a **system administrator**,  
I want **concurrency control to manage multiple roaster processing**,  
So that **system resources are used efficiently**.

**Acceptance Criteria:**

**Given** multiple roasters need processing  
**When** I run full cadence  
**Then** orchestrator:
- Processes roasters concurrently (configurable, default 3 concurrent)
- Uses `asyncio.gather()` or `asyncio.Semaphore` for concurrency control
- Respects platform-specific limits:
  - Shopify: 2 concurrent requests max
  - WooCommerce: 1 concurrent request max
- Queues roasters if concurrency limit reached
- Logs concurrency: `{"concurrent_roasters": count, "queued_roasters": count}`

**And** concurrency is configurable via `config.yaml`  
**And** platform limits are respected  
**And** system doesn't overload with too many concurrent requests  
**And** queue processing is fair (FIFO)

**Prerequisites:** Story 5.1

**Technical Notes:**
- Concurrency: Use `asyncio.Semaphore(3)` for limiting concurrent roasters
- Platform limits: Different limits per platform (Shopify: 2, WooCommerce: 1)
- Configuration: `config.yaml` with `concurrency` settings
- Queue: Use asyncio queue or simple list for queuing roasters

---

**Epic 5 Summary:**
- **Stories:** 5 stories covering orchestrator, scheduler, price cadence, manual triggers, and concurrency
- **FRs Covered:** FR8, FR9
- **User Value:** System can run scraping automatically on schedule and manually trigger runs
- **Prerequisites for Epic 6:** Orchestration must be complete for dashboard to show run data

---

## Epic 6: Monitoring & Operations Dashboard

**Goal:** Build Streamlit dashboard for monitoring scraping runs, viewing errors, and manually correcting data. This epic provides operational visibility and control.

**User Value:** After this epic, operations team can monitor system health, view run history, track errors, and manually correct data when needed.

**FRs Covered:** FR10 (Monitoring Dashboard), FR11 (Error Tracking & Alerts), FR12 (Manual Data Correction)

### Story 6.1: Streamlit App Structure

As a **developer**,  
I want **a properly structured Streamlit app**,  
So that **dashboard pages can be organized and maintained**.

**Acceptance Criteria:**

**Given** Streamlit is installed  
**When** I create the dashboard app  
**Then** `dashboard/streamlit_app.py` contains:
- Main app entry point with Streamlit configuration
- Page routing using Streamlit `pages/` directory structure
- Pages: `overview.py`, `runs.py`, `roasters.py`, `errors.py`, `warnings.py`, `logs.py`
- Sidebar navigation with page links (UX Spec section 2.1)
- Session state management for filters and selections
- Error handling and loading states
- **Design System Implementation:**
  - Color palette (UX Spec section 3.1): Primary Blue `#1E88E5`, Success Green `#43A047`, Warning Amber `#FB8C00`, Error Red `#E53935`
  - Typography (UX Spec section 3.2): System font stack, H1 32px, H2 24px, Body 16px
  - Spacing system (UX Spec section 3.3): 8px base unit, card padding 24px, form field spacing 16px
  - Component library setup in `dashboard/components/` (UX Spec section 3.4)
- **Theme Configuration:** Colors defined in `config/theme.py` or CSS variables (UX Spec section 10.2)
- **Responsive Breakpoints:** Mobile <768px, Tablet 768-1024px, Desktop >1024px (UX Spec section 7.1)
- **Accessibility:** Keyboard navigation, ARIA labels, focus indicators (UX Spec section 8)

**And** app can be run with `streamlit run dashboard/streamlit_app.py`  
**And** pages are accessible via sidebar navigation  
**And** app handles errors gracefully (error boundaries with retry buttons, UX Spec section 6.2)  
**And** app shows loading states during data fetching (skeleton screens, UX Spec section 6.1)  
**And** app follows Streamlit-specific patterns (UX Spec section 10.1): `st.session_state` for state, `@st.cache_data` for caching, query parameters for filters

**Prerequisites:** Story 1.1

**Technical Notes:**
- Streamlit pages: Use `pages/` directory for automatic routing
- Session state: `st.session_state` for filters and selections
- Styling: Custom CSS in `dashboard/styles/` implementing UX Spec color palette and typography
- Error handling: Try/except blocks, show error messages with retry buttons (UX Spec section 6.2)
- Component library: Create reusable components in `dashboard/components/` (metrics.py, tables.py, forms.py)
- Reference UX Design Specification sections 2.1 (Navigation), 3 (Visual Design), 8 (Accessibility), 10.1 (Streamlit Considerations)

---

### Story 6.2: Dashboard Overview Page

As a **operations team member**,  
I want **to see system overview metrics**,  
So that **I can monitor system health at a glance**.

**Acceptance Criteria:**

**Given** dashboard is running  
**When** I view the overview page  
**Then** `dashboard/pages/overview.py` displays (UX Spec section 4.1):
- **Key Metrics Cards** (using MetricCard component, UX Spec section 5.1):
  - **Active Roasters:** Large number (32px bold), label "Active Roasters", trend indicator (↑/↓ with %), icon optional
  - **Active Products:** Large number, label "Active Products", trend indicator
  - **Runs Today:** Number with label "Runs Today"
  - **Errors Today:** Number with label "Errors Today" (clickable → Errors page), red color if >0
  - Card styling: White background `#FFFFFF`, 8px border radius, 24px padding, shadow `0 2px 4px rgba(0,0,0,0.1)`
- **Recent Runs Table** (UX Spec section 4.1):
  - Last 10 runs with columns: Roaster, Status (badge), Products Processed, Errors, Time (relative: "2h ago")
  - Status badges: Green `#43A047` (OK), Amber `#FB8C00` (Partial), Red `#E53935` (Fail)
  - Table styling: Header semibold gray background `#F5F5F5`, alternating rows (white/`#FAFAFA`), hover highlight `#E3F2FD`
  - Clickable rows → Expandable run details (no navigation)
  - Sortable by time (newest first)
- **Quick Actions** (top right):
  - "Trigger Manual Run" button (Primary blue `#1E88E5`, 40px height, 12px 24px padding)
  - "View All Runs" link → Runs page
  - "View Errors" link → Errors page (if errors > 0)
- **System Status Section:**
  - Last Full Cadence: Date/time display
  - Next Price Cadence: Date/time display
  - System Health: 🟢 Healthy indicator (green/amber/red badge)
- Data fetched from Supabase: `roasters`, `coffees`, `scrape_runs` tables
- Auto-refresh: Updates every 30 seconds (configurable, UX Spec section 10.1)
- **Loading State:** Skeleton screens for metrics cards and table during initial load (UX Spec section 6.1)
- **Empty State:** Friendly message if no runs yet, "Trigger First Run" button (UX Spec section 6.3)

**And** metrics are accurate and up-to-date  
**And** page loads quickly (<2 seconds, UX Spec section 11.2)  
**And** page handles missing data gracefully (empty states, UX Spec section 6.3)  
**And** quick actions trigger runs (Epic 5) with loading spinner on button (UX Spec section 6.1)  
**And** page is responsive: Mobile shows stacked cards, tablet/desktop shows 4-column grid (UX Spec section 7.2)

**Prerequisites:** Story 6.1, Story 5.1

**Technical Notes:**
- Metrics: Use Supabase client to query aggregated data, cache with `@st.cache_data(ttl=300)` (5-minute TTL, UX Spec section 9.2)
- MetricCard component: Create in `dashboard/components/metrics.py` with props: `value`, `label`, `trend`, `color`, `icon` (UX Spec section 5.1)
- StatusBadge component: Create in `dashboard/components/` with props: `status`, `type`, `size` (UX Spec section 5.2)
- Layout: Use `st.columns(4)` for metric cards grid
- Reference UX Design Specification sections 4.1 (Overview Page), 5.1 (Metric Card), 5.2 (Status Badge), 6.1 (Loading States), 6.3 (Empty States)

---

### Story 6.3: Run History Page

As a **operations team member**,  
I want **to view run history and details**,  
So that **I can troubleshoot issues**.

**Acceptance Criteria:**

**Given** dashboard is running  
**When** I view the runs page  
**Then** `dashboard/pages/runs.py` displays (UX Spec section 4.2):
- **Filter Bar** (using FilterBar component, UX Spec section 5.4):
  - Date Range: Date picker (default: Last 7 days), `st.date_input` with range selection
  - Status: Multi-select dropdown (OK, Partial, Fail), uses StatusBadge colors
  - Roaster: Searchable dropdown (filters as you type, debounced 300ms, UX Spec section 9.1)
  - Run Type: Multi-select (Full Cadence, Price Cadence, Manual, Single Roaster)
  - Apply/Reset buttons on right, active filters show count badge
  - Horizontal layout, wraps on mobile (UX Spec section 7.2)
- **Runs Table:**
  - Columns: Run ID (link), Roaster (link to roaster page), Type (badge), Status (badge), Products Processed, Coffee Products, Non-Coffee Filtered, Errors Count, Warnings Count, Started At, Duration
  - Table styling: Header semibold gray background `#F5F5F5`, alternating rows, hover highlight `#E3F2FD`, cell padding 12px vertical 16px horizontal
  - Sortable columns (click header to sort)
  - **Expandable Row Details** (using ExpandableTableRow component, UX Spec section 5.3):
    - Chevron icon (▶ collapsed, ▼ expanded), smooth animation
    - Expanded section: Light gray background `#F5F5F5`, 24px padding, indented content
    - Details include:
      - Start/Finish timestamps (ISO format)
      - Duration (formatted: "2h 30m")
      - Statistics: Products discovered, processed, non-coffee filtered, errors, warnings
      - Links: "View Artifacts", "View Logs", "View Errors" buttons
- **Pagination:** 50 items per page (UX Spec section 9.1), use `st.pagination` or manual with session state
- **Export Button:** "Export CSV" button (top right) for filtered results
- Data fetched from `scrape_runs` table with joins to `product_sources` and `roasters`
- Sorting: By date (newest first) by default
- **Loading State:** Skeleton table during data fetch (UX Spec section 6.1)
- **Empty State:** "No runs match your filters" message with clear filters button (UX Spec section 6.3)

**And** filters work correctly (date range, status, roaster)  
**And** expandable details show comprehensive information  
**And** page handles large datasets efficiently (pagination, lazy loading)  
**And** page loads quickly (<3 seconds, UX Spec section 11.2)  
**And** filters persist in URL query parameters (shareable URLs, UX Spec section 10.1)  
**And** table is responsive: Horizontal scroll on mobile, card layout alternative (UX Spec section 7.2)

**Prerequisites:** Story 6.1

**Technical Notes:**
- FilterBar component: Create in `dashboard/components/` with config array, apply/reset callbacks (UX Spec section 5.4)
- ExpandableTableRow component: Create in `dashboard/components/` with controlled state, chevron animation (UX Spec section 5.3)
- Filters: Use `st.date_input` for date range, `st.multiselect` for multi-select, `st.selectbox` for single select
- Table: Use `st.dataframe` with custom styling or custom table component
- Pagination: Store page number in `st.session_state`
- Caching: Cache filter options, stale-while-revalidate for table data (UX Spec section 9.2)
- Reference UX Design Specification sections 4.2 (Runs Page), 5.3 (Expandable Row), 5.4 (Filter Bar), 6.1 (Loading States), 9.1 (Performance)

---

### Story 6.4: Error Tracking Page

As a **operations team member**,  
I want **to view error logs with details**,  
So that **I can fix issues quickly**.

**Acceptance Criteria:**

**Given** dashboard is running  
**When** I view the errors page  
**Then** `dashboard/pages/errors.py` displays (UX Spec section 4.4):
- **Filter Bar:**
  - Error Level: Multi-select (Critical, Error, Warning) with color-coded badges
  - Date Range: Date picker (default: Last 7 days)
  - Roaster: Searchable dropdown (debounced 300ms)
  - Error Type: Multi-select (API, Parse, Validation, Database, etc.)
  - Group by: Dropdown (None, Type, Roaster) - affects table grouping
- **Error Log Table:**
  - Columns: Time (relative: "2h ago"), Roaster (link), Error Type (badge with color), Message (truncated, expandable), Actions (View Details, Retry)
  - Error type badges: API (blue), Parse (amber), Validation (red), Database (dark red)
  - **Expandable Error Details** (using ExpandableTableRow component):
    - Full error message (human-readable, not raw exceptions, UX Spec section 4.4)
    - Context: What was happening when error occurred
    - Traceback: Collapsible section (Show/Hide button), monospace font
    - Related entities: Run ID (link), Product ID (link)
    - Actions: "View Run" button, "View Product" button, "Retry" button, "Mark Resolved" button
- **Error Grouping** (optional view):
  - Group by Type: Errors grouped by error type with counts
  - Group by Roaster: Errors grouped by roaster with counts
  - Collapsible groups with expand/collapse all
- **Export Button:** "Export CSV" button (top right) for filtered errors
- Data fetched from `scrape_artifacts` table where `validation_status = 'invalid'` or `validation_errors IS NOT NULL`
- Parse `validation_errors` JSON field to display structured error data
- **Loading State:** Skeleton table during fetch (UX Spec section 6.1)
- **Empty State:** "No errors found" message with filters hint (UX Spec section 6.3)

**And** errors are displayed clearly and readably (human-readable messages, not raw exceptions)  
**And** error details include sufficient context (what, when, where)  
**And** filters work correctly (date range, roaster, type, level)  
**And** page handles large error logs efficiently (pagination, grouping)  
**And** retry functionality works for transient errors (calls orchestrator, UX Spec section 4.4)  
**And** mark as resolved updates error status (for manual fixes)

**Prerequisites:** Story 6.1

**Technical Notes:**
- Error parsing: Parse `validation_errors` JSON to extract: `error_type`, `message`, `context`, `traceback`, `run_id`, `product_id`
- Error display: Use custom component with color coding (red for errors, dark red for critical)
- Traceback: Use `st.expander` or custom collapsible component, monospace font (UX Spec section 3.2)
- Grouping: Use `st.selectbox` for group by option, group data in Python before rendering
- Retry: Call `trigger_manual_run()` from Epic 5 with same roaster
- Reference UX Design Specification sections 4.4 (Errors Page), 5.3 (Expandable Row), 6.1 (Loading States), 6.2 (Error States)

---

### Story 6.5: Warning Tracking Page

As a **operations team member**,  
I want **to view warning logs**,  
So that **I can identify data quality issues**.

**Acceptance Criteria:**

**Given** dashboard is running  
**When** I view the warnings page  
**Then** `dashboard/pages/warnings.py` displays (UX Spec section 4.5):
- **Data Quality Summary** (collapsible section, hidden by default):
  - Key metrics cards: Low Confidence count, Missing Fields count, Extraction Issues count, Validation Warnings count
  - Expandable via "Show Summary" button
  - Uses MetricCard components with color coding
- **Filter Bar:**
  - Warning Type: Multi-select (Low Confidence, Missing Field, Validation, Extraction Issue, etc.)
  - Date Range: Date picker (default: Last 7 days)
  - Roaster: Searchable dropdown (debounced 300ms)
  - Confidence Threshold: Slider (0.0 - 1.0) to filter by minimum confidence
- **Warning Log Table:**
  - Columns: Time (relative), Roaster (link), Warning Type (badge), Product (link), Confidence Score (with color coding)
  - Confidence color coding: Red `< 0.7`, Amber `0.7-0.9`, Green `> 0.9` (UX Spec section 4.5)
  - **Expandable Warning Details** (using ExpandableTableRow component):
    - Warning type and description
    - Affected product (link to product detail)
    - Confidence score (displayed with color-coded badge)
    - Field(s) affected (list)
    - Extracted value (what was extracted)
    - Source data reference (link to artifact)
    - Actions: "View Product" button, "Accept" button (mark as accepted), "Correct" button (opens edit form), "Flag for Review" button
- **Export Button:** "Export CSV" button (top right) for filtered warnings
- Data fetched from `scrape_artifacts` table where `validation_status = 'warning'` or `validation_warnings IS NOT NULL`
- Parse `validation_warnings` JSON field to display structured warning data
- **Loading State:** Skeleton table during fetch (UX Spec section 6.1)
- **Empty State:** "No warnings found" message (UX Spec section 6.3)

**And** warnings are displayed clearly (distinct from errors, amber color scheme)  
**And** warning details include data quality context (field, extracted value, confidence)  
**And** filters work correctly (date range, roaster, type, confidence threshold)  
**And** page distinguishes warnings from errors (different color scheme, different actions)  
**And** confidence scores are color-coded for quick scanning (UX Spec section 4.5)  
**And** actions allow quick resolution without navigation (Accept, Correct, Flag)

**Prerequisites:** Story 6.1

**Technical Notes:**
- Warning parsing: Parse `validation_warnings` JSON to extract: `warning_type`, `message`, `confidence`, `field`, `extracted_value`, `product_id`, `run_id`
- Confidence display: Use color-coded badge component (red/amber/green based on threshold)
- Summary metrics: Aggregate warnings by type, calculate counts
- Actions: "Accept" updates warning status, "Correct" opens edit form modal (Story 6.6), "Flag" marks for review
- Reference UX Design Specification sections 4.5 (Warnings Page), 5.1 (Metric Card), 5.3 (Expandable Row), 6.1 (Loading States)

---

### Story 6.6: Manual Data Correction

As a **product team member**,  
I want **to manually correct product data**,  
So that **I can fix extraction errors**.

**Acceptance Criteria:**

**Given** dashboard is running  
**When** I correct product data  
**Then** `dashboard/pages/roasters.py` contains (UX Spec sections 4.3, 5.5):
- **Roaster List Table** (UX Spec section 4.3):
  - Columns: Name, Platform (badge), Status (badge), Products Count, Last Run
  - Searchable by name (real-time filtering, debounced 300ms)
  - Filterable by Status (Active/Inactive) and Platform (Shopify/WooCommerce)
  - Expandable rows for roaster details
- **Roaster Details (Expanded):**
  - Configuration: Base URL, Products Endpoint
  - Statistics: Last run, product counts (active/discontinued)
  - Actions: "View Products" button, "Edit Config" button, "Trigger Run" button
- **Product View** (navigated from roaster):
  - Product list table with filters (Status, Search)
  - Columns: Name, Variants, Price Range, Status, Last Updated
  - Click product → Product Detail View (expandable or modal)
  - "Edit" button → Opens Edit Form Modal
- **Edit Form Modal** (using EditFormModal component, UX Spec section 5.5):
  - Modal overlay: Dark background 50% opacity, centered modal (max-width 600px)
  - Form fields for coffee and variant data:
    - Coffee fields: name (text), description (textarea), roast_level (select with enum options), process (select), bean_species (select), status (select), tags (multiselect), etc.
    - Variant fields: weight_g (number), grind (select), price (number), in_stock (checkbox), etc.
  - Field styling: Input height 40px, border `#E0E0E0`, border radius 4px, focus border `#1E88E5` with 2px outline
  - Validation: Inline validation errors below fields (red text `#E53935`), field-level error messages
  - Submit button disabled until form valid
  - **Preview Changes:** Shows diff view before save (what changed)
  - Buttons: Cancel (secondary, closes modal), Save (primary blue, shows loading spinner during save)
  - Loading state: Button shows spinner, form disabled during save
  - Success: Toast notification on save completion, modal closes
  - Error: Error message displayed in modal, form remains open
- **Save Functionality:** 
  - Updates coffee record via `rpc_upsert_coffee`
  - Updates variant records via `rpc_upsert_variant`
  - Updates price via `rpc_insert_price` if changed
  - Shows success toast notification (UX Spec section 6.1)
  - **Undo Action:** Available for 5 seconds after save (UX Spec section 6.4)
- **Validation:** 
  - Validates enum values (roast_level, process, bean_species against database enums)
  - Validates data types (numbers, required fields)
  - Client-side validation before API call
- **Audit Trail:** **REQUIRED** - Always tracks manual corrections (timestamp, user, changes) in `coffees.notes_raw` JSON field
  - Format: `{"manual_correction": {"timestamp": "ISO8601", "user": "user_id", "changes": {"field": "old_value -> new_value"}}}`
  - Audit trail is mandatory, not optional

**And** form loads current product data correctly (pre-populates fields)  
**And** form validates input before saving (inline errors, disabled submit)  
**And** changes are saved successfully (success toast, modal closes)  
**And** changes persist across scraping runs (RPC updates database)  
**And** success/error messages are displayed clearly (toast notifications, UX Spec section 6.1)  
**And** form is accessible: Keyboard navigation (Tab order), focus trap in modal, Esc closes modal (UX Spec section 8.1)  
**And** form is responsive: Full-width inputs on mobile, larger touch targets 44px minimum (UX Spec section 7.2)

**Prerequisites:** Story 6.1, Story 1.7

**Technical Notes:**
- EditFormModal component: Create in `dashboard/components/forms.py` with props: `title`, `fields`, `initialValues`, `onSubmit`, `onCancel`, `validation` (UX Spec section 5.5)
- Form: Use Streamlit `st.form` with `st.form_submit_button`, manage modal state in `st.session_state`
- Field config: Array of field objects with `key`, `label`, `type`, `required`, `options`, `validation` (UX Spec section 5.5)
- Validation: Client-side validation function, enum validation against database enums
- Preview: Show diff view (old vs new values) before save
- Toast notifications: Use Streamlit's `st.success()`, `st.error()` or custom toast component
- Undo: Store previous values, allow undo within 5 seconds (UX Spec section 6.4)
- Reference UX Design Specification sections 4.3 (Roasters Page), 5.5 (Edit Form Modal), 6.1 (Loading States), 6.2 (Error States), 6.4 (Confirmation Patterns), 8.1 (Keyboard Navigation)

---

### Story 6.7: Logs Page

As a **operations team member**,  
I want **to view real-time and historical logs**,  
So that **I can debug issues and monitor system activity**.

**Acceptance Criteria:**

**Given** dashboard is running  
**When** I view the logs page  
**Then** `dashboard/pages/logs.py` displays (UX Spec section 4.6):
- **Filter Bar:**
  - Log Level: Multi-select (DEBUG, INFO, WARNING, ERROR, CRITICAL) with color coding
  - Roaster: Searchable dropdown (debounced 300ms)
  - Run ID: Searchable dropdown (list of recent run IDs)
  - Search: Full-text search across log messages (debounced 300ms, highlights matching text)
- **Log Viewer:**
  - Monospace font ("SF Mono", "Monaco", "Consolas", monospace, UX Spec section 3.2)
  - Log entry format: `[TIMESTAMP] [LEVEL] [MODULE] Message` with context JSON below
  - Color coding by level: DEBUG (gray), INFO (blue `#1E88E5`), WARNING (amber `#FB8C00`), ERROR (red `#E53935`), CRITICAL (dark red)
  - Timestamps: ISO format (clickable to filter by time)
  - Context: Collapsible JSON context below each log entry
- **Features:**
  - **Auto-refresh:** Toggle checkbox, configurable interval (5s, 10s, 30s dropdown)
  - **Follow:** Toggle checkbox for auto-scroll to bottom (for real-time viewing)
  - **Export:** "Export" button downloads filtered logs as text file (preserves formatting)
  - **Clear:** "Clear" button clears displayed logs (doesn't delete from database)
- **Loading State:** Shows "Loading logs..." message during initial fetch (UX Spec section 6.1)
- **Empty State:** "No logs match your filters" message with clear filters button (UX Spec section 6.3)

**And** logs are displayed clearly with color coding  
**And** search highlights matching text  
**And** auto-refresh works correctly (updates at specified interval)  
**And** follow mode auto-scrolls to bottom  
**And** export preserves formatting and includes all filtered logs  
**And** page handles large log volumes efficiently (virtual scrolling if needed, UX Spec section 9.1)

**Prerequisites:** Story 6.1

**Technical Notes:**
- Log source: Query logs from database or log files (depending on implementation)
- Log format: Structured JSON logs with timestamp, level, module, message, context
- Color coding: Use CSS classes or inline styles for log level colors
- Auto-refresh: Use `st.rerun()` with `time.sleep()` or Streamlit's auto-refresh mechanism
- Follow mode: Use JavaScript or Streamlit's scroll behavior to auto-scroll to bottom
- Export: Generate text file with filtered logs, use `st.download_button` for download
- Virtual scrolling: For very long logs, consider pagination or virtual scrolling (UX Spec section 9.1)
- Reference UX Design Specification sections 4.6 (Logs Page), 3.2 (Typography), 6.1 (Loading States), 9.1 (Performance)

---

### Story 6.8: Slack Alert Integration

As a **operations team member**,  
I want **to receive Slack alerts for critical errors**,  
So that **I can fix issues quickly**.

**Acceptance Criteria:**

**Given** Slack webhook URL is configured  
**When** a critical error occurs  
**Then** `src/notifications/slack.py` contains:

**Class: `SlackNotifier`**
- Method: `send_alert(level: str, message: str, context: Dict) -> None` that:
  - Formats message with error details
  - Includes context: run_id, roaster_id, product_id, error message
  - Sends to Slack webhook URL
  - Handles webhook errors gracefully (log error, don't crash)
- Alert levels: `"error"`, `"warning"`, `"info"`
- Critical errors trigger alerts:
  - Run failures (`status = "fail"`)
  - High error rate (>10% errors in run)
  - System failures (database connection, API failures)
- Logs alert sending: `{"level": level, "sent": success, "webhook": webhook_url}`

**And** alerts are sent for critical errors only  
**And** alerts include sufficient context  
**And** webhook errors don't crash the system  
**And** alerts are formatted clearly in Slack

**Prerequisites:** Story 5.1, Story 6.1

**Technical Notes:**
- Slack webhook: Use `requests.post()` to send JSON payload
- Message format: Include title, message, context fields, timestamp
- Error handling: Don't raise exceptions, log errors instead
- Configuration: `SLACK_WEBHOOK_URL` environment variable (optional)
- Reference Architecture document for Slack integration

---

**Epic 6 Summary:**
- **Stories:** 8 stories covering dashboard structure, overview, runs, errors, warnings, logs, manual corrections, and Slack alerts
- **FRs Covered:** FR10, FR11, FR12
- **User Value:** Operations team can monitor system, view errors, and manually correct data
- **Prerequisites:** All previous epics must be complete for dashboard to function

---

## Epic 7: Image Handling & ImageKit Integration

**Goal:** Upload product images to ImageKit CDN and store CDN URLs, with URL-based deduplication to avoid re-uploading existing images. Skip image processing entirely during price-only runs.

**User Value:** After this epic, product images are served from ImageKit CDN for better performance and reliability, with automatic deduplication to minimize API calls and costs.

**FRs Covered:** Image handling (part of P0 fields - images)

**Note:** Only processes images during full cadence runs. Price-only runs skip image processing entirely.

### Story 7.1: ImageKit Upload Integration

As a **data team member**,  
I want **product images uploaded to ImageKit CDN**,  
So that **images are served from a reliable CDN with better performance**.

**Acceptance Criteria:**

**Given** product images are extracted from platform APIs  
**When** I process images during a full cadence run  
**Then** `src/imagekit/imagekit_client.py` contains:

**Class: `ImageKitClient`**
- Initializes ImageKit client using environment variables: `IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`
- Method: `async upload_image_from_url(image_url: str) -> Optional[str]` that:
  - Uploads image from URL to ImageKit CDN (no local download required)
  - Returns `imagekit_url` (CDN URL) on success
  - Returns `None` on failure (doesn't raise exception)
  - Handles API errors: retries up to 3 times with exponential backoff (1s, 2s, 4s)
  - Handles rate limits: waits and retries if rate limited
  - Logs upload attempts: `{"image_url": url, "success": success, "imagekit_url": imagekit_url}`

**Method: `async process_images_for_coffee(coffee_id: str, image_urls: List[str], run_type: str) -> List[str]`**
- Checks `run_type` - if `"price_cadence"`, skips processing entirely (returns empty list)
- For each image URL:
  - Queries database: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
  - If `imagekit_url` exists: Skip upload, reuse existing `imagekit_url`
  - If `imagekit_url` doesn't exist: Upload to ImageKit via `upload_image_from_url()`
  - If upload succeeds: Store `imagekit_url`
  - If upload fails: Use original `url` (fallback)
  - Calls `rpc_upsert_coffee_image(p_coffee_id=coffee_id, p_url=image_url, p_imagekit_url=imagekit_url)` where `imagekit_url` is CDN URL or None
- Returns list of `imagekit_url`s (or original URLs if upload failed)
- Handles errors gracefully: Log error, continue with next image (don't block scraping)

**And** function only processes images during full cadence runs (`run_type != 'price_cadence'`)  
**And** function checks database before uploading (URL-based deduplication)  
**And** function handles upload failures gracefully (fallback to original URL)  
**And** function uses retry logic for transient failures  
**And** function logs all operations with context

**Prerequisites:** Story 1.7 (RPC wrappers), Story 4.5 (Image association)

**Technical Notes:**
- ImageKit SDK: Use `imagekitio` Python library
- Upload from URL: ImageKit supports uploading directly from URL (no local download needed)
- Deduplication: Simple database query before upload (no hash computation needed)
- Fallback: Always store original `url` even if ImageKit upload fails
- Error handling: Don't raise exceptions, return None and log errors
- Reference Epic F document for simplified approach

---

### Story 7.2: Price-Only Runs Skip Image Processing

As a **system administrator**,  
I want **price-only runs to skip image processing entirely**,  
So that **price cadence runs complete quickly without unnecessary API calls**.

**Acceptance Criteria:**

**Given** a price cadence run is executing (`run_type = 'price_cadence'`)  
**When** the orchestrator processes products  
**Then** image processing is skipped:
- Check `scrape_runs.run_type == 'price_cadence'` before calling image processing functions
- Skip entire image association step in orchestrator (Story 4.5)
- `process_images_for_coffee()` method returns empty list immediately if `run_type == 'price_cadence'`
- Log: `"Skipping image processing for price-only run"` with context: `{"run_id": run_id, "run_type": "price_cadence"}`
- No ImageKit API calls made during price cadence runs
- No database queries for image deduplication during price cadence runs

**And** code guards prevent image upload calls during `price_cadence` runs  
**And** test asserts image upload function not called during price-only run  
**And** logs clearly indicate images skipped for price-only runs  
**And** price cadence runs complete faster (no image processing overhead)

**Prerequisites:** Story 7.1, Story 5.1 (Orchestrator)

**Technical Notes:**
- Guard: Check `run_type` at orchestrator level before calling image processing
- Early return: `process_images_for_coffee()` checks run type first, returns immediately if price-only
- Testing: Unit test for price cadence path, integration test for full price-only run
- Performance: Price cadence should complete in <2 hours (no image processing overhead)
- Reference Epic F document for price-only guard requirements

---

**Epic 7 Summary:**
- **Stories:** 2 stories covering ImageKit upload integration and price-only skip guard
- **FRs Covered:** Image handling (P0 fields)
- **User Value:** Product images served from ImageKit CDN with automatic deduplication
- **Prerequisites:** Epic 4 (Image association) and Epic 5 (Orchestrator) must be complete

---

## Epic 8: Audit Trail & Enhanced Error Parsing

**Goal:** Provide comprehensive audit trail viewing and reporting capabilities, plus enhanced error parsing with pattern detection to improve operational visibility and troubleshooting efficiency.

**User Value:** After this epic, operations and data teams can view complete audit trails of manual corrections, track who changed what and when, generate audit reports, and benefit from enhanced error parsing that automatically detects patterns and categorizes errors for faster resolution.

**FRs Covered:** Enhanced audit trail (extends FR12), Enhanced error tracking (extends FR11)

**Note:** Performance optimization not required - system handles ~200 roasters with 2000-3000 products efficiently.

### Story 8.1: Audit Trail Viewing & Reporting Page

As a **data team member**,  
I want **to view and report on audit trails of manual corrections**,  
So that **I can track who changed what data and when, ensuring data integrity and compliance**.

**Acceptance Criteria:**

**Given** dashboard is running and manual corrections exist in `coffees.notes_raw`  
**When** I navigate to the audit trail page  
**Then** `dashboard/pages/audit_trail.py` displays:

**Filter Bar (using FilterBar component):**
- Date Range: Date picker (default: Last 30 days), `st.date_input` with range selection
- User: Searchable dropdown (filters as you type, debounced 300ms) - extracts unique users from `manual_corrections` array
- Roaster: Searchable dropdown (filters as you type, debounced 300ms)
- Coffee: Searchable text input (filters by coffee name)
- Field Changed: Multi-select (roast_level, process, bean_species, name, description, etc.) - extracts unique field names from changes
- Apply/Reset buttons on right, active filters show count badge
- Horizontal layout, wraps on mobile

**Audit Trail Table:**
- Columns: Timestamp (relative: "2h ago"), User, Roaster (link), Coffee (link), Field Changed (badge), Old Value → New Value, Actions (View Details, Revert)
- Table styling: Header semibold gray background `#F5F5F5`, alternating rows, hover highlight `#E3F2FD`, cell padding 12px vertical 16px horizontal
- Sortable columns (click header to sort)
- Data fetched from `coffees` table where `notes_raw->>'manual_corrections' IS NOT NULL`
- Parse `notes_raw.manual_corrections` JSON array to display structured audit data
- Each row represents one correction entry from the array
- Sorting: By timestamp (newest first) by default

**Expandable Details (using ExpandableTableRow component):**
- Chevron icon (▶ collapsed, ▼ expanded), smooth animation
- Expanded section: Light gray background `#F5F5F5`, 24px padding, indented content
- Details include:
  - Full correction object (JSON formatted, readable)
  - All fields changed in this correction (if multiple fields changed)
  - Coffee ID, Variant IDs (if variant fields changed)
  - Related corrections: Link to view all corrections for this coffee
  - Actions: "View Coffee" button (link to roasters page), "Revert This Change" button

**Grouping Options:**
- Group by User: Corrections grouped by user with counts (e.g., "alice (15)", "bob (8)")
- Group by Field: Corrections grouped by field changed with counts (e.g., "roast_level (12)", "process (6)")
- Group by Roaster: Corrections grouped by roaster with counts
- Collapsible groups with expand/collapse all toggle
- Group headers show correction count

**Pagination:**
- 50 items per page
- Use `st.pagination` or manual with session state
- Store page number in `st.session_state`
- Pagination works with grouping (groups count as items)

**Export Functionality:**
- "Export CSV" button (top right) for filtered results
- Exports all filtered audit entries with all columns
- CSV includes: Timestamp, User, Roaster, Coffee, Field Changed, Old Value, New Value, Full Correction JSON

**Filter Persistence:**
- Store filters in `st.session_state`
- Persist filters in URL query parameters (shareable URLs)
- Filters restore on page reload

**Loading States:**
- Skeleton table during data fetch
- Loading spinner during filter application

**Empty States:**
- "No audit entries found" message with filters hint
- "Clear Filters" button in empty state
- Graceful handling when no corrections exist

**Performance:**
- Page loads quickly (<3 seconds)
- Handles audit trail data efficiently (pagination, grouping, lazy loading)
- Caching: Cache filter options, stale-while-revalidate for audit data

**Responsive:**
- Horizontal scroll on mobile, card layout alternative
- Table adapts to screen size
- Filter bar wraps on mobile

**And** filters persist in session state and URL  
**And** page handles loading and empty states gracefully  
**And** export generates correct CSV with all audit data  
**And** grouping works correctly with pagination  
**And** expandable details show full correction context

**Prerequisites:** Story 6.6 (Manual Data Correction - audit trail storage)

**Technical Notes:**
- **Data Query:** Query `coffees` table where `notes_raw->>'manual_corrections' IS NOT NULL`
- **JSON Parsing:** Parse `notes_raw.manual_corrections` array - each entry is `{"timestamp": "...", "user": "...", "changes": {...}}`
- **Flattening:** Each correction entry in array becomes one table row (if coffee has 3 corrections, show 3 rows)
- **Field Extraction:** Extract unique field names from `changes` object keys for filter dropdown
- **User Extraction:** Extract unique users from `manual_corrections` array for filter dropdown
- **Revert Functionality:** "Revert This Change" button restores old value from audit entry (calls `rpc_upsert_coffee` with old value, adds revert entry to audit trail)
- **Database:** Use Supabase JSON operators: `notes_raw->>'manual_corrections'` for filtering, `jsonb_array_elements()` for flattening
- **Performance:** With ~200 roasters and 2000-3000 products, query performance is acceptable without special optimization
- **Reference UX Design Specification:** Sections 5.3 (Expandable Row), 5.4 (Filter Bar), 6.1 (Loading States), 6.3 (Empty States), 7.2 (Responsive Design), 9.1 (Performance), 9.2 (Caching), 10.1 (Streamlit Considerations)
- **Reference Epic 6 Tech Spec:** Dashboard structure, component library, filter patterns, table patterns

---

### Story 8.2: Enhanced Error Parsing & Pattern Detection

As an **operations team member**,  
I want **enhanced error parsing with automatic pattern detection**,  
So that **I can quickly identify error patterns, categorize errors more accurately, and resolve issues faster**.

**Acceptance Criteria:**

**Given** dashboard is running and errors exist in `scrape_artifacts.validation_errors`  
**When** I view the errors page  
**Then** `dashboard/pages/errors.py` includes enhanced error parsing:

**Enhanced Error Parsing (`parse_validation_errors` function):**
- **Pattern Detection:** Automatically detect common error patterns:
  - API errors: "Connection timeout", "429 Too Many Requests", "500 Internal Server Error", "SSL certificate", "DNS resolution"
  - Parse errors: "JSON decode error", "HTML parse error", "Missing required field", "Invalid format"
  - Validation errors: "Field validation failed", "Enum value mismatch", "Type mismatch", "Range violation"
  - Database errors: "Foreign key constraint", "Unique constraint", "Null constraint", "Check constraint"
  - Network errors: "Connection refused", "Connection reset", "Host unreachable", "Timeout"
- **Error Categorization:** Automatically categorize errors into types:
  - **API Error:** HTTP errors, API rate limits, API timeouts
  - **Parse Error:** JSON/HTML parsing failures, format mismatches
  - **Validation Error:** Data validation failures, enum mismatches, type errors
  - **Database Error:** Database constraint violations, transaction failures
  - **Network Error:** Connection failures, DNS issues, timeouts
  - **System Error:** Unexpected exceptions, memory errors, system failures
- **Error Severity:** Automatically assign severity levels:
  - **Critical:** System failures, database corruption, data loss
  - **Error:** API failures, validation failures, parse errors
  - **Warning:** Retryable errors, transient failures, recoverable issues
- **Error Grouping:** Group similar errors together:
  - Same error message pattern (normalized)
  - Same error type
  - Same roaster
  - Same time window (within 1 hour)

**Pattern Detection Rules:**
- **API Pattern:** Match against: `"timeout"`, `"429"`, `"500"`, `"502"`, `"503"`, `"SSL"`, `"certificate"`, `"DNS"`
- **Parse Pattern:** Match against: `"JSON"`, `"decode"`, `"parse"`, `"HTML"`, `"missing"`, `"required"`, `"format"`
- **Validation Pattern:** Match against: `"validation"`, `"enum"`, `"type"`, `"range"`, `"constraint"`
- **Database Pattern:** Match against: `"foreign key"`, `"unique"`, `"null"`, `"check"`, `"constraint"`, `"transaction"`
- **Network Pattern:** Match against: `"connection"`, `"refused"`, `"reset"`, `"unreachable"`, `"timeout"`, `"DNS"`
- **Case-insensitive matching:** All pattern matching is case-insensitive
- **Pattern priority:** More specific patterns checked first (e.g., "429 Too Many Requests" before generic "timeout")

**Error Metadata Extraction:**
- Extract error context: What operation was running (extraction, validation, storage)
- Extract affected entity: Coffee ID, Variant ID, Run ID, Roaster ID
- Extract error stack trace: Full traceback for debugging
- Extract error timestamp: When error occurred (from artifact or run)
- Extract retry information: Is error retryable? (transient vs permanent)

**Error Pattern Summary:**
- Display pattern summary at top of errors page:
  - "API Errors: 15 (Connection timeout: 8, Rate limit: 4, Server error: 3)"
  - "Parse Errors: 8 (JSON decode: 5, Missing field: 3)"
  - "Validation Errors: 12 (Enum mismatch: 7, Type error: 5)"
  - Clickable pattern links filter errors by pattern
- Pattern counts update based on current filters
- Pattern summary shows trends (e.g., "API Errors increased 50% in last hour")

**Enhanced Error Display:**
- Error type badge shows detected category (API, Parse, Validation, Database, Network, System)
- Error severity badge shows detected severity (Critical, Error, Warning)
- Error pattern badge shows detected pattern (e.g., "Connection Timeout", "JSON Decode", "Enum Mismatch")
- Error message shows human-readable description (not raw exception)
- Error context shows what was happening when error occurred
- Error grouping shows similar errors grouped together

**Pattern-Based Filtering:**
- Add "Error Pattern" filter to filter bar:
  - Multi-select dropdown with detected patterns
  - Shows pattern counts (e.g., "Connection Timeout (8)")
  - Filters errors by detected pattern
- Add "Error Severity" filter to filter bar:
  - Multi-select dropdown (Critical, Error, Warning)
  - Filters errors by detected severity

**Pattern Detection Configuration:**
- Pattern rules stored in `dashboard/config/error_patterns.yaml`:
  ```yaml
  patterns:
    api:
      - name: "Connection Timeout"
        keywords: ["timeout", "timed out", "connection timeout"]
        category: "API Error"
        severity: "Error"
        retryable: true
      - name: "Rate Limit"
        keywords: ["429", "rate limit", "too many requests"]
        category: "API Error"
        severity: "Warning"
        retryable: true
    parse:
      - name: "JSON Decode"
        keywords: ["json", "decode", "parse error"]
        category: "Parse Error"
        severity: "Error"
        retryable: false
  ```
- Pattern rules are configurable (can add new patterns without code changes)
- Pattern rules loaded at page initialization, cached for performance

**And** pattern detection works for all error types  
**And** error categorization is accurate (tested against sample errors)  
**And** pattern summary updates based on filters  
**And** pattern-based filtering works correctly  
**And** pattern rules are configurable via YAML file  
**And** enhanced error display shows all metadata  
**And** error grouping groups similar errors together

**Prerequisites:** Story 6.4 (Error Tracking Page)

**Technical Notes:**
- **Pattern Detection:** Use regex or string matching against error messages (case-insensitive)
- **Pattern Priority:** Check more specific patterns first, then generic patterns
- **Error Categorization:** Map detected patterns to error categories and severity levels
- **Pattern Rules:** Store pattern rules in YAML file for easy configuration
- **Performance:** Pattern detection runs on error data fetch (cached results), acceptable performance for ~200 roasters
- **Backward Compatibility:** Enhanced parsing works with existing error data (no migration needed)
- **Error Grouping:** Group errors by normalized error message pattern (remove timestamps, IDs, etc. from message)
- **Pattern Summary:** Calculate pattern counts from filtered errors, update dynamically
- **Reference UX Design Specification:** Sections 5.4 (Filter Bar), 6.1 (Loading States), 9.1 (Performance), 9.2 (Caching)
- **Reference Epic 6 Tech Spec:** Error tracking page structure, error parsing patterns, filter patterns

---

**Epic 8 Summary:**
- **Stories:** 2 stories covering audit trail viewing/reporting and enhanced error parsing with pattern detection
- **FRs Covered:** Enhanced audit trail (extends FR12), Enhanced error tracking (extends FR11)
- **User Value:** Complete audit trail visibility and enhanced error parsing for faster troubleshooting and data integrity compliance
- **Prerequisites:** Epic 6 (Monitoring Dashboard) must be complete - specifically Story 6.6 (Manual Data Correction) for audit trail and Story 6.4 (Error Tracking Page) for error parsing

---

## FR Coverage Matrix

| FR | Description | Epic | Story |
|---|---|---|---|
| FR1 | Platform Product Discovery | Epic 1 | Story 1.3 (Shopify), Story 1.4 (WooCommerce) |
| FR2 | Database Integration | Epic 1, Epic 4 | Story 1.5-1.8 (RPC wrappers), Story 4.2-4.6 (data storage) |
| FR3 | HTML Page Fetching | Epic 2 | Story 2.1 (Crawl4ai), Story 2.2 (artifact storage) |
| FR4 | Product Availability Verification | Epic 2 | Story 2.3 (HTML verifier) |
| FR5 | Coffee Product Classification | Epic 2 | Story 2.4-2.7 (classification, filtering) |
| FR6 | LLM-Based Data Extraction | Epic 3 | Story 3.1-3.4 (P0/P1/P2 extraction, application) |
| FR7 | Data Normalization | Epic 4 | Story 4.1 (variant normalization), Story 1.9-1.11 (normalizers) |
| FR8 | Automated Scheduling | Epic 5 | Story 5.2 (APScheduler), Story 5.3 (price cadence) |
| FR9 | Manual Run Triggering | Epic 5 | Story 5.4 (manual trigger) |
| FR10 | Monitoring Dashboard | Epic 6 | Story 6.1-6.3 (dashboard, overview, runs), Story 6.7 (logs) |
| FR11 | Error Tracking & Alerts | Epic 6 | Story 6.4 (errors), Story 6.8 (Slack alerts) |
| FR12 | Manual Data Correction | Epic 6, Epic 8 | Story 6.6 (manual corrections), Story 8.1 (audit trail viewing) |
| Image Handling | ImageKit CDN Upload | Epic 7 | Story 7.1 (ImageKit integration), Story 7.2 (price-only skip) |
| Enhanced Audit Trail | Audit Trail Viewing & Reporting | Epic 8 | Story 8.1 (audit trail page) |
| Enhanced Error Parsing | Error Pattern Detection | Epic 8 | Story 8.2 (enhanced error parsing) |

---

## Summary

This epic breakdown decomposes the ICB Scraping System v4 PRD into **47 implementable stories** organized into **8 epics**:

1. **Epic 1: Foundation** (12 stories) - Project setup, platform adapters, database integration, data normalizers, error handling utilities
2. **Epic 2: HTML Verification & Classification** (7 stories) - Coffee classification (API data, before HTML), HTML fetching (coffee products only), Supabase Storage artifact storage, verification, filtering
3. **Epic 3: LLM Extraction** (4 stories) - P0/P1/P2 field extraction, enrichment application
4. **Epic 4: Data Normalization & Storage** (6 stories) - Variant normalization, coffee/variant/image/flavor note creation, price storage
5. **Epic 5: Orchestration & Scheduling** (5 stories) - Orchestrator, scheduler, price cadence, manual triggers, concurrency
6. **Epic 6: Monitoring & Operations** (8 stories) - Dashboard, overview, runs, errors, warnings, logs, manual corrections, Slack alerts
7. **Epic 7: Image Handling** (2 stories) - ImageKit CDN upload, URL-based deduplication, price-only skip
8. **Epic 8: Audit Trail & Enhanced Error Parsing** (2 stories) - Audit trail viewing/reporting, enhanced error parsing with pattern detection

**All functional requirements from the PRD are covered** by at least one story, ensuring complete implementation coverage.

**Epic Sequencing:**
- Epic 1 must complete first (foundation)
- Epic 2 depends on Epic 1 (HTML fetching needs adapters)
- Epic 3 depends on Epic 2 (classification must complete before LLM extraction)
- Epic 4 depends on Epic 3 (enrichments must be stored before application)
- Epic 5 depends on Epic 4 (orchestration needs all components)
- Epic 6 depends on Epic 5 (dashboard needs run data)
- Epic 7 depends on Epic 4 and Epic 5 (image association needs RPC wrappers, orchestrator needs run type check)
- Epic 8 depends on Epic 6 (audit trail viewing needs manual corrections, enhanced error parsing needs error tracking page)

**Story Sizing:**
- All stories are sized for single dev agent completion
- Stories include detailed acceptance criteria with BDD format
- Stories include technical implementation notes
- Stories include prerequisites (backward dependencies only)

**Context Incorporated:**
- ✅ PRD requirements (all FRs mapped)
- ✅ Architecture technical decisions (RPC functions, data models, tech stack)
- ✅ Product brief vision and goals
- ✅ UX Design interaction patterns (component specs, layouts, responsive design, accessibility)

**Next Steps:**
- Ready for Phase 4: Sprint Planning and Implementation
- Stories can be assigned to development agents
- Use `create-story` workflow to generate detailed implementation plans for individual stories

---

_For implementation: Use the `create-story` workflow to generate individual story implementation plans from this epic breakdown._

_This document will be updated after UX Design workflow (if UI needed) to incorporate interaction details._
