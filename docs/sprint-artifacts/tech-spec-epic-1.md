# Epic Technical Specification: Foundation - Project Setup & Platform Adapters

Date: 2024-12-19
Author: GT
Epic ID: 1
Status: Draft

---

## Overview

Epic 1 establishes the foundational infrastructure for the ICB Scraping System v4, delivering core platform adapters for Shopify and WooCommerce, database integration via Supabase RPC functions, and essential data normalization utilities. This epic enables automated product discovery from roaster websites, eliminating manual product tracking and establishing the data pipeline foundation for subsequent epics.

The epic covers FR1 (Platform Product Discovery) and partial FR2 (Database Integration), delivering the critical infrastructure components that enable product discovery, data storage, and normalization. After completion, the system can automatically discover products from Shopify and WooCommerce platforms and store basic product data in the Supabase database.

## Objectives and Scope

### In Scope

- **Project Structure:** Complete Python project setup with proper directory structure, dependencies, and configuration files
- **Platform Adapters:** Base adapter interface and implementations for Shopify and WooCommerce platforms
- **Database Integration:** Supabase client singleton and RPC function wrappers for run management, data operations, and artifact storage
- **Data Normalization:** Utilities for weight conversion (g/kg/oz/lb), grind mapping (enum normalization), and price conversion (Shopify strings, WooCommerce paise to INR)
- **Error Handling:** Standard error handling utilities with retry logic and exponential backoff
- **Product Discovery:** Automatic product discovery via platform APIs with pagination support
- **Data Storage:** Coffee, variant, image, and price data storage via RPC functions

### Out of Scope

- HTML scraping and verification (Epic 2)
- LLM-based extraction (Epic 3)
- Coffee classification (Epic 2)
- Orchestration and scheduling (Epic 5)
- Monitoring dashboard (Epic 6)
- ImageKit CDN integration (Epic 7)

## System Architecture Alignment

This epic implements the foundational layer of the architecture, establishing:

- **Adapter Layer:** `src/adapters/` - Base adapter interface and platform-specific implementations (Shopify, WooCommerce)
- **Database Layer:** `src/database/` - Supabase client singleton and RPC function wrappers
- **Normalization Layer:** `src/extractors/normalizers.py` - Data normalization utilities
- **Utility Layer:** `src/utils/` - Error handling, logging, and validation utilities

The architecture follows a modular, adapter-based pattern where platform-specific logic is isolated in adapters, database operations are abstracted via RPC wrappers, and data normalization is centralized in reusable utilities. All components use Python 3.11+ with type hints, structured logging, and consistent error handling patterns.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **Base Adapter** | `src/adapters/base.py` | Defines abstract interface for platform adapters | N/A | Abstract base class | Dev |
| **Shopify Adapter** | `src/adapters/shopify.py` | Discovers products from Shopify API, handles pagination | `base_url`, `products_endpoint` | `List[Product]` | Dev |
| **WooCommerce Adapter** | `src/adapters/woocommerce.py` | Discovers products from WooCommerce API, handles variable products | `base_url`, `products_endpoint` | `List[Product]` | Dev |
| **Supabase Client** | `src/database/supabase_client.py` | Singleton Supabase client, connection management | Environment variables | Supabase client instance | Dev |
| **RPC Wrappers** | `src/database/rpc_calls.py` | RPC function wrappers for run management, data operations, artifacts | Function-specific parameters | UUIDs (coffee_id, variant_id, etc.) | Dev |
| **Weight Normalizer** | `src/extractors/normalizers.py` | Converts weights to grams (handles g/kg/oz/lb) | `weight_value`, `unit` | `int` (grams) | Dev |
| **Grind Normalizer** | `src/extractors/normalizers.py` | Maps grind values to enum | `grind_value` | `Optional[str]` (enum value) | Dev |
| **Price Normalizer** | `src/extractors/normalizers.py` | Converts prices to INR (Shopify strings, WooCommerce paise) | `price_value`, `platform` | `float` (INR) | Dev |
| **Error Handler** | `src/utils/error_handler.py` | Retry logic, error handling utilities | Function, max_attempts, delay | Function result or error dict | Dev |

### Data Models and Contracts

#### Product Dataclass
```python
@dataclass
class Product:
    platform_product_id: str  # Platform-specific product ID (as string)
    name: str                   # Product name
    handle: str                 # URL slug/handle
    description: str            # Product description (HTML preserved)
    variants: List[Dict]        # Raw variant data from platform
    images: List[str]           # Image URLs
    url: str                    # Product page URL
```

#### Database Schema (Key Tables)

**scrape_runs:**
- `id` (UUID, primary key)
- `source_id` (UUID, foreign key to `product_sources.id` - NOT directly to roasters)
- `started_at` (timestamp)
- `finished_at` (timestamp, nullable)
- `status` (run_status_enum: `ok`, `partial`, `fail`)
- `stats_json` (JSON, nullable)
- `run_type` (string, nullable)

**coffees:**
- `id` (UUID, primary key)
- `roaster_id` (UUID, foreign key)
- `platform_product_id` (string, unique per roaster)
- `name` (string)
- `slug` (string)
- `description_md` (text)
- `is_coffee` (boolean, nullable) - Coffee classification flag
- Additional fields for P0/P1/P2 data

**variants:**
- `id` (UUID, primary key)
- `coffee_id` (UUID, foreign key)
- `platform_variant_id` (string, nullable) - Can be NULL initially
- `sku` (string, required, non-nullable - use empty string if not available)
- `weight_g` (integer)
- `grind` (grind_enum, nullable)
- `price_current` (numeric, updated via trigger/view)
- Conflict resolution: `(coffee_id, platform_variant_id)` if NOT NULL, else `(coffee_id, weight_g, pack_count, grind)`

**scrape_artifacts:**
- `id` (UUID, primary key)
- `scrape_run_id` (UUID, foreign key to `scrape_runs.id` - note: column name is `scrape_run_id`, not `run_id`)
- `url` (string)
- `http_status` (integer)
- `body_len` (integer)
- `artifact_data` (JSON, nullable) - Stores `p_saved_json` from RPC call
- `saved_html_path` (string, nullable) - Local filesystem path

### APIs and Interfaces

#### BaseAdapter Interface
```python
class BaseAdapter(ABC):
    @abstractmethod
    def discover_products(base_url: str, products_endpoint: str) -> List[Product]:
        """Discover all products from platform API."""
        pass
    
    @abstractmethod
    def get_product_html_url(product: Product, base_url: str) -> str:
        """Construct product page URL."""
        pass
    
    @abstractmethod
    def normalize_variant(variant_data: Dict) -> Dict:
        """Normalize platform-specific variant data."""
        pass
```

#### Supabase RPC Functions

**Run Management:**
- `rpc_scrape_run_start(p_source_id: str) -> str` - Returns run_id (UUID string)
  - **Critical:** Takes `product_sources.id`, not `roasters.id` directly
- `rpc_scrape_run_finish(p_run_id: str, p_stats: Dict, p_status: str) -> None`
  - Status values: `"ok"`, `"partial"`, `"fail"`

**Data Operations:**
- `rpc_upsert_coffee(**coffee_data) -> str` - Returns coffee_id
  - Required: `p_roaster_id`, `p_platform_product_id`, `p_name`, `p_slug`, `p_description_md`, `p_direct_buy_url`, `p_bean_species`, `p_process`, `p_roast_level`, `p_process_raw`, `p_roast_level_raw`, `p_roast_style_raw`
  - Optional: `p_status`, `p_is_coffee`, `p_tags`, `p_varieties`, `p_region`, `p_country`, `p_altitude`, `p_acidity`, `p_body`, `p_flavors`, etc.
  - **Note:** `p_is_coffee` parameter supported (migration 002). If NULL, defaults to `true` on INSERT, keeps existing value on UPDATE.
- `rpc_upsert_variant(**variant_data) -> str` - Returns variant_id
  - Required: `p_coffee_id`, `p_sku` (use empty string `""` if not available), `p_weight_g`
  - Optional: `p_platform_variant_id` (can be NULL - uses different conflict resolution), `p_grind`, `p_pack_count`, `p_price`, `p_currency`, `p_in_stock`, etc.
  - **Conflict Resolution:** If `p_platform_variant_id` is NULL, uses `(coffee_id, weight_g, pack_count, grind)`; if NOT NULL, uses `(coffee_id, platform_variant_id)`
- `rpc_upsert_coffee_image(**image_data) -> str` - Returns image_id
  - Required: `p_coffee_id`, `p_image_url`, `p_alt_text` (optional, can be empty string)
- `rpc_insert_price(**price_data) -> str` - Returns price_id
  - Required: `p_variant_id`, `p_price`, `p_currency`
  - **Note:** Updates `variants.price_current` via database trigger/view automatically

**Artifact Storage:**
- `rpc_record_artifact(**artifact_data) -> str` - Returns artifact_id
  - Required: `p_body_len`, `p_http_status`, `p_run_id` (references `scrape_runs.id`), `p_url`
  - Optional: `p_saved_html_path`, `p_saved_json` (stored as `artifact_data` JSON field)
  - **Critical:** Parameter is `p_run_id` but stored in `scrape_artifacts.scrape_run_id` column

#### Normalization Functions

```python
def normalize_weight(weight_value: Union[str, int, float], unit: str) -> int:
    """Convert weight to grams. Returns integer grams."""
    # Handles: g, kg, oz, lb, lbs, gram, grams, kilogram, kilograms, ounce, ounces, pound, pounds
    # Conversion: kg → *1000, oz → *28.3495, lb → *453.592

def normalize_grind(grind_value: Optional[str]) -> Optional[str]:
    """Map grind value to enum. Returns enum value or None."""
    # Maps to: whole_bean, coarse, medium_coarse, medium, medium_fine, fine, extra_fine, espresso, turksh

def normalize_price(price_value: Union[str, int, float], platform: str) -> float:
    """Convert price to INR. Returns float."""
    # Shopify: float(price_value) - handles strings like "599.00"
    # WooCommerce: float(price_value) / 100.0 - converts paise to INR
```

### Workflows and Sequencing

#### Product Discovery Flow

1. **Initialize Adapter**
   - Create adapter instance (ShopifyAdapter or WooCommerceAdapter)
   - Configure base_url and products_endpoint

2. **Discover Products**
   - Call `discover_products(base_url, products_endpoint)`
   - **Shopify:** Fetch `/products.json?page=1`, handle pagination (250 per page)
   - **WooCommerce:** Fetch `/wp-json/wc/v3/products?per_page=100&page=1`, handle pagination
   - **WooCommerce Variable Products:** If `type == "variable"`, fetch `/wp-json/wc/v3/products/{id}/variations`
   - Extract product data and map to Product dataclass
   - Return list of Product instances

3. **Error Handling**
   - Retry on HTTP errors (3 attempts, exponential backoff: 1s, 2s, 4s)
   - Rate limiting: Shopify (2 req/sec), WooCommerce (1 req/sec)
   - Log errors with context (roaster_id, product_count)

#### Database Storage Flow

1. **Start Run**
   - Call `rpc_scrape_run_start(p_source_id)` where `source_id` references `product_sources.id`
   - Receive `run_id` (UUID string)
   - Log run start

2. **Store Products**
   - For each Product:
     - Normalize variant data (weight, grind, price)
     - Call `rpc_upsert_coffee(**coffee_data)` → get `coffee_id`
     - For each variant:
       - Call `rpc_upsert_variant(**variant_data)` → get `variant_id`
       - Call `rpc_insert_price(**price_data)` → updates `variants.price_current`
     - For each image:
       - Call `rpc_upsert_coffee_image(**image_data)`

3. **Finish Run**
   - Calculate stats: `{"products_found": N, "products_processed": M, "errors": E}`
   - Determine status: `"ok"` (no errors), `"partial"` (some errors), `"fail"` (critical failure)
   - Call `rpc_scrape_run_finish(run_id, stats, status)`
   - Log run completion

## Non-Functional Requirements

### Performance

- **Product Discovery:** Handle roasters with 1000+ products (pagination support required)
- **API Rate Limits:** 
  - Shopify: Max 2 requests/second
  - WooCommerce: Max 1 request/second
- **Database Operations:** Batch operations where possible to reduce round trips
- **Retry Delays:** Exponential backoff (1s, 2s, 4s) for transient failures
- **Target:** Discover 100 products in <30 seconds (with rate limiting)

### Security

- **API Keys:** Store Supabase credentials in environment variables (`.env` file, gitignored)
- **Service Role Key:** Use Supabase service role key for RPC calls (not user key)
- **Input Validation:** Validate all RPC function parameters before calling
- **Error Messages:** Don't expose sensitive information in error messages
- **SQL Injection:** RPC functions are protected (parameterized queries)

### Reliability/Availability

- **Retry Logic:** 3 attempts with exponential backoff for transient failures
- **Error Handling:** Graceful degradation - log errors, continue processing other products
- **Connection Pooling:** Supabase client handles connection pooling automatically
- **Transaction Safety:** RPC functions are transaction-safe
- **Data Integrity:** Upsert logic handles duplicate products/variants correctly

### Observability

- **Structured Logging:** JSON format logs with context (roaster_id, product_id, run_id)
- **Log Levels:** INFO (normal operations), WARNING (retries, non-fatal errors), ERROR (failures)
- **Metrics:** Track products discovered per roaster, API call counts, error rates
- **Error Context:** Include roaster_id, product_id, run_id in all error logs
- **Run Tracking:** All runs tracked in `scrape_runs` table with status and stats

## Dependencies and Integrations

### Python Dependencies

- **supabase>=2.0.0** - Supabase Python client for database operations
- **requests>=2.31.0** - HTTP client for API calls (Shopify, WooCommerce)
- **python-dotenv>=1.0.0** - Environment variable management
- **pyyaml>=6.0.0** - YAML configuration file parsing
- **pydantic>=2.0.0** - Data validation (optional, for type validation)

### External Services

- **Supabase (PostgreSQL):** Database and RPC functions
  - Connection: Via `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` environment variables
  - RPC Functions: See APIs section above
- **Shopify API:** Product discovery endpoint `/products.json`
- **WooCommerce REST API:** Product discovery endpoint `/wp-json/wc/v3/products`

### Environment Variables

Required:
- `SUPABASE_URL` - Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key (for RPC calls)

Optional:
- `LOG_LEVEL` - Logging level (default: INFO)

## Acceptance Criteria (Authoritative)

1. **AC1.1:** Project structure created with all required directories (`src/`, `dashboard/`, `tests/`, `config/`, `scripts/`) and files (`requirements.txt`, `pyproject.toml`, `.gitignore`, `README.md`)

2. **AC1.2:** Base adapter interface (`BaseAdapter`) defined with abstract methods `discover_products()`, `get_product_html_url()`, `normalize_variant()`, and `Product` dataclass

3. **AC1.3:** Shopify adapter discovers products from `/products.json` endpoint, handles pagination (250 per page), extracts all product fields, handles HTTP errors with retry logic (3 attempts, exponential backoff), respects rate limits (2 req/sec)

4. **AC1.4:** WooCommerce adapter discovers products from `/wp-json/wc/v3/products` endpoint, handles pagination (100 per page), fetches variations for variable products, converts paise prices to INR (divide by 100), handles HTTP errors with retry logic, respects rate limits (1 req/sec)

5. **AC1.5:** Supabase client singleton implemented, loads environment variables from `.env`, raises `DatabaseError` if credentials missing, returns same instance on multiple calls

6. **AC1.6:** RPC wrapper `start_scrape_run(source_id)` calls `rpc_scrape_run_start(p_source_id)` and returns `run_id` (UUID string)

7. **AC1.7:** RPC wrapper `finish_scrape_run(run_id, stats, status)` calls `rpc_scrape_run_finish()` with validated status (`ok`/`partial`/`fail`) and stats dictionary

8. **AC1.8:** RPC wrapper `upsert_coffee(coffee_data)` calls `rpc_upsert_coffee()` with all required and optional parameters, returns `coffee_id`, supports `p_is_coffee` parameter

9. **AC1.9:** RPC wrapper `upsert_variant(variant_data)` calls `rpc_upsert_variant()` with required parameters (`coffee_id`, `sku`, `weight_g`), handles NULL `platform_variant_id`, returns `variant_id`

10. **AC1.10:** RPC wrapper `upsert_coffee_image(image_data)` calls `rpc_upsert_coffee_image()` with required parameters, returns `image_id`

11. **AC1.11:** RPC wrapper `insert_price(price_data)` calls `rpc_insert_price()` with required parameters, returns `price_id`, updates `variants.price_current` via trigger

12. **AC1.12:** RPC wrapper `record_artifact(artifact_data)` calls `rpc_record_artifact()` with `p_run_id` (stored as `scrape_run_id` column), `p_saved_json` stored as `artifact_data` JSON field

13. **AC1.13:** Weight normalizer converts weights to grams, handles units (g/kg/oz/lb), handles string inputs (`"250g"`, `"1.5kg"`), returns integer grams, raises `ValueError` for invalid units

14. **AC1.14:** Grind normalizer maps grind values to enum (`whole_bean`, `coarse`, `medium`, etc.), handles variations (hyphens, spaces, case), returns `None` for unrecognized values, case-insensitive matching

15. **AC1.15:** Price normalizer converts Shopify prices (strings like `"599.00"`) to float INR, converts WooCommerce prices (paise integers) to INR (divide by 100), raises `ValueError` for invalid platform

16. **AC1.16:** Error handler `retry_with_backoff()` retries function calls up to 3 times with exponential backoff (1s, 2s, 4s), logs retry attempts, raises exception after all retries exhausted

17. **AC1.17:** Error handlers (`handle_network_error`, `handle_database_error`, `handle_api_error`) return error dictionaries with `type`, `message`, `retryable`, `context`, use structured logging

## Traceability Mapping

| AC | Spec Section | Component/API | Test Idea |
|----|--------------|---------------|-----------|
| AC1.1 | Project Structure | `src/`, `requirements.txt`, `pyproject.toml` | Verify directory structure exists, dependencies install successfully |
| AC1.2 | Base Adapter Interface | `src/adapters/base.py` | Test abstract class cannot be instantiated, subclasses must implement methods |
| AC1.3 | Shopify Adapter | `src/adapters/shopify.py`, `discover_products()` | Test pagination, product extraction, error handling, rate limiting |
| AC1.4 | WooCommerce Adapter | `src/adapters/woocommerce.py`, `discover_products()` | Test pagination, variable products, price conversion, error handling |
| AC1.5 | Supabase Client | `src/database/supabase_client.py`, `get_client()` | Test singleton pattern, environment variable loading, error handling |
| AC1.6 | RPC Run Start | `src/database/rpc_calls.py`, `start_scrape_run()` | Test RPC call, run_id extraction, error handling |
| AC1.7 | RPC Run Finish | `src/database/rpc_calls.py`, `finish_scrape_run()` | Test status validation, stats format, error handling |
| AC1.8 | RPC Upsert Coffee | `src/database/rpc_calls.py`, `upsert_coffee()` | Test required/optional parameters, `p_is_coffee` support, error handling |
| AC1.9 | RPC Upsert Variant | `src/database/rpc_calls.py`, `upsert_variant()` | Test NULL `platform_variant_id` handling, conflict resolution, error handling |
| AC1.10 | RPC Upsert Image | `src/database/rpc_calls.py`, `upsert_coffee_image()` | Test image URL storage, error handling |
| AC1.11 | RPC Insert Price | `src/database/rpc_calls.py`, `insert_price()` | Test price insertion, `variants.price_current` update via trigger |
| AC1.12 | RPC Record Artifact | `src/database/rpc_calls.py`, `record_artifact()` | Test `p_run_id` → `scrape_run_id` mapping, `p_saved_json` → `artifact_data` storage |
| AC1.13 | Weight Normalizer | `src/extractors/normalizers.py`, `normalize_weight()` | Test unit conversions (kg→g, oz→g, lb→g), string parsing, error handling |
| AC1.14 | Grind Normalizer | `src/extractors/normalizers.py`, `normalize_grind()` | Test enum mapping, variation handling, None returns for unrecognized |
| AC1.15 | Price Normalizer | `src/extractors/normalizers.py`, `normalize_price()` | Test Shopify string conversion, WooCommerce paise conversion, error handling |
| AC1.16 | Retry Handler | `src/utils/error_handler.py`, `retry_with_backoff()` | Test retry logic, exponential backoff delays, exception handling |
| AC1.17 | Error Handlers | `src/utils/error_handler.py`, error handler functions | Test error dictionary format, structured logging, retryable determination |

## Risks, Assumptions, Open Questions

### Risks

1. **R1: API Rate Limiting** - Risk: Exceeding platform rate limits causes API bans
   - Mitigation: Implement rate limiting (Shopify: 2 req/sec, WooCommerce: 1 req/sec), use exponential backoff for retries
   - Impact: Medium - Could delay product discovery

2. **R2: Platform API Changes** - Risk: Shopify/WooCommerce API changes break adapters
   - Mitigation: Use versioned API endpoints where possible, implement comprehensive error handling, monitor API documentation
   - Impact: High - Would require adapter updates

3. **R3: Database Connection Failures** - Risk: Supabase connection failures cause data loss
   - Mitigation: Retry logic with exponential backoff, transaction safety in RPC functions, error logging
   - Impact: Medium - Could cause incomplete runs

4. **R4: Variant Conflict Resolution** - Risk: Complex conflict resolution logic for variants with NULL `platform_variant_id`
   - Mitigation: Clear documentation, comprehensive testing, handle edge cases (late attachment of platform_variant_id)
   - Impact: Low - Well-defined in RPC function

### Assumptions

1. **A1:** Supabase RPC functions are stable and won't change during Epic 1 implementation
2. **A2:** Platform APIs (Shopify `/products.json`, WooCommerce REST API) remain stable
3. **A3:** Python 3.11+ is available on deployment environment
4. **A4:** Environment variables (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`) are properly configured
5. **A5:** Network connectivity is reliable (retry logic handles transient failures)

### Open Questions

1. **Q1:** Should we implement async/await for adapters in Epic 1, or defer to later epic?
   - **Decision:** Use synchronous `requests` library for Epic 1, async can be added later if needed
   - **Rationale:** Simpler implementation, sufficient for MVP, can optimize later

2. **Q2:** How should we handle products with >250 variants (Shopify limit)?
   - **Decision:** Include all variants in Product dataclass, handle in Epic 4 during normalization
   - **Rationale:** Adapter responsibility is discovery, not variant processing

3. **Q3:** Should we cache product discovery results?
   - **Decision:** No caching in Epic 1, implement in Epic 5 (orchestration) if needed
   - **Rationale:** Keep Epic 1 focused on core functionality

## Test Strategy Summary

### Test Levels

1. **Unit Tests:**
   - Adapter methods (product discovery, pagination, error handling)
   - Normalizer functions (weight, grind, price conversion)
   - RPC wrapper functions (parameter validation, error handling)
   - Error handler utilities (retry logic, exponential backoff)

2. **Integration Tests:**
   - End-to-end product discovery flow (adapter → database storage)
   - RPC function calls with real Supabase connection (test environment)
   - Error scenarios (network failures, API errors, database errors)

3. **Test Coverage:**
   - Target: 80%+ code coverage for core modules
   - Focus: Critical paths (product discovery, database operations, error handling)
   - Edge cases: Pagination boundaries, NULL values, invalid inputs

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-asyncio** - Async test support (if needed)
- **pytest-mock** - Mocking external dependencies (Supabase, API calls)
- **fixtures** - Sample JSON data from `samples/shopify/` and `samples/woocommerce/`

### Critical Test Scenarios

1. **Product Discovery:**
   - Shopify: Pagination (1 page, multiple pages, empty results)
   - WooCommerce: Simple products, variable products, pagination
   - Error handling: HTTP errors, timeouts, invalid JSON

2. **Database Operations:**
   - RPC calls: Success cases, error cases, parameter validation
   - Conflict resolution: Variants with/without `platform_variant_id`
   - Transaction safety: Multiple operations in sequence

3. **Normalization:**
   - Weight: All unit types, string parsing, edge cases (zero, negative)
   - Grind: All enum values, variations, unrecognized values
   - Price: Shopify strings, WooCommerce paise, invalid platforms

4. **Error Handling:**
   - Retry logic: Transient failures, permanent failures, max retries
   - Error handlers: Network errors, database errors, API errors
   - Logging: Structured logs, error context

