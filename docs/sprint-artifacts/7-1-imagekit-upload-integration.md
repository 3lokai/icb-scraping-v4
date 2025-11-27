# Story 7.1: ImageKit Upload Integration

Status: done

## Story

As a **data team member**,  
I want **product images uploaded to ImageKit CDN**,  
So that **images are served from a reliable CDN with better performance**.

## Acceptance Criteria

1. **AC1:** Given ImageKit credentials are configured via environment variables, when I initialize the ImageKit client, then `src/imagekit/imagekit_client.py` contains:
   - **Class: `ImageKitClient`** that initializes ImageKit client using environment variables: `IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`
   - Initialization uses `imagekitio` Python library: `ImageKit(public_key=..., private_key=..., url_endpoint=...)`
   - Handles missing environment variables gracefully (raises ValueError with clear message)
   - Logs initialization: `{"action": "imagekit_client_initialized", "url_endpoint": url_endpoint}`

2. **AC2:** Given an image URL is available, when I upload an image to ImageKit CDN, then `ImageKitClient` contains:
   - **Method: `async upload_image_from_url(image_url: str) -> Optional[str]`** that:
     - Uploads image from URL to ImageKit CDN (no local download required)
     - Returns `imagekit_url` (CDN URL) on success
     - Returns `None` on failure (doesn't raise exception)
     - Handles API errors: retries up to 3 times with exponential backoff (1s, 2s, 4s)
     - Handles rate limits: waits and retries if rate limited
     - Logs upload attempts: `{"image_url": url, "success": success, "imagekit_url": imagekit_url, "attempt": attempt_number}`

3. **AC3:** Given a coffee record and image URLs are available, when I process images for a coffee during a full cadence run, then `ImageKitClient` contains:
   - **Method: `async process_images_for_coffee(coffee_id: str, image_urls: List[str], run_type: str) -> List[str]`** that:
     - Checks `run_type` - if `"price_cadence"`, skips processing entirely (returns empty list, logs skip message)
     - For each image URL:
       - Queries database: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
       - If `imagekit_url` exists: Skip upload, reuse existing `imagekit_url`
       - If `imagekit_url` doesn't exist: Upload to ImageKit via `upload_image_from_url()`
       - If upload succeeds: Store `imagekit_url`
       - If upload fails: Use original `url` (fallback)
       - Calls `rpc_upsert_coffee_image(p_coffee_id=coffee_id, p_url=image_url, p_imagekit_url=imagekit_url)` where `imagekit_url` is CDN URL or None
     - Returns list of `imagekit_url`s (or original URLs if upload failed)
     - Handles errors gracefully: Log error, continue with next image (don't block scraping)

4. **AC4:** Given image processing is called, when I check run type, then:
   - Function only processes images during full cadence runs (`run_type != 'price_cadence'`)
   - If `run_type == 'price_cadence'`: Returns empty list immediately, logs: `{"coffee_id": coffee_id, "run_type": "price_cadence", "action": "skipped"}`
   - If `run_type == 'full_cadence'`: Continues with image processing

5. **AC5:** Given image URLs are processed, when I check for existing ImageKit URLs, then:
   - Function checks database before uploading (URL-based deduplication)
   - For each image URL, queries: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
   - If `imagekit_url` exists: Reuses existing CDN URL (no upload needed)
   - Logs deduplication check: `{"coffee_id": coffee_id, "url": url, "imagekit_url_exists": bool}`

6. **AC6:** Given ImageKit upload is needed, when I upload to ImageKit CDN, then:
   - Function handles upload failures gracefully (fallback to original URL)
   - If upload succeeds: Stores `imagekit_url` in database
   - If upload fails: Uses original `url` (fallback), continues processing
   - Always stores original `url` even if ImageKit upload fails
   - Logs upload result: `{"coffee_id": coffee_id, "url": url, "imagekit_url": imagekit_url if successful else None, "upload_success": bool}`

7. **AC7:** Given transient failures occur during upload, when I retry upload, then:
   - Function uses retry logic for transient failures
   - Retries up to 3 times with exponential backoff (1s, 2s, 4s)
   - Handles rate limits: waits and retries if rate limited
   - Logs retry attempts: `{"image_url": url, "attempt": attempt_number, "max_attempts": 3, "retry_delay": delay_seconds}`

8. **AC8:** Given image processing completes, when I log operations, then:
   - Function logs all operations with context
   - Logs deduplication checks, upload attempts, skip operations, errors
   - Uses structured logging: `get_logger(__name__)` from `src.utils.logging`
   - Logs summary: `{"coffee_id": coffee_id, "images_processed": count, "images_uploaded": count, "images_reused": count, "images_failed": count}`

## Tasks / Subtasks

- [x] Task 1: Create ImageKit client module structure (AC: #1)
  - [x] Create `src/imagekit/` directory if it doesn't exist
  - [x] Create `src/imagekit/__init__.py` file
  - [x] Create `src/imagekit/imagekit_client.py` file
  - [x] Add type hints: `from typing import Optional, List`
  - [x] Import required modules: `from imagekitio import ImageKit`, `import os`, `import asyncio`
  - [x] Import logging: `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`

- [x] Task 2: Implement ImageKitClient class initialization (AC: #1)
  - [x] Create `class ImageKitClient` with `__init__` method
  - [x] Read environment variables: `IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`
  - [x] Validate all environment variables are present (raises ValueError with clear message if missing)
  - [x] Initialize ImageKit client: `ImageKit(public_key=..., private_key=..., url_endpoint=...)`
  - [x] Store client instance as instance variable
  - [x] Log initialization: `{"action": "imagekit_client_initialized", "url_endpoint": url_endpoint}`
  - [x] Handle initialization errors gracefully

- [x] Task 3: Implement upload_image_from_url method (AC: #2, #7)
  - [x] Create `async def upload_image_from_url(image_url: str) -> Optional[str]` method
  - [x] Add comprehensive docstring with purpose, parameters, return type, examples
  - [x] Validate image_url is not None or empty (returns None if invalid, logs warning)
  - [x] Implement retry logic: 3 attempts with exponential backoff (1s, 2s, 4s)
  - [x] For each attempt:
     - Call ImageKit `upload_file()` with URL parameter (no local download)
     - Extract CDN URL from response
     - Handle rate limits: wait and retry if rate limited
     - Handle API errors: retry with exponential backoff
     - Handle network errors: retry with exponential backoff
     - Handle invalid URLs: log error, return None (don't retry)
  - [x] Log upload attempts: `{"image_url": url, "success": success, "imagekit_url": imagekit_url, "attempt": attempt_number}`
  - [x] Return `imagekit_url` on success, `None` on failure (doesn't raise exception)

- [x] Task 4: Implement process_images_for_coffee method structure (AC: #3, #4)
  - [x] Create `async def process_images_for_coffee(coffee_id: str, image_urls: List[str], run_type: str) -> List[str]` method
  - [x] Add comprehensive docstring with purpose, parameters, return type, examples
  - [x] Import required modules: `from src.database.supabase_client import get_client`, `from src.database.rpc_calls import upsert_coffee_image`
  - [x] Validate inputs: coffee_id, image_urls, run_type (raises ValueError if invalid)
  - [x] Check run_type: If `"price_cadence"`, return empty list immediately, log skip message
  - [x] Handle empty image list: Return empty list, log info message

- [x] Task 5: Implement run type check and skip logic (AC: #4)
  - [x] Validate run_type parameter is not None (raises ValueError if invalid)
  - [x] If `run_type == "price_cadence"`: Return empty list immediately, log: `{"coffee_id": coffee_id, "run_type": "price_cadence", "action": "skipped"}`
  - [x] If `run_type == "full_cadence"`: Continue with image processing
  - [x] Log run type check: `{"run_type": run_type, "coffee_id": coffee_id}`

- [x] Task 6: Implement URL-based deduplication check (AC: #5)
  - [x] For each image URL, query database: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
  - [x] Use Supabase client: `get_client().table("coffee_images").select("imagekit_url").eq("coffee_id", coffee_id).eq("url", image_url).limit(1).execute()`
  - [x] If `imagekit_url` exists and is not None: Reuse existing CDN URL (no upload needed)
  - [x] If `imagekit_url` is NULL or not found: Proceed with ImageKit upload
  - [x] Log deduplication check: `{"coffee_id": coffee_id, "url": url, "imagekit_url_exists": bool}`
  - [x] Handle database query errors gracefully (assume no existing imagekit_url, proceed with upload)

- [x] Task 7: Implement ImageKit upload integration (AC: #2, #6, #7)
  - [x] For each image URL that needs upload:
     - Call `upload_image_from_url(image_url)` method
     - If upload succeeds: Store `imagekit_url` (CDN URL)
     - If upload fails: Use `None` for `imagekit_url` (fallback to original URL)
  - [x] Always store original `url` even if ImageKit upload fails
  - [x] Log upload result: `{"coffee_id": coffee_id, "url": url, "imagekit_url": imagekit_url if successful else None, "upload_success": bool}`
  - [x] Handle upload errors gracefully (log error, continue with next image)

- [x] Task 8: Implement RPC function call for image storage (AC: #3)
  - [x] For each image URL:
     - Prepare image data dictionary:
       - Required: `p_coffee_id` (coffee_id), `p_url` (original image URL)
       - Optional: `p_imagekit_url` (CDN URL or None), `p_alt_text` (empty string), `p_is_primary` (True for first image), `p_sort_order` (index)
     - Call `upsert_coffee_image(image_data)` from `src.database.rpc_calls`
     - Collect `imagekit_url` (or original URL if upload failed) in result list
  - [x] Handle RPC call failure: Log error with context, continue with next image (don't stop processing)
  - [x] Log RPC call: `{"coffee_id": coffee_id, "url": url, "imagekit_url": imagekit_url}`

- [x] Task 9: Implement error handling and logging (AC: #3, #8)
  - [x] Handle all errors gracefully: Log error, continue with next image (don't block scraping)
  - [x] Use structured logging: `get_logger(__name__)` from `src.utils.logging`
  - [x] Log deduplication checks, upload attempts, skip operations, errors with context
  - [x] Log summary: `{"coffee_id": coffee_id, "images_processed": count, "images_uploaded": count, "images_reused": count, "images_failed": count}`
  - [x] Include context fields when available (coffee_id, run_id, roaster_id)

- [x] Task 10: Create comprehensive test suite (AC: #1, #2, #3, #4, #5, #6, #7, #8)
  - [x] Create `tests/unit/test_imagekit_client.py` file
  - [x] Test ImageKitClient initialization (success, missing env vars)
  - [x] Test `upload_image_from_url()` success case
  - [x] Test `upload_image_from_url()` failure case (returns None)
  - [x] Test `upload_image_from_url()` retry logic (3 attempts with exponential backoff)
  - [x] Test `upload_image_from_url()` rate limit handling
  - [x] Test `process_images_for_coffee()` with full cadence run
  - [x] Test `process_images_for_coffee()` with price cadence run (returns empty list)
  - [x] Test `process_images_for_coffee()` deduplication (reuses existing imagekit_url)
  - [x] Test `process_images_for_coffee()` fallback (uses original URL on upload failure)
  - [x] Test error handling (database errors, ImageKit errors, RPC errors)
  - [x] Use pytest for testing
  - [x] Use pytest-asyncio for async test support
  - [x] Use mocking for ImageKit client, Supabase client, and RPC calls

- [x] Task 11: Update requirements.txt with ImageKit dependency (AC: #1)
  - [x] Add `imagekitio>=2.0.0` to `requirements.txt`
  - [x] Document ImageKit dependency in README if needed

## Dev Notes

### Learnings from Previous Story

**From Story 4.5 (Image Association) (Status: done)**

- **Image Association Workflow:** Story 4.5 created `associate_images()` function in `src/orchestrator/run_manager.py` that already handles image processing. This story (7.1) creates the ImageKit client that Story 4.5 will call.
- **Integration Point:** Story 4.5's `associate_images()` function currently has a placeholder for ImageKit upload (line 20: "Uploads to ImageKit CDN via `ImageKitClient.upload_image_from_url()` (Epic 7, Story 7.1)"). This story implements that integration.
- **RPC Function:** Use `upsert_coffee_image()` from `src.database.rpc_calls` module. Function signature: `upsert_coffee_image(image_data: Dict) -> str` where `image_data` contains `p_coffee_id`, `p_url`, `p_imagekit_url`, `p_alt_text`, `p_is_primary`, `p_sort_order`.
- **Database Schema:** `coffee_images` table has `imagekit_url` field (nullable) that stores CDN URL. Query pattern: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`.
- **Error Handling Pattern:** Story 4.5 shows graceful error handling - log errors, continue with next image, don't block scraping. Apply same pattern here.
- **Logging Pattern:** Use structured logging via `get_logger(__name__)` from `src.utils.logging` for all logging operations.

[Source: docs/sprint-artifacts/4-5-image-association.md]

### Project Structure Notes

- **ImageKit Module:** Create `src/imagekit/` directory with `__init__.py` and `imagekit_client.py` files.
- **ImageKit Client:** Create `ImageKitClient` class in `src/imagekit/imagekit_client.py` with initialization from environment variables and async methods for upload and processing.
- **Database Client:** Use `get_client()` from `src.database.supabase_client` for database queries (deduplication check).
- **RPC Functions:** Use `upsert_coffee_image()` from `src.database.rpc_calls` for storing image records with ImageKit CDN URLs.
- **Logging:** Use `get_logger(__name__)` from `src.utils.logging` for structured logging.
- **Dependencies:** Add `imagekitio>=2.0.0` to `requirements.txt`.

### References

- **Epic 7 Tech Spec:** [Source: docs/sprint-artifacts/tech-spec-epic-7.md] - Complete Epic 7 technical specification with detailed design, data models, API interfaces, workflows, and acceptance criteria. Key sections: Story 7.1 Acceptance Criteria, ImageKit Client Configuration, Image Upload Method, Image Processing Method, Error Handling, Performance Considerations
- **Epics Document:** [Source: docs/epics.md#Story-7.1] - Story 7.1 definition with acceptance criteria and technical notes
- **Story 4.5 (Image Association):** [Source: docs/sprint-artifacts/4-5-image-association.md] - Image association workflow that will call ImageKit client, RPC function usage patterns, error handling patterns, logging patterns
- **ImageKit Python SDK Documentation:** https://docs.imagekit.io/ - Official ImageKit Python SDK documentation for `imagekitio` library

## Dev Agent Record

### Context Reference

- docs/sprint-artifacts/7-1-imagekit-upload-integration.context.xml

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

**Implementation Complete (2025-01-27):**

✅ **ImageKit Client Module Created:**
- Created `src/imagekit/` directory with `__init__.py` and `imagekit_client.py`
- Implemented `ImageKitClient` class with initialization from environment variables
- All environment variables validated with clear error messages

✅ **Image Upload Functionality:**
- Implemented `upload_image_from_url()` method with async support
- Retry logic with exponential backoff (3 attempts: 1s, 2s, 4s)
- Rate limit handling with wait and retry
- Graceful error handling (returns None on failure, doesn't raise exceptions)
- Comprehensive logging for all upload attempts

✅ **Image Processing for Coffee Records:**
- Implemented `process_images_for_coffee()` method
- Run type guard: skips processing for `price_cadence` runs
- URL-based deduplication: checks database before uploading
- Fallback to original URL if ImageKit upload fails
- RPC function integration with `upsert_coffee_image()`
- Comprehensive error handling (database errors, ImageKit errors, RPC errors)

✅ **Testing:**
- Created comprehensive test suite: `tests/unit/test_imagekit_client.py`
- 22 test cases covering all acceptance criteria
- All tests passing (100% pass rate)
- Tests cover: initialization, upload success/failure, retry logic, rate limits, deduplication, error handling

✅ **Integration:**
- Ready for integration with `associate_images()` function in `src/orchestrator/run_manager.py`
- Follows existing code patterns and error handling conventions
- Uses structured logging consistent with project standards

### File List

**New Files:**
- `src/imagekit/__init__.py` - ImageKit module initialization
- `src/imagekit/imagekit_client.py` - ImageKitClient class implementation
- `tests/unit/test_imagekit_client.py` - Comprehensive test suite

**Modified Files:**
- None (requirements.txt already had `imagekitio>=2.0.0`)

**Integration Points:**
- `src/orchestrator/run_manager.py` - `associate_images()` function will use `ImageKitClient`
- `src/database/rpc_calls.py` - `upsert_coffee_image()` already supports `p_imagekit_url` parameter

