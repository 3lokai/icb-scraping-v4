# Epic 2: Architectural Briefing - HTML Verification & Coffee Classification

**Date:** 2025-01-XX  
**Architect:** Architect Agent (BMAD BMM)  
**Epic:** Epic 2 - HTML Verification & Coffee Classification  
**Status:** Ready for Implementation

---

## Executive Summary

Epic 2 transitions the system from product discovery (Epic 1) to HTML-based verification and intelligent coffee classification. This epic introduces **async HTML scraping** via Crawl4ai, **early coffee classification** using LLM on API data (before expensive HTML fetching), **Supabase Storage** for artifact management, and **availability verification** using BeautifulSoup parsing.

**Critical Architectural Shift:** This epic introduces the **async/await pattern** throughout the scraping pipeline, moving from synchronous Epic 1 adapters to fully async HTML fetching and processing.

---

## Epic 1 Completion Status

✅ **Epic 1: Foundation - COMPLETE**

All 12 stories completed:
- ✅ Story 1.1: Project Setup & Infrastructure
- ✅ Story 1.2: Base Adapter Interface
- ✅ Story 1.3: Shopify Adapter Implementation
- ✅ Story 1.4: WooCommerce Adapter Implementation
- ✅ Story 1.5: Supabase Database Client
- ✅ Story 1.6: RPC Function Wrappers - Run Management
- ✅ Story 1.7: RPC Function Wrappers - Data Operations
- ✅ Story 1.8: RPC Function Wrappers - Artifact Storage
- ✅ Story 1.9: Data Normalizers - Weight Conversion
- ✅ Story 1.10: Data Normalizers - Grind Mapping
- ✅ Story 1.11: Data Normalizers - Price Conversion
- ✅ Story 1.12: Error Handling Utilities

**Foundation Delivered:**
- Platform adapters (Shopify/WooCommerce) with product discovery
- Supabase RPC wrappers for all database operations
- Data normalization utilities (weight, grind, price)
- Standardized error handling with retry logic and exponential backoff
- Structured logging infrastructure

**Dependencies Satisfied:** All Epic 2 prerequisites from Epic 1 are complete.

---

## Epic 2 Overview

**Goal:** Fetch HTML pages for products, verify availability, and classify products as coffee vs non-coffee. This epic enables product verification and early filtering of non-coffee products, preventing expensive LLM processing of irrelevant items.

**User Value:** After this epic, the system can verify product availability and automatically filter out non-coffee products (merchandise, gift hampers, accessories), ensuring only coffee products proceed through expensive LLM extraction.

**FRs Covered:**
- **FR3:** HTML Page Fetching
- **FR4:** Product Availability Verification
- **FR5:** Coffee Product Classification

**Stories (7 total):**
1. **Story 2.1:** Crawl4ai Integration (drafted)
2. **Story 2.2:** HTML Artifact Storage - Supabase Storage
3. **Story 2.3:** Coffee Product Classification - Early (API Data)
4. **Story 2.4:** Product Availability Verification
5. **Story 2.5:** Coffee Product Classification - Cache Integration
6. **Story 2.6:** Store Classification Results
7. **Story 2.7:** Filter Non-Coffee Products

---

## Critical Architectural Patterns

### 1. Async/Await Pattern (NEW in Epic 2)

**Epic 1:** Synchronous adapters using `requests` library  
**Epic 2:** Fully async HTML fetching using `crawl4ai.AsyncWebCrawler`

**Pattern:**
```python
# Epic 2 Pattern
class Crawl4aiClient:
    def __init__(self):
        self.crawler = AsyncWebCrawler(config=BrowserConfig(headless=True))
    
    async def fetch_html(self, url: str) -> Dict:
        result = await self.crawler.arun(url=url, config=...)
        return {
            "html": result.html,
            "cleaned_html": result.cleaned_html,
            "markdown": result.markdown.raw_markdown,
            "status_code": result.status_code,
            "success": True
        }
```

**Key Points:**
- Use `async def` for all I/O operations (HTML fetching, Storage uploads, LLM calls)
- Use `asyncio.sleep()` for rate limiting (NOT `time.sleep()`)
- Use `asyncio.gather()` for concurrent operations when appropriate
- All error handlers from Epic 1 (`retry_with_backoff()`) must support async

### 2. Early Classification Strategy (CRITICAL)

**Architectural Decision:** Classification happens **BEFORE HTML fetching** using API data only.

**Workflow:**
```
Product Discovery (Epic 1)
    ↓
Early Classification (Story 2.3) - Uses API name/description
    ↓
Filter Non-Coffee (Story 2.7) - Skip if is_coffee = false
    ↓
HTML Fetching (Story 2.1) - ONLY for coffee products
    ↓
Availability Verification (Story 2.4)
```

**Benefits:**
- Reduces HTML scraping costs by 30-50% (filters non-coffee early)
- Faster processing (no HTML fetch for merchandise/accessories)
- Lower LLM costs (classification uses cheaper API data)

**Implementation:**
- Classification uses product `name` and `description` from API response
- No HTML content needed for classification
- Classification result (`is_coffee` flag) stored in memory/context
- HTML fetching checks `is_coffee` flag before proceeding

### 3. Dual Format Strategy (HTML + Markdown)

**Crawl4ai Output:**
- **`html`** (raw): For BeautifulSoup verification (Story 2.4)
- **`cleaned_html`**: HTML without scripts/styles/nav/footer
- **`markdown`**: Cleaned markdown optimized for LLM extraction (Epic 3)

**Why Both?**
- **HTML:** Needed for availability verification (BeautifulSoup parsing)
- **Markdown:** Optimized for LLM extraction (fewer tokens, better accuracy)

**Storage:**
- Store raw `html` in Supabase Storage (for verification)
- Pass `markdown` to Epic 3 LLM extractor (reduces token costs)

### 4. Supabase Storage Integration (ADR-004)

**Decision:** Store HTML artifacts in Supabase Storage, store Storage URLs in database.

**Architecture:**
```
HTML Content (50KB-500KB+)
    ↓
Upload to Supabase Storage
    Path: artifacts/{run_id}/{roaster_id}/{product_id}.html
    ↓
Get Public URL
    ↓
Store URL in scrape_artifacts.artifact_data (JSON)
    {
        "storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path",
        "bucket": "scrape-artifacts",
        "path": "artifacts/{run_id}/{roaster_id}/{product_id}.html"
    }
```

**Key Points:**
- Bucket: Environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
- Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- Retention: 1-month (handled via Supabase Storage lifecycle policies)
- Error handling: Retry with exponential backoff, fallback gracefully (don't fail entire run)
- Uses existing Supabase client (no additional dependencies)

### 5. JavaScript Rendering Support

**Crawl4ai uses Playwright** which automatically executes JavaScript.

**Configuration:**
- `wait_until="networkidle"` - Wait for network activity to settle
- `page_timeout=30000` - 30 seconds in milliseconds (allows JS execution)
- `delay_before_return_html=0.5` - Optional delay to ensure dynamic content rendered

**Works With:**
- React/Vue SPAs
- Shopify (JS-heavy product pages)
- WooCommerce (dynamic content)
- Other JS-heavy e-commerce platforms

**No Additional Configuration Needed:** Playwright handles JS execution automatically.

---

## Technology Stack for Epic 2

### New Dependencies

**Crawl4ai:**
- Library: `crawl4ai>=0.3.0`
- Browser: Playwright (installed via `crawl4ai-setup`)
- Pattern: Async/await for HTML fetching
- Output: HTML, cleaned HTML, markdown

**BeautifulSoup4:**
- Library: `beautifulsoup4>=4.12.0` (already in dependencies)
- Usage: HTML parsing for availability verification
- Pattern: Parse HTML, search for availability indicators

**DeepSeek API:**
- Endpoint: `https://api.deepseek.com/v1/chat/completions`
- Model: `"deepseek-chat"`
- Usage: Coffee classification (Story 2.3)
- Authentication: `DEEPSEEK_API_KEY` from environment
- Cost Target: <$0.01 per classification

**Supabase Storage:**
- Client: Existing `supabase-py` library (no new dependency)
- Bucket: `SUPABASE_STORAGE_BUCKET` environment variable
- Methods: `upload()`, `get_public_url()`

### Existing Dependencies (Epic 1)

- `supabase>=2.0.0` - Database and Storage client
- `asyncio` - Async/await support (Python 3.11+)
- `typing` - Type hints
- Error handling utilities from `src/utils/error_handler.py`
- Logging utilities from `src/utils/logging.py`

---

## Module Structure

### New Modules (Epic 2)

```
src/
├── scrapers/
│   ├── __init__.py
│   ├── crawl4ai_client.py      # NEW: AsyncWebCrawler client
│   └── html_verifier.py        # NEW: BeautifulSoup availability verification
├── extractors/
│   └── llm_extractor.py        # NEW: Coffee classification (early, API data)
├── storage/
│   ├── __init__.py
│   └── artifact_storage.py     # NEW: Supabase Storage client
```

### Integration Points

**Epic 1 Dependencies:**
- `src/database/rpc_calls.py` - `rpc_record_artifact()` for artifact storage
- `src/utils/error_handler.py` - `retry_with_backoff()` for retry logic
- `src/utils/logging.py` - `get_logger()` for structured logging
- `src/database/supabase_client.py` - Supabase client singleton

**Epic 2 → Epic 3:**
- `markdown` output from Crawl4ai passed to Epic 3 LLM extractor
- Classification results (`is_coffee`) stored for Epic 3 filtering

---

## Story Dependencies & Sequencing

### ⚠️ CRITICAL: Story Execution Order vs Story Numbering

**Important:** Story numbers (2.1, 2.2, etc.) do NOT reflect execution order. **Prerequisites determine execution order.**

**Correct Execution Order:**
1. **Story 2.3** (Classification - Early) - **MUST BE FIRST**
2. **Story 2.7** (Filter Non-Coffee)
3. **Story 2.1** (Crawl4ai Integration) - Requires Story 2.3 complete
4. **Story 2.2** (HTML Artifact Storage)
5. **Story 2.4** (Availability Verification)
6. **Story 2.5** (Cache Integration)
7. **Story 2.6** (Store Classification Results)

### Critical Story Order

**Phase 1: Classification (Early Filtering) - EXECUTE FIRST**
1. **Story 2.3:** Coffee Product Classification - Early (API Data)
   - Prerequisites: Story 1.3 (Shopify) or Story 1.4 (WooCommerce)
   - **MUST complete before HTML fetching**
   - **Execution Order: #1** (despite being numbered 2.3)

2. **Story 2.7:** Filter Non-Coffee Products
   - Prerequisites: Story 2.3
   - Filters products before expensive HTML scraping
   - **Execution Order: #2** (despite being numbered 2.7)

**Phase 2: HTML Fetching & Storage - EXECUTE AFTER CLASSIFICATION**
3. **Story 2.1:** Crawl4ai Integration
   - Prerequisites: Story 1.1, **Story 2.3** (classification must complete first)
   - Only processes products where `is_coffee = true`
   - **Execution Order: #3** (numbered 2.1, but requires 2.3 first)

4. **Story 2.2:** HTML Artifact Storage - Supabase Storage
   - Prerequisites: Story 1.8, Story 2.1, Story 2.3
   - Stores HTML artifacts in Supabase Storage
   - **Execution Order: #4**

**Phase 3: Verification & Caching - EXECUTE AFTER HTML FETCHING**
5. **Story 2.4:** Product Availability Verification
   - Prerequisites: Story 2.1
   - Uses BeautifulSoup to parse HTML for availability indicators
   - **Execution Order: #5**

6. **Story 2.5:** Coffee Product Classification - Cache Integration
   - Prerequisites: Story 2.3
   - Adds LLM cache to reduce classification costs
   - **Execution Order: #6** (can be done in parallel with 2.4)

7. **Story 2.6:** Store Classification Results
   - Prerequisites: Story 2.3, Story 2.5
   - Stores classification results in database
   - **Execution Order: #7**

### Dependency Graph

```
Epic 1 (Complete)
    ↓
Story 2.3 (Classification - Early)
    ↓
Story 2.7 (Filter Non-Coffee)
    ↓
Story 2.1 (Crawl4ai) ──┐
    ↓                   │
Story 2.2 (Storage)     │
    ↓                   │
Story 2.4 (Verification)│
                        │
Story 2.5 (Cache) ──────┘
    ↓
Story 2.6 (Store Results)
```

---

## Error Handling Patterns

### Epic 1 Patterns (Reuse)

**Error Handler Utilities:**
- `retry_with_backoff()` - 3 attempts, exponential backoff (1s, 2s, 4s)
- `handle_network_error()` - Network failure retry logic
- `handle_database_error()` - Database failure retry logic
- `handle_api_error()` - API failure retry logic

**Pattern:**
```python
from src.utils.error_handler import retry_with_backoff, handle_network_error
from src.utils.logging import get_logger

_logger = get_logger(__name__)

async def fetch_html(url: str) -> Dict:
    try:
        result = await retry_with_backoff(
            max_attempts=3,
            initial_delay=1.0,
            func=lambda: self.crawler.arun(url=url, config=...)
        )
        return {"success": True, "html": result.html, ...}
    except Exception as e:
        error = handle_network_error(e, context={"url": url})
        return {"success": False, "error": str(error)}
```

### Epic 2 Specific Patterns

**HTML Fetching Errors:**
- Network errors: Retry with exponential backoff
- Timeout errors: 30-second timeout, return error dict
- Rate limiting: 1 request per second (configurable)

**Storage Errors:**
- Supabase Storage upload failures: Retry with exponential backoff
- Fallback: Log error, continue (don't fail entire run)
- Database RPC errors: Raise `DatabaseError` (critical)

**Classification Errors:**
- LLM API errors: Retry with exponential backoff
- Invalid JSON responses: Handle gracefully, return error dict
- Rate limiting: Wait and retry if rate limited

---

## Logging Patterns

### Structured Logging (Epic 1 Pattern)

**Module-Level Logger:**
```python
from src.utils.logging import get_logger

_logger = get_logger(__name__)
```

**Structured Logging:**
```python
_logger.info(
    "HTML fetched successfully",
    extra={
        "url": url,
        "status_code": status_code,
        "success": True,
        "roaster_id": roaster_id,
        "product_id": product_id,
        "run_id": run_id
    }
)
```

### Epic 2 Logging Points

**HTML Fetching:**
- Fetch attempts: `{"url": url, "status_code": status_code, "success": success}`
- Error details: Include context (roaster_id, product_id, run_id)

**Classification:**
- Classification results: `{"product_name": name, "is_coffee": is_coffee, "confidence": confidence}`
- LLM API calls: Include cost tracking

**Storage:**
- Artifact storage: `{"run_id": run_id, "url": url, "artifact_id": artifact_id, "storage_url": storage_url}`
- Upload errors: Include error details and context

**Verification:**
- Availability results: `{"url": url, "available": available, "confidence": confidence, "status": status}`

---

## Performance Considerations

### Rate Limiting

**HTML Fetching:**
- 1 request per second (configurable via environment variable)
- Use `asyncio.sleep(1.0)` for delays (NOT `time.sleep()`)

**LLM Classification:**
- Respect DeepSeek API rate limits
- Wait and retry if rate limited
- Consider batching for high-volume scenarios

### Concurrency

**HTML Fetching:**
- Can use `asyncio.gather()` for concurrent fetches (with rate limiting)
- Monitor resource usage (Playwright browser instances)

**Classification:**
- Can process classifications concurrently (with rate limiting)
- LLM API may have concurrency limits

### Cost Optimization

**Early Classification:**
- Filters 30-50% of non-coffee products before HTML scraping
- Reduces HTML scraping costs significantly

**LLM Caching (Story 2.5):**
- Cache classification results in `llm_cache` table
- Reduces API calls for duplicate products

**Markdown for LLM:**
- Use `markdown` output (not raw HTML) for Epic 3 extraction
- Reduces token costs by 40-60%

---

## Testing Strategy

### Unit Tests

**Crawl4ai Client:**
- Test initialization with BrowserConfig
- Test `fetch_html()` with successful response
- Test network error retry logic
- Test timeout handling
- Test rate limiting
- Test JavaScript rendering configuration
- Mock `AsyncWebCrawler` to avoid actual network calls

**HTML Verifier:**
- Test availability detection (sold out, unavailable, available)
- Test confidence scoring
- Test edge cases (malformed HTML, missing indicators)
- Test BeautifulSoup parsing errors

**Classification:**
- Test LLM API integration
- Test JSON parsing
- Test confidence score validation
- Test error handling (API failures, invalid JSON)
- Mock DeepSeek API responses

**Storage:**
- Test Supabase Storage upload
- Test URL retrieval
- Test RPC call integration
- Test error handling (upload failures, RPC failures)
- Mock Supabase Storage client

### Integration Tests

- Test full workflow: Classification → Filter → HTML Fetch → Storage → Verification
- Test error propagation through pipeline
- Test rate limiting across components
- Test concurrent operations

---

## Security Considerations

### API Keys

**DeepSeek API:**
- Store `DEEPSEEK_API_KEY` in environment variables
- Never commit API keys to repository
- Use `.env` file for local development

**Supabase:**
- Use service role key for Storage uploads (already configured)
- Ensure Storage bucket has appropriate access policies

### HTML Content

**Storage:**
- HTML artifacts stored in private Supabase Storage bucket
- Public URLs only for internal system access
- 1-month retention (automatic cleanup)

**Sanitization:**
- Crawl4ai cleans HTML (removes scripts, styles)
- Markdown output is safe for LLM processing

---

## Migration Notes

### From Epic 1 to Epic 2

**No Breaking Changes:**
- Epic 1 adapters remain synchronous (no changes needed)
- Epic 2 introduces async layer for HTML fetching
- Classification integrates with Epic 1 product discovery

**Integration Points:**
- Epic 1 product discovery → Epic 2 classification → Epic 2 HTML fetching
- Epic 1 RPC wrappers → Epic 2 artifact storage
- Epic 1 error handlers → Epic 2 async error handling

### Future Epic 3 Integration

**Markdown Output:**
- Epic 2 Crawl4ai client returns `markdown` field
- Epic 3 LLM extractor should use `markdown` (not raw HTML)
- Reduces token costs and improves extraction accuracy

**Classification Results:**
- Epic 2 stores `is_coffee` flag
- Epic 3 filters products based on `is_coffee` flag
- Only coffee products proceed to LLM extraction

---

## Architectural Decisions Summary

| Decision | Rationale | Impact |
|----------|-----------|--------|
| **Early Classification (API Data)** | Filter non-coffee products before expensive HTML scraping | Reduces costs by 30-50%, faster processing |
| **Async/Await Pattern** | Crawl4ai requires async, enables concurrency | New pattern for Epic 2, all I/O operations async |
| **Supabase Storage (ADR-004)** | Cost-effective for large HTML artifacts (50KB-500KB+) | No additional dependencies, integrated with Supabase |
| **Dual Format (HTML + Markdown)** | HTML for verification, markdown for LLM extraction | Optimizes both verification and extraction |
| **JavaScript Rendering** | Playwright automatically executes JS | Works with React/Vue SPAs, Shopify, WooCommerce |
| **Rate Limiting (1 req/sec)** | Respects website rate limits, prevents blocking | Configurable, uses asyncio.sleep() |

---

## Implementation Readiness Checklist

### Prerequisites ✅

- [x] Epic 1 complete (all 12 stories done)
- [x] Platform adapters functional (Shopify/WooCommerce)
- [x] Supabase RPC wrappers available
- [x] Error handling utilities available
- [x] Structured logging infrastructure ready

### Epic 2 Setup

- [ ] Crawl4ai installed (`pip install crawl4ai>=0.3.0`)
- [ ] Crawl4ai setup completed (`crawl4ai-setup`)
- [ ] BeautifulSoup4 installed (already in dependencies)
- [ ] DeepSeek API key configured (`DEEPSEEK_API_KEY`)
- [ ] Supabase Storage bucket created (`scrape-artifacts`)
- [ ] Storage bucket lifecycle policies configured (1-month retention)

### Story Readiness

- [x] Story 2.1 drafted (Crawl4ai Integration)
- [ ] Story 2.2 ready (HTML Artifact Storage)
- [x] Story 2.3 ready (Coffee Classification - Early)
- [x] Story 2.4 ready (Availability Verification)
- [x] Story 2.5 ready (Cache Integration) - ✅ DONE
- [ ] Story 2.6 ready (Store Classification Results)
- [x] Story 2.7 ready (Filter Non-Coffee Products)

---

## Next Steps

**⚠️ IMPORTANT:** Follow execution order (not story numbering) when implementing stories.

1. **Create Story 2.3** - Early classification (MUST BE FIRST - despite being numbered 2.3)
2. **Create Story 2.7** - Filter non-coffee products (MUST BE SECOND - despite being numbered 2.7)
3. **Review Story 2.1** (already drafted) - Verify alignment with this briefing, but implement AFTER 2.3 and 2.7
4. **Create Story 2.2** - HTML artifact storage
5. **Create Story 2.4** - Availability verification
6. **Create Story 2.5** - Cache integration
7. **Create Story 2.6** - Store classification results

**Recommended Implementation Order (by Execution Order, not Story Number):**
1. **Story 2.3** (Classification - Early) - **CRITICAL: Must be implemented first**
2. **Story 2.7** (Filter Non-Coffee) - **CRITICAL: Must be implemented second**
3. **Story 2.1** (Crawl4ai Integration) - Already drafted, implement third
4. **Story 2.2** (HTML Artifact Storage)
5. **Story 2.4** (Availability Verification)
6. **Story 2.5** (Cache Integration)
7. **Story 2.6** (Store Classification Results)

---

## Questions & Concerns

**None identified at this time.** All architectural patterns are well-defined, dependencies are satisfied, and Epic 1 foundation is solid.

**For Dev Agents:**
- Follow async/await patterns consistently
- Use Epic 1 error handling utilities
- Implement structured logging with context
- Test thoroughly with mocked dependencies
- Respect rate limits and timeouts

**For QA:**
- Test async operations thoroughly
- Verify JavaScript rendering works with real sites
- Test error handling and retry logic
- Verify Storage upload and URL retrieval
- Test classification accuracy (target: 98%+)

---

**Architect Sign-off:** ✅ Ready for Epic 2 Implementation

