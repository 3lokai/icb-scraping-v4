# Party Mode Review - Decisions & Required Updates

**Date:** 2024-12-19  
**Review Type:** Multi-Agent Document Review (PRD, Architecture, Epics)  
**Participants:** John (PM), Winston (Architect), Bob (SM), Mary (Analyst), Amelia (Developer)

---

## Executive Summary

This document captures all decisions made during the party mode review of the ICB Scraping System v4 documentation. It includes 12 key decisions and the required updates to PRD, Architecture, and Epics documents.

---

## Decisions Made

### 1. Success Metrics Tracking
**Decision:** Track accuracy metrics post-implementation via dashboard analytics (not during development)  
**Rationale:** Focus development on functionality, measure quality post-deployment  
**Impact:** No changes needed to epics (dashboard already tracks metrics)

### 2. Coffee Classification Accuracy Validation
**Decision:** B + C - Improve LLM prompts/retry when possible, accept lower accuracy with dashboard corrections as fallback  
**Rationale:** Balance cost optimization with practical error handling  
**Impact:** Update Epic 2 Story 2.4 to include prompt improvement strategy

### 3. Price Cadence Behavior for Missing Products
**Decision:** B - Only update prices for products that still exist (ignore missing ones)  
**Rationale:** Price cadence optimized for speed; product lifecycle changes belong in full cadence  
**Impact:** Update Epic 5 Story 5.3 acceptance criteria

### 4. Pydantic for Data Validation
**Decision:** A - Add Pydantic v2 to requirements.txt  
**Rationale:** Architecture emphasizes type safety and validation; Pydantic provides robust validation  
**Impact:** Update Architecture requirements.txt, add Pydantic v2

### 5. Platform-Specific Concurrency Limits
**Decision:** B - Global semaphore with platform-specific delays for rate limiting  
**Rationale:** Simpler implementation, delays handle platform-specific rate limits  
**Impact:** Update Epic 5 Story 5.5 technical notes

### 6. HTML Artifact Storage Strategy
**Decision:** B - S3 storage for HTML artifacts (store S3 URLs in database)  
**Rationale:** HTML artifacts can be large (50KB-500KB+); S3 is more cost-effective than database storage  
**Impact:** **MAJOR CHANGE** - Update ADR-004, Epic 2 Story 2.2, add S3 client integration

### 7. Test Coverage Strategy
**Decision:** B + C - Embed testing in each story's acceptance criteria AND add explicit test stories to each epic  
**Rationale:** Comprehensive test coverage requires both embedded and explicit test stories  
**Impact:** Add test stories to each epic, update acceptance criteria format

### 8. Classification Timing Sequence
**Decision:** B - Classify from API data (title, description) BEFORE HTML fetching  
**Rationale:** Filter non-coffee products early to save costs on HTML scraping  
**Impact:** **MAJOR CHANGE** - Reorder Epic 2 stories, update workflow sequence

### 9. Manual Correction Audit Trail
**Decision:** A - Required audit trail, always track manual corrections in `coffees.notes_raw`  
**Rationale:** Audit trail is essential for data quality and debugging  
**Impact:** Update Epic 6 Story 6.6 to make audit trail required (not optional)

### 10. Race Condition Risk with is_coffee Update
**Decision:** A - Database unique constraint handles it (no additional locking needed)  
**Rationale:** Unique constraint on `(roaster_id, platform_product_id)` ensures safe concurrent updates  
**Impact:** No changes needed (current approach is correct)

### 11. Standard Error Handling Patterns
**Decision:** A - Define standard error handling patterns in shared utility story (Epic 1)  
**Rationale:** Consistency across all stories requires shared error handling utilities  
**Impact:** Add new story to Epic 1 for error handling utilities

### 12. ImageKit URL Upload Verification
**Decision:** Verified - ImageKit Python SDK supports uploading directly from URL (no local download needed)  
**Rationale:** Confirmed via Context7 documentation review  
**Impact:** No changes needed (architecture is correct)

---

## Required Document Updates

### PRD Updates

**Section 2.3 (Success Criteria):**
- ✅ No changes needed - metrics tracking via dashboard is acceptable

**Section 4.2 (Epic 2 - HTML Verification):**
- **Update User Story 2.3:** Clarify that classification happens BEFORE HTML fetching, using API data (title, description)
- **Add note:** Classification uses API data to filter non-coffee products early, reducing HTML scraping costs

**Section 4.5 (Epic 5 - Orchestration):**
- **Update User Story 5.2:** Clarify that price cadence only updates prices for existing products; missing products are ignored (not marked discontinued)

**Section 5.3 (Data Requirements):**
- **Update:** Add note that HTML artifacts stored in S3 (not database JSON)
- **Update:** Add S3 storage requirements

**Section 12.2 (Product Decisions):**
- **Update Decision 2:** Manual correction audit trail is REQUIRED (not optional) - always track in `coffees.notes_raw`

### Architecture Updates

**Section 2 (Project Initialization):**
- **Add to requirements.txt:** `pydantic>=2.0.0`
- **Add to requirements.txt:** `boto3>=1.28.0` (for S3 integration)

**Section 5.2 (Architecture Requirements - Scraping Workflow Sequence):**
- **Update Step 3:** Classification happens BEFORE HTML fetching (using API data)
- **Update Step 4:** HTML fetching only for coffee products (`is_coffee = true`)
- **Update Step 5:** HTML artifacts stored in S3, S3 URL stored in database

**Section 5.3 (Integration Requirements - Supabase Integration):**
- **Update rpc_record_artifact:** Store S3 URL instead of JSON in `artifact_data` field
- **Add S3 Integration section:** S3 bucket configuration, upload process, URL storage

**Section 5.4 (Integration Requirements):**
- **Add S3 Integration:**
  - Client: boto3 Python SDK
  - Bucket: Environment variable `S3_BUCKET_NAME`
  - Region: Environment variable `AWS_REGION` (or default)
  - Credentials: AWS credentials via environment variables or IAM role
  - Upload: HTML content uploaded to S3, URL stored in `scrape_artifacts.s3_url` (new column or `artifact_data` JSON)
  - Retention: 1-month retention handled via S3 lifecycle policies

**ADR-004 (Database JSON Storage for Artifact Storage):**
- **MAJOR UPDATE:** Change decision from database JSON to S3 storage
- **New Title:** ADR-004: S3 Storage for HTML Artifact Storage
- **Rationale:** HTML artifacts can be large (50KB-500KB+); S3 is more cost-effective and scalable than database storage
- **Implementation:** Store HTML in S3, store S3 URL in database `scrape_artifacts` table
- **Benefits:** Cost-effective, scalable, better performance, 1-month retention via S3 lifecycle policies
- **Migration:** Update all references from database JSON to S3 storage

**Section 7.1 (Deployment Architecture - Fly.io Considerations):**
- **Update Artifact Storage:** Change from database JSON to S3 storage
- **Add S3 Configuration:** Set S3 credentials in Fly.io secrets

### Epics Updates

**Epic 1: Foundation**

**New Story 1.12: Error Handling Utilities**
- **As a** developer  
- **I want** standard error handling utilities with retry logic and backoff strategies  
- **So that** all components handle errors consistently  
- **Acceptance Criteria:**
  - Create `src/utils/error_handler.py` with:
    - `retry_with_backoff()` function (3 attempts, exponential backoff: 1s, 2s, 4s)
    - `handle_network_error()` function (retry logic for network failures)
    - `handle_database_error()` function (retry logic for database failures)
    - `handle_api_error()` function (retry logic for API failures)
    - Standard error logging format
  - All error handlers use structured logging with context
  - Error handlers return error dicts (don't raise exceptions)
  - Document error handling patterns in code comments

**Story 1.7 (RPC Function Wrappers - Data Operations):**
- **Update:** Add note that `p_is_coffee` is NOT in RPC function (confirmed)
- **Update:** Add note about direct table update for `is_coffee` field

**Epic 2: HTML Verification & Coffee Classification**

**MAJOR REORDERING:** Classification must happen BEFORE HTML fetching

**New Story 2.1: Coffee Product Classification - Early (API Data)**
- **As a** data team member  
- **I want** products classified as coffee vs non-coffee using API data (title, description)  
- **So that** non-coffee products are filtered before expensive HTML scraping  
- **Acceptance Criteria:**
  - Classification happens immediately after product discovery (Epic 1)
  - Uses product name and description from API response (no HTML needed)
  - LLM analyzes product name and description to determine `is_coffee`
  - Products marked with `is_coffee = false` skip HTML fetching entirely
  - Classification results stored in memory/context for later use
  - Classification accuracy target: 98%+ (coffee products correctly identified)
  - **Prerequisites:** Story 1.3 (Shopify) or Story 1.4 (WooCommerce)

**Story 2.2: Filter Non-Coffee Products (Early)**
- **As a** data team member  
- **I want** non-coffee products filtered immediately after classification  
- **So that** only coffee products proceed to HTML fetching  
- **Acceptance Criteria:**
  - Check `is_coffee` flag for each product after classification
  - If `is_coffee = false`: Skip HTML fetching, skip LLM extraction, skip data storage
  - If `is_coffee = true`: Continue to HTML fetching
  - Track filtering statistics: `{"filtered_count": count, "coffee_count": count}`
  - **Prerequisites:** Story 2.1 (Early Classification)

**Story 2.3: Crawl4ai Integration (Renumbered from 2.1)**
- **Update:** Only processes products where `is_coffee = true` (filtered in Story 2.2)
- **Update:** Add note that non-coffee products skip this step entirely

**Story 2.4: HTML Artifact Storage - S3 (Renumbered from 2.2)**
- **MAJOR UPDATE:** Change from database JSON to S3 storage
- **Acceptance Criteria:**
  - Upload HTML content to S3 bucket
  - S3 key format: `artifacts/{run_id}/{roaster_id}/{product_id}.html`
  - Store S3 URL in database via `rpc_record_artifact()`:
    - `p_saved_json`: `{"s3_url": "s3://bucket/key", "s3_key": "key", "bucket": "bucket"}`
    - Or add new column `s3_url` to `scrape_artifacts` table
  - Handle S3 upload errors gracefully (retry with exponential backoff)
  - Log S3 upload: `{"run_id": run_id, "url": url, "s3_url": s3_url}`
  - **Prerequisites:** Story 1.8 (RPC wrappers), Story 2.3 (Crawl4ai)

**Story 2.5: Product Availability Verification (Renumbered from 2.3)**
- **No changes needed**

**Story 2.6: Coffee Product Classification - LLM Integration (Renumbered from 2.4)**
- **UPDATE:** This story is now redundant - classification happens in Story 2.1 (API data)
- **DECISION NEEDED:** Should we keep this for HTML-based classification verification, or remove it?
- **Recommendation:** Keep as optional verification step (lower priority)

**Story 2.7: Coffee Product Classification - Cache Integration (Renumbered from 2.5)**
- **UPDATE:** Cache key should use API data (name + description) instead of HTML content
- **Update cache key:** `md5(f"{name}{description[:500]}".encode()).hexdigest()`

**Story 2.8: Store Classification Results (Renumbered from 2.6)**
- **UPDATE:** Classification happens earlier (Story 2.1), so this story updates to store results after coffee creation
- **Update:** Store classification in `coffees.is_coffee` field via direct table update after coffee creation

**Story 2.9: Filter Non-Coffee Products (Renumbered from 2.7)**
- **UPDATE:** This is now redundant - filtering happens in Story 2.2
- **DECISION:** Remove this story (filtering already handled in Story 2.2)

**Epic 3: LLM-Based Data Extraction**
- **No major changes needed**
- **Update:** Only processes products where `is_coffee = true` (already stated)

**Epic 4: Data Normalization & Database Storage**
- **No major changes needed**

**Epic 5: Orchestration & Scheduling**

**Story 5.3: Price Cadence Optimization**
- **Update Acceptance Criteria:**
  - Add: "Missing products (not in API response) are ignored - prices only updated for existing products"
  - Add: "Product lifecycle changes (discontinued, new products) are NOT handled in price cadence"

**Story 5.5: Concurrency Control**
- **Update Technical Notes:**
  - Use global semaphore with platform-specific delays
  - Shopify: 2 requests/second max (delay 0.5s between requests)
  - WooCommerce: 1 request/second max (delay 1s between requests)
  - Global semaphore limits concurrent roasters (default 3)

**Epic 6: Monitoring & Operations**

**Story 6.6: Manual Data Correction**
- **Update Acceptance Criteria:**
  - **REQUIRED:** Always track manual corrections in `coffees.notes_raw` JSON field
  - Audit trail format: `{"manual_correction": {"timestamp": "ISO8601", "user": "user_id", "changes": {"field": "old_value -> new_value"}}}`
  - Remove "optional" language - audit trail is required

**Epic 7: Image Handling**
- **No changes needed** (ImageKit URL upload verified)

---

## Action Items

### Immediate Updates Required

1. **Update ADR-004** - Change from database JSON to S3 storage
2. **Reorder Epic 2 Stories** - Classification before HTML fetching
3. **Update Epic 2 Story 2.4** - Change to S3 storage instead of database JSON
4. **Add Epic 1 Story 1.12** - Error handling utilities
5. **Update Architecture requirements.txt** - Add Pydantic v2 and boto3
6. **Update Epic 5 Story 5.3** - Clarify price cadence behavior for missing products
7. **Update Epic 6 Story 6.6** - Make audit trail required (not optional)
8. **Update PRD Section 4.2** - Clarify classification timing (before HTML fetch)
9. **Update PRD Section 12.2** - Make audit trail required

### Database Schema Updates Needed

1. **Add S3 URL column** to `scrape_artifacts` table:
   - Option A: Add `s3_url` column (string, nullable)
   - Option B: Store in `artifact_data` JSON field: `{"s3_url": "...", "s3_key": "...", "bucket": "..."}`
   - **Recommendation:** Option B (use existing JSON field, no schema migration needed)

### Configuration Updates Needed

1. **Add S3 environment variables** to `.env.example`:
   - `S3_BUCKET_NAME` - S3 bucket name for HTML artifacts
   - `AWS_REGION` - AWS region (default: us-east-1)
   - `AWS_ACCESS_KEY_ID` - AWS access key (or use IAM role)
   - `AWS_SECRET_ACCESS_KEY` - AWS secret key (or use IAM role)

2. **Add S3 configuration** to `config/config.yaml`:
   - `s3.bucket_name`
   - `s3.region`
   - `s3.retention_days` (30 days)

### Testing Updates Needed

1. **Add test stories** to each epic (per decision #7)
2. **Update acceptance criteria** to include testing requirements
3. **Add test coverage** for new error handling utilities (Story 1.12)

---

## Open Questions

1. **Epic 2 Story 2.6 (LLM Classification):** Should we keep HTML-based classification as optional verification, or remove it entirely since we're classifying from API data?

2. **S3 Storage Schema:** Should we add a new `s3_url` column to `scrape_artifacts`, or store S3 URL in existing `artifact_data` JSON field?

3. **Classification Cache:** Should classification cache (Story 2.7) use API data hash or HTML content hash? (Decision: API data hash)

---

## Summary

**Total Decisions:** 12  
**Major Changes:** 2 (S3 storage, classification timing)  
**Document Updates Required:** 3 (PRD, Architecture, Epics)  
**New Stories:** 1 (Error handling utilities)  
**Story Reordering:** Epic 2 (classification before HTML fetch)  
**Schema Changes:** 0 (use existing JSON field for S3 URL)

All decisions have been documented and action items identified. Ready for implementation planning.

---

_Generated by BMAD Party Mode Review Workflow_  
_Date: 2024-12-19_

