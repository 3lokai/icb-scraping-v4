# Story 4.5: Image Association

Status: ready-for-dev

## Story

As a **data team member**,  
I want **product images to be associated with coffee records**,  
So that **product images are stored correctly**.

## Acceptance Criteria

1. **AC1:** Given coffee_id and image URLs are available, when I associate images, then `src/orchestrator/run_manager.py` contains:
   - **Method: `async def associate_images(coffee_id: str, images: List[str], run_type: str) -> List[str]`**
   - Checks `run_type` - if `"price_cadence"`, skips processing entirely (returns empty list, logs skip message)
   - Processes each image URL from product data (only for full cadence runs)
   - For each image:
     - Checks database for existing `imagekit_url`: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
     - If `imagekit_url` exists: Reuse existing CDN URL
     - If not: Uploads to ImageKit CDN via `ImageKitClient.upload_image_from_url()` (Epic 7, Story 7.1)
     - Prepares image data dictionary:
       - Required: `p_coffee_id`, `p_url` (original URL)
       - Optional: `p_imagekit_url` (CDN URL if upload succeeded, None if failed), `p_alt_text` (empty string if missing), `p_is_primary` (True for first image), `p_sort_order` (index)
     - Calls `rpc_upsert_coffee_image()` from `rpc_calls` module via `rpc_calls.upsert_coffee_image()`
     - Gets `image_id` from RPC response
     - Validates `image_id` is not None or empty (raises error if invalid)
     - Collects image_ids in list
   - Returns list of image_ids
   - Handles errors gracefully (log error, continue with next image, fallback to original URL)
   - Logs image association: `{"coffee_id": coffee_id, "images_associated": count, "imagekit_uploads": count}`

2. **AC2:** Given run_type is checked, when I associate images, then:
   - Validates `run_type` parameter is not None (raises ValueError if invalid)
   - If `run_type == "price_cadence"`: Returns empty list immediately, logs skip message: `{"coffee_id": coffee_id, "run_type": "price_cadence", "action": "skipped", "message": "Skipping image processing for price-only run"}`
   - If `run_type == "full_cadence"`: Continues with image processing
   - Logs run type check: `{"run_type": run_type, "coffee_id": coffee_id}`

3. **AC3:** Given image URLs are available, when I process images, then:
   - Validates `coffee_id` is not None or empty (raises ValueError if invalid)
   - Validates `images` is not None (can be empty list, but not None)
   - Validates `images` is a list (raises ValueError if invalid)
   - Validates each image URL is a string and not empty (logs warning for invalid URLs, skips them)
   - Handles empty image list gracefully: Returns empty list, logs info message: `{"coffee_id": coffee_id, "action": "no_images", "message": "No images to associate"}`
   - Logs validation errors with context

4. **AC4:** Given image URLs are processed, when I check for existing ImageKit URLs, then:
   - For each image URL, queries database: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
   - If `imagekit_url` exists: Reuses existing CDN URL (no upload needed)
   - If `imagekit_url` is NULL or not found: Proceeds with ImageKit upload (Epic 7, optional)
   - Logs deduplication check: `{"coffee_id": coffee_id, "url": url, "imagekit_url_exists": imagekit_url is not None}`

5. **AC5:** Given ImageKit upload is needed, when I upload to ImageKit CDN, then:
   - Calls `ImageKitClient.upload_image_from_url()` from Epic 7 Story 7.1 (optional, may not be implemented yet)
   - If ImageKit client is not available: Logs warning, continues with original URL only
   - If upload succeeds: Stores `imagekit_url` in image data dictionary
   - If upload fails: Logs warning, continues with original URL only (doesn't fail image association)
   - Handles ImageKit errors gracefully (doesn't raise exceptions, logs and continues)
   - Logs ImageKit upload: `{"coffee_id": coffee_id, "url": url, "imagekit_url": imagekit_url if successful else None, "upload_success": bool}`

6. **AC6:** Given image data dictionary is prepared, when I call RPC function, then:
   - Prepares image data dictionary with required fields:
     - `p_coffee_id`: UUID string (coffee ID)
     - `p_url`: String (original image URL from platform)
   - Prepares image data dictionary with optional fields:
     - `p_imagekit_url`: String (ImageKit CDN URL if available, None if not available)
     - `p_alt_text`: String (alt text, empty string if missing)
     - `p_is_primary`: Boolean (True for first image, False for others)
     - `p_sort_order`: Integer (image order, 0-based index)
   - Calls `rpc_upsert_coffee_image()` from `rpc_calls` module via `rpc_calls.upsert_coffee_image()`
   - **Note:** RPC function uses `p_url` (not `p_image_url`) and `p_alt` (not `p_alt_text`) - map accordingly
   - Gets `image_id` from RPC response
   - Validates `image_id` is not None or empty (raises error if invalid)
   - Handles RPC call failure: Logs error with context, continues with next image (doesn't stop processing)
   - Logs RPC call: `{"image_id": image_id, "coffee_id": coffee_id, "url": url, "imagekit_url": imagekit_url}`

7. **AC7:** Given images are associated, when I mark primary image and sort order, then:
   - Marks first image in list as primary: `p_is_primary = True` for first image, `False` for others
   - Sets sort order based on image index: `p_sort_order = 0` for first image, `1` for second, etc.
   - Ensures only one primary image per coffee (first image is always primary)
   - Logs primary image marking: `{"coffee_id": coffee_id, "primary_image_url": first_image_url, "total_images": len(images)}`

8. **AC8:** Given image association encounters edge cases, when I handle edge cases, then:
   - Missing image URLs: Logs warning, skips image (empty list is valid)
   - Invalid image URLs: Logs warning, skips invalid URL, continues with next image
   - ImageKit upload failure: Logs warning, continues with original URL only (doesn't fail association)
   - RPC call failure: Logs error with context, continues with next image (doesn't stop processing)
   - Missing `coffee_id`: Logs error, raises ValueError (required field)
   - Empty image list: Returns empty list, logs info message (not an error)
   - Handles all edge cases gracefully (doesn't raise exceptions for missing optional data, continues processing)

9. **AC9:** Given image association completes, when I log association results, then:
   - Logs image association summary: `{"coffee_id": coffee_id, "images_associated": count, "images_skipped": count, "images_failed": count, "imagekit_uploads": count, "total_images": len(images)}`
   - Uses structured logging with `get_logger(__name__)` from `src.utils.logging`
   - Includes context fields when available (roaster_id, run_id, coffee_id)
   - Logs warnings for missing ImageKit URLs
   - Logs errors for RPC failures
   - Uses structured JSON logging format

## Tasks / Subtasks

- [ ] Task 1: Create associate_images method structure (AC: #1, #2, #3, #9)
  - [ ] Create `async def associate_images(coffee_id: str, images: List[str], run_type: str) -> List[str]` method signature
  - [ ] Add comprehensive docstring with purpose, parameters, return type, examples
  - [ ] Add type hints: `from typing import Dict, Optional, List, Any`
  - [ ] Import required modules: `from src.database.rpc_calls import upsert_coffee_image`, `from src.database.supabase_client import get_client`
  - [ ] Import logging: `from src.utils.logging import get_logger`
  - [ ] Create module-level logger: `_logger = get_logger(__name__)`
  - [ ] Validate inputs: coffee_id, images, run_type (AC: #2, #3)
  - [ ] Handle empty image list: Return empty list, log info message (AC: #3)
  - [ ] Check run_type: Skip processing for price_cadence runs (AC: #2)

- [ ] Task 2: Implement run_type check and skip logic (AC: #2)
  - [ ] Validate run_type parameter is not None (raises ValueError if invalid)
  - [ ] If run_type == "price_cadence": Return empty list immediately, log skip message
  - [ ] If run_type == "full_cadence": Continue with image processing
  - [ ] Log run type check with context

- [ ] Task 3: Implement image URL validation and processing (AC: #3)
  - [ ] Validate coffee_id is not None or empty (raises ValueError if invalid)
  - [ ] Validate images is not None (can be empty list, but not None)
  - [ ] Validate images is a list (raises ValueError if invalid)
  - [ ] Validate each image URL is a string and not empty (logs warning for invalid URLs, skips them)
  - [ ] Handle empty image list gracefully: Return empty list, log info message
  - [ ] Log validation errors with context

- [ ] Task 4: Implement ImageKit URL deduplication check (AC: #4)
  - [ ] For each image URL, query database: `SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ? LIMIT 1`
  - [ ] If imagekit_url exists: Reuse existing CDN URL (no upload needed)
  - [ ] If imagekit_url is NULL or not found: Proceed with ImageKit upload (Epic 7, optional)
  - [ ] Log deduplication check with context

- [ ] Task 5: Implement ImageKit CDN upload integration (AC: #5)
  - [ ] Check if ImageKitClient is available (Epic 7, Story 7.1 - may not be implemented yet)
  - [ ] If ImageKit client is not available: Log warning, continue with original URL only
  - [ ] If available: Call `ImageKitClient.upload_image_from_url()` for each image URL
  - [ ] If upload succeeds: Store imagekit_url in image data dictionary
  - [ ] If upload fails: Log warning, continue with original URL only (doesn't fail image association)
  - [ ] Handle ImageKit errors gracefully (doesn't raise exceptions, logs and continues)
  - [ ] Log ImageKit upload with context

- [ ] Task 6: Implement image data dictionary preparation (AC: #6, #7)
  - [ ] Prepare image data dictionary with required fields: p_coffee_id, p_url
  - [ ] Prepare image data dictionary with optional fields: p_imagekit_url, p_alt_text, p_is_primary, p_sort_order
  - [ ] Map p_alt_text to p_alt for RPC call (RPC uses p_alt, not p_alt_text)
  - [ ] Mark first image as primary: p_is_primary = True for first image, False for others
  - [ ] Set sort order based on image index: p_sort_order = 0, 1, 2, ...
  - [ ] Handle missing fields gracefully (use defaults or None)

- [ ] Task 7: Implement RPC call (AC: #6)
  - [ ] Call rpc_upsert_coffee_image() from rpc_calls module via rpc_calls.upsert_coffee_image()
  - [ ] **Note:** RPC function uses p_url (not p_image_url) and p_alt (not p_alt_text) - map accordingly
  - [ ] Pass all required and optional parameters from image data dictionary
  - [ ] Get image_id from RPC response
  - [ ] Validate image_id is not None or empty (raises error if invalid)
  - [ ] Handle RPC call failure: Log error with context, continue with next image (doesn't stop processing)
  - [ ] Log RPC call with context

- [ ] Task 8: Implement edge case handling (AC: #8)
  - [ ] Handle missing image URLs: Log warning, skip image
  - [ ] Handle invalid image URLs: Log warning, skip invalid URL, continue with next image
  - [ ] Handle ImageKit upload failure: Log warning, continue with original URL only
  - [ ] Handle RPC call failure: Log error with context, continue with next image
  - [ ] Handle missing coffee_id: Log error, raise ValueError
  - [ ] Handle empty image list: Return empty list, log info message
  - [ ] Ensure all edge cases handled gracefully (doesn't raise exceptions for missing optional data, continues processing)

- [ ] Task 9: Implement structured logging (AC: #9)
  - [ ] Import logging: `from src.utils.logging import get_logger`
  - [ ] Create module-level logger: `_logger = get_logger(__name__)`
  - [ ] Log image association summary: `{"coffee_id": coffee_id, "images_associated": count, "images_skipped": count, "images_failed": count, "imagekit_uploads": count, "total_images": len(images)}`
  - [ ] Include context fields when available (roaster_id, run_id, coffee_id)
  - [ ] Log warnings for missing ImageKit URLs
  - [ ] Log errors for RPC failures
  - [ ] Use structured JSON logging format

- [ ] Task 10: Create comprehensive test suite (AC: #1, #2, #3, #4, #5, #6, #7, #8, #9)
  - [ ] Create `tests/unit/test_run_manager_image_association.py` file
  - [ ] Test run_type check (price_cadence skip, full_cadence processing)
  - [ ] Test image URL validation (missing coffee_id, invalid images, empty list)
  - [ ] Test ImageKit URL deduplication check (existing imagekit_url, new image)
  - [ ] Test ImageKit CDN upload integration (success, failure, client not available)
  - [ ] Test image data dictionary preparation (required fields, optional fields, primary image, sort order)
  - [ ] Test RPC call (successful creation, RPC failure, invalid image_id response)
  - [ ] Test edge cases (missing fields, invalid URLs, ImageKit failures, RPC failures)
  - [ ] Test logging (structured logs, context fields)
  - [ ] Use pytest for testing
  - [ ] Use pytest-asyncio for async test support
  - [ ] Use mocking for RPC calls, Supabase client, and ImageKit client

## Prerequisites

- **Story 1.7:** RPC Function Wrappers - Data Operations (provides `rpc_calls.upsert_coffee_image()`)
- **Story 4.2:** Coffee Record Creation (provides `coffee_id` for image association)
- **Epic 7, Story 7.1:** ImageKit Upload Integration (optional - provides `ImageKitClient.upload_image_from_url()`)

## Technical Notes

- **RPC Function:** `rpc_upsert_coffee_image()` signature from Epic 1 Story 1.7:
  - Required: `p_coffee_id`, `p_url` (original image URL from platform)
  - Optional: `p_imagekit_url` (ImageKit CDN URL if available), `p_alt` (alt text, can be empty string), `p_is_primary` (True for first image), `p_sort_order` (image order, 0-based index)
  - **Note:** RPC function uses `p_url` (not `p_image_url`) and `p_alt` (not `p_alt_text`) - map accordingly
  - Returns: `image_id` (UUID string)
- **Run Type Guard:** Check `run_type` parameter - if `"price_cadence"`, skip processing entirely (returns empty list, logs skip message). This is required for Epic 7 Story 7.2 (price-only runs skip image processing).
- **ImageKit Integration:** ImageKit upload is handled in Epic 7 Story 7.1. Story 4.5 stores image URLs and ImageKit URLs if available. If ImageKit client is not available, continue with original URL only (doesn't fail image association).
- **Deduplication:** Check database for existing `imagekit_url` before uploading (URL-based, no hash computation). If `imagekit_url` exists, reuse existing CDN URL (no upload needed).
- **Primary Image:** First image in list marked as `is_primary = true`. Only one primary image per coffee.
- **Sort Order:** Use index (0, 1, 2, ...) for `sort_order` field.
- **Fallback:** Always store original `url` even if ImageKit upload fails.
- **Error Handling:** Don't raise exceptions for ImageKit failures or missing optional data. Log warnings/errors and continue processing.
- **Reference Architecture:** Reference Architecture document section 5.3 for complete RPC function signature.
- **Reference Epic 7:** ImageKit upload integration is optional - if not available, continue with original URL only.

## Dependencies

### Epic Dependencies

- **Epic 1:** RPC function wrappers (`rpc_calls.upsert_coffee_image()`)
- **Epic 4:** Coffee record creation (Story 4.2) - provides `coffee_id`
- **Epic 7:** ImageKit upload integration (Story 7.1) - optional, provides `ImageKitClient.upload_image_from_url()`

### Python Dependencies

- **supabase>=2.0.0** - Supabase Python client for database operations (RPC calls and deduplication queries)
- **asyncio** - Async/await support (Python 3.11+ built-in)
- **typing** - Type hints (Optional, Dict, List)
- **imagekitio>=2.0.0** - ImageKit CDN integration (Epic 7, optional)

### External Services

- **Supabase (PostgreSQL):** Database for image record storage
  - `coffee_images` table: Image records
  - Connection: Via existing Supabase client singleton from Epic 1
- **ImageKit CDN:** Image upload and CDN delivery (Epic 7, optional)
  - Connection: Via `ImageKitClient` from Epic 7 Story 7.1 (may not be implemented yet)

## Test Strategy

### Test Levels

1. **Unit Tests:**
   - Run type check (price_cadence skip, full_cadence processing)
   - Image URL validation (coffee_id, images, empty list)
   - ImageKit URL deduplication check (existing imagekit_url, new image)
   - ImageKit CDN upload integration (success, failure, client not available)
   - Image data dictionary preparation (required fields, optional fields, primary image, sort order)
   - Input validation (coffee_id, images, run_type, required fields)
   - Edge case handling (missing fields, invalid URLs, ImageKit failures, RPC failures)

2. **Integration Tests:**
   - End-to-end image association: Image URLs → Deduplication check → ImageKit upload → RPC call
   - RPC function integration with real Supabase database
   - ImageKit integration (if available) with real ImageKit CDN
   - Run type guard integration (price_cadence skip, full_cadence processing)

3. **Test Coverage:**
   - Target: 80%+ code coverage for `associate_images()` method
   - Focus: Critical paths (run type check, deduplication, ImageKit upload, RPC call, primary image marking)
   - Edge cases: Missing fields, invalid URLs, ImageKit failures, RPC failures, empty lists

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-asyncio** - Async test support
- **pytest-mock** - Mocking RPC calls, Supabase client, and ImageKit client
- **fixtures** - Sample image URLs, coffee_ids, run_types

### Critical Test Scenarios

1. **Run Type Check:**
   - `run_type == "price_cadence"` → Skip processing, return empty list
   - `run_type == "full_cadence"` → Continue with image processing
   - Missing `run_type` → Raise ValueError

2. **Image URL Validation:**
   - Missing `coffee_id` (raises ValueError)
   - Missing `images` (raises ValueError)
   - Invalid `images` type (raises ValueError)
   - Empty image list (returns empty list, logs info message)
   - Invalid image URLs (logs warning, skips them)

3. **ImageKit URL Deduplication:**
   - Existing `imagekit_url` → Reuse existing CDN URL
   - New image → Proceed with ImageKit upload

4. **ImageKit CDN Upload:**
   - ImageKit client available, upload succeeds → Store `imagekit_url`
   - ImageKit client available, upload fails → Log warning, continue with original URL
   - ImageKit client not available → Log warning, continue with original URL

5. **Image Data Preparation:**
   - Required field extraction (p_coffee_id, p_url)
   - Optional field extraction (p_imagekit_url, p_alt_text, p_is_primary, p_sort_order)
   - Primary image marking (first image is primary)
   - Sort order assignment (0, 1, 2, ...)

6. **RPC Call:**
   - Successful image creation
   - RPC failure handling
   - Invalid `image_id` response handling
   - Parameter mapping (p_url, p_alt)

7. **Edge Cases:**
   - Missing image URLs (logs warning, skips)
   - Invalid image URLs (logs warning, skips)
   - ImageKit upload failure (logs warning, continues with original URL)
   - RPC call failure (logs error, continues with next image)
   - Empty image list (returns empty list)

8. **Logging:**
   - Structured logs with context fields
   - Image association summary
   - Error and warning logs

## Dev Notes

### Learnings from Previous Story

**From Story 4.3 (Variant Record Creation - Status: done)**
- **RPC Pattern**: Story 4.3 uses `rpc_calls.upsert_variant()` wrapper function - follow same pattern for image association using `rpc_calls.upsert_coffee_image()`
- **Error Handling**: RPC wrapper raises ValueError for missing required parameters, DatabaseError for RPC failures - handle these exceptions appropriately (log error, continue with next image)
- **Parameter Structure**: All RPC parameters use p_ prefix (p_coffee_id, p_url, etc.) - use same naming in image data dictionary
- **Response Handling**: RPC returns image_id as UUID string - validate response before using
- **Structured Logging**: Story 4.3 uses structured JSON logging with context fields - follow same pattern for image association logging
- **Input Validation**: Story 4.3 validates all inputs before processing - follow same pattern for image association validation
- **Edge Case Handling**: Story 4.3 handles missing fields gracefully with defaults - follow same pattern for image association
- **Run Type Guard**: Story 4.3 doesn't have run type guard, but Story 4.5 needs it for price_cadence skip (Epic 7 Story 7.2 requirement)

**From Story 4.2 (Coffee Record Creation - Status: done)**
- **RPC Pattern**: Story 4.2 uses `rpc_calls.upsert_coffee()` wrapper function - follow same pattern for image association
- **Error Handling**: RPC wrapper raises ValueError for missing required parameters, DatabaseError for RPC failures - handle these exceptions appropriately
- **Parameter Structure**: All RPC parameters use p_ prefix - use same naming in image data dictionary
- **Response Handling**: RPC returns coffee_id as UUID string - validate response before using
- **Structured Logging**: Story 4.2 uses structured JSON logging with context fields - follow same pattern for image association logging

**From Story 1.7 (RPC Function Wrappers - Status: done)**
- **RPC Function**: `rpc_upsert_coffee_image()` uses `p_url` (not `p_image_url`) and `p_alt` (not `p_alt_text`) - map accordingly
- **Parameter Names**: RPC function uses specific parameter names - ensure correct mapping in image data dictionary
- **Error Handling**: RPC wrapper handles errors and raises DatabaseError with context

### Relevant Architecture Patterns and Constraints

- **RPC Function Pattern**: Epic 4 uses RPC functions from Epic 1 for all database operations - `associate_images()` should call `upsert_coffee_image()` from `rpc_calls` module
- **Run Type Guard**: Check `run_type` parameter - if `"price_cadence"`, skip processing entirely (Epic 7 Story 7.2 requirement)
- **ImageKit Integration**: ImageKit upload is handled in Epic 7 Story 7.1 - Story 4.5 stores image URLs and ImageKit URLs if available
- **Deduplication**: Check database for existing `imagekit_url` before uploading (URL-based, no hash computation)
- **Primary Image**: First image in list marked as `is_primary = true`
- **Sort Order**: Use index (0, 1, 2, ...) for `sort_order` field
- **Fallback**: Always store original `url` even if ImageKit upload fails
- **Error Handling Strategy**: Handle errors gracefully (log error, continue with next image, don't stop processing on partial failures)
- **Structured Logging**: JSON format logs with context (roaster_id, coffee_id, image_id, url) - use structured logging throughout

[Source: docs/sprint-artifacts/tech-spec-epic-4.md#Image-Association, docs/architecture.md#Data-Storage]

### Source Tree Components to Touch

- **Existing File**: `src/orchestrator/run_manager.py` - Add `associate_images()` method (file exists from Story 4.2)
- **New File**: `tests/unit/test_run_manager_image_association.py` - Create comprehensive test suite for image association
- **Existing Files**: 
  - `src/database/rpc_calls.py` - Import `upsert_coffee_image()` function (already exists)
  - `src/database/supabase_client.py` - Import `get_supabase_client()` for deduplication queries
  - `src/utils/logging.py` - Import `get_logger()` for structured logging
- **Future File** (Epic 7): `src/imagekit/imagekit_client.py` - Import `ImageKitClient` for CDN upload (may not exist yet)

### Testing Standards Summary

- **Test Framework**: pytest (already in use)
- **Test Coverage**: Comprehensive coverage of all acceptance criteria
- **Test Structure**: 
  - Test run type check (price_cadence skip, full_cadence processing)
  - Test image URL validation (all validation scenarios)
  - Test ImageKit URL deduplication check (existing imagekit_url, new image)
  - Test ImageKit CDN upload integration (success, failure, client not available)
  - Test image data dictionary preparation (required fields, optional fields, primary image, sort order)
  - Test RPC call (successful creation, RPC failure, invalid image_id response)
  - Test edge cases (missing fields, invalid URLs, ImageKit failures, RPC failures)
  - Test logging (structured logs, context fields)
- **Test Location**: `tests/unit/test_run_manager_image_association.py`
- **Test Naming**: Descriptive test names following pytest conventions
- **Mocking**: Use pytest-mock to mock RPC calls, Supabase client, and ImageKit client to avoid dependencies
- **Async Support**: Use pytest-asyncio for async test support

### Project Structure Notes

- **Alignment**: Follows existing orchestrator module structure (matches architecture document)
- **Naming**: Consistent with existing naming conventions (`associate_images` matches tech spec)
- **Imports**: Use absolute imports: `from src.database.rpc_calls import upsert_coffee_image`, `from src.database.supabase_client import get_supabase_client`, `from src.utils.logging import get_logger`
- **Type Hints**: Use `typing` module for type hints (Dict, Optional, List, Any)
- **Async Pattern**: Method should be async (async def) to support async/await pattern for database operations

### References

- **Epic Story**: [Source: docs/epics.md#Story-4.5]
- **Tech Spec**: [Source: docs/sprint-artifacts/tech-spec-epic-4.md#Image-Association]
- **Architecture**: [Source: docs/architecture.md#Data-Storage]
- **Previous Stories**: [Source: docs/sprint-artifacts/1-7-rpc-function-wrappers-data-operations.md, docs/sprint-artifacts/4-2-coffee-record-creation.md, docs/sprint-artifacts/4-3-variant-record-creation.md]
- **RPC Function**: [Source: docs/db/rpc.md#Coffee-Management-Functions]

## File List

### Modified Files
- `src/orchestrator/run_manager.py` - Add `associate_images()` method

### New Files
- `tests/unit/test_run_manager_image_association.py` - Comprehensive test suite for image association

## Change Log

- **2025-01-XX**: Story created from tech-spec-epic-4.md and epics.md documents

---

## Dev Agent Record

### Context Reference

- docs/sprint-artifacts/4-5-image-association.context.xml

### Agent Model Used

{{agent_model_name_version}}

### Debug Log References

### Completion Notes List

### File List

