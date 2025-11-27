# Epic Technical Specification: Monitoring & Operations Dashboard

Date: 2025-01-XX
Author: SM Agent (BMAD BMM)
Epic ID: 6
Status: Draft

---

## Overview

Epic 6 builds a Streamlit-based monitoring and operations dashboard that provides visibility into scraping runs, error tracking, warning management, and manual data correction capabilities. This epic enables operations, data, and product teams to monitor system health, troubleshoot issues, and manually correct product data when automated extraction fails.

**Workflow Flow:**
- **Epic 1-4:** Core scraping components (adapters, extractors, database)
- **Epic 5:** Orchestration and scheduling (run lifecycle, automated cadences, manual triggers)
- **Epic 6:** Dashboard UI that displays run data, errors, warnings, and enables manual corrections
- **Epic 6:** Integration with orchestrator for manual run triggers
- **Epic 6:** Integration with Supabase for data queries and updates

The epic covers FR10 (Monitoring Dashboard), FR11 (Error Tracking & Alerts), and FR12 (Manual Data Correction), providing operational visibility and control over the scraping system.

**Critical Context:**
- Dashboard built with Streamlit (Python-native, rapid development)
- All data fetched from Supabase database (no direct file access)
- Manual run triggers call Epic 5 orchestrator functions
- Manual data corrections update database via RPC functions
- Dashboard follows UX Design Specification for consistent UI/UX
- Real-time updates via auto-refresh (configurable intervals)
- Responsive design: Mobile <768px, Tablet 768-1024px, Desktop >1024px

## Objectives and Scope

### In Scope

- **Streamlit App Structure:** Main app entry point, page routing, sidebar navigation, session state management, error handling, loading states
- **Dashboard Overview Page:** Key metrics cards (roasters, products, runs, errors), recent runs table, quick actions (manual run trigger), system status section
- **Run History Page:** Filterable run history table with expandable row details, pagination, export functionality
- **Error Tracking Page:** Error log table with filters (level, date, roaster, type), expandable error details, grouping options, retry functionality
- **Warning Tracking Page:** Warning log table with filters (type, date, roaster, confidence), data quality summary, expandable warning details, action buttons (Accept, Correct, Flag)
- **Manual Data Correction:** Roaster list table, product view, edit form modal with validation, preview changes, audit trail tracking
- **Logs Page:** Real-time and historical log viewer with filters (level, roaster, run ID, search), auto-refresh, follow mode, export functionality
- **Slack Alert Integration:** Slack webhook integration for critical error alerts (run failures, high error rates, system failures)
- **Component Library:** Reusable components (MetricCard, StatusBadge, FilterBar, ExpandableTableRow, EditFormModal)
- **Design System:** Color palette, typography, spacing system, responsive breakpoints, accessibility features

### Out of Scope

- Scraping orchestration logic (Epic 5)
- Database schema changes (Epic 1, 4)
- Image processing and ImageKit upload (Epic 7)
- Authentication and user management (assumed handled by deployment/infrastructure)
- Email notifications (Slack only for alerts)
- Advanced analytics and reporting (basic metrics only)
- Mobile app (web dashboard only)

## System Architecture Alignment

This epic implements the monitoring and operations layer of the architecture, building on Epic 1-5's components:

- **Dashboard Layer:** `dashboard/streamlit_app.py` - Main Streamlit app entry point
- **Page Layer:** `dashboard/pages/` - Individual dashboard pages (overview, runs, errors, warnings, logs, roasters)
- **Component Layer:** `dashboard/components/` - Reusable UI components (metrics, tables, forms)
- **Integration Points:**
  - **Epic 1 Input:** Supabase client (`supabase_client`), RPC functions (`rpc_upsert_coffee`, `rpc_upsert_variant`, `rpc_insert_price`)
  - **Epic 5 Input:** Manual run trigger (`trigger_manual_run`), run data from `scrape_runs` table
  - **Epic 6 Output:** Dashboard UI for monitoring, manual corrections, error tracking
  - **Database Input:** Queries to `roasters`, `coffees`, `variants`, `scrape_runs`, `scrape_artifacts` tables

The architecture follows Streamlit's component-based pattern with reusable components, session state for filters, and caching for performance. Dashboard integrates with Supabase for all data operations and Epic 5 orchestrator for manual run triggers.

## Detailed Design

### Services and Modules

| Module | File | Responsibilities | Inputs | Outputs | Owner |
|--------|------|------------------|--------|---------|-------|
| **Streamlit App** | `dashboard/streamlit_app.py` | Main app entry point, page routing, sidebar navigation | None (app entry point) | Dashboard UI | Dev |
| **Overview Page** | `dashboard/pages/overview.py` | Display system overview metrics, recent runs, quick actions | Supabase queries | Overview page UI | Dev |
| **Runs Page** | `dashboard/pages/runs.py` | Display run history with filters, expandable details | Supabase queries, filters | Runs page UI | Dev |
| **Errors Page** | `dashboard/pages/errors.py` | Display error logs with filters, expandable details, retry | Supabase queries, filters | Errors page UI | Dev |
| **Warnings Page** | `dashboard/pages/warnings.py` | Display warning logs with filters, data quality summary | Supabase queries, filters | Warnings page UI | Dev |
| **Roasters Page** | `dashboard/pages/roasters.py` | Display roaster list, product view, manual correction | Supabase queries, RPC calls | Roasters page UI | Dev |
| **Logs Page** | `dashboard/pages/logs.py` | Display real-time and historical logs with filters | Log queries, filters | Logs page UI | Dev |
| **MetricCard Component** | `dashboard/components/metrics.py` | Reusable metric card component | `value`, `label`, `trend`, `color`, `icon` | Metric card UI | Dev |
| **StatusBadge Component** | `dashboard/components/` | Reusable status badge component | `status`, `type`, `size` | Status badge UI | Dev |
| **FilterBar Component** | `dashboard/components/` | Reusable filter bar component | Filter config, callbacks | Filter bar UI | Dev |
| **ExpandableTableRow Component** | `dashboard/components/tables.py` | Reusable expandable table row | Row data, expanded state | Expandable row UI | Dev |
| **EditFormModal Component** | `dashboard/components/forms.py` | Reusable edit form modal | Form config, initial values, callbacks | Edit form modal UI | Dev |
| **Slack Notifier** | `src/notifications/slack.py` | Slack webhook integration for alerts | Alert level, message, context | Slack message sent | Dev |

### Data Models and Contracts

#### Run Record Schema

**Table: `scrape_runs`**

**Key Fields:**
- `id`: UUID (run ID)
- `source_id`: UUID (foreign key to `product_sources.id`)
- `roaster_id`: UUID (foreign key to `roasters.id`, via `product_sources`)
- `run_type`: Enum (`"full_cadence"`, `"price_cadence"`, `"single_roaster"`, `"manual"`)
- `status`: Enum (`"ok"`, `"partial"`, `"fail"`)
- `started_at`: Timestamp (run start time)
- `finished_at`: Timestamp (run finish time, nullable)
- `stats`: JSON object with statistics:
  ```json
  {
    "products_found": 50,
    "coffee_products": 45,
    "non_coffee_filtered": 5,
    "price_updates": 0,
    "errors": 0,
    "warnings": 2
  }
  ```

**Query Pattern:**
```python
# Get recent runs with roaster info
response = supabase.table("scrape_runs").select(
    "*, product_sources(roasters(*))"
).order("started_at", desc=True).limit(10).execute()
```

#### Error Record Schema

**Table: `scrape_artifacts`**

**Key Fields:**
- `id`: UUID (artifact ID)
- `run_id`: UUID (foreign key to `scrape_runs.id`)
- `product_id`: UUID (foreign key to products)
- `validation_status`: Enum (`"valid"`, `"invalid"`, `"warning"`)
- `validation_errors`: JSON array with error details:
  ```json
  [
    {
      "error_type": "API",
      "message": "Failed to fetch product data",
      "context": "Product discovery step",
      "traceback": "...",
      "timestamp": "2025-01-XXT..."
    }
  ]
  ```
- `validation_warnings`: JSON array with warning details:
  ```json
  [
    {
      "warning_type": "Low Confidence",
      "message": "Extraction confidence below threshold",
      "confidence": 0.65,
      "field": "roast_level",
      "extracted_value": "Medium",
      "timestamp": "2025-01-XXT..."
    }
  ]
  ```

**Query Pattern:**
```python
# Get errors for date range
response = supabase.table("scrape_artifacts").select(
    "*, scrape_runs(*, product_sources(roasters(*)))"
).eq("validation_status", "invalid").gte(
    "created_at", start_date
).lte("created_at", end_date).execute()
```

#### Coffee Record Schema

**Table: `coffees`**

**Key Fields:**
- `id`: UUID (coffee ID)
- `roaster_id`: UUID (foreign key to `roasters.id`)
- `name`: String (coffee name)
- `description`: Text (coffee description)
- `roast_level`: Enum (`"light"`, `"medium"`, `"dark"`, etc.)
- `process`: Enum (`"washed"`, `"natural"`, `"honey"`, etc.)
- `bean_species`: Enum (`"arabica"`, `"robusta"`, `"blend"`, etc.)
- `status`: Enum (`"active"`, `"discontinued"`, `"draft"`)
- `notes_raw`: JSON field for audit trail:
  ```json
  {
    "manual_correction": {
      "timestamp": "2025-01-XXT...",
      "user": "user_id",
      "changes": {
        "roast_level": "Medium -> Dark",
        "process": "Washed -> Natural"
      }
    }
  }
  ```

**RPC Function: `rpc_upsert_coffee()`**

**Required Parameters:**
- `p_coffee_data`: JSON object with coffee fields
- `p_roaster_id`: UUID string

**Returns:** `coffee_id` (UUID string)

**RPC Function: `rpc_upsert_variant()`**

**Required Parameters:**
- `p_variant_data`: JSON object with variant fields
- `p_coffee_id`: UUID string

**Returns:** `variant_id` (UUID string)

**RPC Function: `rpc_insert_price()`**

**Required Parameters:**
- `p_price_data`: JSON object with price fields
- `p_variant_id`: UUID string

**Returns:** `price_id` (UUID string)

### Dashboard Page Designs

#### Overview Page

**Location:** `dashboard/pages/overview.py`

**Components:**
- **Key Metrics Cards:** 4 cards in grid layout (Active Roasters, Active Products, Runs Today, Errors Today)
- **Recent Runs Table:** Last 10 runs with columns (Roaster, Status, Products Processed, Errors, Time)
- **Quick Actions:** Manual run trigger button, "View All Runs" link, "View Errors" link
- **System Status Section:** Last Full Cadence, Next Price Cadence, System Health indicator

**Data Queries:**
- Active roasters count: `SELECT COUNT(*) FROM roasters WHERE status = 'active'`
- Active products count: `SELECT COUNT(*) FROM coffees WHERE status = 'active'`
- Runs today count: `SELECT COUNT(*) FROM scrape_runs WHERE DATE(started_at) = CURRENT_DATE`
- Errors today count: `SELECT COUNT(*) FROM scrape_artifacts WHERE validation_status = 'invalid' AND DATE(created_at) = CURRENT_DATE`
- Recent runs: `SELECT * FROM scrape_runs ORDER BY started_at DESC LIMIT 10`

**Caching:**
- Metrics cached with `@st.cache_data(ttl=300)` (5-minute TTL)
- Auto-refresh every 30 seconds (configurable)

#### Runs Page

**Location:** `dashboard/pages/runs.py`

**Components:**
- **Filter Bar:** Date range, status, roaster, run type filters
- **Runs Table:** Columns (Run ID, Roaster, Type, Status, Products Processed, Coffee Products, Non-Coffee Filtered, Errors, Warnings, Started At, Duration)
- **Expandable Row Details:** Start/finish timestamps, duration, statistics, action links
- **Pagination:** 50 items per page
- **Export Button:** Export filtered results as CSV

**Data Queries:**
- Filtered runs: `SELECT * FROM scrape_runs WHERE [filters] ORDER BY started_at DESC`
- Join with `product_sources` and `roasters` for roaster name

**Filter Persistence:**
- Filters stored in `st.session_state`
- URL query parameters for shareable URLs

#### Errors Page

**Location:** `dashboard/pages/errors.py`

**Components:**
- **Filter Bar:** Error level, date range, roaster, error type, group by option
- **Error Log Table:** Columns (Time, Roaster, Error Type, Message, Actions)
- **Expandable Error Details:** Full error message, context, traceback (collapsible), related entities, action buttons
- **Error Grouping:** Optional grouping by type or roaster
- **Export Button:** Export filtered errors as CSV

**Data Queries:**
- Errors: `SELECT * FROM scrape_artifacts WHERE validation_status = 'invalid' OR validation_errors IS NOT NULL`
- Parse `validation_errors` JSON field for structured error data

**Error Parsing:**
```python
# Parse validation_errors JSON
errors = artifact["validation_errors"]
for error in errors:
    error_type = error["error_type"]
    message = error["message"]
    context = error.get("context")
    traceback = error.get("traceback")
```

#### Warnings Page

**Location:** `dashboard/pages/warnings.py`

**Components:**
- **Data Quality Summary:** Collapsible section with metrics (Low Confidence count, Missing Fields count, Extraction Issues count, Validation Warnings count)
- **Filter Bar:** Warning type, date range, roaster, confidence threshold slider
- **Warning Log Table:** Columns (Time, Roaster, Warning Type, Product, Confidence Score)
- **Expandable Warning Details:** Warning type, description, affected product, confidence score, affected fields, extracted value, source data reference, action buttons
- **Export Button:** Export filtered warnings as CSV

**Data Queries:**
- Warnings: `SELECT * FROM scrape_artifacts WHERE validation_status = 'warning' OR validation_warnings IS NOT NULL`
- Parse `validation_warnings` JSON field for structured warning data

**Confidence Color Coding:**
- Red: `< 0.7`
- Amber: `0.7 - 0.9`
- Green: `> 0.9`

#### Roasters Page (Manual Data Correction)

**Location:** `dashboard/pages/roasters.py`

**Components:**
- **Roaster List Table:** Columns (Name, Platform, Status, Products Count, Last Run)
- **Roaster Details (Expanded):** Configuration, statistics, actions (View Products, Edit Config, Trigger Run)
- **Product View:** Product list table with filters, product detail view, edit button
- **Edit Form Modal:** Form fields for coffee and variant data, validation, preview changes, save/cancel buttons

**Data Queries:**
- Roasters: `SELECT * FROM roasters ORDER BY name`
- Products: `SELECT * FROM coffees WHERE roaster_id = ? ORDER BY name`

**Manual Correction Flow:**
1. User navigates to roaster → product view
2. User clicks "Edit" button
3. Edit form modal opens with pre-populated fields
4. User modifies fields
5. User clicks "Preview Changes" (shows diff)
6. User clicks "Save"
7. Form validates input
8. RPC calls update database (`rpc_upsert_coffee`, `rpc_upsert_variant`, `rpc_insert_price`)
9. Audit trail updated in `coffees.notes_raw` JSON field
10. Success toast notification, modal closes

**Audit Trail Format:**
```json
{
  "manual_correction": {
    "timestamp": "2025-01-XXT12:00:00Z",
    "user": "user_id",
    "changes": {
      "roast_level": "Medium -> Dark",
      "process": "Washed -> Natural"
    }
  }
}
```

#### Logs Page

**Location:** `dashboard/pages/logs.py`

**Components:**
- **Filter Bar:** Log level, roaster, run ID, search (full-text)
- **Log Viewer:** Monospace font, color-coded by level, collapsible JSON context
- **Features:** Auto-refresh toggle, follow mode toggle, export button, clear button

**Data Queries:**
- Logs: Query from database or log files (depending on implementation)
- Structured JSON logs with timestamp, level, module, message, context

**Log Format:**
```
[TIMESTAMP] [LEVEL] [MODULE] Message
{
  "context": {...}
}
```

**Color Coding:**
- DEBUG: Gray
- INFO: Blue `#1E88E5`
- WARNING: Amber `#FB8C00`
- ERROR: Red `#E53935`
- CRITICAL: Dark red

### Component Library Design

#### MetricCard Component

**Location:** `dashboard/components/metrics.py`

**Props:**
- `value`: Number or string (metric value)
- `label`: String (metric label)
- `trend`: Optional dict with `direction` ("up"/"down") and `percentage` (float)
- `color`: Optional string (color override)
- `icon`: Optional string (icon name)

**Usage:**
```python
metric_card(value=45, label="Active Roasters", trend={"direction": "up", "percentage": 5.2})
```

#### StatusBadge Component

**Location:** `dashboard/components/` (new file or existing)

**Props:**
- `status`: String (status value: "ok", "partial", "fail", etc.)
- `type`: Optional string (badge type: "run", "error", "warning")
- `size`: Optional string ("small", "medium", "large")

**Usage:**
```python
status_badge(status="ok", type="run", size="medium")
```

#### FilterBar Component

**Location:** `dashboard/components/` (new file or existing)

**Props:**
- `filters`: List of filter config dicts
- `on_apply`: Callback function
- `on_reset`: Callback function

**Filter Config Format:**
```python
filters = [
    {"key": "date_range", "type": "date_range", "label": "Date Range"},
    {"key": "status", "type": "multiselect", "label": "Status", "options": ["ok", "partial", "fail"]},
    {"key": "roaster", "type": "searchable_select", "label": "Roaster", "options": roaster_list}
]
```

#### ExpandableTableRow Component

**Location:** `dashboard/components/tables.py`

**Props:**
- `row_data`: Dict (row data)
- `expanded`: Boolean (expanded state)
- `on_toggle`: Callback function
- `details_component`: Optional component for expanded content

**Usage:**
```python
expandable_table_row(
    row_data=run_data,
    expanded=expanded_state,
    on_toggle=toggle_handler,
    details_component=run_details_component
)
```

#### EditFormModal Component

**Location:** `dashboard/components/forms.py`

**Props:**
- `title`: String (modal title)
- `fields`: List of field config dicts
- `initial_values`: Dict (initial form values)
- `on_submit`: Callback function
- `on_cancel`: Callback function
- `validation`: Optional validation function

**Field Config Format:**
```python
fields = [
    {"key": "name", "type": "text", "label": "Name", "required": True},
    {"key": "roast_level", "type": "select", "label": "Roast Level", "options": ["light", "medium", "dark"], "required": True},
    {"key": "description", "type": "textarea", "label": "Description", "required": False}
]
```

### Design System Implementation

#### Color Palette

**Primary Colors:**
- Primary Blue: `#1E88E5`
- Success Green: `#43A047`
- Warning Amber: `#FB8C00`
- Error Red: `#E53935`

**Neutral Colors:**
- Background: `#FFFFFF`
- Card Background: `#FFFFFF`
- Table Header: `#F5F5F5`
- Table Row Alternate: `#FAFAFA`
- Hover Highlight: `#E3F2FD`
- Border: `#E0E0E0`

**Implementation:**
- CSS variables in `dashboard/styles/` directory
- Load via `st.markdown()` with `unsafe_allow_html=True` or Streamlit config

#### Typography

**Font Stack:**
- System font stack: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`
- Monospace: `"SF Mono", "Monaco", "Consolas", monospace` (for logs)

**Sizes:**
- H1: 32px
- H2: 24px
- Body: 16px
- Small: 14px

**Implementation:**
- CSS in `dashboard/styles/` directory

#### Spacing System

**Base Unit:** 8px

**Common Spacings:**
- Card padding: 24px
- Form field spacing: 16px
- Button padding: 12px 24px
- Table cell padding: 12px vertical, 16px horizontal

**Implementation:**
- CSS in `dashboard/styles/` directory

#### Responsive Breakpoints

**Mobile:** `< 768px`
- Stacked cards
- Full-width inputs
- Horizontal scroll for tables

**Tablet:** `768px - 1024px`
- 2-column grid for metrics
- Responsive table layout

**Desktop:** `> 1024px`
- 4-column grid for metrics
- Full table layout

**Implementation:**
- CSS media queries in `dashboard/styles/` directory

#### Accessibility

**Keyboard Navigation:**
- Tab order: Logical flow through interactive elements
- Focus indicators: Visible focus outline (`#1E88E5` with 2px outline)
- Escape key: Closes modals

**ARIA Labels:**
- All interactive elements have ARIA labels
- Form fields have associated labels
- Status badges have ARIA labels

**Focus Management:**
- Focus trap in modals (focus stays within modal)
- Focus returns to trigger element after modal closes

**Implementation:**
- HTML attributes and CSS in components

## Integration Points

### Epic 1 Integration

**Supabase Client:**
- `supabase_client.get_client()` - Get Supabase client instance
- Used for all database queries

**RPC Functions:**
- `rpc_upsert_coffee(coffee_data, roaster_id)` - Update/create coffee record
- `rpc_upsert_variant(variant_data, coffee_id)` - Update/create variant record
- `rpc_insert_price(price_data, variant_id)` - Insert price record

### Epic 5 Integration

**Manual Run Trigger:**
- `trigger_manual_run(roaster_id: str) -> str` - Trigger manual run for specific roaster
- Returns `run_id` immediately (run executes asynchronously)
- Called from Overview page "Trigger Manual Run" button and Roasters page "Trigger Run" button

**Run Data:**
- Dashboard queries `scrape_runs` table for run history
- Displays run status, statistics, errors, warnings
- Run data includes: `run_id`, `source_id`, `roaster_id`, `run_type`, `status`, `started_at`, `finished_at`, `stats`

### Database Integration

**Tables Queried:**
- `roasters` - Roaster information
- `coffees` - Coffee product records
- `variants` - Variant records
- `scrape_runs` - Run history
- `scrape_artifacts` - Error and warning records
- `product_sources` - Product source configuration

**Query Patterns:**
- Aggregations: `COUNT(*)`, `SUM()`, `AVG()`
- Joins: `scrape_runs` → `product_sources` → `roasters`
- Filters: Date range, status, roaster, run type
- Sorting: By date (newest first), by status, by roaster name

**Caching Strategy:**
- `@st.cache_data(ttl=300)` for metrics (5-minute TTL)
- `@st.cache_data(ttl=60)` for filter options (1-minute TTL)
- Stale-while-revalidate for table data

## Error Handling

### Dashboard Error Handling

**Error Categories:**
1. **Database Connection Errors:** Supabase connection lost, query timeout
2. **Data Validation Errors:** Invalid form input, enum validation failures
3. **RPC Function Errors:** RPC call failures, constraint violations
4. **Orchestrator Errors:** Manual run trigger failures

**Error Handling Strategy:**
- **Database Errors:** Show error message with retry button, log error
- **Validation Errors:** Inline validation errors below fields, disable submit until valid
- **RPC Errors:** Show error message in modal/form, log error, keep form open
- **Orchestrator Errors:** Show error toast notification, log error

**Error Display:**
- Error messages: User-friendly, not raw exceptions
- Error boundaries: Wrap page functions in try/except blocks
- Retry buttons: Available for transient errors
- Loading states: Show loading spinner during operations

### Component Error Handling

**MetricCard Errors:**
- Handle missing data gracefully (show "N/A" or 0)
- Handle calculation errors (show error message)

**Table Errors:**
- Handle empty results (show empty state message)
- Handle pagination errors (reset to first page)
- Handle sorting errors (reset to default sort)

**Form Errors:**
- Client-side validation before API call
- Server-side validation errors displayed inline
- Field-level error messages

## Performance Considerations

### Page Load Performance

**Target Metrics:**
- Overview page: <2 seconds initial load
- Runs page: <3 seconds initial load
- Errors/Warnings pages: <3 seconds initial load
- Logs page: <2 seconds initial load

**Optimization Strategies:**
- Caching: `@st.cache_data()` for metrics and filter options
- Pagination: 50 items per page (reduces data transfer)
- Lazy loading: Load data on demand (expandable rows)
- Query optimization: Use indexes, limit result sets

### Real-Time Updates

**Auto-Refresh:**
- Overview page: 30 seconds (configurable)
- Logs page: 5s, 10s, 30s options (configurable)
- Use `st.rerun()` with `time.sleep()` or Streamlit's auto-refresh mechanism

**Follow Mode:**
- Logs page: Auto-scroll to bottom for real-time viewing
- Use JavaScript or Streamlit's scroll behavior

### Large Dataset Handling

**Pagination:**
- 50 items per page (configurable)
- Store page number in `st.session_state`
- Use `st.pagination` or manual pagination controls

**Virtual Scrolling:**
- For very long logs, consider pagination or virtual scrolling
- Streamlit doesn't natively support virtual scrolling, use pagination instead

**Export Performance:**
- Export filtered results only (not all data)
- Generate CSV on-demand (not pre-computed)
- Use streaming for large exports

## Dependencies

### Prerequisites

**Epic 1:**
- Supabase client (`supabase_client`)
- RPC function wrappers (`rpc_upsert_coffee`, `rpc_upsert_variant`, `rpc_insert_price`)

**Epic 5:**
- Manual run trigger (`trigger_manual_run`)
- Run data in `scrape_runs` table

### External Dependencies

**Streamlit:**
- Version: 1.28.0+
- Package: `streamlit`
- Usage: Main dashboard framework, components, session state, caching

**Supabase:**
- Version: 2.0.0+
- Package: `supabase`
- Usage: Database queries, RPC function calls

**Requests:**
- Version: 2.31.0+
- Package: `requests`
- Usage: Slack webhook integration (optional)

### Python Dependencies

**Required:**
- `streamlit>=1.28.0` - Dashboard framework
- `supabase>=2.0.0` - Database client
- `requests>=2.31.0` - HTTP client for Slack webhooks

**Optional:**
- `pandas>=2.0.0` - Data manipulation for exports (if needed)
- `python-dateutil>=2.8.0` - Date parsing (if needed)

## Out of Scope

- Scraping orchestration logic (Epic 5)
- Database schema changes (Epic 1, 4)
- Image processing and ImageKit upload (Epic 7)
- Authentication and user management (assumed handled by deployment/infrastructure)
- Email notifications (Slack only for alerts)
- Advanced analytics and reporting (basic metrics only)
- Mobile app (web dashboard only)
- Real-time WebSocket connections (use polling/auto-refresh instead)
- Advanced search functionality (basic filters only)
- Data export to other formats (CSV only)

## Acceptance Criteria (Authoritative)

1. **AC6.1:** Streamlit app structure includes main app entry point (`dashboard/streamlit_app.py`), page routing using Streamlit `pages/` directory, sidebar navigation with page links, session state management for filters and selections, error handling wrapper (try/except blocks), loading state management, Streamlit app settings (page title, icon, layout), all page files exist (overview.py, runs.py, roasters.py, errors.py, warnings.py, logs.py), component library structure exists (components/ directory with metrics.py, tables.py, forms.py), custom CSS exists in `dashboard/styles/` directory

2. **AC6.2:** Dashboard overview page displays key metrics cards (Active Roasters, Active Products, Runs Today, Errors Today) in 4-column grid, displays recent runs table (last 10 runs with columns: Roaster, Status, Products Processed, Errors, Time), provides quick actions (manual run trigger button, "View All Runs" link, "View Errors" link), displays system status section (Last Full Cadence, Next Price Cadence, System Health indicator), caches metrics with `@st.cache_data(ttl=300)`, auto-refreshes every 30 seconds (configurable)

3. **AC6.3:** Run history page displays filterable run history table with columns (Run ID, Roaster, Type, Status, Products Processed, Coffee Products, Non-Coffee Filtered, Errors, Warnings, Started At, Duration), provides filter bar (date range, status, roaster, run type filters), supports expandable row details (start/finish timestamps, duration, statistics, action links), implements pagination (50 items per page), provides export functionality (export filtered results as CSV), persists filters in `st.session_state` and URL query parameters

4. **AC6.4:** Error tracking page displays error log table with columns (Time, Roaster, Error Type, Message, Actions), provides filter bar (error level, date range, roaster, error type, group by option), supports expandable error details (full error message, context, traceback collapsible, related entities, action buttons), supports error grouping (optional grouping by type or roaster), provides export functionality (export filtered errors as CSV), parses `validation_errors` JSON field for structured error data

5. **AC6.5:** Warning tracking page displays data quality summary (collapsible section with metrics: Low Confidence count, Missing Fields count, Extraction Issues count, Validation Warnings count), displays warning log table with columns (Time, Roaster, Warning Type, Product, Confidence Score), provides filter bar (warning type, date range, roaster, confidence threshold slider), supports expandable warning details (warning type, description, affected product, confidence score, affected fields, extracted value, source data reference, action buttons), provides action buttons (Accept, Correct, Flag), provides export functionality (export filtered warnings as CSV), parses `validation_warnings` JSON field for structured warning data

6. **AC6.6:** Manual data correction displays roaster list table with columns (Name, Platform, Status, Products Count, Last Run), displays roaster details (expanded: configuration, statistics, actions), displays product view (product list table with filters, product detail view, edit button), provides edit form modal (form fields for coffee and variant data, validation, preview changes, save/cancel buttons), validates form input (client-side validation before API call, enum validation against database enums), updates database via RPC calls (`rpc_upsert_coffee`, `rpc_upsert_variant`, `rpc_insert_price`), tracks audit trail in `coffees.notes_raw` JSON field (mandatory, not optional), provides undo functionality (store previous values, allow undo within 5 seconds)

7. **AC6.7:** Logs page displays real-time and historical log viewer with filters (log level, roaster, run ID, search full-text), provides auto-refresh toggle (5s, 10s, 30s options configurable), provides follow mode toggle (auto-scroll to bottom for real-time viewing), displays logs with color coding by level (DEBUG: Gray, INFO: Blue, WARNING: Amber, ERROR: Red, CRITICAL: Dark red), displays logs in monospace font with collapsible JSON context, provides export functionality (export filtered logs as text file), provides clear button

8. **AC6.8:** Slack alert integration sends alerts via Slack webhook using `requests.post()` with JSON payload, includes message format (title, message, context fields, timestamp), handles errors gracefully (don't raise exceptions, log errors instead), configures via `SLACK_WEBHOOK_URL` environment variable (optional), supports alert levels (`"error"`, `"warning"`, `"info"`), sends alerts for critical errors (run failures, high error rates >10%, system failures)

9. **AC6.9:** Component library includes reusable components (MetricCard, StatusBadge, FilterBar, ExpandableTableRow, EditFormModal), all components follow design system (color palette, typography, spacing, responsive breakpoints), all components support accessibility features (keyboard navigation, ARIA labels, focus indicators), components are documented with props and usage examples

10. **AC6.10:** Design system implements color palette (Primary Blue `#1E88E5`, Success Green `#43A047`, Warning Amber `#FB8C00`, Error Red `#E53935`), implements typography (System font stack, H1 32px, H2 24px, Body 16px), implements spacing system (8px base unit, card padding 24px, form field spacing 16px), implements responsive breakpoints (Mobile <768px, Tablet 768-1024px, Desktop >1024px), implements accessibility features (keyboard navigation, ARIA labels, focus indicators), loads CSS via `st.markdown()` with `unsafe_allow_html=True` or Streamlit config

## Traceability Mapping

| AC | Spec Section | Component/API | Test Idea |
|----|--------------|---------------|-----------|
| AC6.1 | Streamlit App Structure | `dashboard/streamlit_app.py`, `dashboard/pages/`, `dashboard/components/` | Test app entry point, page routing, sidebar navigation, session state, error handling, loading states, page files exist, component library structure |
| AC6.2 | Dashboard Overview Page | `dashboard/pages/overview.py`, `MetricCard` component | Test metrics cards display, recent runs table, quick actions, system status, caching, auto-refresh |
| AC6.3 | Run History Page | `dashboard/pages/runs.py`, `FilterBar` component, `ExpandableTableRow` component | Test run history table, filters, expandable rows, pagination, export, filter persistence |
| AC6.4 | Error Tracking Page | `dashboard/pages/errors.py`, error parsing logic | Test error log table, filters, expandable error details, error grouping, export, JSON parsing |
| AC6.5 | Warning Tracking Page | `dashboard/pages/warnings.py`, warning parsing logic | Test data quality summary, warning log table, filters, expandable warning details, action buttons, export, JSON parsing |
| AC6.6 | Manual Data Correction | `dashboard/pages/roasters.py`, `EditFormModal` component, RPC calls | Test roaster list, product view, edit form modal, form validation, preview changes, RPC calls, audit trail, undo |
| AC6.7 | Logs Page | `dashboard/pages/logs.py`, log viewer | Test log viewer, filters, auto-refresh, follow mode, color coding, export, clear button |
| AC6.8 | Slack Alert Integration | `src/notifications/slack.py`, `send_slack_alert()` | Test webhook integration, message format, error handling, alert levels, critical error detection |
| AC6.9 | Component Library | `dashboard/components/`, all component files | Test component props, design system compliance, accessibility features, usage examples |
| AC6.10 | Design System | `dashboard/styles/`, CSS files | Test color palette, typography, spacing, responsive breakpoints, accessibility, CSS loading |

## Risks, Assumptions, Open Questions

### Risks

1. **R1: Dashboard Performance** - Risk: Dashboard pages load slowly with large datasets, causing poor user experience
   - Mitigation: Implement caching (`@st.cache_data`), pagination (50 items per page), lazy loading, query optimization
   - Impact: Medium - Could cause user frustration

2. **R2: Real-Time Updates** - Risk: Auto-refresh causes excessive database queries or performance issues
   - Mitigation: Configurable refresh intervals, caching, efficient queries, monitor query performance
   - Impact: Medium - Could cause database load issues

3. **R3: Manual Data Correction Errors** - Risk: Manual corrections introduce data errors or break data integrity
   - Mitigation: Form validation, enum validation, preview changes, audit trail, undo functionality
   - Impact: High - Could cause data quality issues

4. **R4: Slack Alert Failures** - Risk: Slack alerts fail silently, causing missed critical error notifications
   - Mitigation: Error handling, logging, fallback mechanisms, monitoring alert delivery
   - Impact: Medium - Could cause missed critical alerts

5. **R5: Component Library Consistency** - Risk: Components don't follow design system consistently
   - Mitigation: Design system documentation, component library structure, code review, testing
   - Impact: Low - Could cause UI inconsistencies

6. **R6: Responsive Design Issues** - Risk: Dashboard doesn't work well on mobile or tablet devices
   - Mitigation: Responsive breakpoints, mobile-first design, testing on different screen sizes
   - Impact: Medium - Could limit dashboard accessibility

### Assumptions

1. **A1:** Streamlit library remains stable and compatible with required features
2. **A2:** Supabase client and RPC functions are stable and available
3. **A3:** Epic 5 manual run trigger function is available and stable
4. **A4:** Database tables (`scrape_runs`, `scrape_artifacts`, `coffees`, `variants`) are stable
5. **A5:** Authentication and user management handled by deployment/infrastructure
6. **A6:** System has sufficient resources to handle dashboard queries and real-time updates
7. **A7:** Network connectivity is reliable (retry logic handles transient failures)
8. **A8:** Slack webhook URL is available and configured (optional)
9. **A9:** Users have modern browsers with JavaScript enabled
10. **A10:** Design system CSS loads correctly via Streamlit's mechanism

### Open Questions

1. **Q1:** Should dashboard support real-time WebSocket connections for live updates?
   - **Decision:** No - Use polling/auto-refresh instead (simpler, sufficient for monitoring needs)
   - **Rationale:** WebSocket adds complexity, polling is sufficient for monitoring dashboard

2. **Q2:** How should we handle authentication and user management?
   - **Decision:** Assumed handled by deployment/infrastructure (not in Epic 6 scope)
   - **Rationale:** Authentication is infrastructure concern, not dashboard feature

3. **Q3:** Should dashboard support advanced analytics and reporting?
   - **Decision:** No - Basic metrics only (advanced analytics out of scope)
   - **Rationale:** Focus on monitoring and operations, not analytics

4. **Q4:** How should we handle large log files in logs page?
   - **Decision:** Use pagination and filtering (not load all logs at once)
   - **Rationale:** Prevents performance issues, allows efficient log viewing

5. **Q5:** Should manual corrections support bulk edits?
   - **Decision:** No - Single product edits only (bulk edits out of scope)
   - **Rationale:** Focus on individual corrections, bulk edits can be added later if needed

## Test Strategy Summary

### Test Levels

1. **Unit Tests:**
   - Component functions (MetricCard, StatusBadge, FilterBar, ExpandableTableRow, EditFormModal)
   - Page functions (data queries, filtering, pagination, export)
   - Form validation logic
   - Error parsing logic (JSON field parsing)
   - Slack notification function

2. **Integration Tests:**
   - End-to-end page flows (overview → runs → errors)
   - Database query integration (Supabase client, RPC calls)
   - Manual run trigger integration (Epic 5 orchestrator)
   - Manual data correction flow (form → validation → RPC → audit trail)
   - Slack alert integration (webhook calls)

3. **Test Coverage:**
   - Target: 70%+ code coverage for dashboard pages and components
   - Focus: Critical paths (data queries, form validation, RPC calls, error handling)
   - Edge cases: Empty results, invalid filters, RPC failures, network errors, large datasets

### Test Frameworks

- **pytest** - Unit and integration testing
- **pytest-mock** - Mocking Supabase client, RPC calls, Epic 5 orchestrator
- **streamlit-testing** - Streamlit component testing (if available)
- **fixtures** - Sample run data, error data, warning data, coffee data

### Critical Test Scenarios

1. **Dashboard Overview Page:**
   - Metrics cards display correct values
   - Recent runs table displays last 10 runs
   - Quick actions (manual run trigger, navigation links)
   - System status displays correct information
   - Caching works correctly (5-minute TTL)
   - Auto-refresh updates data every 30 seconds

2. **Run History Page:**
   - Run history table displays filtered runs
   - Filters work correctly (date range, status, roaster, run type)
   - Expandable rows show/hide details
   - Pagination works correctly (50 items per page)
   - Export generates correct CSV
   - Filter persistence (session state, URL parameters)

3. **Error Tracking Page:**
   - Error log table displays errors from `validation_errors` JSON
   - Filters work correctly (error level, date range, roaster, error type)
   - Expandable error details show full error information
   - Error grouping works correctly
   - Export generates correct CSV
   - JSON parsing handles malformed data gracefully

4. **Warning Tracking Page:**
   - Data quality summary displays correct metrics
   - Warning log table displays warnings from `validation_warnings` JSON
   - Filters work correctly (warning type, date range, roaster, confidence threshold)
   - Expandable warning details show full warning information
   - Action buttons work correctly (Accept, Correct, Flag)
   - Export generates correct CSV
   - JSON parsing handles malformed data gracefully

5. **Manual Data Correction:**
   - Roaster list displays all roasters
   - Product view displays products for selected roaster
   - Edit form modal opens with pre-populated fields
   - Form validation works correctly (required fields, enum validation)
   - Preview changes shows diff correctly
   - RPC calls update database correctly
   - Audit trail tracks changes in `notes_raw` JSON field
   - Undo functionality works within 5 seconds

6. **Logs Page:**
   - Log viewer displays logs correctly
   - Filters work correctly (log level, roaster, run ID, search)
   - Auto-refresh updates logs at configured intervals
   - Follow mode auto-scrolls to bottom
   - Color coding works correctly by log level
   - Export generates correct text file
   - Clear button clears displayed logs

7. **Slack Alert Integration:**
   - Webhook integration sends alerts correctly
   - Message format includes all required fields
   - Error handling doesn't raise exceptions
   - Alert levels work correctly (error, warning, info)
   - Critical error detection triggers alerts

8. **Component Library:**
   - All components render correctly with props
   - Components follow design system (colors, typography, spacing)
   - Components support accessibility features
   - Components handle edge cases (missing data, errors)

9. **Design System:**
   - Color palette applied correctly
   - Typography styles applied correctly
   - Spacing system applied correctly
   - Responsive breakpoints work correctly
   - Accessibility features work correctly
   - CSS loads correctly via Streamlit

10. **Error Handling:**
    - Database connection errors show error message with retry button
    - Validation errors show inline error messages
    - RPC errors show error message in modal/form
    - Orchestrator errors show error toast notification
    - Network errors handled gracefully

## Implementation Notes

### Story 6.1: Streamlit App Structure

**Status:** ⏳ Drafted

**Key Implementation Details:**
- Main app entry point: `dashboard/streamlit_app.py`
- Page routing: Use Streamlit's `pages/` directory for automatic routing
- Sidebar navigation: Use Streamlit's built-in sidebar with page links
- Session state: Use `st.session_state` for filters and selections
- Error handling: Wrap page functions in try/except blocks
- Loading states: Use skeleton screens during data fetching
- Design system: CSS in `dashboard/styles/` directory

### Story 6.2: Dashboard Overview Page

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Metrics cards: Use `MetricCard` component in 4-column grid
- Recent runs table: Query last 10 runs, display with `StatusBadge` components
- Quick actions: Manual run trigger button calls `trigger_manual_run()`
- System status: Query last full cadence and next price cadence from scheduler
- Auto-refresh: Updates every 30 seconds (configurable)
- Caching: Metrics cached with `@st.cache_data(ttl=300)`

### Story 6.3: Run History Page

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Filter bar: Use `FilterBar` component with date range, status, roaster, run type filters
- Runs table: Query `scrape_runs` table with joins to `product_sources` and `roasters`
- Expandable rows: Use `ExpandableTableRow` component for run details
- Pagination: 50 items per page, store page in `st.session_state`
- Export: Generate CSV from filtered results
- Filter persistence: Store filters in `st.session_state`, URL query parameters for shareable URLs

### Story 6.4: Error Tracking Page

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Error parsing: Parse `validation_errors` JSON field for structured error data
- Error display: Use custom component with color coding (red for errors, dark red for critical)
- Traceback: Use `st.expander` or custom collapsible component, monospace font
- Grouping: Use `st.selectbox` for group by option, group data in Python before rendering
- Retry: Call `trigger_manual_run()` from Epic 5 with same roaster
- Export: Generate CSV from filtered errors

### Story 6.5: Warning Tracking Page

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Warning parsing: Parse `validation_warnings` JSON field for structured warning data
- Confidence display: Use color-coded badge component (red/amber/green based on threshold)
- Summary metrics: Aggregate warnings by type, calculate counts
- Actions: "Accept" updates warning status, "Correct" opens edit form modal (Story 6.6), "Flag" marks for review
- Export: Generate CSV from filtered warnings

### Story 6.6: Manual Data Correction

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Edit form modal: Use `EditFormModal` component with form config, initial values, callbacks
- Form validation: Client-side validation before API call, enum validation against database enums
- Preview changes: Show diff view (old vs new values) before save
- RPC calls: Update database via `rpc_upsert_coffee`, `rpc_upsert_variant`, `rpc_insert_price`
- Audit trail: Always track manual corrections in `coffees.notes_raw` JSON field (mandatory, not optional)
- Undo: Store previous values, allow undo within 5 seconds

### Story 6.7: Logs Page

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Log source: Query logs from database or log files (depending on implementation)
- Log format: Structured JSON logs with timestamp, level, module, message, context
- Color coding: Use CSS classes or inline styles for log level colors
- Auto-refresh: Use `st.rerun()` with `time.sleep()` or Streamlit's auto-refresh mechanism
- Follow mode: Use JavaScript or Streamlit's scroll behavior to auto-scroll to bottom
- Export: Generate text file with filtered logs, use `st.download_button` for download

### Story 6.8: Slack Alert Integration

**Status:** ⏳ Backlog

**Key Implementation Details:**
- Slack webhook: Use `requests.post()` to send JSON payload
- Message format: Include title, message, context fields, timestamp
- Error handling: Don't raise exceptions, log errors instead
- Configuration: `SLACK_WEBHOOK_URL` environment variable (optional)
- Alert levels: `"error"`, `"warning"`, `"info"`
- Critical errors: Run failures, high error rates (>10%), system failures

## Reference Documents

- **Epic 5 Tech Spec:** `docs/sprint-artifacts/tech-spec-epic-5.md` (orchestrator integration)
- **Epic 5 Retrospective:** `docs/sprint-artifacts/epic-5-retro-2025-01-XX.md` (preparation tasks)
- **Epics Document:** `docs/epics.md` (Epic 6 story definitions)
- **Architecture:** `docs/architecture.md` (dashboard structure, component patterns)
- **UX Design Specification:** `docs/ux-design-specification.md` (complete UX design with components, layouts, accessibility)
- **RPC Functions:** `docs/db/rpc.md` (RPC function signatures)
- **Database Tables:** `docs/db/tables.md` (table schemas, especially `scrape_runs`, `scrape_artifacts`, `coffees`, `variants`)

