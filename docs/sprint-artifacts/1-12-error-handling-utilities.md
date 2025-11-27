# Story 1.12: Error Handling Utilities

Status: done

## Story

As a **developer**,  
I want **standard error handling utilities with retry logic and backoff strategies**,  
So that **all components handle errors consistently**.

## Acceptance Criteria

1. **AC1:** Given the project structure is set up, when I create error handling utilities, then `src/utils/error_handler.py` contains:
   - Function `retry_with_backoff(func: Callable, max_attempts: int = 3, initial_delay: float = 1.0) -> Any` that retries function call up to `max_attempts` times (default: 3)
   - Exponential backoff delays: 1s, 2s, 4s (doubles each attempt)
   - Handles exceptions: Retries on transient errors, raises on permanent errors
   - Returns function result on success
   - Raises exception after all retries exhausted
   - Logs retry attempts: `{"attempt": attempt_num, "delay": delay, "error": error_message}`

2. **AC2:** Function `handle_network_error(error: Exception, context: Dict) -> Dict`:
   - Handles network-related errors (ConnectionError, TimeoutError, etc.)
   - Returns error dictionary: `{"type": "network_error", "message": str, "retryable": bool, "context": context}`
   - Determines if error is retryable (transient vs permanent)
   - Logs error with context: `{"error_type": "network_error", "context": context, "retryable": retryable}`

3. **AC3:** Function `handle_database_error(error: Exception, context: Dict) -> Dict`:
   - Handles database-related errors (DatabaseError, connection failures, etc.)
   - Returns error dictionary: `{"type": "database_error", "message": str, "retryable": bool, "context": context}`
   - Determines if error is retryable
   - Logs error with context

4. **AC4:** Function `handle_api_error(error: Exception, context: Dict) -> Dict`:
   - Handles API-related errors (HTTP errors, rate limits, etc.)
   - Returns error dictionary: `{"type": "api_error", "message": str, "retryable": bool, "status_code": int, "context": context}`
   - Handles rate limit errors specially (longer backoff)
   - Logs error with context

5. **AC5:** All error handlers use structured logging with context:
   - Use `get_logger(__name__)` from `src.utils.logging`
   - Include context fields (roaster_id, product_id, run_id) when available
   - Log error details with structured JSON format

6. **AC6:** Error handlers return error dicts (don't raise exceptions):
   - All handler functions return dictionaries, not exceptions
   - Callers can decide whether to raise or handle based on error dict
   - Error dicts include `retryable` flag for decision-making

7. **AC7:** Retry logic uses exponential backoff (1s, 2s, 4s delays):
   - Default delays: 1.0s, 2.0s, 4.0s (configurable via `initial_delay`)
   - Uses `time.sleep()` for synchronous delays (not `asyncio.sleep()`)
   - Calculates delay as `initial_delay * (2 ** (attempt - 1))`

8. **AC8:** Error handlers document error handling patterns in code comments:
   - Comprehensive docstrings for all functions
   - Examples of usage in docstrings
   - Documentation of retryable vs non-retryable error patterns

9. **AC9:** Error handlers are reusable across all components:
   - Functions can be imported: `from src.utils.error_handler import retry_with_backoff, handle_network_error, handle_database_error, handle_api_error`
   - No component-specific dependencies
   - Works with existing exception hierarchy (`src.utils.errors`)

## Tasks / Subtasks

- [x] Task 1: Create error handler module structure (AC: #5, #9)
  - [x] Create `src/utils/error_handler.py` file
  - [x] Import required modules: `time`, `typing`, `logging`
  - [x] Import existing exceptions: `from src.utils.errors import DatabaseError, AdapterError, ScrapingError`
  - [x] Import logging: `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`

- [x] Task 2: Implement `retry_with_backoff()` function (AC: #1, #7, #8)
  - [x] Define function signature: `def retry_with_backoff(func: Callable, max_attempts: int = 3, initial_delay: float = 1.0) -> Any:`
  - [x] Add comprehensive docstring with examples
  - [x] Implement retry loop:
    - [x] Try to execute function
    - [x] On success, return result
    - [x] On exception, check if retryable
    - [x] If retryable and attempts remaining, wait with exponential backoff
    - [x] If not retryable or no attempts remaining, raise exception
  - [x] Implement exponential backoff: `delay = initial_delay * (2 ** (attempt - 1))`
  - [x] Use `time.sleep(delay)` for delays
  - [x] Log retry attempts with structured logging: `{"attempt": attempt_num, "delay": delay, "error": error_message}`
  - [x] Determine retryable errors: Transient errors (ConnectionError, TimeoutError) are retryable, permanent errors (ValueError, TypeError) are not

- [x] Task 3: Implement `handle_network_error()` function (AC: #2, #5, #6, #8)
  - [x] Define function signature: `def handle_network_error(error: Exception, context: Dict) -> Dict:`
  - [x] Add comprehensive docstring with examples
  - [x] Identify network errors: `ConnectionError`, `TimeoutError`, `requests.exceptions.RequestException`
  - [x] Determine retryability: Network errors are generally retryable (transient)
  - [x] Build error dictionary: `{"type": "network_error", "message": str, "retryable": bool, "context": context}`
  - [x] Log error with structured logging: `{"error_type": "network_error", "context": context, "retryable": retryable}`
  - [x] Return error dictionary (don't raise)

- [x] Task 4: Implement `handle_database_error()` function (AC: #3, #5, #6, #8)
  - [x] Define function signature: `def handle_database_error(error: Exception, context: Dict) -> Dict:`
  - [x] Add comprehensive docstring with examples
  - [x] Identify database errors: `DatabaseError`, `psycopg2.Error`, connection failures
  - [x] Determine retryability: Connection failures are retryable, query errors may not be
  - [x] Build error dictionary: `{"type": "database_error", "message": str, "retryable": bool, "context": context}`
  - [x] Log error with structured logging
  - [x] Return error dictionary (don't raise)

- [x] Task 5: Implement `handle_api_error()` function (AC: #4, #5, #6, #8)
  - [x] Define function signature: `def handle_api_error(error: Exception, context: Dict) -> Dict:`
  - [x] Add comprehensive docstring with examples
  - [x] Identify API errors: HTTP errors, rate limits, `requests.exceptions.HTTPError`
  - [x] Extract status code if available (from HTTPError or context)
  - [x] Determine retryability:
    - [x] Rate limit errors (429) are retryable with longer backoff
    - [x] Server errors (5xx) are retryable
    - [x] Client errors (4xx) are generally not retryable (except 429)
  - [x] Build error dictionary: `{"type": "api_error", "message": str, "retryable": bool, "status_code": int, "context": context}`
  - [x] Log error with structured logging
  - [x] Return error dictionary (don't raise)

- [x] Task 6: Create comprehensive test suite (AC: #1, #2, #3, #4, #7)
  - [x] Create `tests/unit/test_error_handler.py` file
  - [x] Test `retry_with_backoff()`:
    - [x] Test successful function call (no retries needed)
    - [x] Test retry on transient error (ConnectionError)
    - [x] Test failure after max attempts
    - [x] Test exponential backoff timing (verify delays)
    - [x] Test non-retryable error (ValueError) - should not retry
    - [x] Test custom max_attempts and initial_delay
  - [x] Test `handle_network_error()`:
    - [x] Test with ConnectionError (retryable)
    - [x] Test with TimeoutError (retryable)
    - [x] Test error dictionary structure
    - [x] Test logging
  - [x] Test `handle_database_error()`:
    - [x] Test with DatabaseError (connection failure - retryable)
    - [x] Test with DatabaseError (query error - may not be retryable)
    - [x] Test error dictionary structure
  - [x] Test `handle_api_error()`:
    - [x] Test with HTTPError 429 (rate limit - retryable)
    - [x] Test with HTTPError 500 (server error - retryable)
    - [x] Test with HTTPError 404 (client error - not retryable)
    - [x] Test status code extraction
    - [x] Test error dictionary structure

- [x] Task 7: Verify integration with existing code (AC: #9)
  - [x] Verify functions can be imported: `from src.utils.error_handler import retry_with_backoff, handle_network_error, handle_database_error, handle_api_error`
  - [x] Verify compatibility with existing exception hierarchy (`src.utils.errors`)
  - [x] Verify structured logging works with existing logging infrastructure
  - [x] Run full test suite to ensure no regressions

## Dev Notes

### Learnings from Previous Story

**From Story 1-11-data-normalizers-price-conversion (Status: done)**

- **Pattern Established**: Error handling uses `TypeError` for invalid types and `ValueError` for invalid values - follow this pattern for error handlers
- **Module Structure**: Utilities are added to existing modules (e.g., `normalizers.py`) or new utility modules in `src/utils/` - create new `error_handler.py` module
- **Testing Approach**: Comprehensive test suites with 30+ tests covering all acceptance criteria - create similar comprehensive test suite
- **Docstring Format**: Comprehensive docstrings with purpose, parameters, return type, exceptions, and examples - follow same format
- **Type Hints**: Use `Union`, `Optional`, `Callable`, `Dict`, `Any` from `typing` module - use proper type hints throughout
- **Logging**: Module-level logger exists in utilities (`_logger = get_logger(__name__)`) - use same pattern
- **Error Messages**: Include parameter names and expected types/values in error messages - follow same pattern for error handler messages

[Source: docs/sprint-artifacts/1-11-data-normalizers-price-conversion.md#Dev-Agent-Record]

### Relevant Architecture Patterns and Constraints

- **Error Handling Strategy**: Custom exception hierarchy exists in `src/utils/errors.py` (ScrapingError, AdapterError, DatabaseError) - error handlers should work with these exceptions
- **Logging Infrastructure**: Structured JSON logging with context fields (roaster_id, product_id, run_id) - error handlers should use this logging infrastructure
- **Retry Logic**: Adapters (shopify.py, woocommerce.py) already have inline retry logic with exponential backoff - this story centralizes that logic for reuse
- **Synchronous vs Async**: Current implementation is synchronous (uses `requests` library) - use `time.sleep()` not `asyncio.sleep()` for delays
- **Error Dictionary Pattern**: Error handlers return dictionaries instead of raising exceptions - allows callers to decide handling strategy

[Source: docs/architecture.md#Decision-Summary]

### Source Tree Components to Touch

- **New File**: `src/utils/error_handler.py` - Create new error handler module
- **New File**: `tests/unit/test_error_handler.py` - Create comprehensive test suite
- **Existing Files**: 
  - `src/utils/errors.py` - Import existing exceptions (DatabaseError, AdapterError, ScrapingError)
  - `src/utils/logging.py` - Import `get_logger` for structured logging
  - `src/adapters/shopify.py` - Future refactoring opportunity to use centralized retry logic (out of scope for this story)
  - `src/adapters/woocommerce.py` - Future refactoring opportunity to use centralized retry logic (out of scope for this story)

### Testing Standards Summary

- **Test Framework**: pytest (already in use)
- **Test Coverage**: Comprehensive coverage of all acceptance criteria
- **Test Structure**: 
  - Test successful cases
  - Test retry scenarios
  - Test error handling
  - Test edge cases (zero attempts, negative delays, etc.)
  - Test integration with existing exceptions
- **Test Location**: `tests/unit/test_error_handler.py`
- **Test Naming**: Descriptive test names following pytest conventions
- **Mocking**: Use `unittest.mock` or `pytest-mock` for testing retry logic and delays

### Project Structure Notes

- **Alignment**: Follows existing `src/utils/` module structure (errors.py, logging.py)
- **Naming**: Consistent with existing naming conventions (`error_handler.py` matches `errors.py`, `logging.py`)
- **Imports**: Use absolute imports: `from src.utils.errors import DatabaseError`
- **Type Hints**: Use `typing` module for type hints (Callable, Dict, Any, Optional)
- **No Conflicts**: New module, no conflicts with existing code

### References

- **Epic Story**: [Source: docs/epics.md#Story-1.12]
- **Tech Spec**: [Source: docs/sprint-artifacts/tech-spec-epic-1.md]
- **Architecture**: [Source: docs/architecture.md#Decision-Summary]
- **Existing Exceptions**: [Source: src/utils/errors.py]
- **Logging Infrastructure**: [Source: src/utils/logging.py]
- **Previous Story Pattern**: [Source: docs/sprint-artifacts/1-11-data-normalizers-price-conversion.md]
- **Adapter Retry Logic**: [Source: src/adapters/shopify.py#Retry-configuration, src/adapters/woocommerce.py#Retry-configuration]

## Dev Agent Record

### Context Reference

- docs/sprint-artifacts/1-12-error-handling-utilities.context.xml

### Agent Model Used

Auto (Cursor AI Agent)

### Debug Log References

N/A - No debug issues encountered during implementation.

### Completion Notes List

1. **Implementation Complete**: All four functions implemented with comprehensive docstrings, type hints, and error handling.
2. **Test Coverage**: Created comprehensive test suite with 38 tests covering all acceptance criteria - all tests passing.
3. **Integration Verified**: Functions can be imported successfully and work with existing exception hierarchy and logging infrastructure.
4. **Patterns Followed**: Followed patterns from Story 1-11 (normalizers) for docstrings, type hints, logging, and error handling.
5. **Exponential Backoff**: Implemented correctly with formula `delay = initial_delay * (2 ** (attempt - 1))` using `time.sleep()`.
6. **Error Dictionary Pattern**: All error handlers return dictionaries (not raise exceptions) allowing callers to decide handling strategy.
7. **Retryability Logic**: Implemented helper function `_is_retryable_error()` to determine if errors are transient (retryable) or permanent (not retryable).
8. **Structured Logging**: All error handlers use structured JSON logging with context fields as required.

### File List

**Created Files:**
- `src/utils/error_handler.py` - Error handling utilities module (4 functions + 1 helper)
- `tests/unit/test_error_handler.py` - Comprehensive test suite (38 tests)

**Modified Files:**
- `docs/sprint-artifacts/1-12-error-handling-utilities.md` - Updated task checkboxes and Dev Agent Record

**Files Referenced (No Changes):**
- `src/utils/errors.py` - Existing exception hierarchy (ScrapingError, AdapterError, DatabaseError)
- `src/utils/logging.py` - Existing logging infrastructure (get_logger, JSONFormatter, ContextAdapter)
- `src/adapters/shopify.py` - Reference for existing retry patterns (future refactoring opportunity)
- `src/adapters/woocommerce.py` - Reference for existing retry patterns (future refactoring opportunity)

