# Story 1.11: Data Normalizers - Price Conversion

Status: done

## Story

As a **data team member**,  
I want **prices to be normalized to INR consistently**,  
So that **price comparisons are accurate**.

## Acceptance Criteria

1. **AC1:** Given product price data from platform APIs, when I normalize the price, then `src/extractors/normalizers.py` contains:
   - Function `normalize_price(price_value: Union[str, int, float], platform: str) -> float` that converts price to INR (float)
   - Handles Shopify: prices are strings like `"599.00"`, convert to float using `float(price_value)`
   - Handles WooCommerce: prices are in paise (integer), divide by 100 to get INR using `float(price_value) / 100.0`
   - Platform parameter: `"shopify"` or `"woocommerce"` (case-sensitive)
   - Returns float (INR)
   - Raises `ValueError` if `price_value` is negative
   - Raises `ValueError` if `platform` is not `"shopify"` or `"woocommerce"`
   - Handles compare-at-price: same normalization logic applies
   - Handles zero prices: zero is valid (returns `0.0`)
   - Handles very large prices: no upper limit validation (handles as-is)

2. **AC2:** Function `detect_sale_price(price: float, compare_at_price: Optional[float]) -> bool`:
   - Returns `True` if `compare_at_price` exists and `compare_at_price > price`
   - Returns `False` if `compare_at_price` is `None`
   - Returns `False` if `compare_at_price <= price` (not on sale)
   - Handles edge cases: `compare_at_price == price` returns `False` (not on sale)

3. **AC3:** Function handles input type validation:
   - Accepts `price_value` as `Union[str, int, float]`
   - For Shopify: handles string inputs like `"599.00"`, `"1299.50"`, `"0.00"`
   - For WooCommerce: handles integer inputs like `59900` (paise), `129950` (paise), `0` (paise)
   - Raises `TypeError` if `price_value` is not str, int, or float
   - Raises `TypeError` if `platform` is not str
   - Error messages include parameter name and expected type

4. **AC4:** Function has proper type hints:
   - Signature: `normalize_price(price_value: Union[str, int, float], platform: str) -> float`
   - Signature: `detect_sale_price(price: float, compare_at_price: Optional[float]) -> bool`
   - Import `Union` and `Optional` from `typing` module
   - Type hints are correct and complete

5. **AC5:** Function can be imported: `from src.extractors.normalizers import normalize_price, detect_sale_price`

6. **AC6:** Function handles decimal precision correctly:
   - Returns float with appropriate decimal precision (2 decimal places for INR)
   - WooCommerce paise conversion is accurate: `59900` paise → `599.00` INR
   - Shopify string conversion is accurate: `"599.00"` → `599.0` float
   - Handles decimal values correctly: `"599.50"` → `599.5` float

7. **AC7:** Function handles edge cases gracefully:
   - Zero prices: `0`, `"0.00"`, `0.0` → returns `0.0` (valid)
   - Very large prices: no upper limit (handles as-is)
   - Negative prices: raises `ValueError` with clear message
   - Invalid platform: raises `ValueError` with clear message including valid platforms
   - Invalid string format (Shopify): raises `ValueError` if string cannot be converted to float

8. **AC8:** Function has comprehensive docstring:
   - Explains purpose: converts platform-specific prices to INR
   - Documents parameters: `price_value` (Union[str, int, float]), `platform` (str)
   - Documents return type: float (INR)
   - Documents exceptions: `TypeError`, `ValueError`
   - Includes examples for both platforms
   - Documents `detect_sale_price` function: purpose, parameters, return type, examples

9. **AC9:** Function uses existing logging infrastructure:
   - Uses `get_logger(__name__)` from `src.utils.logging`
   - Module-level logger exists: `_logger = get_logger(__name__)` (already exists)
   - Logs warnings for edge cases if needed (optional, not required for this story)

## Tasks / Subtasks

- [x] Task 1: Create price normalization function structure (AC: #3, #4, #5)
  - [x] Verify `src/extractors/normalizers.py` exists (already exists from Story 1.9)
  - [x] Import `Union` and `Optional` from `typing` module (add to existing imports)
  - [x] Verify module-level logger exists: `_logger = get_logger(__name__)` (already exists)

- [x] Task 2: Implement `normalize_price()` function (AC: #1, #2, #3, #6, #7, #8)
  - [x] Define function signature: `def normalize_price(price_value: Union[str, int, float], platform: str) -> float:`
  - [x] Add function docstring explaining purpose, parameters, return type, exceptions, examples
  - [x] Validate input types:
    - [x] Validate `price_value` is str, int, or float (raises `TypeError` if not)
    - [x] Validate `platform` is str (raises `TypeError` if not)
  - [x] Validate platform value:
    - [x] Check `platform` is `"shopify"` or `"woocommerce"` (case-sensitive)
    - [x] Raise `ValueError` if platform not recognized with message including valid platforms
  - [x] Convert price to float:
    - [x] For Shopify: use `float(price_value)` (handles string like `"599.00"`)
    - [x] For WooCommerce: use `float(price_value) / 100.0` (converts paise to INR)
  - [x] Validate price value:
    - [x] Check if converted price is negative (raises `ValueError` if negative)
    - [x] Allow zero prices (returns `0.0`)
    - [x] Allow very large prices (no upper limit)
  - [x] Handle string conversion errors:
    - [x] Catch `ValueError` from `float()` conversion for invalid strings
    - [x] Raise `ValueError` with clear message if string cannot be converted
  - [x] Return float (INR)

- [x] Task 3: Implement `detect_sale_price()` function (AC: #2, #4, #5, #8)
  - [x] Define function signature: `def detect_sale_price(price: float, compare_at_price: Optional[float]) -> bool:`
  - [x] Add function docstring explaining purpose, parameters, return type, examples
  - [x] Handle `None` compare_at_price:
    - [x] Return `False` if `compare_at_price` is `None`
  - [x] Compare prices:
    - [x] Return `True` if `compare_at_price > price` (product is on sale)
    - [x] Return `False` if `compare_at_price <= price` (not on sale)
  - [x] Handle edge case: `compare_at_price == price` returns `False` (not on sale)

- [x] Task 4: Test with sample data (AC: #6, #7)
  - [x] Test Shopify prices from `samples/shopify/bluetokaicoffee-shopify.json`:
    - [x] Test string price: `"5799.00"` → `5799.0`
    - [x] Test zero price: `"0.00"` → `0.0`
    - [x] Test decimal price: `"599.50"` → `599.5`
  - [x] Test WooCommerce prices from `samples/woocommerce/bababeans-woocommerce.json`:
    - [x] Test paise price: `29000` → `290.0` (290.00 INR)
    - [x] Test zero paise: `0` → `0.0`
    - [x] Test large paise: `59900` → `599.0` (599.00 INR)
  - [x] Test `detect_sale_price()`:
    - [x] Test sale price: `price=599.0, compare_at_price=799.0` → `True`
    - [x] Test not on sale: `price=599.0, compare_at_price=599.0` → `False`
    - [x] Test None compare_at_price: `price=599.0, compare_at_price=None` → `False`

- [x] Task 5: Error handling and validation (AC: #3, #7)
  - [x] Test TypeError for invalid `price_value` type:
    - [x] Test with list: raises `TypeError`
    - [x] Test with dict: raises `TypeError`
  - [x] Test TypeError for invalid `platform` type:
    - [x] Test with int: raises `TypeError`
    - [x] Test with None: raises `TypeError`
  - [x] Test ValueError for negative price:
    - [x] Test `-100` with Shopify: raises `ValueError`
    - [x] Test `"-100.00"` with Shopify: raises `ValueError`
    - [x] Test `-10000` with WooCommerce: raises `ValueError`
  - [x] Test ValueError for invalid platform:
    - [x] Test `"shopifyx"`: raises `ValueError` with message
    - [x] Test `"WooCommerce"`: raises `ValueError` (case-sensitive)
    - [x] Test `"amazon"`: raises `ValueError` with message including valid platforms
  - [x] Test ValueError for invalid string format (Shopify):
    - [x] Test `"abc"`: raises `ValueError`
    - [x] Test `"599.00.00"`: raises `ValueError`

- [x] Task 6: Verify integration (AC: #5)
  - [x] Verify function can be imported: `from src.extractors.normalizers import normalize_price, detect_sale_price`
  - [x] Verify function works with existing normalizers module structure
  - [x] Verify no circular imports or dependency issues

## Technical Notes

- **Shopify Price Format:** Prices are strings like `"599.00"`, `"1299.50"`, `"0.00"`. Use `float()` conversion directly.
- **WooCommerce Price Format:** Prices are integers in paise (smallest currency unit). Divide by 100 to get INR (e.g., `59900` paise = `599.00` INR).
- **Platform Parameter:** Must be exactly `"shopify"` or `"woocommerce"` (case-sensitive). No case-insensitive matching.
- **Decimal Precision:** Returns float with appropriate precision. INR typically uses 2 decimal places, but float representation may vary.
- **Zero Prices:** Zero is a valid price (e.g., free products, gift items). Do not raise error for zero.
- **Negative Prices:** Not valid. Raise `ValueError` with clear message.
- **Compare-at-Price:** Uses same normalization logic as regular price. Both should be normalized before comparison.
- **Sale Detection:** Simple comparison: if `compare_at_price > price`, product is on sale. Edge case: `compare_at_price == price` is not a sale.
- **Testing:** Use sample data from `samples/shopify/` and `samples/woocommerce/` directories to verify conversion accuracy.
- **Error Messages:** Include parameter name and expected type/value in error messages for better debugging.

## Prerequisites

- Story 1.1: Project Setup & Infrastructure (for module structure)
- Story 1.9: Data Normalizers - Weight Conversion (for normalizers module structure)

## Related Stories

- Story 1.9: Data Normalizers - Weight Conversion (similar structure)
- Story 1.10: Data Normalizers - Grind Mapping (similar structure)
- Story 4.1: Variant Data Extraction & Normalization (will use `normalize_price()`)

## References

- Sample Shopify data: `samples/shopify/bluetokaicoffee-shopify.json`
- Sample WooCommerce data: `samples/woocommerce/bababeans-woocommerce.json`
- Existing normalizers: `src/extractors/normalizers.py`
- Architecture document: `docs/architecture.md` (section on data normalization)

## Dev Agent Record

### Context Reference

- `docs/sprint-artifacts/1-11-data-normalizers-price-conversion.context.xml` - Story context XML with full implementation details, acceptance criteria, code references, and test specifications

### Debug Log

**Implementation Plan:**
1. Verified existing normalizers.py module structure and imports
2. Added `normalize_price()` function following same patterns as `normalize_weight()` and `normalize_grind()`
3. Added `detect_sale_price()` function for sale detection logic
4. Created comprehensive test suite with 38 tests covering all acceptance criteria
5. Validated all tests pass and no regressions introduced

**Implementation Approach:**
- Followed existing normalization patterns from Stories 1.9 and 1.10
- Used consistent error handling (TypeError for types, ValueError for values)
- Maintained same docstring format and structure
- Leveraged existing module-level logger (no additional logging needed for this story)
- Implemented platform-specific conversion logic: Shopify uses direct float conversion, WooCommerce divides paise by 100

### Completion Notes

**Summary:**
Successfully implemented `normalize_price()` and `detect_sale_price()` functions in `src/extractors/normalizers.py`. All acceptance criteria met with comprehensive test coverage (38 tests, all passing).

**Key Changes:**
- Added `normalize_price()` function: Converts platform-specific prices (Shopify strings, WooCommerce paise) to INR float
- Added `detect_sale_price()` function: Detects if product is on sale by comparing price and compare_at_price
- Created comprehensive test suite: `tests/unit/test_normalizers_price.py` with 38 tests covering all ACs
- All tests pass: 38/38 new tests passing, 242/242 total tests passing (no regressions)

**Technical Details:**
- Shopify: Handles string prices like "599.00" using `float(price_value)`
- WooCommerce: Handles paise integers like 59900 using `float(price_value) / 100.0`
- Platform validation: Case-sensitive check for "shopify" or "woocommerce"
- Error handling: TypeError for invalid types, ValueError for invalid values (negative prices, invalid platform, invalid string format)
- Edge cases: Zero prices are valid, very large prices have no upper limit, compare_at_price == price is not a sale

**Files Modified:**
- `src/extractors/normalizers.py`: Added two new functions (lines 333-436)
- `tests/unit/test_normalizers_price.py`: Created new test file with 38 comprehensive tests

**Validation:**
- All 38 new tests passing
- Full regression suite: 242/242 tests passing (no regressions)
- Linting: No errors
- Imports verified: Functions can be imported from module

## File List

- `src/extractors/normalizers.py` - Added `normalize_price()` and `detect_sale_price()` functions
- `tests/unit/test_normalizers_price.py` - Created comprehensive test suite (38 tests)

## Change Log

- **2024-12-19**: Implemented price normalization functions
  - Added `normalize_price()` function for platform-specific price conversion to INR
  - Added `detect_sale_price()` function for sale detection logic
  - Created comprehensive test suite with 38 tests covering all acceptance criteria
  - All tests passing, no regressions introduced
- **2024-12-19**: Senior Developer Review notes appended

## Senior Developer Review (AI)

**Reviewer:** GT  
**Date:** 2024-12-19  
**Outcome:** Approve

### Summary

The implementation of price normalization functions is **excellent** and fully meets all acceptance criteria. The code follows established patterns from previous normalization stories, includes comprehensive error handling, and has thorough test coverage (38 tests, all passing). No issues found that would block approval.

### Key Findings

**No blocking issues found.** The implementation is production-ready.

#### HIGH Severity Issues
None

#### MEDIUM Severity Issues
None

#### LOW Severity Issues
None

### Acceptance Criteria Coverage

| AC# | Description | Status | Evidence |
|-----|-------------|--------|----------|
| AC1 | `normalize_price()` function with platform-specific conversion | IMPLEMENTED | `src/extractors/normalizers.py:333-403` |
| AC2 | `detect_sale_price()` function with sale detection logic | IMPLEMENTED | `src/extractors/normalizers.py:406-436` |
| AC3 | Input type validation (TypeError for invalid types) | IMPLEMENTED | `src/extractors/normalizers.py:364-370` |
| AC4 | Proper type hints (Union, Optional) | IMPLEMENTED | `src/extractors/normalizers.py:8,333,406` |
| AC5 | Functions can be imported | IMPLEMENTED | `tests/unit/test_normalizers_price.py:8,16` |
| AC6 | Decimal precision handling | IMPLEMENTED | `src/extractors/normalizers.py:382,385` |
| AC7 | Edge cases (zero, large, negative, invalid platform/format) | IMPLEMENTED | `src/extractors/normalizers.py:398-399,373-376,391-395` |
| AC8 | Comprehensive docstrings with examples | IMPLEMENTED | `src/extractors/normalizers.py:334-362,407-429` |
| AC9 | Uses existing logging infrastructure | IMPLEMENTED | `src/extractors/normalizers.py:13` (module-level logger exists) |

**Summary:** 9 of 9 acceptance criteria fully implemented

### Task Completion Validation

| Task | Marked As | Verified As | Evidence |
|------|----------|-------------|----------|
| Task 1: Create price normalization function structure | Complete | VERIFIED COMPLETE | `src/extractors/normalizers.py:8,13` |
| Task 2: Implement `normalize_price()` function | Complete | VERIFIED COMPLETE | `src/extractors/normalizers.py:333-403` |
| Task 3: Implement `detect_sale_price()` function | Complete | VERIFIED COMPLETE | `src/extractors/normalizers.py:406-436` |
| Task 4: Test with sample data | Complete | VERIFIED COMPLETE | `tests/unit/test_normalizers_price.py:262-274` |
| Task 5: Error handling and validation | Complete | VERIFIED COMPLETE | `tests/unit/test_normalizers_price.py:95-196` |
| Task 6: Verify integration | Complete | VERIFIED COMPLETE | `tests/unit/test_normalizers_price.py:11-28` |

**Summary:** 6 of 6 completed tasks verified, 0 questionable, 0 falsely marked complete

### Test Coverage and Gaps

**Test Coverage:** Excellent
- **38 tests** covering all acceptance criteria
- All tests passing: `pytest tests/unit/test_normalizers_price.py` → 38/38 passed
- Test categories:
  - Import tests (2 tests)
  - Shopify price normalization (6 tests)
  - WooCommerce price normalization (5 tests)
  - Type validation (6 tests)
  - Value validation (7 tests)
  - Edge cases (4 tests)
  - Sale detection (5 tests)
  - Sample data tests (2 tests)

**Test Quality:** High
- Tests use descriptive names and docstrings
- Tests cover all edge cases mentioned in ACs
- Tests verify error messages include parameter names
- Tests use pytest.raises for exception testing
- No flakiness observed

**Gaps:** None identified

### Architectural Alignment

**Tech-Spec Compliance:** ✅ Fully compliant
- Functions follow same patterns as `normalize_weight()` and `normalize_grind()`
- Consistent error handling (TypeError for types, ValueError for values)
- Consistent docstring format
- Uses existing module structure

**Architecture Violations:** None

**Code Consistency:**
- Follows existing normalization patterns from Stories 1.9 and 1.10
- Uses same error handling approach
- Maintains same docstring structure
- Leverages existing module-level logger (though not actively used, which is acceptable per AC9)

### Security Notes

**Security Findings:** None
- No injection risks (input validation present)
- No secret management concerns
- No unsafe defaults
- Error messages are informative but don't leak sensitive information

### Best-Practices and References

**Python Best Practices:**
- ✅ Type hints used throughout (`Union`, `Optional`)
- ✅ Comprehensive docstrings with examples
- ✅ Clear error messages with parameter names
- ✅ Consistent with existing codebase patterns
- ✅ No linting errors

**References:**
- Python typing module: https://docs.python.org/3/library/typing.html
- Pytest documentation: https://docs.pytest.org/
- Follows patterns from `normalize_weight()` and `normalize_grind()` in same module

### Action Items

**Code Changes Required:**
None - all acceptance criteria met, all tasks verified complete.

**Advisory Notes:**
- Note: Implementation is production-ready and follows all established patterns
- Note: Consider adding integration tests in future stories when these functions are used in variant data extraction (Story 4.1)

