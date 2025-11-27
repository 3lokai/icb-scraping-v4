# Epic Technical Specification: Image Handling & ImageKit Integration

Date: 2025-01-27
Author: SM Agent (BMAD BMM)
Epic ID: 7
Status: Draft

---

## Overview

Epic 7 integrates ImageKit CDN for product image upload, storage, and delivery. This epic handles image processing during full cadence runs, implements URL-based deduplication to avoid re-uploading existing images, and skips image processing entirely during price-only runs for performance optimization.

**Workflow Flow:**
- **Epic 1-4:** Core scraping components (adapters, extractors, database, image association)
- **Epic 5:** Orchestration and scheduling (run lifecycle, automated cadences, manual triggers)
- **Epic 7:** ImageKit CDN upload integration, URL-based deduplication, price-only skip guard
- **Epic 7:** Integration with Epic 4 image association (`rpc_upsert_coffee_image`)
- **Epic 7:** Integration with Epic 5 orchestrator (run type checking)

The epic covers image handling (part of P0 fields - images), providing reliable CDN delivery with automatic deduplication to minimize API calls and costs.

**Critical Context:**
- ImageKit SDK: `imagekitio` Python library
- Upload from URL: ImageKit supports uploading directly from URL (no local download needed)
- Deduplication: Simple database query before upload (URL-based, no hash computation)
- Fallback: Always store original `url` even if ImageKit upload fails
- Run Type Guard: Skip image processing entirely for `price_cadence` runs
- Error handling: Don't raise exceptions, return None and log errors
- Performance: Price cadence runs complete faster without image processing overhead

## Objectives and Scope

### In Scope

- **ImageKit Client:** `ImageKitClient` class with initialization from environment variables, upload from URL method, and image processing method
- **Image Upload:** Upload images from URL to ImageKit CDN, return CDN URL on success, handle failures gracefully
- **URL-Based Deduplication:** Check database for existing `imagekit_url` before uploading, reuse existing CDN URL if found
- **Image Processing:** Process images for coffee records during full cadence runs, skip for price-only runs
- **Error Handling:** Retry logic with exponential backoff (3 attempts: 1s, 2s, 4s), handle rate limits, log all operations
- **Run Type Guard:** Check `run_type` at orchestrator level and image processing level, skip image processing for `price_cadence` runs
- **Database Integration:** Query `coffee_images` table for deduplication, call `rpc_upsert_coffee_image` with both `p_url` and `p_imagekit_url`
- **Logging:** Structured logging for upload attempts, deduplication checks, skip operations, errors

### Out of Scope

- Image optimization (resize, compression, format conversion) - handled by ImageKit CDN
- Image hash computation for content-based deduplication (using URL-based deduplication instead)
- Local image storage (images uploaded directly from URL to ImageKit)
- Image transformation (handled by ImageKit CDN URL parameters)
- Image deletion from ImageKit (images remain in CDN)
- Image metadata extraction (EXIF, dimensions, etc.)
- Image quality analysis or validation

## System Architecture Alignment

This epic implements the image handling layer of the architecture, building on Epic 1, 4, and 5's components:

- **ImageKit Layer:** `src/imagekit/imagekit_client.py` - ImageKit CDN upload integration
- **Integration Points:**
  - **Epic 1 Input:** Supabase client (`supabase_client`), RPC functions (`rpc_upsert_coffee_image`)
  - **Epic 4 Input:** Image association workflow (Story 4.5), `coffee_images` table structure
  - **Epic 5 Input:** Run type from orchestrator (`run_type` from `scrape_runs` table)
  - **Epic 7 Output:** ImageKit CDN URLs stored in `coffee_images.imagekit_url`, original URLs as fallback

The architecture follows a client-based pattern with async methods, retry logic, and graceful error handling. ImageKit integration is optional - if upload fails, system continues with original URL.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **ImageKit Client** | `src/imagekit/imagekit_client.py` | ImageKit CDN upload, deduplication, image processing | Environment variables, image URLs, coffee_id, run_type | ImageKit CDN URLs, None on failure | Dev |
| **Image Processing** | `src/imagekit/imagekit_client.py` | Process images for coffee records, check run type, deduplication | `coffee_id`, `image_urls`, `run_type` | List of `imagekit_url`s | Dev |

### Data Models and Contracts

#### ImageKit Client Configuration

**Environment Variables:**
- `IMAGEKIT_PUBLIC_KEY`: ImageKit public key (required)
- `IMAGEKIT_PRIVATE_KEY`: ImageKit private key (required)
- `IMAGEKIT_URL_ENDPOINT`: ImageKit URL endpoint (required)

**Initialization:**
```python
from imagekitio import ImageKit

imagekit = ImageKit(
    public_key=os.getenv("IMAGEKIT_PUBLIC_KEY"),
    private_key=os.getenv("IMAGEKIT_PRIVATE_KEY"),
    url_endpoint=os.getenv("IMAGEKIT_URL_ENDPOINT")
)
```

#### Image Upload Method

**Method: `async upload_image_from_url(image_url: str) -> Optional[str]`**

**Parameters:**
- `image_url`: String (URL of image to upload)

**Returns:**
- `Optional[str]`: ImageKit CDN URL on success, `None` on failure

**Behavior:**
- Uploads image from URL to ImageKit CDN (no local download required)
- Retries up to 3 times with exponential backoff (1s, 2s, 4s) on transient failures
- Handles rate limits: waits and retries if rate limited
- Returns `None` on failure (doesn't raise exception)
- Logs upload attempts: `{"image_url": url, "success": success, "imagekit_url": imagekit_url}`

**Error Handling:**
- API errors: Retry with exponential backoff
- Rate limits: Wait and retry
- Network errors: Retry with exponential backoff
- Invalid URLs: Log error, return None
- ImageKit API errors: Log error, return None

#### Image Processing Method

**Method: `async process_images_for_coffee(coffee_id: str, image_urls: List[str], run_type: str) -> List[str]`**

**Parameters:**
- `coffee_id`: String (UUID of coffee record)
- `image_urls`: List[str] (List of image URLs from platform API)
- `run_type`: String (`"full_cadence"`, `"price_cadence"`, `"single_roaster"`, `"manual"`)

**Returns:**
- `List[str]`: List of `imagekit_url`s (or original URLs if upload failed)

**Behavior:**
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

**Deduplication Query:**
```python
# Check for existing imagekit_url
response = supabase.table("coffee_images").select("imagekit_url").eq(
    "coffee_id", coffee_id
).eq("url", image_url).limit(1).execute()

if response.data and response.data[0].get("imagekit_url"):
    # Reuse existing imagekit_url
    imagekit_url = response.data[0]["imagekit_url"]
else:
    # Upload to ImageKit
    imagekit_url = await upload_image_from_url(image_url)
```

**RPC Function Call:**
```python
from src.database.rpc_calls import rpc_upsert_coffee_image

rpc_upsert_coffee_image(
    p_coffee_id=coffee_id,
    p_url=image_url,
    p_imagekit_url=imagekit_url,  # CDN URL or None
    p_alt_text="",  # Empty string if missing
    p_is_primary=(index == 0),  # First image is primary
    p_sort_order=index  # Sort order based on index
)
```

#### Coffee Images Table Schema

**Table: `coffee_images`**

**Key Fields:**
- `id`: UUID (image ID)
- `coffee_id`: UUID (foreign key to `coffees.id`)
- `url`: String (original image URL from platform)
- `imagekit_url`: String (ImageKit CDN URL, nullable)
- `alt_text`: String (image alt text, nullable)
- `is_primary`: Boolean (primary image flag)
- `sort_order`: Integer (sort order)

**Query Pattern:**
```python
# Check for existing imagekit_url
response = supabase.table("coffee_images").select("imagekit_url").eq(
    "coffee_id", coffee_id
).eq("url", image_url).limit(1).execute()
```

**RPC Function: `rpc_upsert_coffee_image()`**

**Required Parameters:**
- `p_coffee_id`: UUID string
- `p_url`: String (original image URL)
- `p_imagekit_url`: String (ImageKit CDN URL, nullable)
- `p_alt_text`: String (image alt text, nullable)
- `p_is_primary`: Boolean (primary image flag)
- `p_sort_order`: Integer (sort order)

**Returns:** `image_id` (UUID string)

### Run Type Guard Implementation

#### Orchestrator Level Guard

**Location:** `src/orchestrator/scraping_orchestrator.py` (Epic 5)

**Guard Logic:**
```python
# Check run type before image processing
if run_type == "price_cadence":
    # Skip image processing entirely
    image_ids = []
    logger.info("Skipping image processing for price-only run", extra={
        "run_id": run_id,
        "run_type": "price_cadence"
    })
else:
    # Process images normally
    image_ids = await imagekit_client.process_images_for_coffee(
        coffee_id=coffee_id,
        image_urls=image_urls,
        run_type=run_type
    )
```

#### Image Processing Level Guard

**Location:** `src/imagekit/imagekit_client.py` (Epic 7)

**Guard Logic:**
```python
async def process_images_for_coffee(
    coffee_id: str,
    image_urls: List[str],
    run_type: str
) -> List[str]:
    # Early return for price-only runs
    if run_type == "price_cadence":
        logger.info("Skipping image processing for price-only run", extra={
            "coffee_id": coffee_id,
            "run_type": "price_cadence"
        })
        return []
    
    # Process images normally
    # ... rest of implementation
```

## Integration Points

### Epic 1 Integration

**Supabase Client:**
- `supabase_client.get_client()` - Get Supabase client instance
- Used for deduplication queries and RPC function calls

**RPC Functions:**
- `rpc_upsert_coffee_image(p_coffee_id, p_url, p_imagekit_url, p_alt_text, p_is_primary, p_sort_order)` - Upsert coffee image record with ImageKit CDN URL

### Epic 4 Integration

**Image Association Workflow:**
- Story 4.5 (`associate_images`) calls `process_images_for_coffee()` from Epic 7
- Epic 7 replaces direct `rpc_upsert_coffee_image` calls with ImageKit upload integration
- Image association workflow updated to use ImageKit client

**Database Schema:**
- `coffee_images` table structure (from Epic 4)
- `imagekit_url` field (nullable) stores CDN URL
- `url` field stores original image URL (fallback)

### Epic 5 Integration

**Run Type Checking:**
- Orchestrator checks `run_type` from `scrape_runs` table
- Passes `run_type` to `process_images_for_coffee()` method
- Image processing skipped for `price_cadence` runs

**Run Lifecycle:**
- Image processing occurs during product processing phase (after LLM extraction, before run completion)
- Image upload failures don't block run completion
- Run statistics include image upload success/failure counts

### ImageKit API Integration

**ImageKit Python SDK:**
- Package: `imagekitio>=2.0.0`
- Authentication: Public key, private key, URL endpoint from environment variables
- Upload Method: `upload_file()` with URL parameter (no local download)

**Upload Flow:**
1. Initialize ImageKit client with credentials
2. Call `upload_file()` with image URL
3. Get CDN URL from response
4. Store CDN URL in database

**Error Handling:**
- Retry logic: 3 attempts with exponential backoff (1s, 2s, 4s)
- Rate limit handling: Wait and retry if rate limited
- Network errors: Retry with exponential backoff
- Invalid URLs: Log error, return None
- ImageKit API errors: Log error, return None

## Error Handling

### ImageKit Upload Errors

**Error Categories:**
1. **API Errors:** ImageKit API returns error response (invalid credentials, quota exceeded, etc.)
2. **Network Errors:** Connection timeout, DNS resolution failure, etc.
3. **Rate Limits:** Too many requests, rate limit exceeded
4. **Invalid URLs:** Malformed image URLs, inaccessible URLs
5. **Image Format Errors:** Unsupported image formats, corrupted images

**Error Handling Strategy:**
- **API Errors:** Retry with exponential backoff (3 attempts: 1s, 2s, 4s), log error, return None
- **Network Errors:** Retry with exponential backoff, log error, return None
- **Rate Limits:** Wait and retry, log warning, return None
- **Invalid URLs:** Log error, return None (don't retry)
- **Image Format Errors:** Log error, return None (don't retry)

**Error Logging:**
```python
logger.error("ImageKit upload failed", extra={
    "image_url": image_url,
    "error": str(e),
    "attempt": attempt,
    "max_attempts": 3
})
```

### Deduplication Query Errors

**Error Categories:**
1. **Database Connection Errors:** Supabase connection lost, query timeout
2. **Query Errors:** Invalid query, constraint violations

**Error Handling Strategy:**
- **Database Errors:** Log error, assume no existing imagekit_url, proceed with upload
- **Query Errors:** Log error, assume no existing imagekit_url, proceed with upload

### Image Processing Errors

**Error Categories:**
1. **Upload Failures:** ImageKit upload fails for one or more images
2. **RPC Function Errors:** `rpc_upsert_coffee_image` call fails
3. **Empty Image Lists:** No images provided

**Error Handling Strategy:**
- **Upload Failures:** Log error, continue with next image, use original URL as fallback
- **RPC Function Errors:** Log error, continue with next image, don't block scraping
- **Empty Image Lists:** Return empty list, log info message

**Error Recovery:**
- Always store original `url` even if ImageKit upload fails
- Image processing errors don't block scraping run
- Failed uploads logged but don't raise exceptions

## Performance Considerations

### Image Upload Performance

**Target Metrics:**
- Image upload: <2 seconds per image (including retries)
- Deduplication query: <100ms per query
- Image processing for coffee: <10 seconds for 5 images (with deduplication)

**Optimization Strategies:**
- **Deduplication:** Check database before upload (avoids unnecessary API calls)
- **Async Processing:** Use async/await for concurrent uploads (if multiple images)
- **Retry Logic:** Exponential backoff prevents overwhelming ImageKit API
- **Rate Limit Handling:** Wait and retry if rate limited

### Price-Only Run Performance

**Performance Impact:**
- Price cadence runs skip image processing entirely
- No ImageKit API calls during price-only runs
- No database queries for image deduplication during price-only runs
- Price cadence runs complete faster (no image processing overhead)

**Target Metrics:**
- Price cadence run: <2 hours (no image processing overhead)
- Full cadence run: Includes image processing time

### Database Query Optimization

**Deduplication Query:**
- Use indexed columns: `coffee_id`, `url`
- Limit result set: `LIMIT 1` (only need one result)
- Efficient query: Single table query with indexed columns

**Query Pattern:**
```python
# Optimized deduplication query
response = supabase.table("coffee_images").select("imagekit_url").eq(
    "coffee_id", coffee_id
).eq("url", image_url).limit(1).execute()
```

## Dependencies

### Prerequisites

**Epic 1:**
- Supabase client (`supabase_client`)
- RPC function wrappers (`rpc_upsert_coffee_image`)

**Epic 4:**
- Image association workflow (Story 4.5)
- `coffee_images` table structure
- `rpc_upsert_coffee_image` RPC function

**Epic 5:**
- Orchestrator with run type checking
- `scrape_runs` table with `run_type` field

### External Dependencies

**ImageKit Python SDK:**
- Package: `imagekitio>=2.0.0`
- Installation: `pip install imagekitio>=2.0.0`
- Documentation: https://docs.imagekit.io/

**Environment Variables:**
- `IMAGEKIT_PUBLIC_KEY`: ImageKit public key (required)
- `IMAGEKIT_PRIVATE_KEY`: ImageKit private key (required)
- `IMAGEKIT_URL_ENDPOINT`: ImageKit URL endpoint (required)

### Python Dependencies

**Required Packages:**
- `imagekitio>=2.0.0` - ImageKit Python SDK
- `supabase>=2.0.0` - Supabase client (from Epic 1)
- `asyncio` - Async/await support (built-in Python 3.11+)

## Acceptance Criteria

### Story 7.1: ImageKit Upload Integration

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

### Story 7.2: Price-Only Runs Skip Image Processing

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

## Testing Strategy

### Unit Tests

**ImageKit Client Tests:**
- Test `upload_image_from_url()` success case
- Test `upload_image_from_url()` failure case (returns None)
- Test `upload_image_from_url()` retry logic (3 attempts with exponential backoff)
- Test `upload_image_from_url()` rate limit handling
- Test `process_images_for_coffee()` with full cadence run
- Test `process_images_for_coffee()` with price cadence run (returns empty list)
- Test `process_images_for_coffee()` deduplication (reuses existing imagekit_url)
- Test `process_images_for_coffee()` fallback (uses original URL on upload failure)

**Test File:** `tests/unit/test_imagekit_client.py`

### Integration Tests

**Image Processing Integration Tests:**
- Test image processing during full cadence run
- Test image processing skip during price cadence run
- Test image deduplication with existing imagekit_url
- Test image upload failure fallback to original URL
- Test RPC function call with imagekit_url

**Test File:** `tests/integration/test_image_processing.py`

### End-to-End Tests

**Full Cadence Run Test:**
- Run full cadence for test roaster
- Verify images uploaded to ImageKit
- Verify imagekit_url stored in database
- Verify images accessible via CDN URL

**Price Cadence Run Test:**
- Run price cadence for test roaster
- Verify image processing skipped (no ImageKit API calls)
- Verify price cadence completes faster than full cadence

**Test File:** `tests/e2e/test_image_handling.py`

## Deployment Considerations

### Environment Variables

**Required:**
- `IMAGEKIT_PUBLIC_KEY`: ImageKit public key
- `IMAGEKIT_PRIVATE_KEY`: ImageKit private key
- `IMAGEKIT_URL_ENDPOINT`: ImageKit URL endpoint

**Optional:**
- None (all ImageKit configuration via environment variables)

### ImageKit Account Setup

**Prerequisites:**
- ImageKit account created
- Public key, private key, and URL endpoint obtained
- ImageKit account configured for image uploads

### Database Migration

**No Migration Required:**
- `coffee_images` table already has `imagekit_url` field (nullable)
- Existing records have `imagekit_url = NULL` (will be populated on next full cadence run)

### Rollback Strategy

**Rollback Plan:**
- If ImageKit integration fails, system continues with original URLs
- No database changes required (imagekit_url is nullable)
- Code can be reverted to Epic 4 image association (without ImageKit)

### Monitoring

**Metrics to Monitor:**
- Image upload success rate
- Image upload failure rate
- Image deduplication hit rate (existing imagekit_url found)
- ImageKit API response times
- Price cadence run duration (should be faster without image processing)

**Logging:**
- All image upload attempts logged with success/failure
- Deduplication checks logged
- Skip operations logged for price-only runs
- Errors logged with context (image_url, error message, attempt number)

---

*Generated: 2025-01-27*  
*Epic: 7 - Image Handling & ImageKit Integration*  
*Tech Spec Type: Epic Technical Specification*

