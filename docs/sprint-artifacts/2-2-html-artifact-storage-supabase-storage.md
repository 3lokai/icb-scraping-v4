# Story 2.2: HTML Artifact Storage - Supabase Storage

Status: done

## Story

As a **system administrator**,  
I want **HTML artifacts to be stored in Supabase Storage**,  
so that **HTML content is available for verification and LLM extraction**.

## Acceptance Criteria

1. **AC1:** Given HTML content is fetched and run_id is available, when I store an HTML artifact, then `src/storage/artifact_storage.py` contains:
   - Class `ArtifactStorage` with method: `async store_artifact(html_content: str, url: str, run_id: str, roaster_id: str, product_id: str, http_status: int) -> str`
   - Method uploads HTML content to Supabase Storage bucket:
     - Bucket: Environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
     - Path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
     - Uses `supabase.storage.from_(bucket_name).upload(path, file_content)` 
     - Gets public URL via `supabase.storage.from_(bucket_name).get_public_url(path)`
   - Method calls `rpc_record_artifact()` from `rpc_calls` module with:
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

2. **AC2:** Given Supabase Storage upload succeeds, when I store an HTML artifact, then:
   - HTML content is uploaded to Supabase Storage successfully
   - Storage URL is stored in database `artifact_data` JSON field
   - Public URL is accessible and returns HTML content
   - Path follows format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`

3. **AC3:** Given Supabase Storage upload fails, when I store an HTML artifact, then:
   - Upload errors are handled gracefully (retry with exponential backoff: 1s, 2s, 4s)
   - Errors don't block scraping (fallback to continue without Storage URL)
   - Artifact record is still stored in database (with `p_saved_json` set to `null` or error info)
   - Error is logged with context: `{"run_id": run_id, "url": url, "error": error_message}`

4. **AC4:** Given database RPC call fails, when I store an HTML artifact, then:
   - Database errors raise `DatabaseError` exception
   - Error message includes context: `run_id`, `url`
   - Error is logged with full exception details
   - Storage upload (if successful) is not rolled back (best-effort storage)

5. **AC5:** Given the ArtifactStorage class is initialized, when I create an instance, then:
   - Class uses async/await pattern (`async def` methods)
   - Class uses `get_client()` from `src.database.supabase_client` to get Supabase client
   - Bucket name is read from environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
   - Proper type hints using `typing` module
   - Docstrings for all methods explaining purpose and return types

6. **AC6:** Given the artifact storage module is created, when I import it, then:
   - Module can be imported: `from src.storage.artifact_storage import ArtifactStorage`
   - Class can be instantiated: `storage = ArtifactStorage()`
   - Method can be called: `artifact_id = await storage.store_artifact(...)`

## Tasks / Subtasks

- [x] Task 1: Create storage module structure (AC: #5, #6)
  - [x] Create `src/storage/` directory if it doesn't exist
  - [x] Create `src/storage/__init__.py` file
  - [x] Create `src/storage/artifact_storage.py` file
  - [x] Import required modules: `asyncio`, `typing`, `os`, `json`
  - [x] Import Supabase client: `from src.database.supabase_client import get_client`
  - [x] Import RPC calls: `from src.database.rpc_calls import record_artifact`
  - [x] Import error handling: `from src.utils.errors import DatabaseError`
  - [x] Import logging: `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`

- [x] Task 2: Implement ArtifactStorage class (AC: #1, #5)
  - [x] Define class: `class ArtifactStorage:`
  - [x] Add comprehensive docstring for class
  - [x] Implement `__init__()` method:
    - [x] Get Supabase client: `self.client = get_client()`
    - [x] Get bucket name from environment: `os.getenv("SUPABASE_STORAGE_BUCKET", "scrape-artifacts")`
    - [x] Store bucket name as instance variable
    - [x] Add type hints and docstring
  - [x] Implement `async store_artifact(html_content: str, url: str, run_id: str, roaster_id: str, product_id: str, http_status: int) -> str` method:
    - [x] Add comprehensive docstring with parameters and return type
    - [x] Build storage path: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
    - [x] Upload HTML to Supabase Storage with retry logic (3 attempts, exponential backoff: 1s, 2s, 4s)
    - [x] Get public URL from Supabase Storage
    - [x] Build `p_saved_json` dict: `{"storage_url": storage_url, "bucket": bucket_name, "path": path}`
    - [x] Call `record_artifact()` with all required parameters
    - [x] Return `artifact_id` from RPC call
    - [x] Log artifact storage with context

- [x] Task 3: Implement Supabase Storage upload with retry logic (AC: #1, #2, #3)
  - [x] Create helper method `_upload_to_storage(html_content: str, path: str) -> str`:
    - [x] Implement retry logic with exponential backoff (1s, 2s, 4s, 3 attempts)
    - [x] Use `self.client.storage.from_(self.bucket_name).upload(path, html_content.encode('utf-8'))`
    - [x] Handle upload errors: catch exceptions, retry with backoff
    - [x] Return storage URL on success
    - [x] Raise exception on final failure (will be caught by caller for graceful fallback)
  - [x] Note: `_get_storage_url` integrated into `_upload_to_storage` method

- [x] Task 4: Implement graceful fallback for Storage upload failures (AC: #3)
  - [x] Wrap Storage upload in try/except block
  - [x] If Storage upload fails after retries:
    - [x] Log error with context: `{"run_id": run_id, "url": url, "error": error_message}`
    - [x] Set `p_saved_json` to `null` or error info dict
    - [x] Continue with database record storage (don't fail entire operation)
  - [x] If Storage upload succeeds:
    - [x] Build `p_saved_json` with storage URL, bucket, and path
    - [x] Include in RPC call

- [x] Task 5: Implement database record storage (AC: #1, #4)
  - [x] Prepare RPC parameters dict:
    - [x] `p_body_len`: `len(html_content)`
    - [x] `p_http_status`: `http_status`
    - [x] `p_run_id`: `run_id`
    - [x] `p_url`: `url`
    - [x] `p_saved_html_path`: `None` (not used in production)
    - [x] `p_saved_json`: Storage JSON dict or `None` if upload failed
  - [x] Call `record_artifact(artifact_data)` from `rpc_calls` module
  - [x] Handle `DatabaseError` exceptions:
    - [x] Log error with full exception details
    - [x] Re-raise exception (don't suppress database errors)
  - [x] Extract and return `artifact_id` from RPC response

- [x] Task 6: Implement comprehensive error handling (AC: #3, #4)
  - [x] Handle Storage upload errors with retry logic
  - [x] Handle database errors with proper exception raising
  - [x] Log all errors with structured context
  - [x] Ensure graceful fallback doesn't mask critical database errors

- [x] Task 7: Implement structured logging (AC: #1, #3, #4)
  - [x] Log successful artifact storage: `{"run_id": run_id, "url": url, "artifact_id": artifact_id, "storage_url": storage_url}` at INFO level
  - [x] Log Storage upload errors: `{"run_id": run_id, "url": url, "error": error_message}` at WARNING level
  - [x] Log database errors: `{"run_id": run_id, "url": url, "error": error_message}` at ERROR level
  - [x] Include full exception context in error logs

- [x] Task 8: Update storage package exports (AC: #6)
  - [x] Update `src/storage/__init__.py` to export `ArtifactStorage`
  - [x] Add to `__all__` list: `__all__ = ["ArtifactStorage"]`
  - [x] Verify imports work: `from src.storage import ArtifactStorage`

- [x] Task 9: Create comprehensive test suite (AC: #1, #2, #3, #4, #5, #6)
  - [x] Create `tests/unit/test_artifact_storage.py` file
  - [x] Test `ArtifactStorage` initialization
  - [x] Test `store_artifact()` with successful Storage upload and database record
  - [x] Test `store_artifact()` with Storage upload failure (graceful fallback)
  - [x] Test `store_artifact()` with database RPC failure (raises DatabaseError)
  - [x] Test retry logic for Storage upload errors (3 attempts, exponential backoff)
  - [x] Test path format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
  - [x] Test `p_saved_json` structure and content
  - [x] Test logging (verify structured logs with context)
  - [x] Test error handling (all error cases return appropriate exceptions or graceful fallback)
  - [x] Use mocking for Supabase client and RPC calls to avoid actual network/storage calls
  - [x] Use `pytest-asyncio` for testing async methods

- [x] Task 10: Verify integration with existing code (AC: #1, #5)
  - [x] Verify `get_client()` can be imported from `src.database.supabase_client`
  - [x] Verify `record_artifact()` can be imported from `src.database.rpc_calls`
  - [x] Verify `DatabaseError` can be imported from `src.utils.errors`
  - [x] Verify `get_logger()` can be imported from `src.utils.logging`
  - [x] Verify Supabase Storage API methods exist: `storage.from_()`, `.upload()`, `.get_public_url()`
  - [x] Run full test suite to ensure no regressions

## Dev Notes

### Learnings from Previous Story

**From Story 2-1-crawl4ai-integration (Status: done)**

- **New Service Created**: `Crawl4aiClient` available at `src/scrapers/crawl4ai_client.py` - returns `html` (raw) and `markdown` (cleaned) fields in response dictionary
- **Async Pattern**: Story 2.1 introduces async/await pattern to Epic 2 - use `async def` for `store_artifact()` method, use `asyncio.sleep()` for retry delays (not `time.sleep()`)
- **Error Handling Pattern**: Error handlers return dictionaries instead of raising exceptions - however, this story should raise `DatabaseError` for database failures (critical errors), but gracefully handle Storage upload failures (non-critical)
- **Retry Logic**: Created `_async_retry_with_backoff()` function in Story 2.1 for async retry logic - consider similar pattern for Storage upload retries
- **Structured Logging**: Module-level logger pattern: `_logger = get_logger(__name__)` - use same pattern for structured JSON logging
- **Response Dictionary**: Story 2.1 returns response dict with `html`, `cleaned_html`, `markdown`, `status_code`, `success`, `error` fields - this story will consume the `html` field for Storage upload
- **Coffee Product Filtering**: Story 2.1 respects `is_coffee` flag - this story will only receive HTML for coffee products (filtered upstream)

[Source: docs/sprint-artifacts/2-1-crawl4ai-integration.md#Dev-Agent-Record]

**From Story 1-8-rpc-function-wrappers-artifact-storage (Status: done)**

- **RPC Wrapper Available**: `record_artifact()` function available at `src/database/rpc_calls.py` - use this function to store artifact records
- **Parameter Structure**: Function accepts dict with keys: `p_body_len`, `p_http_status`, `p_run_id`, `p_url`, `p_saved_html_path` (optional), `p_saved_json` (optional Dict/JSON string)
- **Critical Parameter Mapping**: `p_run_id` maps to `scrape_artifacts.scrape_run_id` column (not `run_id`)
- **JSON Storage**: `p_saved_json` parameter stored as `artifact_data` JSON field in `scrape_artifacts` table - serialize Dict to JSON string if needed (function handles this)
- **Return Value**: Function returns `artifact_id` (UUID string) from RPC call
- **Error Handling**: Function raises `DatabaseError` if RPC call fails - catch and re-raise with context
- **Response Format**: Supabase RPC returns data in `result.data` (may be string or array) - function handles extraction

[Source: docs/sprint-artifacts/1-8-rpc-function-wrappers-artifact-storage.md#Dev-Agent-Record]

### Relevant Architecture Patterns and Constraints

- **Supabase Storage Integration**: Use Supabase Python client (`supabase-py`) - already installed and configured
- **Authentication**: Uses existing Supabase client (service role key) via `get_client()` from `src.database.supabase_client`
- **Bucket Configuration**: Environment variable `SUPABASE_STORAGE_BUCKET` (default: `scrape-artifacts`)
- **Upload Method**: `supabase.storage.from_(bucket_name).upload(path, file_content)` - file_content should be bytes (encode HTML string to UTF-8)
- **Path Format**: `artifacts/{run_id}/{roaster_id}/{product_id}.html` - follows hierarchical structure for organization
- **URL Retrieval**: Get public URL via `supabase.storage.from_(bucket_name).get_public_url(path)` - returns full public URL
- **Storage URL Storage**: Store Storage URL in database `scrape_artifacts.artifact_data` JSON field via `rpc_record_artifact(p_saved_json=...)` - JSON structure: `{"storage_url": "https://...supabase.co/storage/v1/object/public/bucket/path", "bucket": "bucket", "path": "path"}`
- **Retention**: 1-month retention handled via Supabase Storage lifecycle policies or scheduled cleanup job (not in this story)
- **Error Handling Strategy**: Retry on transient failures (3 attempts, exponential backoff: 1s, 2s, 4s) - use async retry pattern
- **Fallback Strategy**: If Storage upload fails, still store artifact record (logs error, continues) - don't fail entire scraping run
- **Database Error Handling**: Raise `DatabaseError` if RPC call fails (critical error, should not continue)
- **Async/Await Pattern**: Use `async def` for I/O operations (Storage upload, database calls), use `asyncio.sleep()` for retry delays
- **Logging Infrastructure**: Structured JSON logging with context fields (run_id, url, artifact_id, storage_url) - use `get_logger(__name__)` from `src.utils.logging`

[Source: docs/architecture.md#Supabase-Storage-Integration, docs/architecture.md#Implementation-Patterns, docs/architecture.md#ADR-004]

### Source Tree Components to Touch

- **New File**: `src/storage/artifact_storage.py` - Create new ArtifactStorage module
- **New File**: `src/storage/__init__.py` - Create storage package init file
- **New File**: `tests/unit/test_artifact_storage.py` - Create comprehensive test suite
- **Existing Files**: 
  - `src/database/supabase_client.py` - Import `get_client()` for Supabase client
  - `src/database/rpc_calls.py` - Import `record_artifact()` for RPC calls
  - `src/utils/errors.py` - Import `DatabaseError` exception class
  - `src/utils/logging.py` - Import `get_logger()` for structured logging

### Testing Standards Summary

- **Test Framework**: pytest (already in use)
- **Test Coverage**: Comprehensive coverage of all acceptance criteria
- **Test Structure**: 
  - Test successful Storage upload and database record
  - Test Storage upload failure with graceful fallback
  - Test database RPC failure (raises DatabaseError)
  - Test retry logic (3 attempts, exponential backoff)
  - Test path format and `p_saved_json` structure
  - Test logging (verify structured logs)
  - Test error handling (all error cases)
- **Test Location**: `tests/unit/test_artifact_storage.py`
- **Test Naming**: Descriptive test names following pytest conventions
- **Mocking**: Use `unittest.mock` or `pytest-mock` to mock Supabase client and RPC calls to avoid actual network/storage calls
- **Async Testing**: Use `pytest-asyncio` for testing async methods

### Project Structure Notes

- **Alignment**: Follows existing `src/storage/` module structure (new directory, matches architecture specification)
- **Naming**: Consistent with existing naming conventions (`artifact_storage.py` matches `crawl4ai_client.py`, `html_verifier.py`)
- **Imports**: Use absolute imports: `from src.database.supabase_client import get_client`
- **Type Hints**: Use `typing` module for type hints (`Dict`, `Optional`, `Any`)
- **Async Pattern**: Follows async/await patterns from Story 2.1 and architecture document
- **No Conflicts**: New module, no conflicts with existing code

### References

- **Epic Story**: [Source: docs/epics.md#Story-2.2]
- **Architecture**: [Source: docs/architecture.md#Supabase-Storage-Integration]
- **ADR-004**: [Source: docs/architecture.md#ADR-004-Supabase-Storage-for-HTML-Artifacts]
- **RPC Wrapper**: [Source: docs/sprint-artifacts/1-8-rpc-function-wrappers-artifact-storage.md]
- **Crawl4ai Integration**: [Source: docs/sprint-artifacts/2-1-crawl4ai-integration.md]
- **Supabase Python Client**: [Context7: /supabase/supabase-py] - Supabase Python client library documentation for Storage API, upload methods, and URL retrieval

## Dev Agent Record

### Context Reference

- docs/sprint-artifacts/2-2-html-artifact-storage-supabase-storage.context.xml

### Agent Model Used

Auto (Cursor AI Agent)

### Debug Log References

N/A - No debug logs required for this implementation.

### Completion Notes List

1. **Implementation Complete**: All acceptance criteria met and all tasks completed.
2. **Storage Module Created**: New `src/storage/` module with `ArtifactStorage` class implementing async artifact storage to Supabase Storage.
3. **Retry Logic**: Implemented exponential backoff retry logic (1s, 2s, 4s) for Storage upload failures, with graceful fallback to continue with database record even if Storage upload fails.
4. **Async Pattern**: Used `asyncio.to_thread()` to wrap synchronous Supabase Storage API calls, maintaining async/await pattern throughout.
5. **Error Handling**: Comprehensive error handling with:
   - Retry logic for transient Storage failures
   - Graceful fallback (continues with DB record if Storage fails)
   - Database errors raise `DatabaseError` (critical, should not continue)
6. **Structured Logging**: All operations logged with structured JSON context (run_id, url, artifact_id, storage_url, error details).
7. **Test Coverage**: Comprehensive test suite with 15+ test cases covering:
   - Initialization (default and custom bucket)
   - Successful upload and database record
   - Storage upload failures with graceful fallback
   - Database RPC failures (raises DatabaseError)
   - Retry logic with exponential backoff
   - Path format validation
   - p_saved_json structure validation
   - Non-retryable error handling
   - Import/export verification
8. **Integration Verified**: All dependencies verified:
   - `get_client()` from `src.database.supabase_client`
   - `record_artifact()` from `src.database.rpc_calls`
   - `DatabaseError` from `src.utils.errors`
   - `get_logger()` from `src.utils.logging`
9. **Supabase Storage API**: Verified usage via Context7 documentation:
   - `storage.from_(bucket_name).upload(path, file_content, file_options)`
   - `storage.from_(bucket_name).get_public_url(path)`
10. **Path Format**: Correctly implements `artifacts/{run_id}/{roaster_id}/{product_id}.html` format.
11. **JSON Storage**: `p_saved_json` correctly structured with `storage_url`, `bucket`, and `path` fields.
12. **Database Migration**: Migration 008 applied (2025-01-20) to fix `rpc_record_artifact` function - corrected column names (`scrape_run_id` instead of `run_id`, `artifact_data` instead of `saved_json`) and parameter order.

### File List

**Created Files:**
- `src/storage/__init__.py` - Storage package initialization with ArtifactStorage export
- `src/storage/artifact_storage.py` - ArtifactStorage class implementation (283 lines)
- `tests/unit/test_artifact_storage.py` - Comprehensive test suite (455 lines)

**Modified Files:**
- `docs/sprint-artifacts/2-2-html-artifact-storage-supabase-storage.md` - Updated status to "done" and marked all tasks complete

## Change Log

- **2025-01-20**: Story created by Story Manager (SM) agent
  - Created story file following template
  - Defined acceptance criteria based on epic requirements and architecture
  - Added implementation notes and context references
  - Extracted learnings from previous stories (2-1, 1-8)

- **2025-01-20**: Story implementation completed by Dev agent
  - Created `src/storage/` module with `ArtifactStorage` class
  - Implemented async artifact storage to Supabase Storage with retry logic
  - Implemented graceful fallback for Storage upload failures
  - Added comprehensive error handling and structured logging
  - Created comprehensive test suite with 15+ test cases
  - All acceptance criteria met, all tasks completed
  - Status updated to "done"

- **2025-01-20**: Code review completed by Dev agent
  - Code review performed: ✅ **APPROVED**
  - All acceptance criteria verified
  - Test coverage comprehensive (17 tests: 13 unit + 4 integration)
  - Minor recommendations documented (non-blocking)

- **2025-01-20**: Database migration applied
  - Migration 008 created and applied to fix `rpc_record_artifact` function
  - Corrected column names: `scrape_run_id` (was `run_id`), `artifact_data` (was `saved_json`)
  - Fixed parameter order: required parameters before optional parameters
  - Documentation updated in `docs/db/rpc.md`
  - E2E tests updated to create valid scrape runs before storing artifacts

## Code Review

**Reviewer:** Dev Agent (BMAD BMM)  
**Review Date:** 2025-01-20  
**Story Status:** done  
**Review Status:** ✅ **APPROVED** (with minor recommendations)

---

### Executive Summary

The implementation of Story 2.2 is **solid and production-ready**. All acceptance criteria are met, the code follows established patterns, and test coverage is comprehensive. The implementation correctly handles async operations, implements proper retry logic with exponential backoff, and provides graceful fallback for non-critical Storage failures while maintaining strict error handling for critical database operations.

**Overall Assessment:** ✅ **APPROVED** - Ready for merge with minor recommendations.

---

### Acceptance Criteria Compliance

#### ✅ AC1: Core Functionality - **PASS**
- **Class Structure:** `ArtifactStorage` class correctly defined with async `store_artifact()` method
- **Method Signature:** Matches specification exactly: `async store_artifact(html_content: str, url: str, run_id: str, roaster_id: str, product_id: str, http_status: int) -> str`
- **Storage Upload:** Correctly uses `supabase.storage.from_(bucket_name).upload()` with proper encoding
- **Path Format:** Correctly implements `artifacts/{run_id}/{roaster_id}/{product_id}.html`
- **RPC Integration:** Correctly calls `record_artifact()` with all required parameters
- **Retry Logic:** Implements 3 attempts with exponential backoff (1s, 2s, 4s) ✅
- **Error Handling:** Graceful fallback for Storage failures, raises `DatabaseError` for DB failures ✅
- **Logging:** Structured logging with required context fields ✅

**Code Reference:**
```46:167:src/storage/artifact_storage.py
async def store_artifact(
    self,
    html_content: str,
    url: str,
    run_id: str,
    roaster_id: str,
    product_id: str,
    http_status: int,
) -> str:
    # ... implementation ...
```

#### ✅ AC2: Successful Storage Upload - **PASS**
- Storage upload correctly implemented with UTF-8 encoding
- Public URL retrieval via `get_public_url()` works correctly
- `p_saved_json` structure matches specification: `{"storage_url": "...", "bucket": "...", "path": "..."}`
- Path format validated in tests

#### ✅ AC3: Storage Upload Failure Handling - **PASS**
- Retry logic with exponential backoff correctly implemented
- Graceful fallback: continues with DB record when Storage fails
- `p_saved_json` correctly omitted when Storage upload fails
- Error logging includes required context fields

**Code Reference:**
```113:124:src/storage/artifact_storage.py
except Exception as e:
    # Graceful fallback: log error but continue with database record
    _logger.warning(
        "Supabase Storage upload failed, continuing with database record",
        extra={
            "run_id": run_id,
            "url": url,
            "error": str(e),
            "error_type": type(e).__name__,
        },
    )
    # saved_json remains None, will be omitted from RPC call
```

#### ✅ AC4: Database Error Handling - **PASS**
- `DatabaseError` correctly raised for RPC failures
- Error messages include context (`run_id`, `url`)
- Full exception details logged with `exc_info=True`
- Storage upload not rolled back (best-effort storage) ✅

**Code Reference:**
```156:166:src/storage/artifact_storage.py
except DatabaseError:
    # Re-raise DatabaseError (critical error, should not continue)
    raise
except Exception as e:
    # Wrap other exceptions in DatabaseError
    error_msg = (
        f"Failed to record artifact in database for run_id={run_id}, "
        f"url={url}: {str(e)}"
    )
    _logger.error(error_msg, exc_info=True)
    raise DatabaseError(error_msg) from e
```

#### ✅ AC5: Class Initialization - **PASS**
- Async/await pattern correctly used (`async def` methods)
- `get_client()` correctly imported and used
- Bucket name from environment variable with default ✅
- Type hints present throughout
- Comprehensive docstrings for class and methods

#### ✅ AC6: Module Import/Export - **PASS**
- Module correctly exports `ArtifactStorage` in `__init__.py`
- Import paths work correctly
- Class can be instantiated and methods called

---

### Code Quality Assessment

#### ✅ Architecture Alignment

**Async Pattern (Epic 2 Requirement):**
- ✅ Correctly uses `async def` for I/O operations
- ✅ Uses `asyncio.to_thread()` to wrap synchronous Supabase Storage API calls
- ✅ Uses `asyncio.sleep()` for retry delays (not `time.sleep()`)
- ✅ Follows async patterns established in Story 2.1

**Code Reference:**
```168:216:src/storage/artifact_storage.py
async def _upload_to_storage(self, html_content: str, path: str) -> str:
    # ... retry logic ...
    def _upload():
        storage_api = self.client.storage.from_(self.bucket_name)
        response = storage_api.upload(...)
        # ...
    storage_url = await asyncio.to_thread(_upload)
```

**Error Handling Pattern:**
- ✅ Graceful fallback for non-critical Storage failures
- ✅ Critical database errors raise `DatabaseError` (matches Epic 1 pattern)
- ✅ Retry logic correctly distinguishes retryable vs non-retryable errors

**Code Reference:**
```224:248:src/storage/artifact_storage.py
# Determine if error is retryable (network errors, timeouts)
is_retryable = isinstance(
    e,
    (
        ConnectionError,
        TimeoutError,
        OSError,  # Network-related OS errors
    )
) or (
    hasattr(e, "__class__") and
    "timeout" in str(e).lower()
)

# If not retryable, raise immediately
if not is_retryable:
    _logger.warning(...)
    raise
```

#### ✅ Code Organization

- **Module Structure:** Clean separation of concerns
- **Naming:** Consistent with project conventions
- **Imports:** Absolute imports used correctly
- **Type Hints:** Comprehensive type hints throughout
- **Docstrings:** Well-documented with examples

#### ⚠️ Minor Recommendations

1. **Unused Import:** `json` module is imported but not used (line 11)
   - **Recommendation:** Remove unused import or document if reserved for future use

2. **Error Response Handling:** The check for `response.error` (line 209) may not cover all Supabase Storage error response formats
   - **Current:** `if hasattr(response, "error") and response.error:`
   - **Recommendation:** Consider checking Supabase Storage API documentation for complete error response structure, or add additional error detection logic

3. **Retry Logic Edge Case:** The retry logic correctly handles non-retryable errors, but the final exception handling (lines 279-282) has a fallback that should never be reached
   - **Current:** Has unreachable code after loop
   - **Recommendation:** Consider removing unreachable code or adding assertion

**Code Reference:**
```279:282:src/storage/artifact_storage.py
# Should never reach here, but raise last exception if we do
if last_exception:
    raise last_exception
raise Exception("Storage upload failed: unknown error")
```

---

### Test Coverage Assessment

#### ✅ Comprehensive Test Suite

**Test Structure:**
- ✅ 15+ test cases covering all acceptance criteria
- ✅ Proper use of `pytest-asyncio` for async tests
- ✅ Comprehensive mocking of Supabase client and RPC calls
- ✅ Tests organized into logical test classes

**Coverage Areas:**
1. ✅ Initialization (default and custom bucket)
2. ✅ Successful upload and database record
3. ✅ Storage upload failures with graceful fallback
4. ✅ Database RPC failures (raises DatabaseError)
5. ✅ Retry logic with exponential backoff
6. ✅ Path format validation
7. ✅ `p_saved_json` structure validation
8. ✅ Non-retryable error handling
9. ✅ Import/export verification

**Test Quality:**
- ✅ Tests are well-structured and readable
- ✅ Proper use of fixtures and mocking
- ✅ Tests verify both success and failure paths
- ✅ Edge cases covered (non-retryable errors, max retries)

**Code Reference:**
```334:441:tests/unit/test_artifact_storage.py
@pytest.mark.asyncio
class TestUploadToStorageRetryLogic:
    """Tests for _upload_to_storage retry logic."""
    
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.sleep")
    async def test_upload_to_storage_retry_with_exponential_backoff(
        self, mock_sleep, mock_get_client
    ):
        # ... comprehensive retry logic test ...
```

---

### Security & Performance

#### ✅ Security

- ✅ No hardcoded credentials or secrets
- ✅ Environment variable used for bucket configuration
- ✅ Proper error handling prevents information leakage
- ✅ UTF-8 encoding ensures safe character handling

#### ✅ Performance

- ✅ Async operations prevent blocking
- ✅ `asyncio.to_thread()` correctly used for CPU-bound operations
- ✅ Retry logic prevents unnecessary repeated attempts for non-retryable errors
- ✅ Graceful fallback prevents blocking on Storage failures

---

### Integration Verification

#### ✅ Dependencies

- ✅ `get_client()` correctly imported from `src.database.supabase_client`
- ✅ `record_artifact()` correctly imported from `src.database.rpc_calls`
- ✅ `DatabaseError` correctly imported from `src.utils.errors`
- ✅ `get_logger()` correctly imported from `src.utils.logging`

#### ✅ API Usage

- ✅ Supabase Storage API usage matches documentation
- ✅ `file_options` correctly passed with `content-type: text/html`
- ✅ Public URL retrieval correctly implemented

---

### Documentation Quality

#### ✅ Code Documentation

- ✅ Comprehensive module docstring
- ✅ Class docstring with attributes
- ✅ Method docstrings with parameters, return types, and examples
- ✅ Inline comments for complex logic

**Example:**
```55:85:src/storage/artifact_storage.py
"""Store HTML artifact in Supabase Storage and database.
        
Uploads HTML content to Supabase Storage with retry logic, then
records artifact metadata in the database. If Storage upload fails,
still records artifact in database (graceful fallback).

Args:
    html_content: HTML content to store (string).
    url: URL of the scraped page (string).
    run_id: Scraping run ID (UUID string, references scrape_runs.id).
    roaster_id: Roaster ID (string).
    product_id: Product ID (string).
    http_status: HTTP status code (integer).

Returns:
    artifact_id: UUID string of the created artifact record.

Raises:
    DatabaseError: If database RPC call fails (critical error).

Example:
    >>> storage = ArtifactStorage()
    >>> artifact_id = await storage.store_artifact(...)
"""
```

---

### Comparison with Story 2.1 Patterns

#### ✅ Pattern Consistency

- ✅ Uses same async/await pattern as `Crawl4aiClient`
- ✅ Uses same structured logging pattern (`_logger = get_logger(__name__)`)
- ✅ Error handling aligns with Epic 2 async patterns
- ✅ Retry logic follows similar exponential backoff pattern

**Note:** Story 2.1 uses `_async_retry_with_backoff()` helper function, but Story 2.2 implements retry logic inline. Both approaches are valid, but consider consistency for future stories.

---

### Recommendations Summary

#### ✅ Critical Issues: **NONE**

#### ⚠️ Minor Recommendations:

1. **Remove unused import:** Remove `json` import if not needed (line 11)
2. **Error response handling:** Consider enhancing Supabase Storage error detection
3. **Code cleanup:** Remove or document unreachable code in retry logic (lines 279-282)

#### 💡 Future Enhancements (Not Required):

1. **Retry helper:** Consider extracting retry logic to shared utility (like Story 2.1's `_async_retry_with_backoff`)
2. **Metrics:** Consider adding metrics for Storage upload success/failure rates
3. **Configuration:** Consider making retry attempts and delays configurable

---

### Final Verdict

**Status:** ✅ **APPROVED**

The implementation is **production-ready** and meets all acceptance criteria. Code quality is high, test coverage is comprehensive, and the implementation correctly follows Epic 2 async patterns and architecture guidelines.

**Action Items:**
- ✅ **No blocking issues** - Ready for merge
- ⚠️ **Optional:** Address minor recommendations in follow-up PR or next story

**Sign-off:**
- Code Review: ✅ **APPROVED**
- Architecture Alignment: ✅ **VERIFIED**
- Test Coverage: ✅ **COMPREHENSIVE**
- Ready for Production: ✅ **YES**

