# UX Design Specification
**Project:** ICB Scraping System v4  
**Author:** UX Designer Agent (BMAD BMM)  
**Date:** 2024-12-19  
**Status:** Draft - Ready for Review

---

## Executive Summary

This UX design specification defines the user experience for the ICB Scraping System v4 Streamlit dashboard. The dashboard serves as the primary interface for operations, data, and product teams to monitor scraping runs, manage roasters, review errors, and manually correct data. The design prioritizes clarity, efficiency, and actionable insights for operational excellence.

**Key Design Principles:**
- **Clarity First:** Information hierarchy guides users to what matters most
- **Operational Efficiency:** Common tasks accessible within 2-3 clicks
- **Actionable Insights:** Errors and warnings presented with context and resolution paths
- **Progressive Disclosure:** Detailed information available on demand without overwhelming
- **Consistent Patterns:** Reusable components ensure familiarity across pages

---

## 1. User Personas & Goals

### 1.1 Primary Personas

**Persona 1: Operations Team Member**
- **Role:** Monitor system health, respond to alerts, trigger manual runs
- **Goals:**
  - Quickly assess system status at a glance
  - Identify and resolve errors quickly
  - Trigger manual runs for specific roasters
  - Review run history and statistics
- **Pain Points:**
  - Too many clicks to find critical information
  - Unclear error messages without context
  - No quick way to see what needs attention
- **Tech Comfort:** Moderate (comfortable with dashboards, not developers)

**Persona 2: Data Team Member**
- **Role:** Ensure data accuracy, review extraction quality, validate results
- **Goals:**
  - Review data quality warnings
  - Verify extraction accuracy
  - Track coverage metrics (products discovered, fields extracted)
  - Identify patterns in extraction failures
- **Pain Points:**
  - Hard to filter and search through large datasets
  - No clear view of data quality trends
  - Manual correction workflow is cumbersome
- **Tech Comfort:** High (data analysts, comfortable with tables and filters)

**Persona 3: Product Team Member**
- **Role:** Manually correct product data when automated extraction fails
- **Goals:**
  - Find products needing correction quickly
  - Edit product data efficiently
  - See what changed after manual edits
  - Understand why extraction failed
- **Pain Points:**
  - Editing forms are not intuitive
  - No preview of changes before saving
  - Hard to find specific products
- **Tech Comfort:** Moderate (product managers, less technical)

### 1.2 User Journey Mapping

**Journey 1: Daily Health Check (Operations Team)**
1. Open dashboard → Overview page loads
2. Scan key metrics cards (roasters, products, runs, errors)
3. Check "Recent Runs" table for any failures
4. If errors found → Navigate to Errors page
5. Review error details → Take action or escalate

**Journey 2: Manual Run Trigger (Operations Team)**
1. Navigate to Roasters page
2. Search/filter for specific roaster
3. Click "Trigger Run" button
4. Confirm action
5. Monitor run status in real-time
6. Review run results when complete

**Journey 3: Data Quality Review (Data Team)**
1. Navigate to Warnings page
2. Filter by warning type (low confidence, missing fields)
3. Review warning details and affected products
4. Navigate to product detail view
5. Review extraction results and source data
6. Decide: Accept, correct manually, or flag for review

**Journey 4: Manual Data Correction (Product Team)**
1. Navigate to Roasters page
2. Select roaster → View products
3. Filter products by status (needs review, errors)
4. Click on product → View details
5. Click "Edit" button
6. Modify fields in form
7. Preview changes
8. Save → Confirm success

---

## 2. Information Architecture

### 2.1 Navigation Structure

```
Dashboard Root
├── Overview (Home)
│   ├── Key Metrics Cards
│   ├── Recent Runs Table
│   ├── System Status Indicators
│   └── Quick Actions
├── Runs
│   ├── Run History Table
│   ├── Run Details (Expandable)
│   ├── Statistics & Metrics
│   └── Filters (Date, Status, Roaster, Type)
├── Roasters
│   ├── Roaster List Table
│   ├── Roaster Details (Expandable)
│   ├── Product List (per roaster)
│   ├── Manual Run Trigger
│   └── Configuration Editing
├── Errors
│   ├── Error Log Table
│   ├── Error Details (Expandable)
│   ├── Error Grouping (by Type, Roaster)
│   └── Filters (Level, Date, Roaster, Type)
├── Warnings
│   ├── Warning Log Table
│   ├── Warning Details (Expandable)
│   ├── Data Quality Metrics
│   └── Filters (Type, Date, Roaster, Confidence)
└── Logs
    ├── Real-time Log Viewer
    ├── Log Filters (Level, Roaster, Run, Search)
    └── Export Functionality
```

### 2.2 Page Hierarchy & Relationships

**Primary Pages (Top Navigation):**
- Overview: Entry point, system health summary
- Runs: Detailed run history and statistics
- Roasters: Roaster management and product views
- Errors: Error tracking and resolution
- Warnings: Data quality warnings and review
- Logs: Real-time and historical logs

**Secondary Views (Modal/Expandable):**
- Run Details: Expandable from Runs table
- Roaster Details: Expandable from Roasters table
- Product Details: Navigate from Roasters → Products
- Error Details: Expandable from Errors table
- Warning Details: Expandable from Warnings table
- Edit Forms: Modal overlays for manual corrections

---

## 3. Visual Design System

### 3.1 Color Palette

**Primary Colors:**
- **Primary Blue:** `#1E88E5` - Primary actions, links, active states
- **Primary Dark:** `#1565C0` - Hover states, emphasis
- **Primary Light:** `#64B5F6` - Subtle highlights, backgrounds

**Semantic Colors:**
- **Success Green:** `#43A047` - Successful runs, positive metrics
- **Warning Amber:** `#FB8C00` - Warnings, caution states
- **Error Red:** `#E53935` - Errors, critical alerts
- **Info Blue:** `#1E88E5` - Informational messages
- **Neutral Gray:** `#757575` - Secondary text, borders

**Background Colors:**
- **Background:** `#FAFAFA` - Main background
- **Surface:** `#FFFFFF` - Cards, tables, panels
- **Surface Hover:** `#F5F5F5` - Interactive element hover

**Text Colors:**
- **Primary Text:** `#212121` - Main content
- **Secondary Text:** `#757575` - Supporting text, labels
- **Disabled Text:** `#BDBDBD` - Disabled states

### 3.2 Typography

**Font Family:**
- Primary: System font stack (Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto)
- Monospace: "SF Mono", "Monaco", "Consolas", monospace (for logs, code)

**Font Sizes:**
- **H1:** 32px / 2rem - Page titles
- **H2:** 24px / 1.5rem - Section headers
- **H3:** 20px / 1.25rem - Subsection headers
- **Body:** 16px / 1rem - Main content
- **Small:** 14px / 0.875rem - Secondary text, labels
- **Caption:** 12px / 0.75rem - Metadata, timestamps

**Font Weights:**
- **Bold:** 700 - Headings, emphasis
- **Semibold:** 600 - Subheadings, labels
- **Regular:** 400 - Body text
- **Light:** 300 - Large display text

### 3.3 Spacing System

**Base Unit:** 8px

**Spacing Scale:**
- **XS:** 4px (0.25rem) - Tight spacing
- **SM:** 8px (0.5rem) - Small gaps
- **MD:** 16px (1rem) - Default spacing
- **LG:** 24px (1.5rem) - Section spacing
- **XL:** 32px (2rem) - Large gaps
- **XXL:** 48px (3rem) - Page-level spacing

**Component Spacing:**
- Card padding: 24px (1.5rem)
- Table cell padding: 12px vertical, 16px horizontal
- Form field spacing: 16px between fields
- Button spacing: 8px between buttons

### 3.4 Component Library

**Cards:**
- Background: White (`#FFFFFF`)
- Border: 1px solid `#E0E0E0`
- Border radius: 8px
- Shadow: 0 2px 4px rgba(0,0,0,0.1)
- Padding: 24px

**Buttons:**
- Primary: Blue background, white text, 8px radius
- Secondary: White background, blue border, blue text
- Danger: Red background, white text (for destructive actions)
- Size: Height 40px, padding 12px 24px
- Hover: Darker shade, slight elevation

**Tables:**
- Header: Semibold, gray background (`#F5F5F5`)
- Rows: Alternating background (white/`#FAFAFA`)
- Hover: Light blue highlight (`#E3F2FD`)
- Border: 1px solid `#E0E0E0`
- Cell padding: 12px vertical, 16px horizontal

**Forms:**
- Input height: 40px
- Border: 1px solid `#E0E0E0`
- Border radius: 4px
- Focus: Blue border (`#1E88E5`), 2px outline
- Error state: Red border (`#E53935`)

**Badges/Status Indicators:**
- Success: Green background (`#43A047`), white text
- Warning: Amber background (`#FB8C00`), white text
- Error: Red background (`#E53935`), white text
- Info: Blue background (`#1E88E5`), white text
- Size: Height 24px, padding 4px 12px, 4px radius

---

## 4. Page Designs

### 4.1 Overview Page

**Purpose:** Provide at-a-glance system health and quick access to critical information.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  Overview                          [Quick Actions]      │
├─────────────────────────────────────────────────────────┤
│  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐               │
│  │ 150  │  │ 2.4K │  │  12  │  │   3  │               │
│  │Active│  │Active│  │ Runs │  │Errors│               │
│  │Roast.│  │Prod. │  │Today │  │Today │               │
│  └──────┘  └──────┘  └──────┘  └──────┘               │
├─────────────────────────────────────────────────────────┤
│  Recent Runs                                            │
│  ┌───────────────────────────────────────────────────┐ │
│  │ Roaster    │ Status │ Products │ Errors │ Time   │ │
│  ├───────────────────────────────────────────────────┤ │
│  │ Blue Tokai │ ✓ OK   │   45     │   0    │ 2h ago │ │
│  │ Rosette    │ ⚠ Part │   32     │   2    │ 3h ago │ │
│  │ Bababeans  │ ✗ Fail │    0     │   5    │ 5h ago │ │
│  └───────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────┤
│  System Status                                          │
│  ┌───────────────────────────────────────────────────┐ │
│  │ Last Full Cadence: Dec 1, 2024 2:00 AM          │ │
│  │ Next Price Cadence: Dec 9, 2024 3:00 AM        │ │
│  │ System Health: 🟢 Healthy                         │ │
│  └───────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

**Key Metrics Cards:**
- **Active Roasters:** Total active roasters (with trend indicator)
- **Active Products:** Total active products (with trend)
- **Runs Today:** Number of runs completed today
- **Errors Today:** Number of errors today (clickable → Errors page)

**Recent Runs Table:**
- Columns: Roaster, Status (badge), Products Processed, Errors, Time
- Sortable by time (newest first)
- Clickable rows → Run Details (expandable)
- Status badges: Green (OK), Amber (Partial), Red (Fail)

**Quick Actions:**
- "Trigger Manual Run" button (top right)
- "View All Runs" link → Runs page
- "View Errors" link → Errors page

**Design Notes:**
- Metrics cards use large numbers with descriptive labels
- Color-coded status badges for quick scanning
- Recent runs limited to 10 most recent
- System status shows next scheduled run

### 4.2 Runs Page

**Purpose:** Detailed view of all scraping runs with filters, statistics, and expandable details.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  Runs                                                   │
├─────────────────────────────────────────────────────────┤
│  Filters: [Date Range ▼] [Status ▼] [Roaster ▼] [Type▼]│
│  [Apply] [Reset]                                       │
├─────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────┐ │
│  │ Run ID │ Roaster │ Type │ Status │ Products │...│ │
│  ├───────────────────────────────────────────────────┤ │
│  │ ▶ 123  │ Blue... │ Full │ ✓ OK   │   45    │...│ │
│  │   ┌────────────────────────────────────────────┐ │ │
│  │   │ Run Details (Expanded)                     │ │ │
│  │   │ Started: Dec 1, 2024 2:00 AM             │ │ │
│  │   │ Finished: Dec 1, 2024 4:30 AM            │ │ │
│  │   │ Duration: 2h 30m                          │ │ │
│  │   │ Products Discovered: 50                  │ │ │
│  │   │ Products Processed: 45                    │ │ │
│  │   │ Non-Coffee Filtered: 5                   │ │ │
│  │   │ Errors: 0                                │ │ │
│  │   │ Warnings: 3                               │ │ │
│  │   │ [View Artifacts] [View Logs]             │ │ │
│  │   └────────────────────────────────────────────┘ │ │
│  │ ▶ 124  │ Rosette │ Price│ ⚠ Part │   32    │...│ │
│  └───────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

**Filters:**
- Date Range: Date picker (default: Last 7 days)
- Status: Multi-select (OK, Partial, Fail)
- Roaster: Searchable dropdown
- Run Type: Multi-select (Full Cadence, Price Cadence, Manual, Single Roaster)

**Table Columns:**
- Run ID (link to details)
- Roaster (link to roaster page)
- Type (badge)
- Status (badge)
- Products Processed
- Errors Count
- Warnings Count
- Started At
- Duration
- Actions (View Details, View Logs)

**Expandable Run Details:**
- Start/Finish timestamps
- Duration
- Statistics:
  - Products discovered
  - Products processed
  - Non-coffee filtered
  - Errors count
  - Warnings count
- Links: View Artifacts, View Logs, View Errors

**Design Notes:**
- Pagination for large result sets (50 per page)
- Sortable columns
- Expandable rows for details (no navigation away)
- Export button for filtered results (CSV)

### 4.3 Roasters Page

**Purpose:** Manage roasters, view products, trigger manual runs, edit configurations.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  Roasters                          [Trigger Run]        │
├─────────────────────────────────────────────────────────┤
│  Search: [________________]  Filter: [Status ▼] [Platform▼]│
├─────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────┐ │
│  │ Name      │ Platform │ Status │ Products │ Last │ │
│  ├───────────────────────────────────────────────────┤ │
│  │ ▶ Blue... │ Shopify  │ Active │   45     │ 2h   │ │
│  │   ┌────────────────────────────────────────────┐ │ │
│  │   │ Roaster Details (Expanded)                 │ │ │
│  │   │ Base URL: https://bluetokaicoffee.com      │ │ │
│  │   │ Products Endpoint: /products.json          │ │ │
│  │   │ Last Run: Dec 1, 2024 2:00 AM             │ │ │
│  │   │ Products: 45 active, 5 discontinued       │ │ │
│  │   │ [View Products] [Edit Config] [Trigger Run] │ │ │
│  │   └────────────────────────────────────────────┘ │ │
│  │ ▶ Rosette │ WooComm │ Active │   32     │ 3h   │ │
│  └───────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

**Roaster List Table:**
- Columns: Name, Platform (badge), Status (badge), Products Count, Last Run
- Searchable by name
- Filterable by Status (Active/Inactive) and Platform (Shopify/WooCommerce)
- Expandable rows for details

**Roaster Details (Expanded):**
- Configuration: Base URL, Products Endpoint
- Statistics: Last run, product counts
- Actions: View Products, Edit Config, Trigger Run

**Product View (Navigated from Roaster):**
- Product list table with filters
- Columns: Name, Variants, Price Range, Status, Last Updated
- Search and filter capabilities
- Click product → Product Detail View
- Edit button → Edit Form (modal)

**Edit Form (Modal):**
- Form fields for product data
- Validation feedback
- Preview changes before save
- Save/Cancel buttons

**Design Notes:**
- Search is real-time (filters as you type)
- Expandable details reduce navigation
- Modal forms keep context
- Confirmation dialogs for destructive actions

### 4.4 Errors Page

**Purpose:** Track and resolve errors with context and actionable information.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  Errors                                    [Export CSV] │
├─────────────────────────────────────────────────────────┤
│  Filters: [Level ▼] [Date ▼] [Roaster ▼] [Type ▼]      │
│  Group by: [None ▼] [Type] [Roaster]                   │
├─────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────┐ │
│  │ Time     │ Roaster │ Type │ Message │ Actions  │ │
│  ├───────────────────────────────────────────────────┤ │
│  │ ▶ 2h ago │ Blue... │ API  │ Failed...│ [View]  │ │
│  │   ┌────────────────────────────────────────────┐ │ │
│  │   │ Error Details (Expanded)                  │ │ │
│  │   │ Error: API request failed                 │ │ │
│  │   │ Context: Product discovery, Blue Tokai    │ │ │
│  │   │ Traceback: [Show/Hide]                    │ │ │
│  │   │ Run ID: 123                               │ │ │
│  │   │ Product ID: abc-123                       │ │ │
│  │   │ [View Run] [View Product] [Retry]        │ │ │
│  │   └────────────────────────────────────────────┘ │ │
│  │ ▶ 3h ago │ Rosette │ Parse│ Invalid...│ [View]│ │
│  └───────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

**Filters:**
- Error Level: Critical, Error, Warning
- Date Range: Date picker
- Roaster: Searchable dropdown
- Error Type: Multi-select (API, Parse, Validation, Database, etc.)

**Grouping Options:**
- None (chronological list)
- By Type (grouped by error type)
- By Roaster (grouped by roaster)

**Table Columns:**
- Time (relative: "2h ago")
- Roaster (link)
- Error Type (badge)
- Message (truncated, expandable)
- Actions (View Details, Retry)

**Error Details (Expanded):**
- Full error message
- Context (what was happening)
- Traceback (collapsible)
- Related entities (Run ID, Product ID)
- Actions: View Run, View Product, Retry, Mark Resolved

**Design Notes:**
- Error messages are human-readable (not raw exceptions)
- Grouping helps identify patterns
- Retry functionality for transient errors
- Mark as resolved for manual fixes

### 4.5 Warnings Page

**Purpose:** Review data quality warnings and extraction confidence issues.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  Warnings                                  [Export CSV]  │
├─────────────────────────────────────────────────────────┤
│  Filters: [Type ▼] [Date ▼] [Roaster ▼] [Confidence ▼] │
│  Summary: [Show]                                         │
├─────────────────────────────────────────────────────────┤
│  Data Quality Summary (Collapsible)                     │
│  ┌───────────────────────────────────────────────────┐ │
│  │ Low Confidence: 23  │ Missing Fields: 12         │ │
│  │ Extraction Issues: 8│ Validation Warnings: 5      │ │
│  └───────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────┐ │
│  │ Time     │ Roaster │ Type │ Product │ Confidence│ │
│  ├───────────────────────────────────────────────────┤ │
│  │ ▶ 1h ago │ Blue... │ Low  │ Product │   0.65    │ │
│  │   ┌────────────────────────────────────────────┐ │ │
│  │   │ Warning Details (Expanded)                │ │ │
│  │   │ Type: Low Confidence Extraction          │ │ │
│  │   │ Product: Blue Tokai - Dark Roast         │ │ │
│  │   │ Confidence: 0.65                          │ │ │
│  │   │ Field: roast_level                        │ │ │
│  │   │ Extracted: "medium-dark"                  │ │ │
│  │   │ Source: HTML + API data                   │ │ │
│  │   │ [View Product] [Accept] [Correct] [Flag] │ │ │
│  │   └────────────────────────────────────────────┘ │ │
│  └───────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

**Data Quality Summary:**
- Key metrics: Low confidence count, Missing fields count, etc.
- Collapsible section (hidden by default, expandable)

**Filters:**
- Warning Type: Multi-select (Low Confidence, Missing Field, Validation, etc.)
- Date Range: Date picker
- Roaster: Searchable dropdown
- Confidence Threshold: Slider (0.0 - 1.0)

**Table Columns:**
- Time
- Roaster
- Warning Type (badge)
- Product (link)
- Confidence Score (with color coding: red < 0.7, amber 0.7-0.9, green > 0.9)

**Warning Details (Expanded):**
- Warning type and description
- Affected product
- Confidence score
- Field(s) affected
- Extracted value
- Source data reference
- Actions: View Product, Accept, Correct Manually, Flag for Review

**Design Notes:**
- Confidence scores color-coded for quick scanning
- Summary metrics help prioritize review
- Actions allow quick resolution without navigation
- Link to product detail for full context

### 4.6 Logs Page

**Purpose:** Real-time and historical log viewing with search and filtering.

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  Logs                                    [Export] [Clear]│
├─────────────────────────────────────────────────────────┤
│  Filters: [Level ▼] [Roaster ▼] [Run ▼] [Search: ___] │
│  Auto-refresh: [✓] 5s  │  Follow: [✓]                   │
├─────────────────────────────────────────────────────────┤
│  ┌───────────────────────────────────────────────────┐ │
│  │ 2024-12-01 14:30:15 [INFO] Run started: 123     │ │
│  │ 2024-12-01 14:30:16 [DEBUG] Fetching products... │ │
│  │ 2024-12-01 14:30:20 [INFO] Products discovered: 50│ │
│  │ 2024-12-01 14:30:25 [WARN] Low confidence: 0.65 │ │
│  │ 2024-12-01 14:30:30 [ERROR] API request failed   │ │
│  │ 2024-12-01 14:30:35 [INFO] Run completed: 123   │ │
│  └───────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

**Filters:**
- Log Level: Multi-select (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- Roaster: Searchable dropdown
- Run ID: Searchable dropdown
- Search: Full-text search across log messages

**Features:**
- Auto-refresh: Toggle, configurable interval (5s, 10s, 30s)
- Follow: Auto-scroll to bottom (for real-time viewing)
- Color coding: Log levels have distinct colors
- Timestamps: ISO format, clickable to filter by time
- Export: Download filtered logs as text file

**Log Entry Format:**
```
[TIMESTAMP] [LEVEL] [MODULE] Message
Context: {roaster_id: "abc", run_id: "123", ...}
```

**Design Notes:**
- Monospace font for logs
- Color coding: DEBUG (gray), INFO (blue), WARNING (amber), ERROR (red), CRITICAL (dark red)
- Search highlights matching text
- Export preserves formatting

---

## 5. Component Specifications

### 5.1 Metric Card Component

**Purpose:** Display key metrics with visual emphasis.

**Props:**
- `value`: Number or string (the metric value)
- `label`: String (descriptive label)
- `trend`: Optional object `{direction: "up"|"down"|"neutral", value: number}`
- `color`: Optional string (primary, success, warning, error)
- `icon`: Optional string (icon name)

**Visual Design:**
- Large number (32px, bold)
- Label below (14px, secondary color)
- Trend indicator (arrow + percentage) if provided
- Icon on left if provided
- Hover: Slight elevation

**Example:**
```
┌─────────────┐
│ 📊   150    │
│   Active    │
│  Roasters   │
│   ↑ 5%      │
└─────────────┘
```

### 5.2 Status Badge Component

**Purpose:** Display status with color coding.

**Props:**
- `status`: String (status value)
- `type`: String (success, warning, error, info, neutral)
- `size`: String (sm, md, lg)

**Visual Design:**
- Colored background with white text
- Rounded corners (4px radius)
- Size variants: sm (20px height), md (24px), lg (28px)
- Icon optional (checkmark, warning, X)

**Status Mappings:**
- OK/Success → Green
- Partial/Warning → Amber
- Fail/Error → Red
- Info → Blue
- Neutral → Gray

### 5.3 Expandable Table Row Component

**Purpose:** Show details inline without navigation.

**Props:**
- `rowData`: Object (table row data)
- `detailsComponent`: Component (component to render in expanded view)
- `isExpanded`: Boolean (controlled state)

**Visual Design:**
- Chevron icon (▶ when collapsed, ▼ when expanded)
- Expanded section: Light gray background, indented content
- Smooth animation on expand/collapse
- Details section padding: 24px

### 5.4 Filter Bar Component

**Purpose:** Consistent filtering interface across pages.

**Props:**
- `filters`: Array of filter configs
- `onApply`: Function (callback when filters applied)
- `onReset`: Function (callback when filters reset)

**Filter Config:**
```typescript
{
  key: string,
  label: string,
  type: "select" | "multiselect" | "date" | "search" | "slider",
  options?: Array<{label: string, value: string}>,
  defaultValue?: any
}
```

**Visual Design:**
- Horizontal layout with filters side-by-side
- Apply/Reset buttons on right
- Filters wrap on smaller screens
- Active filters show count badge

### 5.5 Edit Form Modal Component

**Purpose:** Modal form for editing product/roaster data.

**Props:**
- `title`: String (modal title)
- `fields`: Array of field configs
- `initialValues`: Object (initial form values)
- `onSubmit`: Function (callback on submit)
- `onCancel`: Function (callback on cancel)
- `validation`: Function (validation function)

**Field Config:**
```typescript
{
  key: string,
  label: string,
  type: "text" | "textarea" | "select" | "number" | "checkbox",
  required?: boolean,
  options?: Array<{label: string, value: string}>,
  validation?: Function
}
```

**Visual Design:**
- Modal overlay (dark background, 50% opacity)
- Centered modal (max-width: 600px)
- Form fields with labels
- Validation errors below fields (red text)
- Buttons: Cancel (secondary), Save (primary)
- Loading state during save

---

## 6. Interaction Patterns

### 6.1 Loading States

**Page Load:**
- Skeleton screens for tables and cards
- Progress indicator for initial load
- Stale-while-revalidate: Show cached data while refreshing

**Action Loading:**
- Button shows spinner, disabled state
- Toast notification on completion
- Optimistic updates where possible

### 6.2 Error States

**Page Errors:**
- Error message with retry button
- Fallback to cached data if available
- Contact support link for persistent errors

**Form Errors:**
- Inline validation errors
- Field-level error messages
- Submit button disabled until valid

### 6.3 Empty States

**No Data:**
- Friendly message explaining why
- Illustration or icon
- Action button (e.g., "Trigger First Run")

**No Results (Filtered):**
- Message: "No results match your filters"
- Clear filters button
- Suggest alternative filters

### 6.4 Confirmation Patterns

**Destructive Actions:**
- Confirmation dialog with warning
- Action description and consequences
- Cancel (default) and Confirm buttons
- Confirm button is red/danger style

**Data Changes:**
- Unsaved changes warning on navigation
- Save confirmation toast
- Undo action available for 5 seconds

---

## 7. Responsive Design

### 7.1 Breakpoints

- **Mobile:** < 768px
- **Tablet:** 768px - 1024px
- **Desktop:** > 1024px

### 7.2 Mobile Adaptations

**Navigation:**
- Hamburger menu for mobile
- Bottom navigation for quick access
- Collapsible sidebar

**Tables:**
- Horizontal scroll for tables
- Card layout alternative for mobile
- Stack filters vertically

**Forms:**
- Full-width inputs
- Larger touch targets (44px minimum)
- Sticky submit button

### 7.3 Tablet Adaptations

- Sidebar navigation (collapsible)
- Tables: Horizontal scroll if needed
- Filters: 2-column layout

---

## 8. Accessibility

### 8.1 Keyboard Navigation

- Tab order follows visual hierarchy
- Skip links for main content
- Keyboard shortcuts:
  - `/` - Focus search
  - `Esc` - Close modals
  - `Enter` - Submit forms

### 8.2 Screen Reader Support

- Semantic HTML elements
- ARIA labels for icons and buttons
- ARIA live regions for dynamic content
- Alt text for images and charts

### 8.3 Color Contrast

- Text meets WCAG AA standards (4.5:1 ratio)
- Status indicators use icons + color
- Error states use text + color

### 8.4 Focus Management

- Visible focus indicators (2px blue outline)
- Focus trap in modals
- Focus return after modal close

---

## 9. Performance Considerations

### 9.1 Data Loading

- Pagination for large tables (50 items per page)
- Lazy loading for expandable details
- Virtual scrolling for very long lists
- Debounced search (300ms delay)

### 9.2 Caching Strategy

- Cache dashboard metrics (5-minute TTL)
- Cache filter options
- Stale-while-revalidate for tables

### 9.3 Optimization

- Code splitting by page
- Lazy load heavy components
- Optimize images and assets
- Minimize re-renders with React.memo

---

## 10. Implementation Notes

### 10.1 Streamlit-Specific Considerations

**Component Limitations:**
- Streamlit's native components may need customization
- Use `st.columns()` for layout
- Custom components via `streamlit-components` for advanced UI

**State Management:**
- Use `st.session_state` for form state
- Query parameters for filters (shareable URLs)
- Cache expensive computations with `@st.cache_data`

**Real-time Updates:**
- Page refresh for updates (Streamlit limitation)
- Auto-refresh option for logs page
- Polling for run status updates

### 10.2 Design System Implementation

**Color Variables:**
- Define colors in `config/theme.py` or CSS
- Use CSS variables for theming
- Streamlit theme configuration

**Component Library:**
- Create reusable functions in `dashboard/components/`
- Consistent styling via shared CSS
- Document component usage

### 10.3 Migration Path

**Phase 1: Core Pages**
- Overview, Runs, Roasters pages
- Basic tables and filters
- Essential functionality

**Phase 2: Enhanced Features**
- Errors, Warnings, Logs pages
- Expandable details
- Advanced filters

**Phase 3: Polish**
- Animations and transitions
- Empty states and error handling
- Accessibility improvements

---

## 11. Success Metrics

### 11.1 Usability Metrics

- **Task Completion Rate:** > 90% for common tasks
- **Time to Complete:** < 2 minutes for daily health check
- **Error Rate:** < 5% user errors
- **Satisfaction Score:** > 4.0/5.0 (user survey)

### 11.2 Performance Metrics

- **Page Load Time:** < 2 seconds
- **Time to Interactive:** < 3 seconds
- **API Response Time:** < 500ms (p95)

### 11.3 Adoption Metrics

- **Daily Active Users:** Operations team uses daily
- **Feature Usage:** All pages used regularly
- **Manual Corrections:** < 10% of products require manual correction

---

## 12. Future Enhancements

### 12.1 Short-term (v4.1)

- Dark mode support
- Export functionality (CSV, PDF)
- Keyboard shortcuts
- Bulk actions (select multiple, apply action)

### 12.2 Medium-term (v4.2)

- Customizable dashboard (drag-and-drop widgets)
- Advanced analytics and charts
- Email/Slack notifications for errors
- Mobile app (React Native)

### 12.3 Long-term (v5.0)

- Real-time collaboration (multiple users)
- Advanced search (full-text across all data)
- AI-powered error resolution suggestions
- Custom report builder

---

## Appendix A: Design Assets

### A.1 Color Palette (Hex Codes)

```
Primary:
- Primary Blue: #1E88E5
- Primary Dark: #1565C0
- Primary Light: #64B5F6

Semantic:
- Success Green: #43A047
- Warning Amber: #FB8C00
- Error Red: #E53935
- Info Blue: #1E88E5
- Neutral Gray: #757575

Background:
- Background: #FAFAFA
- Surface: #FFFFFF
- Surface Hover: #F5F5F5

Text:
- Primary Text: #212121
- Secondary Text: #757575
- Disabled Text: #BDBDBD
```

### A.2 Typography Scale

```
H1: 32px / 2rem / 700
H2: 24px / 1.5rem / 700
H3: 20px / 1.25rem / 600
Body: 16px / 1rem / 400
Small: 14px / 0.875rem / 400
Caption: 12px / 0.75rem / 400
```

### A.3 Spacing Scale

```
XS: 4px (0.25rem)
SM: 8px (0.5rem)
MD: 16px (1rem)
LG: 24px (1.5rem)
XL: 32px (2rem)
XXL: 48px (3rem)
```

---

## Document Status

**Status:** ✅ **Complete - Ready for Review**

**Next Steps:**
1. Review UX design with stakeholders
2. Validate design against technical constraints
3. Create design mockups/wireframes (optional)
4. Begin implementation in Streamlit
5. User testing with operations team

**Approvals Needed:**
- [ ] Product Owner approval
- [ ] Operations Team review
- [ ] Technical feasibility review

---

**Document Version History:**
- v1.0 (2024-12-19): Initial UX design specification created

---

_Generated by BMAD UX Design Workflow v1.0_  
_Date: 2024-12-19_  
_For: ICB Scraping System v4_

