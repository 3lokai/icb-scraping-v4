# Scraping System Analysis & Technical Specifications
**Analyst:** BMAD BMM Agent  
**Date:** 2024-12-19  
**Project:** Indian Specialty Coffee Directory - Backend Scraping System

---

## Executive Summary

This document provides comprehensive analysis and specifications for building a multi-platform scraping system to capture structured product data from 120-150 Indian specialty coffee roaster websites (60-70% Shopify, 30-40% WooCommerce).

**Key Requirements:**
- Public API endpoints for product discovery
- HTML page verification for product availability
- LLM-based extraction for unstructured product datapoints
- Monthly full cadence runs, weekly price cadence runs
- Streamlit monitoring dashboard
- INR-only pricing

---

## 1. Product-Specific Datapoints Extraction Matrix

### 1.1 Core Product Attributes (coffees table)

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Product Name** | API: `title` / HTML: `<h1>` | Direct mapping | P0 | Required |
| **Slug** | Generated from name | Algorithm | P0 | URL-friendly |
| **Description** | API: `description` / HTML: product description section | Direct + LLM cleanup | P0 | Markdown format |
| **Direct Buy URL** | API: `handle` / HTML: canonical URL | Direct mapping | P0 | Required |
| **Platform Product ID** | API: `id` | Direct mapping | P0 | Required for deduplication |
| **Vendor SKU** | API: `vendor` + product ID | Composite | P1 | Optional |
| **Status** | API: `status` / HTML: availability check | Mapping function | P0 | active/seasonal/discontinued |
| **Is Coffee** | HTML: product type, category | LLM classification | P1 | Filter non-coffee items |
| **Is Limited** | HTML: badges, labels, text | LLM extraction | P2 | "Limited edition", "Seasonal" |
| **Decaf** | HTML: description, tags, title | LLM extraction | P1 | "Decaf", "Decaffeinated" |
| **Crop Year** | HTML: description, specs | LLM extraction | P2 | "2024", "Harvest 2023" |
| **Harvest Window** | HTML: description | LLM extraction | P2 | "Jan-Mar", "Winter harvest" |
| **SEO Title** | HTML: `<title>` | Direct extraction | P1 | Meta tag |
| **SEO Description** | HTML: `<meta name="description">` | Direct extraction | P1 | Meta tag |
| **Notes Language** | HTML: lang attribute, content analysis | Detection | P2 | en/hi/ta/te/etc. |

### 1.2 Coffee-Specific Attributes

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Roast Level** | HTML: description, specs, tags | LLM extraction → enum mapping | P0 | light/light_medium/medium/medium_dark/dark |
| **Roast Level Raw** | HTML: original text | Direct extraction | P1 | Preserve original wording |
| **Roast Style Raw** | HTML: description | LLM extraction | P2 | "City Roast", "Full City+" |
| **Process** | HTML: description, specs | LLM extraction → enum mapping | P0 | washed/natural/honey/etc. |
| **Process Raw** | HTML: original text | Direct extraction | P1 | Preserve original wording |
| **Bean Species** | HTML: description, specs | LLM extraction → enum mapping | P1 | arabica/robusta/blend/etc. |
| **Default Grind** | HTML: variant options, description | LLM inference | P2 | Most common variant grind |
| **Varieties** | HTML: description, specs | LLM extraction → array | P2 | ["SL34", "Bourbon", "Typica"] |
| **Tags** | API: `tags` / HTML: categories, tags | Direct + LLM extraction | P1 | Product tags array |

### 1.3 Geographic Attributes

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Regions** | HTML: description, specs | LLM extraction → regions table | P1 | Many-to-many with percentage |
| **Estates** | HTML: description, specs | LLM extraction → estates table | P2 | Many-to-many with percentage |
| **Altitude** | HTML: description, specs | LLM extraction | P2 | Min/max altitude in meters |

### 1.4 Sensory & Flavor Attributes

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Flavor Notes** | HTML: tasting notes, flavor profile | LLM extraction → flavor_notes table | P1 | Many-to-many relationship |
| **Acidity** | HTML: tasting notes, cupping score | LLM extraction (0-10) | P2 | Sensory params table |
| **Sweetness** | HTML: tasting notes | LLM extraction (1-10) | P2 | Sensory params table |
| **Body** | HTML: tasting notes | LLM extraction (0-10) | P2 | Sensory params table |
| **Bitterness** | HTML: tasting notes | LLM extraction (1-10) | P2 | Sensory params table |
| **Aftertaste** | HTML: tasting notes | LLM extraction (1-10) | P2 | Sensory params table |
| **Clarity** | HTML: tasting notes | LLM extraction (1-10) | P2 | Sensory params table |
| **Brew Methods** | HTML: description, recommendations | LLM extraction → brew_methods table | P2 | Many-to-many relationship |

### 1.5 Variant Attributes (variants table)

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Platform Variant ID** | API: `variant.id` | Direct mapping | P0 | Required for deduplication |
| **SKU** | API: `variant.sku` | Direct mapping | P1 | Optional |
| **Barcode** | API: `variant.barcode` | Direct mapping | P2 | Optional |
| **Weight (grams)** | API: `variant.weight` / HTML: variant title | Unit conversion + extraction | P0 | Convert to grams |
| **Grind** | API: `variant.option1/2/3` / HTML: variant selector | LLM extraction → enum | P0 | whole/filter/espresso/etc. |
| **Pack Count** | HTML: variant title, description | LLM extraction | P1 | "Pack of 2", "3-pack" |
| **Currency** | API: `currency` / HTML: price display | Direct mapping | P0 | Always INR |
| **Current Price** | API: `variant.price` / HTML: price display | Direct + conversion to INR | P0 | Required |
| **Compare At Price** | API: `compare_at_price` / HTML: original price | Direct + conversion | P1 | MSRP/Original price |
| **In Stock** | API: `inventory_quantity > 0` / HTML: availability | Boolean logic | P0 | Required |
| **Stock Quantity** | API: `inventory_quantity` | Direct mapping | P1 | Optional |
| **Subscription Available** | HTML: subscription badge, options | LLM extraction | P2 | Boolean |

### 1.6 Image Attributes (coffee_images table)

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Image URL** | API: `images[]` / HTML: `<img src>` | Direct extraction | P0 | Multiple images per product |
| **Alt Text** | HTML: `<img alt>` | Direct extraction | P1 | SEO optimization |
| **Width/Height** | HTML: image attributes / API | Direct extraction | P2 | For optimization |
| **Sort Order** | API: image position / HTML: order | Sequential numbering | P1 | Primary image first |
| **Content Hash** | Image download + hash | MD5/SHA256 | P1 | Deduplication |

### 1.7 Price History (prices table)

| Datapoint | Source Location | Extraction Method | Priority | Notes |
|-----------|----------------|-------------------|----------|-------|
| **Price** | API: `variant.price` / HTML: price display | Direct extraction | P0 | Weekly cadence |
| **Currency** | Fixed | Always INR | P0 | No conversion needed |
| **Is Sale** | Compare: `price` vs `compare_at_price` | Boolean logic | P0 | price < compare_at_price |
| **Scraped At** | System timestamp | Auto-generated | P0 | Required |
| **Source URL** | Product page URL | Direct mapping | P0 | Audit trail |

---

## 2. Scraping Workflow Architecture

### 2.1 High-Level Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    SCRAPING ORCHESTRATOR                     │
│  (Scheduler: Monthly Full Cadence / Weekly Price Cadence)    │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                    ROASTER QUEUE MANAGER                     │
│  - Load roasters from DB (roasters table)                    │
│  - Filter by platform (shopify/woocommerce)                 │
│  - Respect concurrency limits (default_concurrency)            │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
        ┌───────────────┴───────────────┐
        │                               │
        ▼                               ▼
┌───────────────┐              ┌──────────────────┐
│ SHOPIFY       │              │ WOOCOMMERCE      │
│ ADAPTER       │              │ ADAPTER          │
└───────┬───────┘              └────────┬─────────┘
        │                               │
        └───────────────┬───────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│              STEP 1: PRODUCT DISCOVERY (API)                 │
│  - Shopify: /products.json or GraphQL Storefront API         │
│  - WooCommerce: /wp-json/wc/v3/products                    │
│  - Extract: product IDs, handles, basic metadata            │
│  - Store: product_sources.last_ok_ping                     │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         STEP 2: HTML PAGE VERIFICATION (Crawl4ai/Firecrawl) │
│  - For each product: Fetch HTML page                        │
│  - Verify: Product is active/available                       │
│  - Check: HTTP status, page structure                       │
│  - Store: scrape_artifacts (HTML + metadata)                │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         STEP 3: STRUCTURED DATA EXTRACTION (LLM)             │
│  - Input: HTML content + API JSON (if available)            │
│  - LLM: Extract all product-specific datapoints              │
│  - Output: Structured JSON matching schema                   │
│  - Store: enrichments table (LLM results)                    │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         STEP 4: DATA NORMALIZATION & VALIDATION              │
│  - Unit conversion (weight → grams)                         │
│  - Enum mapping (roast_level, process, grind)                │
│  - Currency normalization (always INR)                      │
│  - Data validation (required fields, constraints)            │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         STEP 5: DATABASE UPSERT (RPC Functions)              │
│  - rpc_upsert_roaster (if new)                              │
│  - rpc_upsert_coffee                                        │
│  - rpc_upsert_variant (for each variant)                    │
│  - rpc_insert_price (for price history)                     │
│  - rpc_upsert_coffee_image (for each image)                 │
│  - rpc_upsert_coffee_flavor_note (for flavor notes)         │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         STEP 6: RUN COMPLETION & STATISTICS                  │
│  - rpc_scrape_run_finish                                    │
│  - Update: scrape_runs.status, stats_json                    │
│  - Log: Errors, warnings, metrics                           │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 Platform-Specific Adapters

#### Shopify Adapter
```python
class ShopifyAdapter:
    def discover_products(self, base_url: str) -> List[Product]:
        # Use public Storefront API or /products.json
        endpoint = f"{base_url}/products.json"
        # Or: GraphQL Storefront API
        # query = "{ products(first: 250) { edges { node { id title handle } } } }"
        
    def get_product_html(self, handle: str) -> str:
        # Fetch: {base_url}/products/{handle}
        
    def extract_variants(self, product_json: dict) -> List[Variant]:
        # Map Shopify variant structure to our schema
```

#### WooCommerce Adapter
```python
class WooCommerceAdapter:
    def discover_products(self, base_url: str) -> List[Product]:
        # Use REST API: /wp-json/wc/v3/products
        endpoint = f"{base_url}/wp-json/wc/v3/products"
        
    def get_product_html(self, slug: str) -> str:
        # Fetch: {base_url}/product/{slug}
        
    def extract_variants(self, product_json: dict) -> List[Variant]:
        # Map WooCommerce variation structure to our schema
```

### 2.3 LLM Extraction Pipeline

```python
class LLMExtractor:
    def extract_product_data(self, html: str, api_json: dict = None) -> dict:
        """
        Extract structured product data using LLM.
        Input: HTML content + optional API JSON
        Output: Structured JSON matching coffees table schema
        """
        prompt = f"""
        Extract coffee product information from this HTML page.
        
        Required fields:
        - roast_level (light/light_medium/medium/medium_dark/dark)
        - process (washed/natural/honey/etc.)
        - bean_species (arabica/robusta/blend/etc.)
        - decaf (boolean)
        - is_limited (boolean)
        - crop_year (number)
        - harvest_window (string)
        - varieties (array)
        - tags (array)
        
        Optional fields:
        - roast_level_raw, roast_style_raw, process_raw
        - flavor_notes (extract tasting notes)
        - regions, estates, altitude
        - sensory_params (acidity, sweetness, body, etc.)
        - brew_methods
        
        HTML Content:
        {html}
        
        Return JSON matching the schema.
        """
        
        # Call LLM (OpenAI, Anthropic, etc.)
        # Cache results in llm_cache table
        # Store in enrichments table
```

### 2.4 Cadence Management

#### Full Cadence (Monthly)
- **Trigger:** Scheduled monthly (e.g., 1st of month)
- **Scope:** All roasters, all products
- **Actions:**
  - Discover all products via API
  - Verify HTML pages for all products
  - Extract all product datapoints (LLM)
  - Upsert all data (coffees, variants, images, etc.)
  - Detect new products, discontinued products
  - Update product statuses

#### Price Cadence (Weekly)
- **Trigger:** Scheduled weekly (e.g., Monday)
- **Scope:** All roasters, existing products only
- **Actions:**
  - Fetch current prices via API (faster than HTML)
  - For each variant: Compare with last known price
  - Insert new price records if changed
  - Update variant.price_current
  - Trigger alerts if price_delta_pct > threshold

---

## 3. Data Extraction Pipeline Specifications

### 3.1 Extraction Priority Matrix

**P0 (Critical - Must Extract):**
- Product name, slug, description
- Platform product ID, direct buy URL
- Status (active/seasonal/discontinued)
- Variant: weight, grind, price, in_stock
- Images: primary image URL

**P1 (Important - Should Extract):**
- Roast level, process, bean species
- Variant: SKU, compare_at_price, stock_qty
- Tags, vendor SKU
- SEO metadata
- Geographic data (regions)

**P2 (Nice to Have - Optional):**
- Crop year, harvest window
- Sensory parameters
- Flavor notes, brew methods
- Estates, altitude
- Subscription availability

### 3.2 Data Normalization Rules

#### Weight Conversion
```python
def normalize_weight(value: float, unit: str) -> int:
    """Convert weight to grams."""
    conversions = {
        'g': 1,
        'kg': 1000,
        'oz': 28.35,
        'lb': 453.59,
        'grams': 1,
        'kilograms': 1000
    }
    return int(value * conversions.get(unit.lower(), 1))
```

#### Roast Level Mapping
```python
def map_roast_level(raw_text: str) -> roast_level_enum:
    """Map raw roast level text to enum."""
    mappings = {
        'light': 'light',
        'light-medium': 'light_medium',
        'medium': 'medium',
        'medium-dark': 'medium_dark',
        'dark': 'dark',
        # ... more mappings
    }
    # Use LLM if not found in mappings
```

#### Process Mapping
```python
def map_process(raw_text: str) -> process_enum:
    """Map raw process text to enum."""
    mappings = {
        'washed': 'washed',
        'natural': 'natural',
        'dry process': 'natural',
        'honey': 'honey',
        # ... more mappings
    }
```

#### Grind Extraction
```python
def extract_grind(variant_title: str, options: List[str]) -> grind_enum:
    """Extract grind type from variant title or options."""
    # Check variant title: "250g Whole Bean"
    # Check options: ["Whole Bean", "Filter", "Espresso"]
    # Use LLM if ambiguous
```

### 3.3 Error Handling & Retry Logic

```python
class ScrapingError(Exception):
    """Base exception for scraping errors."""
    pass

class APIError(ScrapingError):
    """API endpoint errors."""
    pass

class HTMLError(ScrapingError):
    """HTML parsing/verification errors."""
    pass

class LLMError(ScrapingError):
    """LLM extraction errors."""
    pass

def retry_with_backoff(func, max_retries=3):
    """Exponential backoff retry logic."""
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            wait_time = 2 ** attempt
            time.sleep(wait_time)
```

---

## 4. Streamlit Monitoring Dashboard Specifications

### 4.1 Dashboard Structure

```
┌─────────────────────────────────────────────────────────────┐
│  ICB Scraping System - Monitoring Dashboard                 │
├─────────────────────────────────────────────────────────────┤
│  [Navigation: Overview | Runs | Roasters | Errors | Logs]   │
└─────────────────────────────────────────────────────────────┘
```

### 4.2 Core Features

#### 4.2.1 Overview Tab
- **Key Metrics:**
  - Total roasters (active/inactive)
  - Total products (active/discontinued)
  - Last full cadence run (date, status)
  - Last price cadence run (date, status)
  - Pending runs count
  - Error rate (last 7 days)

- **Quick Actions:**
  - [Trigger Full Cadence] button
  - [Trigger Price Cadence] button
  - [Trigger Single Roaster] dropdown + button
  - [Pause Scraping] toggle

#### 4.2.2 Runs Tab
- **Run History Table:**
  - Columns: Run ID, Roaster, Type (Full/Price), Started, Finished, Status, Products Processed, Errors, Warnings
  - Filterable by: Date range, Status, Platform, Roaster
  - Sortable by: Started date, Status

- **Run Details (Expandable):**
  - Full statistics (stats_json)
  - Products discovered/updated
  - Variants processed
  - Prices updated
  - Errors/warnings list

#### 4.2.3 Roasters Tab
- **Roaster Management:**
  - Table: Name, Platform, Status, Last Run, Products Count, Next Run Scheduled
  - Actions: [Trigger Run], [Edit Config], [View Products]

- **Roaster Configuration:**
  - Platform type (Shopify/WooCommerce)
  - Base URL
  - API endpoints
  - Concurrency settings
  - Cadence settings
  - Firecrawl/Crawl4ai settings

#### 4.2.4 Errors Tab
- **Error Log:**
  - Columns: Timestamp, Roaster, Run ID, Error Type, Message, Product/Variant (if applicable)
  - Filterable by: Date range, Error type, Roaster, Severity
  - Grouped by: Error type (for pattern detection)

- **Error Details:**
  - Full error traceback
  - Context (URL, payload, etc.)
  - Suggested fixes
  - [Retry] button

#### 4.2.5 Warnings Tab
- **Warning Log:**
  - Missing data warnings (e.g., "Roast level not found")
  - Data quality warnings (e.g., "Price seems unusually high")
  - Extraction confidence warnings (e.g., "Low confidence in process extraction")
  - Filterable by: Warning type, Roaster, Date

#### 4.2.6 Logs Tab
- **Real-time Log Viewer:**
  - Stream logs from scraping runs
  - Filter by: Log level (INFO/WARN/ERROR), Roaster, Run ID
  - Search functionality
  - Export logs option

### 4.3 Technical Implementation

```python
# streamlit_app.py
import streamlit as st
import supabase
from datetime import datetime, timedelta

# Initialize Supabase connection
@st.cache_resource
def init_supabase():
    return supabase.create_client(...)

def main():
    st.title("ICB Scraping System - Monitoring Dashboard")
    
    # Sidebar navigation
    page = st.sidebar.selectbox(
        "Navigation",
        ["Overview", "Runs", "Roasters", "Errors", "Warnings", "Logs"]
    )
    
    if page == "Overview":
        show_overview()
    elif page == "Runs":
        show_runs()
    elif page == "Roasters":
        show_roasters()
    elif page == "Errors":
        show_errors()
    elif page == "Warnings":
        show_warnings()
    elif page == "Logs":
        show_logs()

def show_overview():
    # Fetch metrics from DB
    # Display key metrics
    # Show quick action buttons
    
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Trigger Full Cadence"):
            trigger_full_cadence()
    with col2:
        if st.button("Trigger Price Cadence"):
            trigger_price_cadence()
    with col3:
        roaster = st.selectbox("Select Roaster", get_roasters())
        if st.button("Trigger Single Roaster"):
            trigger_roaster_run(roaster)

def trigger_full_cadence():
    # Call scraping orchestrator API/function
    # Show progress indicator
    pass
```

### 4.4 Database Queries for Dashboard

```sql
-- Overview metrics
SELECT 
    COUNT(*) FILTER (WHERE is_active = true) as active_roasters,
    COUNT(*) FILTER (WHERE is_active = false) as inactive_roasters,
    (SELECT COUNT(*) FROM coffees WHERE status = 'active') as active_products
FROM roasters;

-- Recent runs
SELECT 
    sr.id,
    r.name as roaster_name,
    sr.started_at,
    sr.finished_at,
    sr.status,
    sr.stats_json->>'products_processed' as products_processed,
    sr.stats_json->>'errors_count' as errors_count
FROM scrape_runs sr
JOIN product_sources ps ON sr.source_id = ps.id
JOIN roasters r ON ps.roaster_id = r.id
ORDER BY sr.started_at DESC
LIMIT 50;

-- Error log
SELECT 
    sa.created_at,
    r.name as roaster_name,
    sa.scrape_run_id,
    sa.validation_status,
    sa.validation_errors
FROM scrape_artifacts sa
JOIN scrape_runs sr ON sa.scrape_run_id = sr.id
JOIN product_sources ps ON sr.source_id = ps.id
JOIN roasters r ON ps.roaster_id = r.id
WHERE sa.validation_status = 'invalid'
ORDER BY sa.created_at DESC;
```

---

## 5. Implementation Roadmap

### Phase 1: Foundation (Weeks 1-2)
- [ ] Set up project structure (Python/TypeScript)
- [ ] Create platform adapters (Shopify, WooCommerce)
- [ ] Implement basic API product discovery
- [ ] Set up Supabase connection and RPC calls
- [ ] Create basic error handling and logging

### Phase 2: HTML Verification (Weeks 2-3)
- [ ] Integrate Crawl4ai/Firecrawl
- [ ] Implement HTML page fetching
- [ ] Create product availability verification
- [ ] Store artifacts in scrape_artifacts table
- [ ] Implement retry logic with backoff

### Phase 3: LLM Extraction (Weeks 3-4)
- [ ] Set up LLM service (OpenAI/Anthropic)
- [ ] Create extraction prompts for all datapoints
- [ ] Implement LLM cache (llm_cache table)
- [ ] Store enrichments (enrichments table)
- [ ] Build data normalization layer

### Phase 4: Data Pipeline (Weeks 4-5)
- [ ] Implement unit conversion utilities
- [ ] Create enum mapping functions
- [ ] Build data validation layer
- [ ] Implement RPC function calls (upsert operations)
- [ ] Create variant extraction logic

### Phase 5: Orchestration (Weeks 5-6)
- [ ] Build scraping orchestrator
- [ ] Implement cadence scheduler (monthly/weekly)
- [ ] Create roaster queue manager
- [ ] Implement concurrency control
- [ ] Add rate limiting per platform

### Phase 6: Monitoring (Weeks 6-7)
- [ ] Build Streamlit dashboard
- [ ] Implement overview metrics
- [ ] Create runs history view
- [ ] Build error/warning loggers
- [ ] Add manual trigger functionality

### Phase 7: Testing & Optimization (Weeks 7-8)
- [ ] Test with sample roasters (5-10)
- [ ] Optimize LLM extraction (reduce costs)
- [ ] Fine-tune error handling
- [ ] Performance testing (120-150 roasters)
- [ ] Documentation

---

## 6. Technical Considerations

### 6.1 Rate Limiting
- **Shopify:** 2 requests/second (Storefront API)
- **WooCommerce:** Varies by hosting (typically 10-30 req/min)
- **Crawl4ai/Firecrawl:** Respect robots.txt, add delays
- **LLM API:** Respect token limits, implement batching

### 6.2 Cost Optimization
- **LLM Caching:** Use llm_cache table to avoid duplicate extractions
- **Incremental Updates:** Only extract changed products
- **Batch Processing:** Process multiple products in single LLM call
- **Selective Extraction:** Only use LLM for P0/P1 fields, skip P2 if cost-sensitive

### 6.3 Data Quality
- **Validation Rules:** Validate all extracted data before upsert
- **Confidence Scores:** Store LLM confidence in enrichments table
- **Manual Review:** Flag low-confidence extractions for review
- **Anomaly Detection:** Detect unusual prices, missing required fields

### 6.4 Scalability
- **Concurrency:** Use roasters.default_concurrency for parallel processing
- **Queue System:** Use task queue (Celery, BullMQ) for large-scale runs
- **Database Indexing:** Ensure indexes on frequently queried columns
- **Caching:** Cache roaster configs, API responses

---

## 7. Technology Decisions (Finalized)

1. **LLM Provider:** DeepSeek LLM
2. **HTML Scraping:** Crawl4ai (primary)
3. **Task Queue:** Simple scheduler (no Celery/BullMQ)
4. **Error Notification:** Slack alerts for critical errors
5. **Data Retention:** Store HTML artifacts locally for 1 month (until next full cadence run)
6. **Manual Overrides:** Yes, allow manual data correction in dashboard
7. **API Authentication:** Public API endpoints (no auth required)

---

## 8. Success Metrics

- **Coverage:** 120-150 roasters successfully integrated
- **Data Completeness:** 80%+ products have all P0 fields extracted
- **Accuracy:** 95%+ correct status detection (active/discontinued)
- **Performance:** Full cadence completes in <24 hours
- **Reliability:** <5% error rate per run
- **Cost:** LLM costs <$X per month (to be determined)

---

## Appendix A: Database Schema Mapping

### Product Discovery → coffees table
- API `id` → `platform_product_id`
- API `title` → `name`
- API `handle` → `slug` (with roaster prefix)
- API `description` → `description_md`
- API `vendor` → `vendor_sku` (partial)
- HTML verification → `status`

### Variant Discovery → variants table
- API `variant.id` → `platform_variant_id`
- API `variant.sku` → `sku`
- API `variant.price` → `price_current`
- API `variant.compare_at_price` → `compare_at_price`
- API `variant.inventory_quantity` → `stock_qty`
- API `variant.inventory_policy` → `in_stock`
- HTML extraction → `grind`, `weight_g`

### Price History → prices table
- API `variant.price` → `price`
- System timestamp → `scraped_at`
- Comparison logic → `is_sale`
- Product URL → `source_url`

---

**Document Status:** Draft - Ready for Review  
**Next Steps:** Review with team, finalize LLM provider decision, begin Phase 1 implementation

