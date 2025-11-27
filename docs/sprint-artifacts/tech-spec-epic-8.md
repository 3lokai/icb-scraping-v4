# Epic Technical Specification: Audit Trail & Enhanced Error Parsing

Date: 2025-01-27
Author: SM Agent (BMAD BMM)
Epic ID: 8
Status: Draft

---

## Overview

Epic 8 provides comprehensive audit trail viewing and reporting capabilities, plus enhanced error parsing with automatic pattern detection. This epic extends Epic 6's monitoring dashboard with advanced audit trail visibility and intelligent error categorization to improve operational troubleshooting efficiency and data integrity compliance.

**Workflow Flow:**
- **Epic 1-4:** Core scraping components (adapters, extractors, database)
- **Epic 5:** Orchestration and scheduling (run lifecycle, automated cadences)
- **Epic 6:** Monitoring dashboard with manual data correction (audit trail storage in `coffees.notes_raw`)
- **Epic 8:** Audit trail viewing/reporting page and enhanced error parsing with pattern detection
- **Epic 8:** Extends Epic 6's manual correction audit trail with viewing/reporting capabilities
- **Epic 8:** Extends Epic 6's error tracking page with intelligent pattern detection

The epic covers enhanced audit trail (extends FR12) and enhanced error tracking (extends FR11), providing complete visibility into manual corrections and intelligent error categorization for faster troubleshooting.

**Critical Context:**
- Audit trail data stored in `coffees.notes_raw->>'manual_corrections'` JSON array (from Story 6.6)
- Each correction entry: `{"timestamp": "ISO8601", "user": "username", "changes": {"field": {"old": "old_value", "new": "new_value"}}}`
- Error data stored in `scrape_artifacts.validation_errors` JSON array (from Story 6.4)
- Pattern detection uses configurable YAML rules for easy maintenance
- Performance: System handles ~200 roasters with 2000-3000 products efficiently (no special optimization required)
- Dashboard follows Epic 6 component library patterns (FilterBar, ExpandableTableRow, StatusBadge)

## Objectives and Scope

### In Scope

- **Audit Trail Viewing Page:** `dashboard/pages/audit_trail.py` - Display audit trail of manual corrections with filters, grouping, pagination, export
- **Enhanced Error Parsing:** Enhanced `parse_validation_errors()` function in `dashboard/pages/errors.py` with pattern detection, categorization, severity assignment
- **Pattern Detection Rules:** Configurable YAML file (`dashboard/config/error_patterns.yaml`) for error pattern matching
- **Error Pattern Summary:** Pattern summary display on errors page with clickable filters
- **Pattern-Based Filtering:** Additional filters for error pattern and severity on errors page
- **Audit Trail Export:** CSV export functionality for filtered audit trail data
- **Revert Functionality:** Ability to revert manual corrections from audit trail page
- **Error Grouping:** Group similar errors by pattern, type, roaster, time window
- **Component Reuse:** Use existing FilterBar, ExpandableTableRow, StatusBadge components from Epic 6

### Out of Scope

- Authentication and user management (assumed handled by deployment/infrastructure)
- Real-time audit trail updates (page refresh required)
- Advanced analytics and reporting (basic export only)
- Conflict resolution for manual corrections (handled by scraper logic, not this epic)
- Error auto-resolution (manual resolution only)
- Email notifications for audit trail changes (Slack alerts only for errors)
- Mobile app (web dashboard only)

## System Architecture Alignment

This epic extends the monitoring and operations layer of the architecture, building on Epic 6's components:

- **Audit Trail Page:** `dashboard/pages/audit_trail.py` - New page for audit trail viewing
- **Enhanced Error Parsing:** `dashboard/pages/errors.py` - Enhanced error parsing function
- **Pattern Configuration:** `dashboard/config/error_patterns.yaml` - Configurable pattern rules
- **Integration Points:**
  - **Epic 6 Input:** Manual correction audit trail data from `coffees.notes_raw->>'manual_corrections'`
  - **Epic 6 Input:** Error data from `scrape_artifacts.validation_errors`
  - **Epic 6 Input:** Component library (FilterBar, ExpandableTableRow, StatusBadge)
  - **Epic 1 Input:** Supabase client (`supabase_client`), RPC functions (`rpc_upsert_coffee`)
  - **Epic 8 Output:** Audit trail viewing page, enhanced error parsing with pattern detection

The architecture follows Epic 6's component-based pattern with reusable components, session state for filters, and caching for performance. Audit trail page queries `coffees` table for manual corrections, and enhanced error parsing extends existing error tracking page.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **Audit Trail Page** | `dashboard/pages/audit_trail.py` | Display audit trail with filters, grouping, pagination, export | Supabase queries, filters | Audit trail page UI | Dev |
| **Enhanced Error Parsing** | `dashboard/pages/errors.py` | Pattern detection, categorization, severity assignment | Error data, pattern rules | Enhanced error data with patterns | Dev |
| **Pattern Configuration** | `dashboard/config/error_patterns.yaml` | Configurable error pattern rules | YAML file | Pattern rules loaded at runtime | Dev |
| **Pattern Loader** | `dashboard/pages/errors.py` | Load and cache pattern rules from YAML | YAML file path | Pattern rules dictionary | Dev |

### Data Models and Contracts

#### Audit Trail Entry Schema

**Source:** `coffees.notes_raw->>'manual_corrections'` JSON array

**Structure:**
```json
{
  "manual_corrections": [
    {
      "timestamp": "2025-01-27T10:30:00Z",
      "user": "alice",
      "changes": {
        "roast_level": {
          "old": "light",
          "new": "medium"
        },
        "process": {
          "old": "washed",
          "new": "natural"
        }
      }
    }
  ]
}
```

**Query Pattern:**
```python
# Query coffees with manual corrections
response = supabase.table("coffees").select(
    "id, name, notes_raw, roasters(id, name)"
).not_.is_("notes_raw->>'manual_corrections'", "null").execute()

# Flatten corrections (each correction becomes one row)
for coffee in response.data:
    corrections = coffee.get("notes_raw", {}).get("manual_corrections", [])
    for correction in corrections:
        # Create audit trail row
        audit_row = {
            "coffee_id": coffee["id"],
            "coffee_name": coffee["name"],
            "roaster_name": coffee["roasters"]["name"],
            "timestamp": correction["timestamp"],
            "user": correction["user"],
            "changes": correction["changes"]
        }
```

**Flattening Logic:**
- Each correction entry in `manual_corrections` array becomes one table row
- If coffee has 3 corrections, show 3 rows in audit trail table
- Extract unique field names from `changes` object keys for filter dropdown
- Extract unique users from `manual_corrections` array for filter dropdown

#### Error Pattern Rules Schema

**File:** `dashboard/config/error_patterns.yaml`

**Structure:**
```yaml
patterns:
  api:
    - name: "Connection Timeout"
      keywords: ["timeout", "timed out", "connection timeout"]
      category: "API Error"
      severity: "Error"
      retryable: true
    - name: "Rate Limit"
      keywords: ["429", "rate limit", "too many requests"]
      category: "API Error"
      severity: "Warning"
      retryable: true
  parse:
    - name: "JSON Decode"
      keywords: ["json", "decode", "parse error"]
      category: "Parse Error"
      severity: "Error"
      retryable: false
  validation:
    - name: "Enum Mismatch"
      keywords: ["enum", "mismatch", "invalid value"]
      category: "Validation Error"
      severity: "Error"
      retryable: false
  database:
    - name: "Foreign Key Constraint"
      keywords: ["foreign key", "constraint", "reference"]
      category: "Database Error"
      severity: "Error"
      retryable: false
  network:
    - name: "Connection Refused"
      keywords: ["connection", "refused", "unreachable"]
      category: "Network Error"
      severity: "Error"
      retryable: true
```

**Pattern Matching:**
- Case-insensitive keyword matching
- More specific patterns checked first (priority order)
- Pattern name used for display and grouping
- Category maps to error type badge
- Severity maps to severity badge
- Retryable flag indicates if error can be retried

#### Enhanced Error Data Schema

**Source:** `scrape_artifacts.validation_errors` JSON array (enhanced with pattern detection)

**Enhanced Structure:**
```json
{
  "error_type": "API",
  "message": "Connection timeout after 30 seconds",
  "context": "Product discovery step",
  "traceback": "...",
  "timestamp": "2025-01-27T10:30:00Z",
  "run_id": "...",
  "product_id": "...",
  "pattern": "Connection Timeout",
  "category": "API Error",
  "severity": "Error",
  "retryable": true,
  "normalized_message": "connection timeout"
}
```

**Pattern Detection Process:**
1. Load pattern rules from YAML file (cached)
2. Normalize error message (remove timestamps, IDs, case-insensitive)
3. Match against pattern keywords (priority order)
4. Assign pattern, category, severity, retryable flag
5. Group errors by normalized message pattern

### APIs and Interfaces

#### Audit Trail Page Functions

**Function: `fetch_audit_trail(filters: Dict[str, Any]) -> List[Dict[str, Any]]`**

**Parameters:**
- `filters`: Dictionary with filter values:
  - `date_start`: Optional[datetime] - Start date for date range filter
  - `date_end`: Optional[datetime] - End date for date range filter
  - `users`: Optional[List[str]] - List of user names to filter
  - `roaster_ids`: Optional[List[str]] - List of roaster IDs to filter
  - `coffee_name`: Optional[str] - Coffee name search text
  - `fields_changed`: Optional[List[str]] - List of field names to filter

**Returns:**
- `List[Dict[str, Any]]`: List of audit trail entries (flattened corrections)

**Behavior:**
- Queries `coffees` table where `notes_raw->>'manual_corrections' IS NOT NULL`
- Filters by date range, user, roaster, coffee name, fields changed
- Flattens `manual_corrections` array (each correction becomes one row)
- Joins with `roasters` table for roaster names
- Returns sorted by timestamp (newest first)

**Function: `export_audit_trail_csv(audit_entries: List[Dict[str, Any]]) -> bytes`**

**Parameters:**
- `audit_entries`: List of audit trail entries to export

**Returns:**
- `bytes`: CSV file content as bytes

**Behavior:**
- Generates CSV with columns: Timestamp, User, Roaster, Coffee, Field Changed, Old Value, New Value, Full Correction JSON
- Handles multiple fields changed per correction
- Returns CSV content as bytes for download

**Function: `revert_correction(correction: Dict[str, Any], username: str) -> bool`**

**Parameters:**
- `correction`: Audit trail entry to revert
- `username`: Username for revert audit trail entry

**Returns:**
- `bool`: True if revert successful, False otherwise

**Behavior:**
- Restores old value from correction entry
- Calls `rpc_upsert_coffee` with old value
- Adds revert entry to audit trail (new correction with old value restored)
- Returns success status

#### Enhanced Error Parsing Functions

**Function: `load_pattern_rules() -> Dict[str, Any]`**

**Parameters:**
- None

**Returns:**
- `Dict[str, Any]`: Pattern rules dictionary loaded from YAML file

**Behavior:**
- Loads pattern rules from `dashboard/config/error_patterns.yaml`
- Caches rules in `st.session_state` for performance
- Returns pattern rules dictionary

**Function: `detect_error_pattern(error_message: str, pattern_rules: Dict[str, Any]) -> Dict[str, Any]`**

**Parameters:**
- `error_message`: Error message string to analyze
- `pattern_rules`: Pattern rules dictionary from YAML file

**Returns:**
- `Dict[str, Any]`: Pattern detection result:
  - `pattern`: Pattern name (e.g., "Connection Timeout")
  - `category`: Error category (e.g., "API Error")
  - `severity`: Severity level (e.g., "Error")
  - `retryable`: Boolean indicating if error is retryable

**Behavior:**
- Normalizes error message (remove timestamps, IDs, case-insensitive)
- Matches against pattern keywords in priority order (more specific first)
- Returns first matching pattern or default pattern if no match

**Function: `enhance_error_parsing(validation_errors: Any, pattern_rules: Dict[str, Any]) -> List[Dict[str, Any]]`**

**Parameters:**
- `validation_errors`: JSON field from `scrape_artifacts.validation_errors`
- `pattern_rules`: Pattern rules dictionary from YAML file

**Returns:**
- `List[Dict[str, Any]]`: Enhanced error list with pattern detection

**Behavior:**
- Parses `validation_errors` JSON field (existing parsing logic)
- For each error, detects pattern using `detect_error_pattern()`
- Adds pattern, category, severity, retryable fields to error object
- Normalizes error message for grouping
- Returns enhanced error list

**Function: `calculate_pattern_summary(errors: List[Dict[str, Any]]) -> Dict[str, Any]`**

**Parameters:**
- `errors`: List of enhanced errors

**Returns:**
- `Dict[str, Any]`: Pattern summary dictionary:
  - `by_category`: Counts by error category
  - `by_pattern`: Counts by error pattern
  - `by_severity`: Counts by severity level

**Behavior:**
- Groups errors by category, pattern, severity
- Calculates counts for each group
- Returns summary dictionary for display

### Workflows and Sequencing

#### Audit Trail Viewing Workflow

1. **Page Load:**
   - Load filter options (users, roasters, fields) from database
   - Initialize filters from session state or URL query parameters
   - Display filter bar with FilterBar component

2. **Filter Application:**
   - User selects filters (date range, user, roaster, coffee, field)
   - Click "Apply" button
   - Query database with filters
   - Flatten `manual_corrections` array (each correction = one row)
   - Display audit trail table

3. **Grouping:**
   - User selects grouping option (User, Field, Roaster, None)
   - Group audit entries by selected option
   - Display grouped table with collapsible groups
   - Show correction counts in group headers

4. **Pagination:**
   - Display 50 items per page
   - Store page number in session state
   - Pagination works with grouping (groups count as items)

5. **Export:**
   - User clicks "Export CSV" button
   - Generate CSV from filtered audit entries
   - Download CSV file

6. **Revert:**
   - User clicks "Revert This Change" button on audit entry
   - Confirm revert action
   - Call `revert_correction()` function
   - Update audit trail with revert entry
   - Refresh audit trail table

#### Enhanced Error Parsing Workflow

1. **Page Load:**
   - Load pattern rules from YAML file (cached in session state)
   - Query errors from `scrape_artifacts` table
   - Parse `validation_errors` JSON field (existing logic)

2. **Pattern Detection:**
   - For each error, call `detect_error_pattern()` with error message and pattern rules
   - Normalize error message (remove timestamps, IDs)
   - Match against pattern keywords (priority order)
   - Assign pattern, category, severity, retryable flag

3. **Error Enhancement:**
   - Add pattern detection results to error object
   - Normalize error message for grouping
   - Calculate pattern summary using `calculate_pattern_summary()`

4. **Display:**
   - Show pattern summary at top of errors page
   - Display enhanced error badges (pattern, category, severity)
   - Filter errors by pattern and severity (new filters)
   - Group similar errors together

5. **Pattern Summary Updates:**
   - Pattern summary updates based on current filters
   - Clickable pattern links filter errors by pattern
   - Show trends (e.g., "API Errors increased 50% in last hour")

## Non-Functional Requirements

### Performance

**Target Metrics:**
- Audit trail page load: <3 seconds for initial load
- Error parsing with pattern detection: <500ms per 100 errors
- Pattern rules loading: <100ms (cached after first load)
- Filter application: <1 second for filtered results
- CSV export: <2 seconds for 1000 audit entries

**Optimization Strategies:**
- Cache pattern rules in session state (load once per session)
- Cache filter options (users, roasters, fields) with `@st.cache_data(ttl=300)`
- Use pagination for large audit trail datasets (50 items per page)
- Lazy loading for expandable details (load on expand)
- Efficient JSON parsing (use `jsonb_array_elements()` for flattening)

**Performance Notes:**
- System handles ~200 roasters with 2000-3000 products efficiently
- No special optimization required (acceptable performance with current scale)
- Pattern detection runs on error data fetch (cached results)

### Security

**Audit Trail Security:**
- Audit trail data is read-only (no direct modification)
- Revert functionality requires explicit user action (confirmation)
- Username from form input (honor system for internal tool, no authentication required)
- Audit trail entries cannot be deleted (preserves full history)

**Error Data Security:**
- Error data is read-only (no direct modification)
- Pattern rules are configuration files (no user input validation needed)
- Error grouping and pattern detection are display-only (no data modification)

**Data Access:**
- All data accessed via Supabase client (Epic 1)
- RPC functions used for data updates (Epic 1)
- No direct database access (all queries via Supabase client)

### Reliability/Availability

**Error Handling:**
- Graceful handling when no audit trail data exists (empty state)
- Graceful handling when pattern rules file is missing (default patterns)
- Graceful handling when error parsing fails (fallback to basic parsing)
- Error messages displayed to user for failed operations

**Data Consistency:**
- Audit trail data is immutable (append-only)
- Revert operations create new audit entries (preserves history)
- Pattern detection is idempotent (same error = same pattern)

**Availability:**
- Audit trail page available when dashboard is running
- Pattern detection works with existing error data (no migration needed)
- Backward compatibility: Enhanced parsing works with existing errors

### Observability

**Logging:**
- Log audit trail queries (query parameters, result counts)
- Log pattern detection results (patterns detected, counts)
- Log revert operations (correction reverted, username, timestamp)
- Log CSV export operations (export count, timestamp)

**Metrics:**
- Track audit trail page views
- Track pattern detection performance (time per error)
- Track revert operations (count, success rate)
- Track CSV exports (count, size)

**Monitoring:**
- Monitor audit trail query performance (query time, result count)
- Monitor pattern detection performance (detection time, pattern distribution)
- Monitor error parsing performance (parsing time, error counts)

## Dependencies and Integrations

### Prerequisites

**Epic 1:**
- Supabase client (`supabase_client`)
- RPC function wrappers (`rpc_upsert_coffee`)

**Epic 6:**
- Manual data correction audit trail storage (Story 6.6)
- Error tracking page (Story 6.4)
- Component library (FilterBar, ExpandableTableRow, StatusBadge)
- Dashboard structure and patterns

### External Dependencies

**Python Packages:**
- `streamlit>=1.28.0` - Dashboard framework (from Epic 6)
- `supabase>=2.0.0` - Supabase client (from Epic 1)
- `pyyaml>=6.0.0` - YAML parsing for pattern rules
- `pandas>=2.0.0` - CSV generation (optional, can use built-in CSV module)

**Configuration Files:**
- `dashboard/config/error_patterns.yaml` - Pattern rules configuration (new file)

### Integration Points

**Epic 6 Integration:**
- Use existing FilterBar component for audit trail filters
- Use existing ExpandableTableRow component for audit trail details
- Use existing StatusBadge component for field changed badges
- Extend existing error parsing function in `dashboard/pages/errors.py`

**Database Integration:**
- Query `coffees` table for audit trail data
- Query `scrape_artifacts` table for error data
- Use Supabase JSON operators for filtering and flattening
- Use RPC functions for revert operations

## Acceptance Criteria (Authoritative)

### Story 8.1: Audit Trail Viewing & Reporting Page

**AC1:** Given dashboard is running and manual corrections exist in `coffees.notes_raw`, when I navigate to the audit trail page, then `dashboard/pages/audit_trail.py` displays filter bar with date range, user, roaster, coffee, field changed filters.

**AC2:** Given audit trail page is displayed, when I apply filters, then audit trail table shows filtered results with columns: Timestamp, User, Roaster, Coffee, Field Changed, Old Value → New Value, Actions.

**AC3:** Given audit trail table is displayed, when I click on expandable row, then details section shows full correction object, all fields changed, coffee ID, variant IDs, related corrections link, view coffee button, revert button.

**AC4:** Given audit trail table is displayed, when I select grouping option (User, Field, Roaster), then corrections are grouped with counts and collapsible groups.

**AC5:** Given audit trail table is displayed, when I navigate pages, then pagination works correctly with 50 items per page and grouping.

**AC6:** Given audit trail table is displayed, when I click "Export CSV" button, then CSV file is generated with all filtered audit entries and columns.

**AC7:** Given audit trail entry is displayed, when I click "Revert This Change" button, then correction is reverted (old value restored) and revert entry is added to audit trail.

**AC8:** Given filters are applied, when I reload page, then filters persist in session state and URL query parameters.

**AC9:** Given audit trail page is loading, when data is fetched, then loading states (skeleton table, loading spinner) are displayed.

**AC10:** Given no audit trail data exists, when I view audit trail page, then empty state message is displayed with "Clear Filters" button.

### Story 8.2: Enhanced Error Parsing & Pattern Detection

**AC1:** Given dashboard is running and errors exist in `scrape_artifacts.validation_errors`, when I view the errors page, then enhanced error parsing detects patterns, categorizes errors, assigns severity levels.

**AC2:** Given error parsing is enhanced, when errors are displayed, then error type badge shows detected category, severity badge shows detected severity, pattern badge shows detected pattern.

**AC3:** Given pattern rules are configured in `dashboard/config/error_patterns.yaml`, when errors are parsed, then pattern detection uses configurable rules for matching.

**AC4:** Given errors are parsed, when pattern summary is displayed, then pattern summary shows counts by category, pattern, severity with clickable filter links.

**AC5:** Given errors are parsed, when I filter by error pattern or severity, then errors are filtered by detected pattern and severity.

**AC6:** Given errors are parsed, when similar errors are grouped, then errors are grouped by normalized message pattern, error type, roaster, time window.

**AC7:** Given pattern rules file is missing, when errors are parsed, then default patterns are used and error is logged.

**AC8:** Given error parsing is enhanced, when errors are displayed, then error message shows human-readable description (not raw exception).

**AC9:** Given error parsing is enhanced, when errors are displayed, then error context shows what was happening when error occurred.

**AC10:** Given pattern detection is implemented, when errors are parsed, then pattern detection performance is acceptable (<500ms per 100 errors).

## Traceability Mapping

| AC | Spec Section | Component/API | Test Idea |
|----|--------------|---------------|-----------|
| AC1 (8.1) | Filter Bar | `dashboard/pages/audit_trail.py` - FilterBar component | Test filter bar displays with all filters |
| AC2 (8.1) | Audit Trail Table | `dashboard/pages/audit_trail.py` - Table rendering | Test table displays filtered results with correct columns |
| AC3 (8.1) | Expandable Details | `dashboard/pages/audit_trail.py` - ExpandableTableRow component | Test expandable row shows full correction details |
| AC4 (8.1) | Grouping | `dashboard/pages/audit_trail.py` - Grouping logic | Test grouping works correctly with counts |
| AC5 (8.1) | Pagination | `dashboard/pages/audit_trail.py` - Pagination logic | Test pagination works with grouping |
| AC6 (8.1) | Export | `dashboard/pages/audit_trail.py` - CSV export function | Test CSV export generates correct file |
| AC7 (8.1) | Revert | `dashboard/pages/audit_trail.py` - Revert function | Test revert restores old value and adds revert entry |
| AC8 (8.1) | Filter Persistence | `dashboard/pages/audit_trail.py` - Session state, URL params | Test filters persist on page reload |
| AC9 (8.1) | Loading States | `dashboard/pages/audit_trail.py` - Loading UI | Test loading states display during data fetch |
| AC10 (8.1) | Empty States | `dashboard/pages/audit_trail.py` - Empty state UI | Test empty state displays when no data |
| AC1 (8.2) | Pattern Detection | `dashboard/pages/errors.py` - Enhanced parsing function | Test pattern detection works for all error types |
| AC2 (8.2) | Enhanced Display | `dashboard/pages/errors.py` - Error badges | Test error badges show detected pattern, category, severity |
| AC3 (8.2) | Pattern Rules | `dashboard/config/error_patterns.yaml` - Pattern configuration | Test pattern rules are loaded and used correctly |
| AC4 (8.2) | Pattern Summary | `dashboard/pages/errors.py` - Pattern summary display | Test pattern summary shows counts and clickable links |
| AC5 (8.2) | Pattern Filtering | `dashboard/pages/errors.py` - Filter bar with pattern filters | Test pattern and severity filters work correctly |
| AC6 (8.2) | Error Grouping | `dashboard/pages/errors.py` - Error grouping logic | Test errors are grouped by pattern, type, roaster, time |
| AC7 (8.2) | Default Patterns | `dashboard/pages/errors.py` - Fallback logic | Test default patterns used when YAML file missing |
| AC8 (8.2) | Human-Readable Messages | `dashboard/pages/errors.py` - Message formatting | Test error messages are human-readable |
| AC9 (8.2) | Error Context | `dashboard/pages/errors.py` - Context display | Test error context shows operation details |
| AC10 (8.2) | Performance | `dashboard/pages/errors.py` - Pattern detection performance | Test pattern detection performance is acceptable |

## Risks, Assumptions, Open Questions

### Risks

**Risk 1: Performance with Large Audit Trail Datasets**
- **Description:** Large number of manual corrections could slow down audit trail page
- **Mitigation:** Use pagination (50 items per page), efficient JSON parsing, caching
- **Impact:** Medium (acceptable performance with current scale)

**Risk 2: Pattern Detection Accuracy**
- **Description:** Pattern detection may misclassify errors if patterns are too generic
- **Mitigation:** Use priority order (specific patterns first), test against sample errors, allow pattern rule updates
- **Impact:** Low (patterns are configurable, can be refined)

**Risk 3: JSON Parsing Errors**
- **Description:** Malformed JSON in `notes_raw` or `validation_errors` could cause parsing errors
- **Mitigation:** Graceful error handling, fallback to basic parsing, log parsing errors
- **Impact:** Low (graceful handling, fallback available)

### Assumptions

**Assumption 1: Audit Trail Data Format**
- Audit trail data in `coffees.notes_raw->>'manual_corrections'` follows expected format (array of correction objects)
- If format differs, parsing will need adjustment

**Assumption 2: Error Data Format**
- Error data in `scrape_artifacts.validation_errors` follows expected format (array of error objects)
- Enhanced parsing extends existing parsing logic (backward compatible)

**Assumption 3: Performance Requirements**
- System handles ~200 roasters with 2000-3000 products efficiently
- No special optimization required (acceptable performance with current scale)

**Assumption 4: User Identification**
- Username from form input (honor system for internal tool)
- No authentication required (assumed handled by deployment/infrastructure)

### Open Questions

**Question 1: Pattern Rule Updates**
- How often will pattern rules need updates?
- **Resolution:** Pattern rules are configurable YAML file, can be updated without code changes

**Question 2: Audit Trail Retention**
- How long should audit trail data be retained?
- **Resolution:** Out of scope for this epic (handled by database retention policies)

**Question 3: Revert Confirmation**
- Should revert operations require confirmation?
- **Resolution:** Yes, revert operations require explicit user confirmation (UX Spec section 6.4)

## Test Strategy Summary

### Unit Tests

**Audit Trail Page Tests:**
- Test `fetch_audit_trail()` function with various filters
- Test `export_audit_trail_csv()` function with sample data
- Test `revert_correction()` function with sample correction
- Test JSON parsing and flattening logic
- Test filter extraction (users, fields) from corrections

**Enhanced Error Parsing Tests:**
- Test `load_pattern_rules()` function with YAML file
- Test `detect_error_pattern()` function with various error messages
- Test `enhance_error_parsing()` function with sample errors
- Test `calculate_pattern_summary()` function with sample errors
- Test pattern matching priority order
- Test default patterns when YAML file missing

**Test Files:**
- `tests/unit/test_audit_trail.py`
- `tests/unit/test_enhanced_error_parsing.py`

### Integration Tests

**Audit Trail Integration Tests:**
- Test audit trail page with real database data
- Test filter application with database queries
- Test grouping with real audit trail data
- Test pagination with large datasets
- Test CSV export with real data
- Test revert operation with database updates

**Enhanced Error Parsing Integration Tests:**
- Test enhanced error parsing with real error data
- Test pattern detection with various error types
- Test pattern summary calculation with real errors
- Test pattern-based filtering with real errors
- Test error grouping with real errors

**Test Files:**
- `tests/integration/test_audit_trail_integration.py`
- `tests/integration/test_enhanced_error_parsing_integration.py`

### End-to-End Tests

**Audit Trail E2E Tests:**
- Test complete audit trail viewing workflow
- Test filter application and persistence
- Test grouping and pagination
- Test CSV export workflow
- Test revert operation workflow

**Enhanced Error Parsing E2E Tests:**
- Test enhanced error parsing on errors page
- Test pattern detection and display
- Test pattern summary and filtering
- Test error grouping and display

**Test Files:**
- `tests/e2e/test_audit_trail_e2e.py`
- `tests/e2e/test_enhanced_error_parsing_e2e.py`

---

*Generated: 2025-01-27*  
*Epic: 8 - Audit Trail & Enhanced Error Parsing*  
*Tech Spec Type: Epic Technical Specification*

