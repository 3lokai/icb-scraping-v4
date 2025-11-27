# Story 4.2: Coffee Record Creation

Status: done

## Story

As a **data team member**,  
I want **coffee records to be created from normalized product data**,  
So that **products are stored in the database**.

## Acceptance Criteria

1. **AC1:** Given normalized product data and classification result are available, when I create a coffee record, then `src/orchestrator/run_manager.py` contains:
   - **Method: `async def create_coffee_record(product: Product, roaster_id: str, classification: Dict, availability: Optional[Dict] = None, enrichments: Dict) -> str`**
   - Prepares coffee data dictionary with required fields:
     - `p_roaster_id`: UUID string (roaster ID)
     - `p_platform_product_id`: String (platform-specific product ID from `product.id`)
     - `p_name`: String (coffee name from `product.name`)
     - `p_slug`: String (URL-friendly slug from `product.slug` or generated from name)
     - `p_description_md`: String (markdown description from `product.description`)
     - `p_direct_buy_url`: String (direct purchase URL from `product.url`)
     - `p_bean_species`: Enum (`arabica`, `robusta`, `liberica`, `excelsa`) - from enrichments P0 fields
     - `p_process`: Enum (`washed`, `natural`, `honey`, `anaerobic`, etc.) - from enrichments P0 fields
     - `p_roast_level`: Enum (`light`, `medium`, `medium-dark`, `dark`) - from enrichments P0 fields
     - `p_process_raw`: String (raw process string from platform or enrichments)
     - `p_roast_level_raw`: String (raw roast level string from platform or enrichments)
     - `p_roast_style_raw`: String (raw roast style string from platform or enrichments)
   - Prepares coffee data dictionary with optional fields (from enrichments):
     - `p_status`: Enum (`active`, `discontinued`, `draft`) - mapped from availability verification
     - `p_is_coffee`: Boolean - from classification result (`classification["is_coffee"]`)
     - `p_tags`: Array of strings - from P1 enrichments
     - `p_region`: String - from P1 enrichments (auto-creates region records via Migration 005)
     - `p_country`: String - from P1 enrichments
     - `p_altitude`: Integer - from P2 enrichments
     - `p_acidity`, `p_body`, `p_sweetness`, `p_bitterness`, `p_aftertaste`, `p_clarity`: Numbers (0-10) - from P2 sensory params
     - `p_crop_year`: Integer - from P2 enrichments
     - `p_source_raw`: JSON - raw product data from platform API
   - Returns `coffee_id` (UUID string)

2. **AC2:** Given classification result is available, when I create a coffee record, then:
   - Sets `p_is_coffee` from `classification["is_coffee"]` in coffee data dictionary
   - Includes `p_is_coffee` parameter in RPC call (no separate UPDATE needed)
   - **Migration 002:** `rpc_upsert_coffee` now supports `p_is_coffee` parameter - use this directly
   - If `p_is_coffee` is `NULL`, defaults to `true` on INSERT, keeps existing value on UPDATE
   - Function only creates records for coffee products (`is_coffee = true`)
   - Logs classification integration: `{"is_coffee": classification["is_coffee"], "product_name": product.name}`

3. **AC3:** Given availability verification result is available, when I create a coffee record, then:
   - Maps availability status to `p_status` field:
     - If `availability` is provided:
       - `availability["status"] == "not_found"` → `p_status = "discontinued"` (product page doesn't exist, product removed)
       - `availability["status"] == "sold_out"` or `"unavailable"` → `p_status = "active"` (product exists but temporarily unavailable)
       - `availability["status"] == "available"` → `p_status = "active"` (product is available)
       - `availability["status"] == "unknown"` → `p_status = "active"` (default to active if uncertain)
     - If `availability` is `None` or not provided: `p_status = "active"` (default)
   - If `p_status` is `NULL`, defaults to `"active"` on INSERT, keeps existing value on UPDATE
   - Includes `p_status` parameter in RPC call
   - Logs availability mapping: `{"availability_status": availability.get("status") if availability else None, "mapped_status": p_status}`

4. **AC4:** Given enrichments from Epic 3 are available, when I create a coffee record, then:
   - Extracts P0 fields from enrichments:
     - `p_bean_species`: From `enrichments.get("bean_species")` or `enrichments.get("species")`
     - `p_process`: From `enrichments.get("process")` or `enrichments.get("processing_method")`
     - `p_roast_level`: From `enrichments.get("roast_level")` or `enrichments.get("roast")`
     - `p_process_raw`: From `enrichments.get("process_raw")` or raw process string
     - `p_roast_level_raw`: From `enrichments.get("roast_level_raw")` or raw roast level string
     - `p_roast_style_raw`: From `enrichments.get("roast_style_raw")` or raw roast style string
   - Extracts P1 fields from enrichments:
     - `p_tags`: Array of strings from `enrichments.get("tags")` or `enrichments.get("flavor_tags")`
     - `p_region`: String from `enrichments.get("region")` (auto-creates region records via Migration 005)
     - `p_country`: String from `enrichments.get("country")`
   - Extracts P2 fields from enrichments:
     - `p_altitude`: Integer from `enrichments.get("altitude")` or `enrichments.get("elevation")`
     - `p_acidity`, `p_body`, `p_sweetness`, `p_bitterness`, `p_aftertaste`, `p_clarity`: Numbers (0-10) from `enrichments.get("sensory_params")` or individual fields
     - `p_crop_year`: Integer from `enrichments.get("crop_year")` or `enrichments.get("harvest_year")`
   - Handles missing enrichments gracefully (log warning, use None for optional fields)
   - Validates enum values before RPC call (bean_species, process, roast_level)

5. **AC5:** Given coffee data dictionary is prepared, when I call RPC function, then:
   - Calls `rpc_upsert_coffee()` from `rpc_calls` module via `rpc_calls.upsert_coffee()`
   - Passes all required and optional parameters from coffee data dictionary
   - Gets `coffee_id` from RPC response
   - Validates `coffee_id` is not None or empty (raises error if invalid)
   - Logs RPC call: `{"coffee_id": coffee_id, "product_name": product.name, "roaster_id": roaster_id, "platform_product_id": product.id}`

6. **AC6:** Given coffee record is created, when I apply enrichments, then:
   - Applies enrichments using `apply_enrichments()` method from Epic 3 Story 3.4
   - Calls `apply_enrichments(coffee_id, artifact_id)` where `artifact_id` is from `product.artifact_id` or `enrichments.get("artifact_id")`
   - Enrichments are stored in `enrichments` table with `applied=False` flag (from Epic 3)
   - `apply_enrichments()` updates `enrichments.applied` flag to `True` after successful application
   - Logs enrichment application: `{"coffee_id": coffee_id, "artifact_id": artifact_id, "enrichments_applied": True}`

7. **AC7:** Given coffee record creation encounters edge cases, when I handle edge cases, then:
   - Missing required fields: Logs warning, uses defaults where possible (empty string for slug if missing, "active" for status if missing)
   - Missing classification: Logs error, defaults `p_is_coffee = True` (assumes coffee if classification missing)
   - Missing enrichments: Logs warning, continues with available data (enrichments are optional)
   - Invalid enum values: Logs warning, uses None for invalid enum values (RPC will handle validation)
   - RPC call failure: Logs error with context, raises exception (don't continue with invalid coffee_id)
   - Enrichment application failure: Logs warning, continues (enrichments can be applied later)
   - Handles all edge cases gracefully (doesn't raise exceptions for missing optional data)

8. **AC8:** Given coffee record creation completes, when I log creation results, then:
   - Logs coffee creation: `{"coffee_id": coffee_id, "product_name": product.name, "is_coffee": classification["is_coffee"], "status": p_status, "availability_status": availability.get("status") if availability else None, "roaster_id": roaster_id, "platform_product_id": product.id}`
   - Uses structured logging with `get_logger(__name__)` from `src.utils.logging`
   - Includes context fields when available (roaster_id, run_id, artifact_id)
   - Logs warnings for missing required fields
   - Logs errors for RPC failures
   - Uses structured JSON logging format

9. **AC9:** Given coffee record creation is requested, when I validate inputs, then:
   - Validates `product` is not None (raises ValueError if None)
   - Validates `roaster_id` is not None or empty (raises ValueError if invalid)
   - Validates `classification` is not None (raises ValueError if None)
   - Validates `classification["is_coffee"]` is boolean (raises ValueError if invalid)
   - Validates `enrichments` is not None (can be empty dict, but not None)
   - Validates required product fields: `product.id`, `product.name` (raises ValueError if missing)
   - Logs validation errors with context

10. **AC10:** Given coffee record creation is requested for non-coffee products, when I check classification, then:
    - Checks `classification["is_coffee"]` before processing
    - If `is_coffee = False`: Logs info message, returns None (doesn't create coffee record)
    - If `is_coffee = True`: Proceeds with coffee record creation
    - Function only creates records for coffee products (`is_coffee = true`)

## Tasks / Subtasks

- [x] Task 1: Create create_coffee_record method structure (AC: #1, #9)
  - [x] Create `async def create_coffee_record(product: Product, roaster_id: str, classification: Dict, availability: Optional[Dict] = None, enrichments: Dict) -> str` method signature
  - [x] Add comprehensive docstring with purpose, parameters, return type, examples
  - [x] Add type hints: `from typing import Dict, Optional, Any`
  - [x] Import required modules: `from src.database.rpc_calls import upsert_coffee`, `from src.extractors.llm_extractor import apply_enrichments`
  - [x] Import logging: `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`
  - [x] Validate inputs: product, roaster_id, classification, enrichments (AC: #9)

- [x] Task 2: Implement coffee data dictionary preparation (AC: #1)
  - [x] Prepare coffee data dictionary with required fields: p_roaster_id, p_platform_product_id, p_name, p_slug, p_description_md, p_direct_buy_url, p_bean_species, p_process, p_roast_level, p_process_raw, p_roast_level_raw, p_roast_style_raw
  - [x] Extract required fields from product dataclass: product.id -> p_platform_product_id, product.name -> p_name, product.handle or generate from name -> p_slug, product.description -> p_description_md, product.url -> p_direct_buy_url
  - [x] Extract P0 fields from enrichments: p_bean_species, p_process, p_roast_level, p_process_raw, p_roast_level_raw, p_roast_style_raw
  - [x] Prepare coffee data dictionary with optional fields: p_status, p_is_coffee, p_tags, p_region, p_country, p_altitude, p_acidity, p_body, p_sweetness, p_bitterness, p_aftertaste, p_clarity, p_crop_year, p_source_raw
  - [x] Extract optional fields from enrichments (P1/P2 fields)
  - [x] Handle missing fields gracefully (use defaults or None)

- [x] Task 3: Implement classification integration (AC: #2, #10)
  - [x] Set p_is_coffee from classification["is_coffee"] in coffee data dictionary
  - [x] Check classification["is_coffee"] before processing (AC: #10)
  - [x] If is_coffee = False: Log info message, return None (doesn't create coffee record)
  - [x] If is_coffee = True: Proceed with coffee record creation
  - [x] Handle missing classification: Log error, default p_is_coffee = True (assumes coffee if classification missing)
  - [x] Log classification integration: `{"is_coffee": classification["is_coffee"], "product_name": product.name}`

- [x] Task 4: Implement availability mapping (AC: #3)
  - [x] Map availability status to p_status field: "not_found" -> "discontinued", "sold_out"/"unavailable" -> "active", "available"/"unknown" -> "active", None -> "active" (default)
  - [x] Extract availability status from availability parameter: availability.get("status") if availability else None
  - [x] Handle missing availability: Default p_status = "active"
  - [x] Include p_status parameter in coffee data dictionary
  - [x] Log availability mapping: `{"availability_status": availability.get("status") if availability else None, "mapped_status": p_status}`

- [x] Task 5: Implement enrichment extraction (AC: #4)
  - [x] Extract P0 fields from enrichments: p_bean_species, p_process, p_roast_level, p_process_raw, p_roast_level_raw, p_roast_style_raw
  - [x] Extract P1 fields from enrichments: p_tags, p_region, p_country
  - [x] Extract P2 fields from enrichments: p_altitude, p_acidity, p_body, p_sweetness, p_bitterness, p_aftertaste, p_clarity, p_crop_year
  - [x] Handle missing enrichments gracefully (log warning, use None for optional fields)
  - [x] Validate enum values before RPC call (bean_species, process, roast_level)
  - [x] Convert sensory params from 0.0-1.0 scale to 0-10 scale if needed (multiply by 10)

- [x] Task 6: Implement RPC call (AC: #5)
  - [x] Call rpc_upsert_coffee() from rpc_calls module via rpc_calls.upsert_coffee()
  - [x] Pass all required and optional parameters from coffee data dictionary
  - [x] Get coffee_id from RPC response
  - [x] Validate coffee_id is not None or empty (raises error if invalid)
  - [x] Handle RPC call failure: Log error with context, raise exception (don't continue with invalid coffee_id)
  - [x] Log RPC call: `{"coffee_id": coffee_id, "product_name": product.name, "roaster_id": roaster_id, "platform_product_id": product.id}`

- [x] Task 7: Implement enrichment application (AC: #6)
  - [x] Apply enrichments using apply_enrichments() method from Epic 3 Story 3.4
  - [x] Call apply_enrichments(coffee_id, artifact_id) where artifact_id is from enrichments.get("artifact_id")
  - [x] Handle missing artifact_id: Log warning, skip enrichment application (enrichments can be applied later)
  - [x] Handle enrichment application failure: Log warning, continue (enrichments can be applied later)
  - [x] Log enrichment application: `{"coffee_id": coffee_id, "artifact_id": artifact_id, "enrichments_applied": True}`

- [x] Task 8: Implement edge case handling (AC: #7)
  - [x] Handle missing required fields: Log warning, use defaults where possible (empty string for slug if missing, "active" for status if missing)
  - [x] Handle missing classification: Log error, default p_is_coffee = True (assumes coffee if classification missing)
  - [x] Handle missing enrichments: Log warning, continue with available data (enrichments are optional)
  - [x] Handle invalid enum values: Log warning, use None for invalid enum values (RPC will handle validation)
  - [x] Handle RPC call failure: Log error with context, raise exception (don't continue with invalid coffee_id)
  - [x] Handle enrichment application failure: Log warning, continue (enrichments can be applied later)
  - [x] Ensure all edge cases handled gracefully (doesn't raise exceptions for missing optional data)

- [x] Task 9: Implement structured logging (AC: #8)
  - [x] Import logging: `from src.utils.logging import get_logger`
  - [x] Create module-level logger: `_logger = get_logger(__name__)`
  - [x] Log coffee creation: `{"coffee_id": coffee_id, "product_name": product.name, "is_coffee": classification["is_coffee"], "status": p_status, "availability_status": availability.get("status") if availability else None, "roaster_id": roaster_id, "platform_product_id": product.id}`
  - [x] Include context fields when available (roaster_id, run_id, artifact_id)
  - [x] Log warnings for missing required fields
  - [x] Log errors for RPC failures
  - [x] Use structured JSON logging format

- [x] Task 10: Create comprehensive test suite (AC: #1, #2, #3, #4, #5, #6, #7, #8, #9, #10)
  - [x] Create `tests/unit/test_run_manager_coffee_creation.py` file
  - [x] Test coffee data dictionary preparation with mocked product/classification/availability/enrichments
  - [x] Test classification integration (is_coffee = True/False, missing classification)
  - [x] Test availability mapping (all status values, missing availability)
  - [x] Test enrichment extraction (P0/P1/P2 fields, missing enrichments)
  - [x] Test RPC call (successful creation, RPC failure, invalid coffee_id response)
  - [x] Test enrichment application (successful application, application failure, missing artifact_id)
  - [x] Test input validation (missing product, missing roaster_id, missing classification, invalid classification, missing enrichments, missing required product fields)
  - [x] Test edge cases (missing fields, invalid enums, missing classification, RPC failures, enrichment application failures)
  - [x] Test logging (structured logs, context fields)
  - [x] Use pytest for testing
  - [x] Use pytest-asyncio for async test support
  - [x] Use mocking for RPC calls and Supabase client

## Prerequisites

- **Story 1.7:** RPC Function Wrappers - Data Operations (provides `rpc_calls.upsert_coffee()`)
- **Story 2.4:** Product Availability Verification (provides availability verification result)
- **Story 2.6:** Store Classification Results (provides `is_coffee` flag from classification)
- **Story 3.4:** Apply Enrichments to Coffee Records (provides `apply_enrichments()` method)

## Technical Notes

- **Migration 002:** `rpc_upsert_coffee` now supports `p_is_coffee` parameter - use this directly instead of separate UPDATE
- **Classification Integration:** Include `p_is_coffee` from classification result in coffee data dictionary before calling RPC
- **Availability Integration:** Include `availability` parameter from Story 2.4 verification result - maps to `p_status` field
- **Status Mapping:** 
  - `"not_found"` → `"discontinued"` (product removed, page doesn't exist)
  - `"sold_out"` or `"unavailable"` → `"active"` (temporarily unavailable, product still exists)
  - `"available"` or `"unknown"` → `"active"` (default)
- **Behavior:** If `p_is_coffee` is `NULL`, defaults to `true` on INSERT, keeps existing value on UPDATE
- **Behavior:** If `p_status` is `NULL`, defaults to `"active"` on INSERT, keeps existing value on UPDATE
- **Enrichment Application:** Apply enrichments after coffee record exists (needs `coffee_id`)
- **Reference Architecture:** Reference Architecture document section 5.3 for complete RPC function signature
- **Reference Story 2.4:** Availability verification result structure: `{"available": bool, "status": str, "confidence": float, "indicators": List[str]}`
- **Reference Story 3.4:** `apply_enrichments(coffee_id, artifact_id)` method signature and usage
- **RPC Function:** `rpc_upsert_coffee()` signature from Epic 1 Story 1.7:
  - Required: `p_roaster_id`, `p_platform_product_id`, `p_name`, `p_slug`, `p_description_md`, `p_direct_buy_url`, `p_bean_species`, `p_process`, `p_roast_level`, `p_process_raw`, `p_roast_level_raw`, `p_roast_style_raw`
  - Optional: `p_status`, `p_is_coffee`, `p_tags`, `p_region`, `p_country`, `p_altitude`, `p_acidity`, `p_body`, `p_sweetness`, `p_bitterness`, `p_aftertaste`, `p_clarity`, `p_crop_year`, `p_source_raw`
  - Returns: `coffee_id` (UUID string)

## Dependencies

### Epic Dependencies

- **Epic 1:** RPC function wrappers (`rpc_calls.upsert_coffee()`)
- **Epic 2:** Classification result (`is_coffee` flag) and availability verification result (`status` mapping)
- **Epic 3:** Enrichments (P0/P1/P2 fields) and `apply_enrichments()` method

### Python Dependencies

- **supabase>=2.0.0** - Supabase Python client for database operations (RPC calls)
- **asyncio** - Async/await support (Python 3.11+ built-in)
- **typing** - Type hints (Optional, Dict, List)

### External Services

- **Supabase (PostgreSQL):** Database for coffee record storage
  - `coffees` table: Coffee records
  - `enrichments` table: Extracted data (from Epic 3, applied in this story)
  - Connection: Via existing Supabase client singleton from Epic 1

## Test Strategy

### Test Levels

1. **Unit Tests:**
   - Coffee data dictionary preparation with mocked product/classification/availability/enrichments
   - Classification integration (`p_is_coffee` mapping)
   - Availability mapping (`p_status` mapping)
   - Enrichment extraction (P0/P1/P2 fields)
   - Input validation (product, roaster_id, classification, enrichments)
   - Edge case handling (missing fields, invalid enums, missing classification)

2. **Integration Tests:**
   - End-to-end coffee creation: Product data → Coffee data preparation → RPC call → Enrichment application
   - RPC function integration with real Supabase database
   - Enrichment application integration (Story 3.4)
   - Classification integration (Story 2.6)
   - Availability mapping integration (Story 2.4)

3. **Test Coverage:**
   - Target: 80%+ code coverage for `create_coffee_record()` method
   - Focus: Critical paths (coffee data preparation, RPC call, enrichment application, classification/availability integration)
   - Edge cases: Missing fields, invalid enums, missing classification, RPC failures, enrichment application failures

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-asyncio** - Async test support
- **pytest-mock** - Mocking RPC calls and Supabase client
- **fixtures** - Sample product data, classification results, availability results, enrichments

### Critical Test Scenarios

1. **Coffee Data Preparation:**
   - Required field extraction from product data
   - Optional field extraction from enrichments (P0/P1/P2)
   - Classification integration (`p_is_coffee`)
   - Availability mapping (`p_status`)
   - Missing field handling

2. **Classification Integration:**
   - `is_coffee = True` → creates coffee record
   - `is_coffee = False` → returns None, doesn't create record
   - Missing classification → defaults to `True`, logs error

3. **Availability Mapping:**
   - `"not_found"` → `"discontinued"`
   - `"sold_out"` → `"active"`
   - `"unavailable"` → `"active"`
   - `"available"` → `"active"`
   - `"unknown"` → `"active"`
   - `None` → `"active"` (default)

4. **Enrichment Extraction:**
   - P0 fields (bean_species, process, roast_level)
   - P1 fields (tags, region, country)
   - P2 fields (altitude, sensory params, crop_year)
   - Missing enrichments handling

5. **RPC Call:**
   - Successful coffee creation
   - RPC failure handling
   - Invalid `coffee_id` response handling

6. **Enrichment Application:**
   - Successful enrichment application
   - Enrichment application failure handling
   - Missing `artifact_id` handling

7. **Input Validation:**
   - Missing `product` (raises ValueError)
   - Missing `roaster_id` (raises ValueError)
   - Missing `classification` (raises ValueError)
   - Invalid `classification["is_coffee"]` (raises ValueError)
   - Missing required product fields (raises ValueError)

8. **Edge Cases:**
   - Missing required fields (uses defaults)
   - Missing optional fields (uses None)
   - Invalid enum values (uses None, logs warning)
   - RPC call failure (raises exception)
   - Enrichment application failure (logs warning, continues)

## Dev Notes

### Learnings from Previous Stories

**From Story 1.7 (RPC Function Wrappers - Status: done)**
- **RPC Pattern**: Story 1.7 uses rpc_calls.upsert_coffee() wrapper function - follow same pattern for coffee record creation
- **Error Handling**: RPC wrapper raises ValueError for missing required parameters, DatabaseError for RPC failures - handle these exceptions appropriately
- **Parameter Structure**: All RPC parameters use p_ prefix (p_roaster_id, p_name, etc.) - use same naming in coffee data dictionary
- **Response Handling**: RPC returns coffee_id as UUID string - validate response before using

**From Story 2.4 (Product Availability Verification - Status: done)**
- **Availability Structure**: Availability verification returns {"available": bool, "status": str, "confidence": float, "indicators": List[str]} - extract status field for p_status mapping
- **Status Mapping**: Map availability status to p_status: "not_found" -> "discontinued", "sold_out"/"unavailable" -> "active", "available"/"unknown" -> "active", None -> "active" (default)
- **Optional Parameter**: Availability is optional (Optional[Dict] = None) - handle None gracefully

**From Story 2.6 (Store Classification Results - Status: done)**
- **Classification Structure**: Classification result contains {"is_coffee": bool, "confidence": float, "reason": str} - extract is_coffee for p_is_coffee field
- **Migration 002**: rpc_upsert_coffee supports p_is_coffee parameter - use this directly instead of separate UPDATE
- **Default Behavior**: If p_is_coffee is NULL, defaults to true on INSERT, keeps existing value on UPDATE
- **Non-Coffee Filtering**: Function only creates records for coffee products (is_coffee = true) - check before processing

**From Story 3.4 (Apply Enrichments - Status: done)**
- **Enrichment Application**: apply_enrichments(coffee_id, artifact_id) method applies stored enrichments to coffee record - call after coffee record creation
- **Enrichment Structure**: Enrichments stored in enrichments table with applied=False flag - apply_enrichments() updates flag to True after successful application
- **Artifact ID**: artifact_id links to scrape_artifacts.id - get from product.artifact_id or enrichments.get("artifact_id")
- **Error Handling**: Enrichment application failures are non-critical (data already stored) - log warning, continue processing

### Relevant Architecture Patterns and Constraints

- **RPC Function Pattern**: Epic 4 uses RPC functions from Epic 1 for all database operations - create_coffee_record() should call upsert_coffee() from rpc_calls module
- **Enrichment Integration**: Epic 3 enrichments are stored with applied=False flag, applied in this story using apply_enrichments() method from Story 3.4
- **Classification Integration**: Include p_is_coffee from classification result in coffee data dictionary before calling RPC (Migration 002 supports this)
- **Availability Integration**: Include availability parameter from Story 2.4 verification result - maps to p_status field
- **Data Validation**: Validate all data before storage (required fields, data types, enum values) - validate inputs before processing
- **Error Handling Strategy**: Handle errors gracefully (log error, raise exception for RPC failures, log warning for enrichment application failures)
- **Structured Logging**: JSON format logs with context (roaster_id, coffee_id, product_name, platform_product_id) - use structured logging throughout

[Source: docs/sprint-artifacts/tech-spec-epic-4.md#Coffee-Record-Creation, docs/architecture.md#Data-Storage]

### Source Tree Components to Touch

- **New File**: `src/orchestrator/run_manager.py` - Add `create_coffee_record()` method (may need to create file if it doesn't exist)
- **New File**: `tests/unit/test_run_manager_coffee_creation.py` - Create comprehensive test suite for coffee record creation
- **Existing Files**: 
  - `src/adapters/base.py` - Import Product dataclass (already exists)
  - `src/database/rpc_calls.py` - Import upsert_coffee() function (already exists)
  - `src/extractors/llm_extractor.py` - Import apply_enrichments() method (already exists)
  - `src/utils/logging.py` - Import get_logger() for structured logging

### Testing Standards Summary

- **Test Framework**: pytest (already in use)
- **Test Coverage**: Comprehensive coverage of all acceptance criteria
- **Test Structure**: 
  - Test coffee data dictionary preparation
  - Test classification integration (is_coffee = True/False, missing classification)
  - Test availability mapping (all status values, missing availability)
  - Test enrichment extraction (P0/P1/P2 fields, missing enrichments)
  - Test RPC call (successful creation, RPC failure, invalid coffee_id response)
  - Test enrichment application (successful application, application failure, missing artifact_id)
  - Test input validation (all validation scenarios)
  - Test edge cases (missing fields, invalid enums, missing classification, RPC failures, enrichment application failures)
  - Test logging (structured logs, context fields)
- **Test Location**: `tests/unit/test_run_manager_coffee_creation.py`
- **Test Naming**: Descriptive test names following pytest conventions
- **Mocking**: Use pytest-mock to mock RPC calls and Supabase client to avoid dependencies
- **Async Support**: Use pytest-asyncio for async test support

### Project Structure Notes

- **Alignment**: Follows existing orchestrator module structure (matches architecture document)
- **Naming**: Consistent with existing naming conventions (`create_coffee_record` matches tech spec)
- **Imports**: Use absolute imports: `from src.database.rpc_calls import upsert_coffee`, `from src.extractors.llm_extractor import apply_enrichments`, `from src.utils.logging import get_logger`
- **Type Hints**: Use `typing` module for type hints (Dict, Optional, Any)
- **Async Pattern**: Method should be async (async def) to support async/await pattern for database operations

### References

- **Epic Story**: [Source: docs/epics.md#Story-4.2]
- **Tech Spec**: [Source: docs/sprint-artifacts/tech-spec-epic-4.md#Coffee-Record-Creation]
- **Architecture**: [Source: docs/architecture.md#Data-Storage]
- **Previous Stories**: [Source: docs/sprint-artifacts/1-7-rpc-function-wrappers-data-operations.md, docs/sprint-artifacts/2-4-product-availability-verification.md, docs/sprint-artifacts/2-6-store-classification-results.md, docs/sprint-artifacts/3-4-apply-enrichments-to-coffee-records.md]

## File List

### Modified Files
_(To be updated during implementation)_

### New Files
_(To be updated during implementation)_

## Change Log

- **2025-01-XX**: Story created from tech-spec-epic-4.md and epics.md documents
- **2025-01-XX**: Story context XML created - Added comprehensive context file with tasks, acceptance criteria, code artifacts, constraints, and test guidance
- **2025-01-XX**: Implementation completed - Created `src/orchestrator/run_manager.py` with `create_coffee_record()` method implementing all acceptance criteria. Created comprehensive test suite in `tests/unit/test_run_manager_coffee_creation.py` covering all scenarios.

---

## Code Review

**Review Date:** 2025-01-XX  
**Reviewer:** Senior Developer (via BMAD code-review workflow)  
**Status:** ✅ **APPROVED with Minor Issues**

### Summary

The implementation of `create_coffee_record()` in `src/orchestrator/run_manager.py` is **well-structured and comprehensive**, meeting all acceptance criteria with robust error handling, validation, and logging. The test suite provides excellent coverage. However, there are a few minor issues that should be addressed before merging.

### ✅ Strengths

1. **Comprehensive Input Validation (AC #9)**
   - All required parameters are validated with clear error messages
   - Type checking for classification and enrichments
   - Product field validation (platform_product_id, name)
   - Proper use of ValueError for validation errors

2. **Classification Integration (AC #2, #10)**
   - Correctly checks `is_coffee` before processing
   - Returns `None` for non-coffee products (doesn't create records)
   - Proper logging of classification integration
   - Handles missing classification gracefully (defaults to `True`)

3. **Availability Mapping (AC #3)**
   - Correct mapping logic: `not_found` → `discontinued`, others → `active`
   - Handles `None` availability gracefully (defaults to `active`)
   - Proper logging of availability mapping

4. **Enrichment Extraction (AC #4)**
   - Comprehensive P0/P1/P2 field extraction
   - Good enum validation with `_validate_enum_value()` helper
   - Handles missing enrichments gracefully
   - Correct sensory parameter conversion (0.0-1.0 → 0-10 scale)
   - Supports alternative field names (e.g., `species` for `bean_species`)

5. **RPC Integration (AC #5)**
   - Correct use of `upsert_coffee()` wrapper
   - Proper error handling with DatabaseError
   - Validates `coffee_id` response
   - Comprehensive logging

6. **Enrichment Application (AC #6)**
   - Correct async call to `apply_enrichments()`
   - Proper error handling (non-critical, continues on failure)
   - Handles missing `artifact_id` gracefully

7. **Edge Case Handling (AC #7)**
   - Missing required fields handled with defaults
   - Invalid enum values handled gracefully
   - RPC failures properly logged and raised
   - Enrichment failures don't block processing

8. **Structured Logging (AC #8)**
   - Uses `get_logger(__name__)` correctly
   - Comprehensive structured logging with context fields
   - Appropriate log levels (info, warning, error)

9. **Code Quality**
   - Clean, readable code structure
   - Good separation of concerns with helper functions
   - Comprehensive docstring with examples
   - Proper type hints throughout

10. **Test Coverage**
    - Excellent test coverage across all acceptance criteria
    - Good use of fixtures and mocking
    - Tests edge cases and error conditions
    - Proper async test support

### ⚠️ Issues Found

#### **Issue 1: Test Bug - Invalid Attribute Assignment (CRITICAL)**

**Location:** `tests/unit/test_run_manager_coffee_creation.py:614`

**Problem:**
```python
sample_product.artifact_id = artifact_id
```

The `Product` dataclass does not have an `artifact_id` attribute. This will raise an `AttributeError` at runtime.

**Impact:** Test will fail when executed.

**Fix:**
```python
# Set artifact_id in enrichments instead
sample_enrichments["artifact_id"] = artifact_id
```

**Severity:** 🔴 **HIGH** - Test will fail

---

#### **Issue 2: Missing Default Value for enrichments Parameter (MINOR)**

**Location:** `src/orchestrator/run_manager.py:80`

**Problem:**
```python
enrichments: Dict = None,
```

Using `None` as default for a mutable type parameter is a Python anti-pattern. While the function validates that `enrichments` is not `None`, it's better to use `None` with proper type hinting or use `Optional[Dict] = None`.

**Current Code:**
```python
enrichments: Dict = None,
```

**Recommendation:**
```python
enrichments: Optional[Dict] = None,
```

**Note:** The function already validates `enrichments is None` and raises `ValueError`, so this is more of a type hinting improvement than a functional issue.

**Severity:** 🟡 **LOW** - Type hinting improvement

---

#### **Issue 3: Potential Issue with Product Serialization (MINOR)**

**Location:** `src/orchestrator/run_manager.py:339-356`

**Problem:**
The code attempts to serialize the `Product` dataclass to JSON, but `variants` and `images` are complex types (`List[Dict]` and `List[str]`). While this should work, if `variants` contains non-serializable objects, it could fail.

**Current Code:**
```python
product_dict = {
    "platform_product_id": product.platform_product_id,
    "name": product.name,
    "handle": product.handle,
    "description": product.description,
    "variants": product.variants,  # List[Dict] - should be OK
    "images": product.images,       # List[str] - should be OK
    "url": product.url,
}
coffee_data["p_source_raw"] = json.dumps(product_dict)
```

**Recommendation:**
The current implementation is actually fine since `variants` is `List[Dict]` and `images` is `List[str]`, both JSON-serializable. The error handling with try/except is appropriate.

**Severity:** 🟢 **INFO** - Already handled correctly

---

#### **Issue 4: Missing Type Import (MINOR)**

**Location:** `src/orchestrator/run_manager.py:9`

**Problem:**
The code uses `Optional` in the type hints but doesn't import it explicitly. However, looking at line 9, `Optional` is imported from `typing`.

**Current Code:**
```python
from typing import Dict, Optional, Any
```

**Status:** ✅ Already imported correctly

**Severity:** 🟢 **NONE** - No issue

---

### 📋 Acceptance Criteria Verification

| AC | Description | Status | Notes |
|---|---|---|---|
| AC1 | Coffee data dictionary preparation | ✅ PASS | All required and optional fields handled correctly |
| AC2 | Classification integration | ✅ PASS | `p_is_coffee` set correctly, non-coffee products filtered |
| AC3 | Availability mapping | ✅ PASS | All status mappings correct, defaults handled |
| AC4 | Enrichment extraction | ✅ PASS | P0/P1/P2 fields extracted, enum validation works |
| AC5 | RPC call | ✅ PASS | Correct call, proper error handling, validation |
| AC6 | Enrichment application | ✅ PASS | Async call correct, error handling appropriate |
| AC7 | Edge case handling | ✅ PASS | All edge cases handled gracefully |
| AC8 | Structured logging | ✅ PASS | Comprehensive logging with context |
| AC9 | Input validation | ✅ PASS | All validations implemented correctly |
| AC10 | Non-coffee filtering | ✅ PASS | Returns `None` for non-coffee products |

### 🔍 Code Quality Assessment

**Overall Rating:** ⭐⭐⭐⭐⭐ (5/5)

- **Readability:** Excellent - Clear function structure, good naming, comprehensive docstrings
- **Maintainability:** Excellent - Well-organized, helper functions, good separation of concerns
- **Testability:** Excellent - Comprehensive test suite, good mocking strategy
- **Error Handling:** Excellent - Proper exception handling, graceful degradation
- **Logging:** Excellent - Structured logging with appropriate levels and context
- **Type Safety:** Good - Type hints present, could use `Optional[Dict]` for enrichments

### 📝 Recommendations

1. **Fix Test Bug (Issue 1)** - Remove invalid `artifact_id` assignment from test
2. **Improve Type Hints (Issue 2)** - Use `Optional[Dict]` for enrichments parameter
3. **Consider Adding Integration Tests** - While unit tests are comprehensive, consider adding integration tests that test the full flow with a test database

### ✅ Approval Status

**Status:** ✅ **APPROVED** - All critical issues fixed

**Actions Completed:**
1. ✅ Fixed test bug in `test_continues_on_enrichment_application_failure` (Issue 1) - Changed to set `artifact_id` in `enrichments` dict instead of on `Product` object
2. ✅ Updated type hint for `enrichments` parameter to `Optional[Dict]` (Issue 2)

**Optional Improvements (Future):**
- Consider adding integration tests for end-to-end flow
- Consider adding performance tests for large enrichment dictionaries

### 📊 Test Coverage

- **Unit Tests:** ✅ Comprehensive coverage of all acceptance criteria
- **Edge Cases:** ✅ Well-tested
- **Error Conditions:** ✅ Properly tested
- **Integration Tests:** ⚠️ Not present (optional improvement)

### 🎯 Final Verdict

The implementation is **production-ready** after fixing the test bug. The code demonstrates excellent software engineering practices with comprehensive error handling, validation, and logging. The test suite is thorough and well-structured.

**Recommendation:** ✅ **APPROVED** - All issues have been fixed. Code is ready for merge.

---

