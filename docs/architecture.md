# Architecture
**Project:** ICB Scraping System v4  
**Author:** Architect Agent (BMAD BMM)  
**Date:** 2024-12-19  
**Status:** Complete - Ready for Implementation

---

## Executive Summary

The ICB Scraping System v4 is a Python-based data collection platform that uses modular adapters for multi-platform scraping (Shopify/WooCommerce), LLM-powered extraction for unstructured data, and a Streamlit dashboard for operations. The architecture follows a layered, adapter-based pattern with clear separation between platform-specific adapters, data extraction, orchestration, and monitoring layers.

---

## Project Initialization

This is a custom Python project built from scratch. No starter template is used.

**Initial Setup:**
```bash
# Create project directory
mkdir icb-scraping-v4
cd icb-scraping-v4

# Create virtual environment (Python 3.11+)
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install core dependencies
pip install supabase>=2.0.0
pip install crawl4ai>=0.3.0
pip install apscheduler>=4.0.0
pip install streamlit>=1.28.0
pip install requests>=2.31.0
pip install beautifulsoup4>=4.12.0
pip install python-dotenv>=1.0.0
pip install pyyaml>=6.0.0
pip install imagekitio>=2.0.0
pip install pydantic>=2.0.0

# Post-installation setup for Crawl4ai
crawl4ai-setup
```

---

## Decision Summary

| Category | Decision | Version | Affects Epics | Rationale |
| -------- | -------- | ------- | ------------- | --------- |
| **Language** | Python | 3.11+ | All | Industry standard for scraping, excellent library ecosystem |
| **Database** | Supabase (PostgreSQL) | Latest | Epic 1, 4 | Managed PostgreSQL with RPC functions, already set up |
| **LLM Provider** | DeepSeek API | Latest | Epic 3 | Cost-effective, good performance for extraction tasks |
| **HTML Scraping** | Crawl4ai | 0.3.0+ | Epic 2 | LLM-friendly crawler, async support, markdown extraction |
| **Scheduler** | APScheduler | 4.0.0+ | Epic 5 | Simple, reliable, supports cron and interval triggers |
| **Monitoring** | Streamlit | 1.28.0+ | Epic 6 | Rapid dashboard development, Python-native |
| **HTTP Client** | Requests | 2.31.0+ | Epic 1 | Simple, reliable for API calls |
| **HTML Parsing** | BeautifulSoup4 | 4.12.0+ | Epic 2 | Robust HTML parsing for verification |
| **Image CDN** | ImageKit | Latest | Epic 7 | Image upload and CDN delivery |
| **Configuration** | YAML + python-dotenv | Latest | All | Human-readable config, environment variable support |
| **Concurrency** | asyncio (built-in) | 3.11+ | Epic 1, 2, 3 | Native async/await support, no external dependencies |
| **Error Handling** | Custom exceptions + logging | Built-in | All | Structured error handling with Python logging |
| **Storage** | Supabase Storage | Supabase | Epic 2 | HTML artifacts stored in Supabase Storage, URLs in database, 1-month retention |
| **Data Validation** | Pydantic v2 | 2.0.0+ | All | Runtime validation for all data structures |

---

## Project Structure

```
icb-scraping-v4/
├── src/
│   ├── __init__.py
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py              # Base adapter interface (ABC)
│   │   ├── shopify.py           # Shopify adapter implementation
│   │   └── woocommerce.py       # WooCommerce adapter implementation
│   ├── extractors/
│   │   ├── __init__.py
│   │   ├── llm_extractor.py    # DeepSeek LLM extraction
│   │   ├── html_parser.py      # HTML parsing utilities
│   │   └── normalizers.py      # Data normalization (weight, grind, price)
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── crawl4ai_client.py  # Crawl4ai integration wrapper
│   │   └── html_verifier.py    # Product availability verification
│   ├── database/
│   │   ├── __init__.py
│   │   ├── supabase_client.py  # Supabase connection singleton
│   │   └── rpc_calls.py        # RPC function wrappers
│   ├── scheduler/
│   │   ├── __init__.py
│   │   ├── scraper_scheduler.py # APScheduler setup
│   │   └── cadence_manager.py  # Cadence logic (full/price)
│   ├── orchestrator/
│   │   ├── __init__.py
│   │   ├── scraping_orchestrator.py # Main orchestration logic
│   │   └── run_manager.py      # Run lifecycle management
│   ├── notifications/
│   │   ├── __init__.py
│   │   └── slack.py            # Slack webhook integration
│   ├── imagekit/
│   │   ├── __init__.py
│   │   └── imagekit_client.py  # ImageKit CDN upload integration
│   ├── storage/
│   │   ├── __init__.py
│   │   └── artifact_storage.py # Supabase Storage client for HTML artifact storage
│   └── utils/
│       ├── __init__.py
│       ├── logging.py          # Logging configuration
│       ├── errors.py           # Custom exception classes
│       ├── error_handler.py    # Standard error handling utilities with retry logic
│       └── validators.py       # Data validation utilities
├── dashboard/
│   ├── streamlit_app.py        # Main Streamlit app entry point
│   ├── pages/
│   │   ├── __init__.py
│   │   ├── overview.py         # Dashboard overview page
│   │   ├── runs.py             # Run history page
│   │   ├── roasters.py         # Roaster management page
│   │   ├── errors.py           # Error log page
│   │   ├── warnings.py         # Warning log page
│   │   └── logs.py             # Real-time logs page
│   └── components/
│       ├── __init__.py
│       ├── metrics.py          # Reusable metric components
│       ├── tables.py           # Reusable table components
│       └── forms.py            # Form components for manual edits
├── storage/
│   └── artifacts/              # Local debugging artifacts (optional, production uses S3)
│       └── .gitkeep
├── config/
│   ├── config.yaml             # Configuration file
│   └── .env.example            # Environment variables template
├── tests/
│   ├── __init__.py
│   ├── unit/
│   │   ├── __init__.py
│   │   ├── test_adapters.py
│   │   ├── test_normalizers.py
│   │   └── test_validators.py
│   ├── integration/
│   │   ├── __init__.py
│   │   ├── test_orchestrator.py
│   │   └── test_database.py
│   └── fixtures/
│       ├── __init__.py
│       ├── shopify_sample.json
│       └── woocommerce_sample.json
├── scripts/
│   ├── run_scraper.py          # Manual scraper execution script
│   ├── cleanup_artifacts.py     # Artifact cleanup (1 month retention)
│   └── migrate_data.py          # Data migration utilities
├── requirements.txt             # Python dependencies
├── requirements-dev.txt         # Development dependencies
├── .env                         # Environment variables (gitignored)
├── .gitignore
├── README.md
└── pyproject.toml              # Python project configuration
```

---

## Epic to Architecture Mapping

| Epic | Components | Key Files | Description |
|------|-----------|-----------|-------------|
| **Epic 1: Foundation** | Platform Adapters, Database Integration | `src/adapters/`, `src/database/`, `src/utils/normalizers.py` | Shopify/WooCommerce adapters, Supabase RPC wrappers, data normalizers |
| **Epic 2: HTML Verification** | HTML Scraping, Classification | `src/scrapers/`, `src/extractors/html_parser.py`, `src/extractors/llm_extractor.py` (classification), `src/storage/artifact_storage.py` | Early coffee classification (API data), Crawl4ai integration, HTML fetching (coffee products only), Supabase Storage artifact storage, availability verification |
| **Epic 3: LLM Extraction** | LLM Integration, Extraction | `src/extractors/llm_extractor.py` | DeepSeek LLM integration, P0/P1/P2 field extraction, caching |
| **Epic 4: Data Pipeline** | Normalization, Validation | `src/extractors/normalizers.py`, `src/utils/validators.py`, `src/database/rpc_calls.py` | Weight/grind/price normalization, data validation, RPC calls |
| **Epic 5: Orchestration** | Scheduler, Orchestrator | `src/scheduler/`, `src/orchestrator/` | APScheduler setup, run orchestration, cadence management |
| **Epic 6: Monitoring** | Dashboard, Notifications | `dashboard/`, `src/notifications/` | Streamlit dashboard, Slack alerts, manual corrections |
| **Epic 7: Image Handling** | ImageKit Integration | `src/imagekit/`, `src/database/rpc_calls.py` | ImageKit CDN upload, URL-based deduplication, price-only skip |

---

## Technology Stack Details

### Core Technologies

**Python 3.11+**
- Language runtime
- Native async/await support
- Type hints for better code quality

**Supabase (PostgreSQL)**
- Database: Managed PostgreSQL via Supabase
- Client: `supabase-py` library
- Access: RPC functions for all data operations
- Connection: Singleton pattern via `supabase_client.py`

**DeepSeek API**
- LLM Provider: DeepSeek API
- Integration: Direct HTTP API calls (or official SDK if available)
- Caching: Results cached in `llm_cache` table
- Cost Target: <$0.01 per product

**Crawl4ai**
- HTML Scraping: Crawl4ai library
- Browser: Playwright (installed via `crawl4ai-setup`)
- Output: Markdown or HTML extraction
- Async: Full async/await support

**APScheduler**
- Scheduler: APScheduler 4.0+
- Triggers: CronTrigger for monthly/weekly cadences
- Executor: AsyncExecutor for non-blocking execution
- Storage: In-memory (no persistence needed for simple use case)

**Streamlit**
- Dashboard Framework: Streamlit
- Pages: Multi-page app structure
- Components: Custom components for metrics, tables, forms
- Manual Corrections: Dashboard allows manual data corrections with **REQUIRED** audit trail in `coffees.notes_raw`
- Deployment: Can run locally or deploy to Streamlit Cloud

### Integration Points

**Supabase Integration:**
- RPC Functions:
  - `rpc_scrape_run_start` - Start scrape run (takes `p_source_id` referencing `product_sources.id`)
  - `rpc_scrape_run_finish` - Finish scrape run
  - `rpc_record_artifact` - Store HTML artifacts (takes `p_run_id` referencing `scrape_runs.id`)
  - `rpc_upsert_coffee` - Upsert coffee records
  - `rpc_upsert_variant` - Upsert variant records
  - `rpc_upsert_coffee_image` - Upsert image records
  - `rpc_insert_price` - Insert price history
  - `rpc_upsert_coffee_flavor_note` - Associate flavor notes
  - `rpc_upsert_roaster` - Upsert roaster records
  - `rpc_upsert_flavor_note` - Upsert flavor note definitions
  - `cleanup_expired_llm_cache` - Clean up expired LLM cache entries
- Connection: Singleton pattern, initialized once
- Error Handling: Retry logic with exponential backoff

**DeepSeek LLM Integration:**
- API Endpoint: DeepSeek API endpoint
- Authentication: API key from environment variable
- Request Format: JSON with prompt and parameters
- Response Format: JSON with extracted data
- Caching: Check `llm_cache` table before API call
- Error Handling: Retry on transient failures

**Crawl4ai Integration:**
- Client: `AsyncWebCrawler` from crawl4ai
- Configuration: `BrowserConfig` and `CrawlerRunConfig`
- Output: Markdown or HTML content
- **Note:** Only processes products where `is_coffee = true` (non-coffee products filtered before HTML fetching)
- Storage: HTML content uploaded to Supabase Storage, Storage URL stored in `scrape_artifacts.artifact_data` field via `rpc_record_artifact(p_saved_json=...)`
- Error Handling: Retry on network failures

**Supabase Storage Integration:**
- Client: Supabase Python client (`supabase-py`) - already installed and configured
- Authentication: Uses existing Supabase client (service role key)
- Bucket: Environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
- Upload: HTML content uploaded via `supabase.storage.from_(bucket_name).upload(path, file_content)`
- Path Format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- URL Retrieval: Get public URL via `supabase.storage.from_(bucket_name).get_public_url(path)`
- Storage URL stored in database `scrape_artifacts.artifact_data` JSON field
- Retention: 1-month retention handled via Supabase Storage lifecycle policies or scheduled cleanup job
- Error Handling: Retry on transient failures (3 attempts, exponential backoff)
- Fallback: Log error and continue (don't fail entire run)
- **Benefits:** No additional dependencies, uses existing Supabase connection, integrated with Supabase platform

**ImageKit Integration:**
- Client: ImageKit Python SDK (`imagekitio`)
- Authentication: Public key, private key, URL endpoint from environment variables (`IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`)
- Upload Method: Upload image from URL (no local download required)
- Deduplication: Check `coffee_images.imagekit_url` for existing `(coffee_id, url)` before uploading
- Error Handling: Retry on transient failures (3 attempts, exponential backoff)
- Fallback: Use original `url` if ImageKit upload fails
- Run Type Guard: Skip image processing entirely for `price_cadence` runs

**Slack Integration:**
- Method: Webhook URL
- Format: JSON payload with attachments
- Levels: Error, Warning, Info
- Context: Include run ID, roaster, error details

---

## Implementation Patterns

These patterns ensure consistent implementation across all AI agents:

### Naming Conventions

**Python Modules:**
- File names: `snake_case.py` (e.g., `llm_extractor.py`)
- Class names: `PascalCase` (e.g., `LLMExtractor`)
- Function names: `snake_case` (e.g., `extract_product_data`)
- Constants: `UPPER_SNAKE_CASE` (e.g., `MAX_RETRIES`)

**Database:**
- Table names: `snake_case` (e.g., `coffees`, `scrape_runs`)
- Column names: `snake_case` (e.g., `platform_product_id`)
- RPC functions: `rpc_` prefix (e.g., `rpc_upsert_coffee`)

**Configuration:**
- YAML keys: `snake_case` (e.g., `rate_limits`, `concurrency`)
- Environment variables: `UPPER_SNAKE_CASE` (e.g., `SUPABASE_URL`)

### Code Organization

**Module Structure:**
- One class per file (except small utility classes)
- Related functions grouped in same module
- Imports: Standard library → Third-party → Local (with blank lines)

**Test Organization:**
- Tests mirror source structure: `tests/unit/test_adapters.py` → `src/adapters/`
- Fixtures in `tests/fixtures/`
- Integration tests in `tests/integration/`

**Shared Utilities:**
- Common utilities in `src/utils/`
- Platform-specific utilities in platform modules
- No circular dependencies

### Format Patterns

**API Response Format:**
- Success: Return data directly or dict with `data` key
- Error: Raise custom exceptions, catch at orchestrator level
- RPC Calls: Return result directly from Supabase response

**Error Format:**
- Custom exceptions in `src/utils/errors.py`
- Standard error handling utilities in `src/utils/error_handler.py`:
  - `retry_with_backoff()` - 3 attempts with exponential backoff (1s, 2s, 4s)
  - `handle_network_error()` - Retry logic for network failures
  - `handle_database_error()` - Retry logic for database failures
  - `handle_api_error()` - Retry logic for API failures
- Include context: roaster_id, product_id, error message
- Log with structured logging (JSON format)
- Error handlers return error dicts (don't raise exceptions) for consistent handling

**Date/Time Format:**
- Database: ISO 8601 strings (handled by Supabase)
- Logs: ISO 8601 timestamps
- Display: Format in dashboard layer

### Communication Patterns

**Async/Await:**
- Use `async def` for I/O operations (API calls, database, scraping)
- Use `asyncio.gather()` for concurrent operations
- Use `asyncio.create_task()` for fire-and-forget tasks

**Error Propagation:**
- Raise exceptions, don't return error codes
- Catch at orchestrator level, log and continue
- Store errors in `scrape_artifacts.validation_errors`

**State Management:**
- Run state: Tracked in `scrape_runs` table
- Product state: Tracked in `coffees` and `variants` tables
- No in-memory state between runs

### Lifecycle Patterns

**Loading States:**
- Track in `scrape_runs.status` enum
- States: `ok` (completed successfully), `partial` (completed with some issues), `fail` (failed)
- Note: Run lifecycle is tracked via `started_at` and `finished_at` timestamps, not status enum

**Error Recovery:**
- Retry logic: 3 attempts with exponential backoff
- Continue on partial failures (log errors, continue with other products)
- Store failed products for manual review

**Retry Logic:**
- Network errors: Retry with exponential backoff
- Rate limits: Wait and retry
- Database errors: Retry once, then log and continue

### Location Patterns

**File Storage:**
- HTML artifacts: Stored in Supabase Storage bucket, Storage URL stored in `scrape_artifacts.artifact_data` database field as JSON
- Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- Config files: `config/config.yaml`
- Environment: `.env` (gitignored)
- Note: Local development can optionally save HTML to filesystem for debugging, but production uses Supabase Storage

**URL Structure:**
- Dashboard pages: `/overview`, `/runs`, `/roasters`, `/errors`, `/warnings`, `/logs`
- Streamlit routing: Via `pages/` directory structure

**Import Paths:**
- Absolute imports: `from src.adapters.shopify import ShopifyAdapter`
- No relative imports beyond same directory

### Consistency Patterns

**Logging:**
- Format: Structured JSON logging
- Levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
- Include: timestamp, level, module, message, context (roaster_id, run_id)

**User-Facing Errors:**
- Dashboard: Display friendly error messages
- Include: Error type, suggestion, link to logs
- Don't expose internal errors to users

**Date Formatting:**
- Display: User-friendly format (e.g., "Dec 19, 2024 14:30")
- Storage: ISO 8601 in database
- Logs: ISO 8601 timestamps

---

## Consistency Rules

### Naming Conventions

**Files:**
- Python files: `snake_case.py`
- Config files: `kebab-case.yaml` or `snake_case.yaml`
- Test files: `test_*.py`

**Classes:**
- Adapters: `{Platform}Adapter` (e.g., `ShopifyAdapter`)
- Extractors: `{Type}Extractor` (e.g., `LLMExtractor`)
- Managers: `{Purpose}Manager` (e.g., `RunManager`)

**Functions:**
- Action verbs: `discover_products()`, `extract_data()`, `normalize_price()`
- Boolean returns: `is_*()` or `has_*()` (e.g., `is_coffee()`)
- Getters: `get_*()` (e.g., `get_product_html_url()`)

### Code Organization

**Module Imports:**
```python
# Standard library
import os
import asyncio
from typing import List, Dict, Optional

# Third-party
from supabase import create_client
from crawl4ai import AsyncWebCrawler

# Local
from src.adapters.base import BaseAdapter
from src.utils.errors import ScrapingError
```

**Class Structure:**
```python
class ExampleClass:
    """Class docstring."""
    
    # Class constants
    MAX_RETRIES = 3
    
    def __init__(self, param: str):
        """Initialize instance."""
        self.param = param
    
    def public_method(self) -> str:
        """Public method docstring."""
        return self._private_method()
    
    def _private_method(self) -> str:
        """Private method docstring."""
        return self.param
```

### Error Handling

**Exception Hierarchy:**
```python
# src/utils/errors.py
class ScrapingError(Exception):
    """Base exception for scraping errors."""
    pass

class AdapterError(ScrapingError):
    """Error in platform adapter."""
    pass

class ExtractionError(ScrapingError):
    """Error in data extraction."""
    pass

class DatabaseError(ScrapingError):
    """Error in database operation."""
    pass
```

**Error Handling Pattern:**
```python
try:
    result = await adapter.discover_products(url)
except AdapterError as e:
    logger.error(f"Adapter error: {e}", extra={"roaster_id": roaster_id})
    raise
except Exception as e:
    logger.error(f"Unexpected error: {e}", extra={"roaster_id": roaster_id})
    raise ScrapingError(f"Unexpected error: {e}") from e
```

### Logging Strategy

**Structured Logging:**
```python
import logging
import json

logger = logging.getLogger(__name__)

# Log with context
logger.info(
    "Product discovered",
    extra={
        "roaster_id": roaster_id,
        "product_count": len(products),
        "run_id": run_id
    }
)
```

**Log Levels:**
- DEBUG: Detailed debugging information
- INFO: General informational messages (product discovered, run started)
- WARNING: Warning messages (missing field, low confidence)
- ERROR: Error messages (API failure, parsing error)
- CRITICAL: Critical errors (system failure, data corruption)

---

## Data Architecture

### Database Schema (Supabase)

**Core Tables:**
- `roasters` - Roaster information and configuration
- `product_sources` - Product source information for scraping (links roasters to scraping endpoints)
- `coffees` - Coffee product records
- `variants` - Product variants (weight, grind, price)
- `coffee_images` - Product images
- `prices` - Price history
- `scrape_runs` - Scraping run tracking
- `scrape_artifacts` - HTML artifacts and validation errors
- `enrichments` - LLM-extracted enrichment data
- `llm_cache` - LLM response caching
- `coffee_flavor_notes` - Flavor note associations
- `coffee_regions` - Geographic region associations
- `regions` - Geographic region definitions
- `estates` - Coffee estate information
- `coffee_estates` - Coffee to estate associations
- `sensory_params` - Sensory analysis parameters
- `flavor_notes` - Flavor note definitions
- `brew_methods` - Brew method definitions
- `coffee_brew_methods` - Coffee to brew method associations
- `user_roles` - User role assignments for dashboard access

**Relationships:**
- `coffees.roaster_id` → `roasters.id`
- `variants.coffee_id` → `coffees.id`
- `coffee_images.coffee_id` → `coffees.id`
- `prices.variant_id` → `variants.id`
- `product_sources.roaster_id` → `roasters.id`
- `scrape_runs.source_id` → `product_sources.id`
- `scrape_artifacts.scrape_run_id` → `scrape_runs.id` (note: column name is `scrape_run_id`, not `run_id`)
- `enrichments.artifact_id` → `scrape_artifacts.id`

**Key Fields:**
- `coffees.is_coffee` - Boolean flag for coffee vs non-coffee classification (can be set via `rpc_upsert_coffee` with `p_is_coffee` parameter - see migration 002)
- `coffees.platform_product_id` - Platform-specific product ID for deduplication
- `variants.platform_variant_id` - Platform-specific variant ID (nullable - affects conflict resolution, can be attached later if initially NULL)
- `variants.price_current` - Current price (updated via trigger/view when prices inserted, not via RPC)
- `scrape_runs.status` - Run status enum (`ok`, `partial`, `fail`)
- `scrape_runs.run_type` - Run type enum (`full_cadence`, `price_cadence`, `manual`, `single_roaster`)
- `scrape_runs.source_id` - Foreign key to `product_sources.id` (not directly to roasters)
- `scrape_artifacts.scrape_run_id` - Foreign key to `scrape_runs.id` (column name is `scrape_run_id`, not `run_id`)
- `scrape_artifacts.validation_status` - Validation status (`valid`, `invalid`, `pending_review`, `warning`)
- `scrape_artifacts.validation_errors` - JSON field for blocking validation errors
- `scrape_artifacts.validation_warnings` - JSON field for non-blocking data quality warnings
- `scrape_artifacts.artifact_data` - JSON field storing raw artifact data (maps to `p_saved_json` parameter)

### Data Flow

**Product Discovery → Storage:**
1. Run started via `rpc_scrape_run_start(p_source_id)` where `source_id` references `product_sources.id`
2. Adapter discovers products from API (using `product_sources.base_url` and `products_endpoint`)
3. Products parsed into internal `Product` dataclass
4. **Coffee classification performed (LLM) - determines `is_coffee` flag using API data (name, description) - happens BEFORE HTML fetching**
5. **Non-coffee products filtered (`is_coffee = false`) - skip HTML fetching and subsequent processing**
6. HTML fetched via Crawl4ai (only for products where `is_coffee = true`)
7. HTML content uploaded to Supabase Storage bucket (path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`)
8. Artifact stored via `rpc_record_artifact(p_run_id, p_saved_json=...)` - Supabase Storage URL stored in `scrape_artifacts.artifact_data` field as JSON: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}`
9. LLM extraction for coffee products only (P0/P1/P2 fields) - results stored in `enrichments` table linked to `artifact_id`
10. Data normalized (weight, grind, price)
11. Data validated
12. Coffee record created/updated via `rpc_upsert_coffee` (note: `is_coffee` must be set via direct table update as RPC doesn't support it)
13. Variant records created/updated via `rpc_upsert_variant` (no price field - prices stored separately)
14. Price history inserted via `rpc_insert_price` (updates `variants.price_current` via trigger/view)
15. Images processed (only for full cadence runs, skipped for price-only):
    - Check if `imagekit_url` exists for `(coffee_id, url)` in database
    - If exists: Reuse existing `imagekit_url`
    - If not: Upload to ImageKit CDN, get `imagekit_url`
    - Store via `rpc_upsert_coffee_image(p_url=..., p_imagekit_url=...)` (fallback to original URL if upload fails)
16. Flavor notes associated via `rpc_upsert_coffee_flavor_note` (requires flavor note to exist via `rpc_upsert_flavor_note` first)
17. Run finished via `rpc_scrape_run_finish(run_id, stats, status)`

---

## API Contracts

### Supabase RPC Functions

**rpc_upsert_coffee:**
```python
{
    # Required fields
    "p_roaster_id": str,
    "p_platform_product_id": str,
    "p_name": str,
    "p_slug": str,
    "p_description_md": str,
    "p_direct_buy_url": str,
    "p_bean_species": species_enum,
    "p_process": process_enum,
    "p_roast_level": roast_level_enum,
    "p_process_raw": str,
    "p_roast_level_raw": str,
    "p_roast_style_raw": str,
    
    # Optional fields
    "p_status": Optional[coffee_status_enum],
    "p_is_limited": Optional[bool],
    "p_decaf": Optional[bool],
    "p_vendor_sku": Optional[str],
    "p_tags": Optional[List[str]],
    "p_varieties": Optional[List[str]],
    "p_region": Optional[str],
    "p_country": Optional[str],
    "p_altitude": Optional[int],
    "p_acidity": Optional[float],
    "p_body": Optional[float],
    "p_flavors": Optional[List[str]],
    "p_default_grind": Optional[grind_enum],
    "p_description_cleaned": Optional[str],
    "p_title_cleaned": Optional[str],
    "p_content_hash": Optional[str],
    "p_raw_hash": Optional[str],
    "p_source_raw": Optional[Json],
    "p_notes_raw": Optional[Json],  # REQUIRED for manual corrections - audit trail must be tracked here
    "p_is_coffee": Optional[bool],  # NEW: Coffee classification flag (defaults to true on INSERT if NULL)
    # ... other optional fields
    
    # p_is_coffee Parameter Behavior:
    # - On INSERT: If NULL, defaults to true (assumes coffee unless explicitly marked as non-coffee)
    # - On UPDATE: If NULL, keeps existing value (COALESCE(p_is_coffee, is_coffee))
    # - Backward Compatible: Existing calls without p_is_coffee continue to work
    # - Migration: See docs/db/migrations/002_add_is_coffee_to_upsert_coffee.sql
    
    # CRITICAL: Manual Correction Audit Trail
    # When manual corrections are made via dashboard, p_notes_raw MUST be updated with audit trail:
    # {"manual_correction": {"timestamp": "ISO8601", "user": "user_id", "changes": {"field": "old_value -> new_value"}}}
    # Audit trail is REQUIRED (not optional) for all manual corrections
}
# Returns: coffee_id (UUID)
```
<｜tool▁calls▁begin｜><｜tool▁call▁begin｜>
read_file

**rpc_upsert_variant:**
```python
{
    # Required fields
    "p_coffee_id": str,
    "p_sku": str,  # Required (non-nullable), use "" if not available
    "p_weight_g": int,
    
    # Optional fields
    "p_platform_variant_id": Optional[str],  # Can be NULL - affects conflict resolution
    "p_grind": Optional[grind_enum],
    "p_pack_count": Optional[int],
    "p_compare_at_price": Optional[float],
    "p_currency": Optional[str],
    "p_in_stock": Optional[bool],
    "p_stock_qty": Optional[int],
    "p_subscription_available": Optional[bool],
    "p_source_raw": Optional[Json],
    
    # CRITICAL: price_current is NOT in RPC function
    # Prices are stored separately via rpc_insert_price
    # The variants.price_current column is updated via database trigger or computed view
    # when prices are inserted
}
# Returns: variant_id (UUID)
# Conflict resolution: 
#   - If p_platform_variant_id is NOT NULL: Uses ON CONFLICT (coffee_id, platform_variant_id)
#   - If p_platform_variant_id IS NULL: Uses ON CONFLICT (coffee_id, weight_g, pack_count, grind)
# Late attachment: If a variant was created without platform_variant_id (NULL), and a subsequent 
#   call includes platform_variant_id, the function will automatically attach it via 
#   coalesce(variants.platform_variant_id, excluded.platform_variant_id)
```

**rpc_record_artifact:**
```python
{
    # Required fields (parameter order matches RPC signature)
    "p_body_len": int,  # Note: parameter name is p_body_len, not p_body_length
    "p_http_status": int,
    "p_run_id": str,  # Maps to scrape_runs.id (stored as scrape_run_id in scrape_artifacts table)
    "p_url": str,
    
    # Optional fields
    "p_saved_html_path": Optional[str],  # Set to NULL in production (Fly.io), can be used for local debugging
    "p_saved_json": Optional[Json]  # REQUIRED in production - stores Supabase Storage URL as JSON: {"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}
                                     # Stored as artifact_data in scrape_artifacts table
                                     # HTML content is stored in Supabase Storage, not in database
}
# Returns: artifact_id (UUID)
# Note: Artifact is NOT directly linked to coffee_id at creation time
# Link artifacts to coffees via URL matching or through enrichments table
# Artifacts are created before coffee records exist
# The scrape_artifacts table stores this as scrape_run_id (not run_id)
# Production: Store HTML in Supabase Storage, store Storage URL in p_saved_json (not filesystem or database JSON)
```

### DeepSeek LLM API

**Request Format:**
```python
{
    "model": "deepseek-chat",
    "messages": [
        {"role": "system", "content": "You are a coffee product data extraction expert."},
        {"role": "user", "content": "<extraction_prompt>"}
    ],
    "temperature": 0.1,
    "max_tokens": 2000
}
```

**Response Format:**
```json
{
    "roast_level": "medium",
    "process": "washed",
    "bean_species": "arabica",
    "decaf": false,
    "is_limited": false,
    "crop_year": 2024,
    "flavor_notes": ["chocolate", "nutty"],
    # ... other extracted fields
}
```

---

## Security Architecture

### Authentication & Authorization

**Database Access:**
- Supabase service role key stored in environment variable
- Never commit keys to repository
- Use `.env` file (gitignored)

**API Keys:**
- DeepSeek API key: Environment variable `DEEPSEEK_API_KEY`
- Slack webhook URL: Environment variable `SLACK_WEBHOOK_URL`
- Supabase credentials: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`
- Supabase Storage bucket: Environment variable `SUPABASE_STORAGE_BUCKET` (optional, default: `scrape-artifacts`)

### Data Protection

**Sensitive Data:**
- API keys: Environment variables only
- HTML artifacts: Stored in Supabase Storage (private bucket), Storage URLs in database
- Database credentials: Supabase-managed, service role key in env

**Access Control:**
- Dashboard: No authentication required (internal tool)
- Database: Row-level security via Supabase (if needed)
- Artifacts: Supabase Storage bucket with private access, URLs stored in database

---

## Performance Considerations

### Concurrency

**Platform-Specific Limits:**
- Global semaphore limits concurrent roasters (default: 3)
- Platform-specific delays for rate limiting:
  - Shopify: 2 requests/second max (delay 0.5s between requests)
  - WooCommerce: 1 request/second max (delay 1s between requests)
- Simpler implementation: Global semaphore with platform-specific delays handles rate limits

**Async Processing:**
- Use `asyncio.gather()` for concurrent product processing
- Use `asyncio.create_task()` for fire-and-forget operations
- Respect platform rate limits with delays

### Caching

**LLM Cache:**
- Cache key: MD5 hash of API data (name + description) for classification; MD5 hash of HTML + API data for extraction
- Storage: `llm_cache` table
- TTL: 30 days
- Check cache before API call
- Classification cache uses API data only (no HTML needed): `md5(f"{name}{description[:500]}".encode()).hexdigest()`

**Database Queries:**
- Use indexes on frequently queried columns
- Batch RPC calls where possible
- Use connection pooling (handled by Supabase client)

### Optimization

**Full Cadence Performance:**
- Target: <24 hours for 120-150 roasters
- Parallel roaster processing
- Skip non-coffee products early (before HTML fetching - classification happens using API data)
- Batch database operations

**Price Cadence Performance:**
- Target: <2 hours for all roasters
- Only fetch prices, no HTML scraping
- Parallel API calls
- Minimal database writes
- **Behavior:** Only updates prices for products that still exist in API response; missing products (not in API response) are ignored - prices only updated for existing products
- **Note:** Product lifecycle changes (discontinued, new products) are NOT handled in price cadence - these belong in full cadence runs

---

## Type Safety & Production Readiness

### Type Safety Strategy

**Python Type Hints:**
- All function signatures must include type hints
- All class attributes must be typed
- Return types must be explicitly declared
- Use `typing` module for complex types (Optional, List, Dict, Union)

**Static Type Checking:**
- **Tool:** `mypy` with strict configuration
- **Configuration:** `mypy.ini` with `strict = True` and `warn_return_any = True`
- **Pre-commit hooks:** Run mypy before commits
- **CI/CD:** Fail builds if mypy finds type errors
- **Target:** Zero type errors before deployment

**Runtime Validation:**
- **Pydantic Models:** Use Pydantic for all data structures:
  - Coffee records (from API responses)
  - Variant records (from platform adapters)
  - LLM extraction results
  - Supabase RPC function parameters
- **Validation at Boundaries:**
  - Validate all external API responses (Shopify, WooCommerce, DeepSeek)
  - Validate all database RPC function parameters
  - Validate all LLM extraction results before storing
- **Error Handling:** Wrap all external calls with proper exception handling:
  - Network errors (retry with exponential backoff)
  - Validation errors (log and continue with next item)
  - Type errors (fail fast with clear error messages)

**Type Checking Configuration:**
```ini
# mypy.ini
[mypy]
strict = True
warn_return_any = True
warn_unused_configs = True
disallow_untyped_defs = True
disallow_incomplete_defs = True
check_untyped_defs = True
no_implicit_optional = True
warn_redundant_casts = True
warn_unused_ignores = True
```

### Production Error Prevention

**Pre-Deployment Checklist:**
1. ✅ All mypy type checks pass
2. ✅ All Pydantic models validate correctly
3. ✅ All external API calls have error handling
4. ✅ All database RPC calls have retry logic
5. ✅ Environment variables are validated on startup
6. ✅ Error messages are user-friendly (not stack traces)
7. ✅ Slack alerts are tested and working

**Error Handling Patterns:**
- **Network Errors:** Retry 3 times with exponential backoff, then log and continue
- **Validation Errors:** Log error with context, skip item, continue processing
- **Type Errors:** Fail fast with clear error message, don't proceed
- **Database Errors:** Retry once, then log and continue (don't fail entire run)

**Logging Strategy:**
- **User-Friendly Messages:** Simple, actionable messages (e.g., "Run failed for Blue Tokai - 5 products couldn't be extracted")
- **Technical Details:** Store in database (`scrape_artifacts.validation_errors`) for debugging
- **Slack Alerts:** Human-readable summaries, not stack traces
- **Log Levels:** Use appropriate levels (INFO for normal operations, ERROR for failures, DEBUG for troubleshooting)

---

## Deployment Architecture

### Development Environment

**Local Setup:**
- Python 3.11+ virtual environment
- Environment variables in `.env`
- Artifact storage: Supabase Storage (can use local filesystem for debugging)
- Streamlit dashboard runs locally

**Requirements:**
- Python 3.11+
- pip or uv package manager
- Playwright browsers (installed via `crawl4ai-setup`)

### Production Deployment

**Options:**
1. **Local Server:** Run on dedicated server/VPS
2. **Docker:** Containerize application
3. **Fly.io:** Cloud deployment (recommended for production)
4. **Streamlit Cloud:** Deploy dashboard separately

**Considerations:**
- Artifact storage: Supabase Storage bucket (see ADR-004)
- Scheduler: Run as systemd service, cron job, or Fly.io cron jobs
- Dashboard: Deploy separately or run on same server
- Monitoring: Health checks, error alerts

### Fly.io Deployment Considerations

**Target Platform:** Fly.io for production deployment

**Key Considerations:**

**1. Artifact Storage:**
- **Decision:** Store HTML artifacts in Supabase Storage, store Storage URLs in `scrape_artifacts.artifact_data` field
- **Rationale:** HTML artifacts can be large (50KB-500KB+); Supabase Storage is more cost-effective and scalable than database storage, and integrates seamlessly with existing Supabase infrastructure
- **Implementation:** 
  - Upload HTML content to Supabase Storage bucket via `supabase.storage.from_(bucket_name).upload(path, file_content)`
  - Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
  - Get public URL via `supabase.storage.from_(bucket_name).get_public_url(path)`
  - Store Storage URL as JSON in `artifact_data` field via `rpc_record_artifact(p_saved_json=...)`: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}`
  - Set `p_saved_html_path` to `NULL` (not used in Fly.io deployment)
- **Benefits:** 
  - Works with ephemeral filesystem
  - Cost-effective for large HTML files
  - Scalable storage solution
  - No additional dependencies (uses existing Supabase client)
  - Integrated with Supabase platform
  - 1-month retention handled via Supabase Storage lifecycle policies or scheduled cleanup
  - Accessible from any server instance

**2. Environment Variables:**
- Set all required environment variables in Fly.io secrets:
  - `SUPABASE_URL`
  - `SUPABASE_SERVICE_ROLE_KEY`
  - `DEEPSEEK_API_KEY`
  - `SLACK_WEBHOOK_URL` (optional)
  - `SUPABASE_STORAGE_BUCKET` (optional, default: `scrape-artifacts`)
- Use `fly secrets set KEY=value` command
- Validate all environment variables on application startup

**3. Scheduler (APScheduler):**
- **Challenge:** APScheduler may not persist across cold starts
- **Solution Options:**
  - Option A: Use Fly.io cron jobs for scheduled runs (recommended)
  - Option B: Use persistent storage for APScheduler state (Redis)
  - Option C: Run scheduler as separate process with health checks
- **Recommendation:** Use Fly.io cron jobs for monthly/weekly cadences, keep APScheduler for manual triggers

**4. Cold Starts:**
- Application may experience cold starts on Fly.io
- **Mitigation:**
  - Use health checks to keep app warm
  - Consider using Fly.io's "always on" option for critical services
  - Test cold start behavior (database connections, scheduler initialization)

**5. Database Connections:**
- Supabase connection pooling handles connection management
- **Best Practices:**
  - Use connection retry logic
  - Set appropriate connection timeouts
  - Monitor connection pool usage
  - Handle connection errors gracefully

**6. Playwright/Crawl4ai:**
- Crawl4ai requires Playwright browsers
- **Fly.io Considerations:**
  - Install Playwright browsers in Dockerfile
  - Use `crawl4ai-setup` during build
  - Ensure browser binaries are included in deployment
  - Test browser functionality in Fly.io environment

**7. Deployment Checklist:**
- ✅ All environment variables set in Fly.io secrets
- ✅ Dockerfile includes Playwright browser installation
- ✅ Artifact storage uses Supabase Storage (not filesystem or database JSON)
- ✅ Supabase Storage bucket created and configured with lifecycle policies for 1-month retention
- ✅ Scheduler configured for Fly.io (cron jobs or persistent storage)
- ✅ Health checks configured
- ✅ Error handling tested (including Storage upload retry logic)
- ✅ Slack alerts tested
- ✅ Type checking passes (mypy)
- ✅ All tests pass

**Fly.io Deployment Steps:**
1. Create `fly.toml` configuration file
2. Create `Dockerfile` with Playwright setup
3. Set environment variables via `fly secrets set`
4. Configure cron jobs for scheduled runs (if using Fly.io cron)
5. Deploy application: `fly deploy`
6. Verify health checks and error alerts
7. Test manual run trigger
8. Monitor first scheduled run

---

## Development Environment

### Prerequisites

- Python 3.11 or higher
- pip or uv package manager
- Git
- Supabase project (already set up)
- DeepSeek API key
- Slack webhook URL (optional)

### Setup Commands

```bash
# Clone repository (if applicable)
git clone <repository-url>
cd icb-scraping-v4

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Crawl4ai browser dependencies
crawl4ai-setup

# Copy environment template
cp config/.env.example .env

# Edit .env with your credentials
# SUPABASE_URL=...
# SUPABASE_SERVICE_ROLE_KEY=...
# DEEPSEEK_API_KEY=...
# SLACK_WEBHOOK_URL=... (optional)

# Run tests
pytest tests/

# Run dashboard
streamlit run dashboard/streamlit_app.py

# Run manual scraper
python scripts/run_scraper.py --roaster-id <roaster-id>
```

### Environment Variables

**Required:**
- `SUPABASE_URL` - Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key
- `DEEPSEEK_API_KEY` - DeepSeek API key

**Optional:**
- `SLACK_WEBHOOK_URL` - Slack webhook for alerts
- `LOG_LEVEL` - Logging level (DEBUG, INFO, WARNING, ERROR)
- `SUPABASE_STORAGE_BUCKET` - Supabase Storage bucket name for HTML artifacts (default: `scrape-artifacts`)
- `ARTIFACT_RETENTION_DAYS` - Artifact retention days (default: 30, handled via Supabase Storage lifecycle policies or cleanup job)

---

## Architecture Decision Records (ADRs)

### ADR-001: Python as Primary Language

**Decision:** Use Python 3.11+ as the primary programming language.

**Rationale:**
- Excellent library ecosystem for web scraping (Crawl4ai, BeautifulSoup)
- Native async/await support for concurrent processing
- Strong LLM integration libraries
- Streamlit for rapid dashboard development
- Team familiarity with Python

**Alternatives Considered:**
- Node.js: Less mature scraping libraries, more complex async patterns
- Go: Faster but less ecosystem support for LLM integration
- Java: More verbose, less suitable for rapid development

**Consequences:**
- Positive: Rapid development, rich ecosystem, easy maintenance
- Negative: Performance not as fast as compiled languages (acceptable for this use case)

---

### ADR-002: Adapter Pattern for Platform Support

**Decision:** Use adapter pattern with base interface for platform-specific implementations.

**Rationale:**
- Clear separation of concerns
- Easy to add new platforms (Magento, BigCommerce) in future
- Testable in isolation
- Consistent interface across platforms

**Implementation:**
- `BaseAdapter` abstract base class
- `ShopifyAdapter` and `WooCommerceAdapter` implementations
- Common methods: `discover_products()`, `get_product_html_url()`, `normalize_variant()`

**Consequences:**
- Positive: Maintainable, extensible, testable
- Negative: Slight overhead from abstraction (minimal)

---

### ADR-003: LLM-Based Extraction with Caching

**Decision:** Use DeepSeek LLM for unstructured data extraction with database-backed caching.

**Rationale:**
- Cost-effective LLM provider
- Good extraction accuracy for coffee product data
- Caching reduces API costs significantly
- Database cache allows cross-run cache hits

**Implementation:**
- Check `llm_cache` table before API call
- Cache key: 
  - Classification: MD5 hash of API data only: `md5(f"{name}{description[:500]}".encode()).hexdigest()`
  - Extraction: MD5 hash of HTML + API data
- 30-day TTL for cache entries
- Store enrichment results in `enrichments` table

**Consequences:**
- Positive: Cost-effective, accurate extraction, fast for cached products
- Negative: Initial extraction cost, requires prompt engineering

---

### ADR-004: Supabase Storage for HTML Artifact Storage

**Decision:** Store HTML artifacts in Supabase Storage bucket, store Storage URLs in `scrape_artifacts.artifact_data` database field (not local filesystem or database JSON).

**Rationale:**
- HTML artifacts can be large (50KB-500KB+); Supabase Storage is more cost-effective than database storage
- Works with ephemeral filesystems (Fly.io, serverless)
- Scalable storage solution for large files
- Persistent storage accessible from any server instance
- 1-month retention handled via Supabase Storage lifecycle policies or cleanup job
- Better performance for large file storage and retrieval
- **Key Advantage:** No additional dependencies - uses existing Supabase client already installed
- Integrated with Supabase platform - single authentication and connection

**Implementation:**
- Upload HTML content to Supabase Storage bucket via `supabase.storage.from_(bucket_name).upload(path, file_content)`
- Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- Get public URL via `supabase.storage.from_(bucket_name).get_public_url(path)`
- Store Storage URL as JSON in `artifact_data` field via `rpc_record_artifact(p_saved_json=...)`
- JSON structure: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}`
- Set `p_saved_html_path` to `NULL` (not used in production)
- Cleanup: Supabase Storage lifecycle policies or scheduled cleanup job deletes old artifacts (30 days)
- For local development: Can optionally save to filesystem for debugging, but production uses Supabase Storage

**Migration from Database JSON Storage:**
- Original plan was database JSON storage (`scrape_artifacts.artifact_data` field)
- Changed to Supabase Storage for cost-effectiveness and scalability
- Local development can still use filesystem for debugging, but production uses Supabase Storage

**Consequences:**
- Positive: Cost-effective for large files, works with ephemeral filesystems, scalable, better performance, no additional dependencies, integrated with existing Supabase infrastructure
- Negative: Requires Supabase Storage bucket setup (minimal overhead, already using Supabase)
- Note: Supabase Storage is optimized for large file storage and retrieval, more cost-effective than database storage for HTML artifacts, and eliminates need for separate AWS S3 credentials

---

### ADR-005: Streamlit for Dashboard

**Decision:** Use Streamlit for operations dashboard.

**Rationale:**
- Rapid development, Python-native
- No frontend framework knowledge required
- Good for internal tools
- Easy to deploy and maintain

**Implementation:**
- Multi-page app structure
- Custom components for metrics, tables, forms
- Real-time updates via page refresh

**Consequences:**
- Positive: Fast development, easy maintenance, Python team can maintain
- Negative: Less customizable than custom React/Vue app (acceptable for internal tool)

---

### ADR-006: APScheduler for Task Scheduling

**Decision:** Use APScheduler for monthly/weekly cadence runs.

**Rationale:**
- Simple, reliable scheduler
- Supports cron-style triggers
- No external dependencies (Redis, database) needed for simple use case
- Easy to configure and maintain

**Implementation:**
- `CronTrigger` for monthly (1st at 2 AM) and weekly (Monday at 3 AM) cadences
- Async executor for non-blocking execution
- In-memory storage (no persistence needed)

**Consequences:**
- Positive: Simple, reliable, no infrastructure overhead
- Negative: Not distributed (acceptable for single-server deployment)

---

## Next Steps

1. **Review Architecture:** Validate decisions align with requirements
2. **Create Epics and Stories:** Break down implementation into stories
3. **Implementation Readiness:** Validate PRD, Architecture, and Stories alignment
4. **Begin Implementation:** Start with Epic 1 (Foundation)

---

_Generated by BMAD Decision Architecture Workflow v1.0_  
_Date: 2024-12-19_  
_For: GT_

