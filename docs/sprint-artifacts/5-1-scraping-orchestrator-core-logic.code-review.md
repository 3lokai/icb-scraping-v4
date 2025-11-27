# Code Review: Story 5.1 - Scraping Orchestrator - Core Logic

**Review Date:** 2025-01-22  
**Reviewer:** Dev Agent (Senior Developer)  
**Story Status:** in-progress  
**Epic:** 5  
**Story ID:** 1

---

## Executive Summary

**Overall Assessment:** ⚠️ **APPROVED WITH RECOMMENDATIONS - Minor Issues to Address**

The implementation of `ScrapingOrchestrator` is well-structured and follows the established patterns from previous epics. The code demonstrates good error handling, comprehensive workflow orchestration, and proper separation of concerns. Most acceptance criteria have been met, but there are a few minor issues and improvements recommended before marking the story as complete.

**Implementation Status:**
- ✅ Core workflow orchestration implemented
- ✅ All run types supported (full_cadence, price_cadence, single_roaster, manual)
- ✅ Error handling and statistics tracking implemented
- ✅ Comprehensive test coverage (912 lines of tests)
- ⚠️ Minor issues identified (see below)
- ⚠️ Some edge cases need attention

**Recommendation:** Address the identified issues, then mark story as complete.

---

## Acceptance Criteria Review

### AC1: ScrapingOrchestrator Class and run_scrape Method ✅

**Status:** PASSED

**Findings:**
- ✅ `ScrapingOrchestrator` class exists in `src/orchestrator/scraping_orchestrator.py`
- ✅ `async def run_scrape(source_id: str, run_type: str) -> Dict` method signature matches specification
- ✅ Step 1: Start Run - calls `start_scrape_run()`, validates `run_id`, logs run start
- ✅ Step 2: Get Product Source - queries `product_sources` table, validates required fields
- ✅ Step 3: Discover Products - instantiates correct adapter, calls `discover_products()`
- ✅ Step 4: Product processing loop implemented (delegated to `_process_product()`)
- ✅ Step 5: Finish Run - calls `finish_scrape_run()`, builds stats, determines status
- ✅ Returns run summary dictionary with `run_id`, `status`, `stats`
- ✅ Uses structured logging with `get_logger(__name__)`

**Code Quality:**
```61:116:src/orchestrator/scraping_orchestrator.py
async def run_scrape(self, source_id: str, run_type: str) -> Dict:
    """Run a complete scraping workflow for a product source.
    
    **Workflow Steps:**
    1. Start run: Create run record via RPC
    2. Get product source: Query product_sources table
    3. Discover products: Use adapter to discover products
    4. For each product:
       a. Classify as coffee/non-coffee (before HTML fetching)
       b. If non-coffee: Store classification, skip processing
       c. If coffee (full cadence): Full processing workflow
       d. If price-only run: Only update prices
    5. Finish run: Update run record with stats and status
```

The docstring is comprehensive and clearly documents the workflow.

**Minor Issues:**
- Line 158: Run type validation happens AFTER run start. Should validate before starting run to avoid creating run records for invalid run types. **RECOMMENDATION:** Move validation to beginning of method.

---

### AC2: Error Handling ✅

**Status:** PASSED

**Findings:**
- ✅ Errors at any step are caught and logged with context
- ✅ Errors don't stop processing of other products (continue with next product)
- ✅ Error counter is incremented in stats
- ✅ Critical errors (database connection failure) set status to `"fail"`
- ✅ Non-critical errors (single product processing failure) set status to `"partial"`
- ✅ Error logs include context: `product_id`, `step`, `run_id`, `error`

**Code Quality:**
```277:301:src/orchestrator/scraping_orchestrator.py
# Step 4: Process each product
for product in products:
    try:
        await self._process_product(
            product=product,
            roaster_id=roaster_id,
            run_id=run_id,
            run_type=run_type,
            platform=platform,
            stats=stats,
        )
    except Exception as e:
        # Log error but continue with next product
        stats["errors"] += 1
        _logger.error(
            "Product processing failed",
            extra={
                "product_id": getattr(product, "platform_product_id", "unknown"),
                "run_id": run_id,
                "error": str(e),
                "error_type": type(e).__name__,
            },
            exc_info=True
        )
        # Continue with next product (don't stop processing)
```

Error handling is robust and follows the specification. Errors are logged with full context and processing continues.

**Minor Issues:**
- None identified

---

### AC3: Statistics Tracking ✅

**Status:** PASSED

**Findings:**
- ✅ Tracks `products_found`: Total products discovered from API
- ✅ Tracks `coffee_products`: Products classified as coffee and processed
- ✅ Tracks `non_coffee_filtered`: Products filtered out as non-coffee
- ✅ Tracks `price_updates`: Price updates for price-only runs
- ✅ Tracks `errors`: Number of errors encountered during processing
- ✅ Statistics are accumulated throughout the run
- ✅ Statistics are included in run summary and logged

**Code Quality:**
```117:124:src/orchestrator/scraping_orchestrator.py
# Initialize statistics
stats = {
    "products_found": 0,
    "coffee_products": 0,
    "non_coffee_filtered": 0,
    "price_updates": 0,
    "errors": 0,
}
```

Statistics tracking is comprehensive and follows the specification.

**Minor Issues:**
- None identified

---

### AC4: Run Type Handling ✅

**Status:** PASSED (with note)

**Findings:**
- ✅ `"full_cadence"`: Full processing (classification, HTML fetching, LLM extraction, data storage, images)
- ✅ `"price_cadence"`: Price-only processing (skip HTML, classification, LLM, images; only update prices)
- ✅ `"single_roaster"`: Full processing for single roaster (same as full_cadence)
- ✅ `"manual"`: Full processing triggered manually (same as full_cadence)
- ✅ Run type is validated (raises ValueError if invalid)
- ✅ Run type is logged at run start
- ✅ Run type affects which steps are executed (price_cadence skips expensive operations)

**Code Quality:**
```388:392:src/orchestrator/scraping_orchestrator.py
# Step 4a: Classification (only for non-price-only runs)
if run_type == "price_cadence":
    # Price-only run: Skip classification, process prices directly
    await self._process_price_only(product, roaster_id, run_id, stats)
    return
```

Run type handling is correct. Price-only runs skip expensive operations as specified.

**Minor Issues:**
- Line 158: Run type validation should happen before run start (see AC1 issue)

---

### AC5: Product Source Query ✅

**Status:** PASSED

**Findings:**
- ✅ Queries `product_sources` table using `source_id`
- ✅ Gets required fields: `roaster_id`, `base_url`, `products_endpoint`, `platform`
- ✅ Validates `platform` is one of: `"shopify"`, `"woocommerce"` (raises ValueError if invalid)
- ✅ Handles missing product source: Raises ValueError with context
- ✅ Logs product source retrieval with all fields

**Code Quality:**
```164:222:src/orchestrator/scraping_orchestrator.py
# Step 2: Get product source
try:
    supabase = get_client()
    response = (
        supabase.table("product_sources")
        .select("roaster_id, base_url, products_endpoint, platform")
        .eq("id", source_id)
        .execute()
    )
    
    if not response.data or len(response.data) == 0:
        error_msg = f"Product source not found for source_id: {source_id}"
        _logger.error(error_msg, extra={"source_id": source_id})
        raise ValueError(error_msg)
    
    product_source = response.data[0]
    roaster_id = product_source.get("roaster_id")
    base_url = product_source.get("base_url")
    products_endpoint = product_source.get("products_endpoint")
    platform = product_source.get("platform")
    
    # Validate required fields
    required_fields = {
        "roaster_id": roaster_id,
        "base_url": base_url,
        "products_endpoint": products_endpoint,
        "platform": platform,
    }
    
    missing_fields = [
        field for field, value in required_fields.items() if not value
    ]
    
    if missing_fields:
        error_msg = f"Missing required fields in product source: {missing_fields}"
        _logger.error(
            error_msg,
            extra={"source_id": source_id, "missing_fields": missing_fields}
        )
        raise ValueError(error_msg)
    
    # Validate platform
    if platform not in VALID_PLATFORMS:
        error_msg = f"Invalid platform: {platform}. Must be one of: {VALID_PLATFORMS}"
        _logger.error(
            error_msg,
            extra={"source_id": source_id, "platform": platform}
        )
        raise ValueError(error_msg)
```

Product source query and validation is comprehensive.

**Minor Issues:**
- None identified

---

### AC6: Adapter Usage ✅

**Status:** PASSED

**Findings:**
- ✅ Instantiates correct adapter based on `platform` field:
  - `"shopify"` → `ShopifyAdapter()` from `src.adapters.shopify`
  - `"woocommerce"` → `WooCommerceAdapter()` from `src.adapters.woocommerce`
- ✅ Calls `adapter.discover_products(base_url, products_endpoint)`
- ✅ Handles adapter errors: Logs error, sets status to `"fail"`, returns early
- ✅ Returns list of `Product` dataclass instances
- ✅ Logs product discovery with count

**Code Quality:**
```231:275:src/orchestrator/scraping_orchestrator.py
# Step 3: Discover products
try:
    # Instantiate adapter based on platform
    if platform == "shopify":
        adapter = ShopifyAdapter()
    elif platform == "woocommerce":
        adapter = WooCommerceAdapter()
    else:
        # This should never happen due to validation above, but include for safety
        error_msg = f"Unsupported platform: {platform}"
        _logger.error(error_msg, extra={"source_id": source_id, "platform": platform})
        raise ValueError(error_msg)
    
    # Discover products
    products = adapter.discover_products(base_url, products_endpoint)
    
    if not isinstance(products, list):
        error_msg = f"Adapter.discover_products returned non-list: {type(products)}"
        _logger.error(error_msg, extra={"source_id": source_id, "platform": platform})
        raise ValueError(error_msg)
    
    stats["products_found"] = len(products)
    
    _logger.info(
        "Products discovered",
        extra={
            "products_found": len(products),
            "source_id": source_id,
            "platform": platform,
        }
    )
except ValueError:
    # Re-raise ValueError as-is
    raise
except Exception as e:
    error_msg = f"Failed to discover products: {str(e)}"
    _logger.error(
        error_msg,
        extra={"source_id": source_id, "platform": platform},
        exc_info=True
    )
    # Adapter errors are critical - set status to fail and return early
    status = "fail"
    stats["errors"] += 1
    raise DatabaseError(error_msg) from e
```

Adapter instantiation and error handling is correct.

**Minor Issues:**
- None identified

---

### AC7: Workflow Sequence Coordination ✅

**Status:** PASSED (with note)

**Findings:**
- ✅ Follows workflow sequence from Architecture document:
  1. Classification (Story 2.3) - BEFORE HTML fetching ✅
  2. HTML fetching (Story 2.1) - only for coffee products ✅
  3. Artifact storage (Story 2.2) ✅
  4. Availability verification (Story 2.4) ✅
  5. LLM extraction (Stories 3.1, 3.2, 3.3) ✅
  6. Variant normalization (Story 4.1) ✅
  7. Coffee record creation (Story 4.2) ✅
  8. Variant record creation (Story 4.3) ✅
  9. Price history storage (Story 4.4) ✅
  10. Image association (Story 4.5) - only for full cadence ✅
  11. Flavor note association (Story 4.6) ✅
- ✅ Each step is executed in sequence
- ✅ Errors at any step are caught and logged (continue with next product)
- ✅ Coffee ID is passed between steps that require it

**Code Quality:**
```490:636:src/orchestrator/scraping_orchestrator.py
# Step 4c: Coffee processing (full cadence)
try:
    # Execute workflow sequence
    # 1. Fetch HTML via Crawl4ai
    html_result = await self.crawl4ai_client.fetch_html(...)
    
    # 2. Store artifact in Supabase Storage
    artifact_id = await self.artifact_storage.store_artifact(...)
    
    # 3. Verify availability
    availability = self.html_verifier.verify_availability(...)
    
    # 4. Extract P0/P1/P2 fields via LLM
    enrichments = {}
    p0_result = await extract_p0_fields_fallback(...)
    p1_result = await extract_p1_fields_fallback(...)
    p2_result = await extract_p2_fields_fallback(...)
    
    # 5. Normalize variant data
    normalized_variants = normalize_variants(variants_data, platform)
    
    # 6. Create coffee record
    coffee_id = await create_coffee_record(...)
    
    # 7. Create variant records with prices
    variant_ids = await create_variant_records_with_prices(...)
    
    # 8. Store price history (already done in create_variant_records_with_prices)
    
    # 9. Associate images (only for full cadence, not price-only)
    if run_type != "price_cadence":
        await associate_images(...)
    
    # 10. Associate flavor notes
    await associate_flavor_notes(...)
```

Workflow sequence is correct and follows the architecture specification.

**Minor Issues:**
- Line 617: Comment says "Store price history (already done in create_variant_records_with_prices)" - this is correct, but the comment could be clearer that this step is intentionally skipped because it's handled in step 7.

---

### AC8: Price-Only Run Handling ✅

**Status:** PASSED (with note)

**Findings:**
- ✅ Skips HTML fetching (no Crawl4ai calls)
- ✅ Skips classification (assumes all products are coffee)
- ✅ Skips LLM extraction (no field extraction)
- ✅ Skips image processing entirely (no ImageKit calls, no image association)
- ✅ Only: Discovers products from API, extracts price data from API response, updates prices for products that still exist
- ✅ Missing products are ignored (not marked discontinued)
- ✅ Updates price history via `insert_price()` for existing products only
- ✅ Logs price-only run processing

**Code Quality:**
```663:811:src/orchestrator/scraping_orchestrator.py
async def _process_price_only(
    self,
    product: Product,
    roaster_id: str,
    run_id: str,
    stats: Dict,
) -> None:
    """Process price-only updates for a product.
    
    Skips HTML fetching, classification, LLM extraction, and image processing.
    Only updates prices for existing products.
    """
    product_id = getattr(product, "platform_product_id", "unknown")
    
    try:
        # Get existing coffee record
        supabase = get_client()
        coffee_response = (
            supabase.table("coffees")
            .select("id")
            .eq("platform_product_id", product_id)
            .eq("roaster_id", roaster_id)
            .execute()
        )
        
        if not coffee_response.data or len(coffee_response.data) == 0:
            # Product doesn't exist - ignore (not marked discontinued)
            _logger.debug(
                "Product not found in database, skipping price update",
                extra={
                    "product_id": product_id,
                    "run_id": run_id,
                }
            )
            return
```

Price-only processing is correctly implemented and skips all expensive operations.

**Minor Issues:**
- Line 696: Uses `_logger.debug()` for missing products. Should use `_logger.info()` or add a counter for "products_not_found" in stats to track how many products were skipped. **RECOMMENDATION:** Consider adding a stat counter for missing products in price-only runs.

---

## Code Quality Review

### Structure and Organization ✅

**Findings:**
- ✅ Well-organized class structure with clear separation of concerns
- ✅ Private methods (`_process_product`, `_process_price_only`) properly encapsulate logic
- ✅ Comprehensive docstrings with workflow descriptions
- ✅ Type hints used throughout
- ✅ Constants defined at module level (`VALID_RUN_TYPES`, `VALID_PLATFORMS`)

**Code Quality:** Excellent

---

### Error Handling ✅

**Findings:**
- ✅ Comprehensive try-except blocks at appropriate levels
- ✅ Errors are logged with full context (product_id, run_id, error message, error type)
- ✅ Processing continues on non-critical errors
- ✅ Critical errors properly escalate (DatabaseError)
- ✅ Error counter tracked in stats

**Code Quality:** Excellent

---

### Logging ✅

**Findings:**
- ✅ Structured JSON logging throughout
- ✅ Context fields included: `source_id`, `run_id`, `roaster_id`, `product_id`, `coffee_id`
- ✅ Appropriate log levels (info, warning, error)
- ✅ Exception info included with `exc_info=True` for errors

**Code Quality:** Excellent

---

### Test Coverage ✅

**Findings:**
- ✅ Comprehensive test suite (912 lines)
- ✅ Tests for all acceptance criteria
- ✅ Tests for error scenarios
- ✅ Tests for all run types
- ✅ Tests for statistics tracking
- ✅ Tests for workflow sequence
- ✅ Proper use of mocking for dependencies

**Code Quality:** Excellent

**Test File:** `tests/unit/test_scraping_orchestrator.py`

---

## Issues and Recommendations

### Critical Issues

**None identified**

---

### Minor Issues

**1. Run Type Validation Timing (AC1, AC4)**
- **Location:** Line 158
- **Issue:** Run type validation happens AFTER run start. This means invalid run types will create run records before failing.
- **Impact:** Low - creates unnecessary run records in database
- **Recommendation:** Move run type validation to the beginning of `run_scrape()` method, before Step 1 (Start Run)
- **Priority:** Medium

**2. Missing Product Tracking in Price-Only Runs (AC8)**
- **Location:** Line 696
- **Issue:** Missing products in price-only runs are logged at debug level but not tracked in stats
- **Impact:** Low - makes it harder to monitor how many products are missing
- **Recommendation:** Consider adding a `products_not_found` counter to stats for price-only runs, or log at info level
- **Priority:** Low

**3. Price History Storage Comment Clarity (AC7)**
- **Location:** Line 617
- **Issue:** Comment about price history storage could be clearer
- **Impact:** Very Low - documentation clarity only
- **Recommendation:** Update comment to: "Price history storage is handled within create_variant_records_with_prices() - no separate step needed"
- **Priority:** Low

---

### Improvements

**1. Classification Error Handling**
- **Location:** Lines 405-417
- **Current:** Classification failures are treated as non-coffee (safe fallback)
- **Suggestion:** Consider logging classification failures as errors and incrementing error counter, since classification is a critical step
- **Priority:** Low

**2. Empty Products List Handling**
- **Location:** Line 278
- **Current:** Empty products list is handled gracefully (loop doesn't execute)
- **Suggestion:** Consider logging an info message when products list is empty to aid debugging
- **Priority:** Low

**3. Status Determination Logic**
- **Location:** Lines 304-312
- **Current:** Status determination is correct but could be more explicit
- **Suggestion:** Consider extracting status determination to a helper method for clarity
- **Priority:** Low

---

## Integration Points Review

### Dependencies ✅

**Findings:**
- ✅ All required imports present
- ✅ RPC functions used correctly (`start_scrape_run`, `finish_scrape_run`, `insert_price`)
- ✅ Adapters used correctly (`ShopifyAdapter`, `WooCommerceAdapter`)
- ✅ Run manager functions used correctly (`create_coffee_record`, `create_variant_records_with_prices`, `associate_images`, `associate_flavor_notes`)
- ✅ LLM extractor functions used correctly (`classify_coffee_product`, `extract_p0_fields_fallback`, `extract_p1_fields_fallback`, `extract_p2_fields_fallback`)
- ✅ Normalizers used correctly (`normalize_variants`)
- ✅ Scrapers used correctly (`Crawl4aiClient`, `HTMLVerifier`)
- ✅ Storage used correctly (`ArtifactStorage`)

**Code Quality:** Excellent

---

### Workflow Sequence Alignment ✅

**Findings:**
- ✅ Workflow sequence matches Architecture document section 5.2
- ✅ Classification happens BEFORE HTML fetching (critical for performance)
- ✅ Non-coffee products are filtered early (before expensive operations)
- ✅ Price-only runs skip all expensive operations
- ✅ Coffee ID is passed correctly between steps

**Code Quality:** Excellent

---

## Test Coverage Review

### Test Suite Overview ✅

**Findings:**
- ✅ Comprehensive test coverage (912 lines)
- ✅ Tests organized by acceptance criteria
- ✅ Proper use of pytest fixtures
- ✅ Proper use of mocking for all dependencies
- ✅ Async test support with `@pytest.mark.asyncio`
- ✅ Tests cover all run types
- ✅ Tests cover error scenarios
- ✅ Tests cover statistics tracking

**Test Classes:**
1. `TestScrapingOrchestratorClassStructure` - AC1
2. `TestRunStartAndProductSourceRetrieval` - AC1, AC5
3. `TestProductDiscovery` - AC1, AC6
4. `TestRunTypeValidation` - AC4
5. `TestProductProcessing` - AC1, AC4, AC7, AC8
6. `TestPriceOnlyProcessing` - AC8
7. `TestErrorHandling` - AC2
8. `TestStatisticsTracking` - AC3
9. `TestRunFinish` - AC1

**Code Quality:** Excellent

---

## Final Recommendations

### Before Marking Story as Complete

1. **Move run type validation** to beginning of `run_scrape()` method (before Step 1)
2. **Consider adding missing product tracking** for price-only runs (optional)
3. **Update price history comment** for clarity (optional)

### Post-Review Actions

1. ✅ All acceptance criteria met
2. ⚠️ Address minor issues (recommended but not blocking)
3. ✅ Test coverage is comprehensive
4. ✅ Code quality is excellent
5. ✅ Integration points are correct

---

## Approval Status

**Status:** ✅ **APPROVED WITH RECOMMENDATIONS**

**Recommendation:** Address the minor issues identified above, then mark story as complete. The implementation is solid and ready for production use after addressing the run type validation timing issue.

**Blockers:** None

**Next Steps:**
1. Move run type validation to beginning of method
2. Test the change
3. Mark story as complete

---

## Review Checklist

- [x] All acceptance criteria reviewed
- [x] Code quality assessed
- [x] Error handling reviewed
- [x] Logging reviewed
- [x] Test coverage reviewed
- [x] Integration points verified
- [x] Workflow sequence verified
- [x] Issues documented
- [x] Recommendations provided
- [x] Approval status determined

---

**Review Completed:** 2025-01-22  
**Reviewer:** Dev Agent (Senior Developer)  
**Story Status After Review:** in-progress → ready-for-review (after addressing minor issues)

