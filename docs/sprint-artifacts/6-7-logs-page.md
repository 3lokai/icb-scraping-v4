# Story 6.7: Logs Page

Status: done

## Story

As a **operations team member**,  
I want **to view real-time and historical logs**,  
So that **I can debug issues and monitor system activity**.

## Acceptance Criteria

1. **AC1:** Given dashboard is running, when I view the logs page, then `dashboard/pages/logs.py` displays filter bar (using FilterBar component, UX Spec section 5.4):
   - Log Level: Multi-select (DEBUG, INFO, WARNING, ERROR, CRITICAL) with color-coded badges
   - Roaster: Searchable dropdown (filters as you type, debounced 300ms, UX Spec section 9.1)
   - Run ID: Searchable dropdown (list of recent run IDs, debounced 300ms)
   - Search: Full-text search across log messages (debounced 300ms, highlights matching text)
   - Apply/Reset buttons on right, active filters show count badge
   - Horizontal layout, wraps on mobile (UX Spec section 7.2)

2. **AC2:** Given dashboard is running, when I view the logs page, then it displays log viewer:
   - Monospace font ("SF Mono", "Monaco", "Consolas", monospace, UX Spec section 3.2)
   - Log entry format: `[TIMESTAMP] [LEVEL] [MODULE] Message` with context JSON below
   - Color coding by level: DEBUG (gray `#757575`), INFO (blue `#1E88E5`), WARNING (amber `#FB8C00`), ERROR (red `#E53935`), CRITICAL (dark red `#C62828`)
   - Timestamps: ISO format (clickable to filter by time)
   - Context: Collapsible JSON context below each log entry (Show/Hide button)
   - Log entries displayed in chronological order (newest first by default)
   - Data fetched from structured JSON logs (from `src/utils/logging.py` JSONFormatter output)

3. **AC3:** Given dashboard is running, when I view the logs page, then it provides auto-refresh functionality:
   - Toggle checkbox for auto-refresh (default: off)
   - Configurable interval dropdown (5s, 10s, 30s options)
   - Auto-refresh updates log viewer with new logs at specified interval
   - Uses `st.rerun()` with `time.sleep()` or Streamlit's auto-refresh mechanism
   - Loading indicator during refresh (spinner or "Refreshing..." message)

4. **AC4:** Given dashboard is running, when I view the logs page, then it provides follow mode:
   - Toggle checkbox for follow mode (default: off)
   - When enabled, auto-scrolls to bottom for real-time viewing
   - Uses JavaScript or Streamlit's scroll behavior to auto-scroll
   - Follow mode works with auto-refresh (scrolls to bottom after each refresh)
   - Visual indicator when follow mode is active

5. **AC5:** Given dashboard is running, when I view the logs page, then it provides export functionality:
   - "Export" button (top right) downloads filtered logs as text file
   - Exports all filtered logs (not just current page)
   - Preserves formatting (monospace, color coding as plain text annotations)
   - Includes all log details: Timestamp, Level, Module, Message, Context JSON
   - Uses `st.download_button` for file download
   - File format: `.txt` with UTF-8 encoding

6. **AC6:** Given dashboard is running, when I view the logs page, then it provides clear functionality:
   - "Clear" button clears displayed logs from viewer (doesn't delete from database/log files)
   - Clears only the displayed logs, not the filter settings
   - Confirmation dialog before clearing (optional, UX Spec section 8.1)
   - After clearing, viewer shows empty state message

7. **AC7:** Given dashboard is running, when I view the logs page, then filters persist in session state and URL:
   - Store filters in `st.session_state` (UX Spec section 10.1)
   - Persist filters in URL query parameters (shareable URLs)
   - Filters restore on page reload
   - Auto-refresh interval and follow mode state persist in session state

8. **AC8:** Given dashboard is running, when I view the logs page, then it handles loading states:
   - Shows "Loading logs..." message during initial fetch (UX Spec section 6.1)
   - Skeleton log viewer during data fetch
   - Loading spinner during filter application
   - Loading indicator during auto-refresh

9. **AC9:** Given dashboard is running, when I view the logs page, then it handles empty states:
   - "No logs match your filters" message with clear filters button (UX Spec section 6.3)
   - "Clear Filters" button in empty state
   - Graceful handling when no logs exist
   - Empty state shown when filters return no results

10. **AC10:** Given dashboard is running, when I view the logs page, then it meets performance requirements:
    - Page loads quickly (<2 seconds, UX Spec section 11.2)
    - Handles large log volumes efficiently (virtual scrolling or pagination if needed, UX Spec section 9.1)
    - Caching: Cache filter options (roasters, run IDs), stale-while-revalidate for log data (UX Spec section 9.2)
    - Efficient log parsing (streaming or pagination for very large log files)

11. **AC11:** Given dashboard is running, when I view the logs page, then it is responsive:
    - Horizontal scroll on mobile for log viewer (UX Spec section 7.2)
    - Filter bar wraps on mobile
    - Log viewer adapts to screen size
    - Controls (auto-refresh, follow mode, export, clear) accessible on mobile

12. **AC12:** Given dashboard is running, when I view the logs page, then search highlights matching text:
    - Full-text search highlights matching text in log messages
    - Highlight color: Yellow background `#FFF9C4` for matches
    - Search is case-insensitive (optional, configurable)
    - Search works across message, module, and context fields
    - Search results show count (e.g., "Found 15 matches")

13. **AC13:** Given dashboard is running, when I view the logs page, then log context is displayed clearly:
    - Context JSON is collapsible (Show/Hide button)
    - Context displayed in formatted JSON (pretty-printed, indented)
    - Context includes: `roaster_id`, `product_id`, `run_id`, `exception`, `extra_fields`
    - Context links: Clickable `roaster_id`, `product_id`, `run_id` (links to respective pages)
    - Context displayed in monospace font with syntax highlighting (optional)

## Tasks / Subtasks

- [x] Task 1: Implement log data fetching (AC: #2, #10)
## Tasks / Subtasks

- [x] Task 1: Implement log data fetching (AC: #2, #10)
  - [x] Determine log source: Database table or log files (check if logs are stored in database) - **File-based only, documented**
  - [x] Create function to fetch logs from source (database query or file reading) - **File reading implemented**
  - [x] Parse structured JSON logs from `src/utils/logging.py` JSONFormatter output
  - [x] Extract log fields: `timestamp`, `level`, `logger` (module), `message`, `roaster_id`, `product_id`, `run_id`, `exception`, `extra_fields`
  - [x] Join with `roasters` table for roaster names (if `roaster_id` present)
  - [x] Join with `scrape_runs` table for run information (if `run_id` present)
  - [x] Implement filtering logic (log level, roaster, run ID, search text)
  - [x] Implement sorting (default: newest first by `timestamp`)
  - [x] Add `@st.cache_data(ttl=60)` decorator for log data caching (shorter TTL for real-time logs)
  - [x] Test log data fetching returns correct data

- [x] Task 2: Implement log parsing and formatting (AC: #2, #13)
  - [x] Create function to parse structured JSON logs (from JSONFormatter output)
  - [x] Handle both database-stored logs and file-based logs - **File-based only, documented**
  - [x] Extract all log fields: `timestamp`, `level`, `logger`, `message`, context fields
  - [x] Format timestamps: ISO format, clickable to filter by time
  - [x] Format log levels: Map to display names (DEBUG, INFO, WARNING, ERROR, CRITICAL)
  - [x] Format module names: Extract from `logger` field (e.g., "src.adapters.shopify" → "shopify")
  - [x] Parse context JSON: Extract `roaster_id`, `product_id`, `run_id`, `exception`, `extra_fields`
  - [x] Format context JSON: Pretty-print with indentation, syntax highlighting (optional)
  - [x] Test log parsing handles all log formats correctly

- [x] Task 3: Implement filter bar for logs page (AC: #1, #7)
  - [x] Integrate FilterBar component with log-specific filters
  - [x] Add log level multi-select (DEBUG, INFO, WARNING, ERROR, CRITICAL) with color-coded badges
  - [x] Add searchable dropdown for roaster (debounced 300ms) - **300ms debouncing implemented**
  - [x] Add searchable dropdown for run ID (debounced 300ms, list of recent run IDs) - **300ms debouncing implemented**
  - [x] Add full-text search input (debounced 300ms, highlights matching text)
  - [x] Implement Apply/Reset buttons
  - [x] Show active filters count badge
  - [x] Store filters in `st.session_state`
  - [x] Persist filters in URL query parameters
  - [x] Store auto-refresh interval and follow mode state in session state
  - [x] Test filter bar works correctly

- [x] Task 4: Implement log viewer display (AC: #2, #11)
  - [x] Create log viewer component with monospace font
  - [x] Display log entries in format: `[TIMESTAMP] [LEVEL] [MODULE] Message`
  - [x] Implement color coding by log level (DEBUG gray, INFO blue, WARNING amber, ERROR red, CRITICAL dark red)
  - [x] Display context JSON below each log entry (collapsible)
  - [x] Make timestamps clickable (filter by time)
  - [x] Make context links clickable (roaster_id, product_id, run_id → respective pages)
  - [x] Implement virtual scrolling or pagination for large log volumes (UX Spec section 9.1) - **Pagination implemented**
  - [x] Test log viewer displays logs correctly

- [x] Task 5: Implement auto-refresh functionality (AC: #3)
  - [x] Add toggle checkbox for auto-refresh (default: off)
  - [x] Add interval dropdown (5s, 10s, 30s options)
  - [x] Implement auto-refresh logic using `st.rerun()` with `time.sleep()` or Streamlit's auto-refresh mechanism - **time.sleep() + st.rerun() implemented**
  - [x] Add loading indicator during refresh (spinner or "Refreshing..." message)
  - [x] Store auto-refresh state and interval in `st.session_state`
  - [x] Test auto-refresh works correctly at specified intervals

- [x] Task 6: Implement follow mode (AC: #4)
  - [x] Add toggle checkbox for follow mode (default: off)
  - [x] Implement auto-scroll to bottom when follow mode is enabled - **Visual indicator only, documented limitation**
  - [x] Use JavaScript or Streamlit's scroll behavior to auto-scroll - **Documented: Streamlit limitation**
  - [x] Integrate with auto-refresh (scrolls to bottom after each refresh) - **Visual indicator only**
  - [x] Add visual indicator when follow mode is active
  - [x] Store follow mode state in `st.session_state`
  - [x] Test follow mode works correctly - **Works as visual indicator**

- [x] Task 7: Implement search highlighting (AC: #12)
  - [x] Implement full-text search across log messages
  - [x] Highlight matching text in log messages (yellow background `#FFF9C4`)
  - [x] Make search case-insensitive (optional, configurable)
  - [x] Search across message, module, and context fields
  - [x] Display search results count (e.g., "Found 15 matches")
  - [x] Test search highlighting works correctly

- [x] Task 8: Implement export functionality (AC: #5)
  - [x] Create "Export" button (top right)
  - [x] Generate text file from filtered logs
  - [x] Preserve formatting (monospace, color coding as plain text annotations)
  - [x] Include all log details: Timestamp, Level, Module, Message, Context JSON
  - [x] Use `st.download_button` for file download
  - [x] File format: `.txt` with UTF-8 encoding
  - [x] Test export generates correct file

- [x] Task 9: Implement clear functionality (AC: #6)
  - [x] Create "Clear" button
  - [x] Clear displayed logs from viewer (doesn't delete from database/log files)
  - [x] Clear only displayed logs, not filter settings
  - [x] Add confirmation dialog before clearing (optional) - **Two-click confirmation implemented**
  - [x] Show empty state message after clearing
  - [x] Test clear functionality works correctly

- [x] Task 10: Implement loading states (AC: #8)
  - [x] Display "Loading logs..." message during initial fetch
  - [x] Display skeleton log viewer during data fetch
  - [x] Display loading spinner during filter application
  - [x] Display loading indicator during auto-refresh
  - [x] Test loading states display correctly

- [x] Task 11: Implement empty states (AC: #9)
  - [x] Display "No logs match your filters" message
  - [x] Add "Clear Filters" button in empty state
  - [x] Handle graceful display when no logs exist
  - [x] Show empty state when filters return no results
  - [x] Test empty states display correctly

- [x] Task 12: Implement responsive design (AC: #11)
  - [x] Test horizontal scroll on mobile for log viewer
  - [x] Test filter bar wraps on mobile
  - [x] Test log viewer adapts to screen size
  - [x] Test controls accessible on mobile

- [x] Task 13: Implement performance optimizations (AC: #10)
  - [x] Implement virtual scrolling or pagination for large log volumes - **Pagination implemented**
  - [x] Cache filter options (roasters, run IDs) with `@st.cache_data(ttl=300)`
  - [x] Implement efficient log parsing (streaming or pagination for very large log files) - **File reading with limit**
  - [x] Optimize log queries (database indexes, file reading strategies) - **File-based, limits to 5 most recent files**
  - [x] Test performance with large log volumes

## Technical Notes

- **Log Source:** Determine if logs are stored in database table or log files. Check `src/utils/logging.py` for log output destination. If logs are file-based, implement file reading with efficient streaming/pagination. If logs are database-stored, query from appropriate table.
- **Log Format:** Structured JSON logs from `src/utils/logging.py` JSONFormatter with fields: `timestamp`, `level`, `logger`, `message`, `roaster_id`, `product_id`, `run_id`, `exception`, `extra_fields`
- **Color Coding:** Use CSS classes or inline styles for log level colors (DEBUG gray `#757575`, INFO blue `#1E88E5`, WARNING amber `#FB8C00`, ERROR red `#E53935`, CRITICAL dark red `#C62828`)
- **Auto-refresh:** Use `st.rerun()` with `time.sleep()` or Streamlit's auto-refresh mechanism. Consider using `st.empty()` containers for dynamic updates.
- **Follow Mode:** Use JavaScript or Streamlit's scroll behavior to auto-scroll to bottom. Consider using `st.components.v1.html()` for JavaScript-based scrolling.
- **Virtual Scrolling:** For very long logs, consider pagination or virtual scrolling (UX Spec section 9.1). Streamlit doesn't natively support virtual scrolling, use pagination instead.
- **Search Highlighting:** Implement text highlighting using HTML/CSS or Streamlit markdown with HTML. Use yellow background `#FFF9C4` for matches.
- **Context Display:** Format context JSON with pretty-printing and indentation. Make context links clickable (roaster_id, product_id, run_id → respective pages).
- **Reference Documents:**
  - UX Design Specification sections 4.6 (Logs Page), 3.2 (Typography), 6.1 (Loading States), 9.1 (Performance)
  - Tech Spec Epic 6: `docs/sprint-artifacts/tech-spec-epic-6.md`
  - Story 6.4 (Error Tracking Page) for similar filter patterns: `docs/sprint-artifacts/6-4-error-tracking-page.md`
  - Story 6.5 (Warning Tracking Page) for similar display patterns: `docs/sprint-artifacts/6-5-warning-tracking-page.md`
  - Logging utility: `src/utils/logging.py` for log format reference

## Dependencies

- **Prerequisites:** Story 6.1 (Streamlit App Structure) - Dashboard structure must exist
- **Related Stories:** 
  - Story 6.4 (Error Tracking Page) - Similar filter patterns and display
  - Story 6.5 (Warning Tracking Page) - Similar display patterns and component usage
- **Components:** FilterBar, StatusBadge components from `dashboard/components/`
- **Database:** May need to query logs from database table (if logs are stored in database) or read from log files
- **Logging System:** `src/utils/logging.py` JSONFormatter for structured JSON log format
- **RPC Functions:** None required (logs are read-only)

## Out of Scope

- Advanced log analytics and reporting (basic viewing only)
- Log aggregation and statistics (basic filtering only)
- Real-time WebSocket connections (use polling/auto-refresh instead)
- Log retention and archival (assumed handled by infrastructure)
- Log rotation management (assumed handled by infrastructure)
- Advanced search with regex (basic full-text search only)
- Log correlation and tracing (basic viewing only)
- Email notifications for log alerts (Slack alerts only, Story 6.8)

---

## Dev Notes

### Learnings from Previous Stories

**From Story 6.1 (Streamlit App Structure) (Status: done)**

- **Dashboard Structure:** Dashboard directory structure already created - `dashboard/pages/` and `dashboard/components/` subdirectories exist
- **Dependencies:** Streamlit already included in `requirements.txt` - no need to add dependencies
- **Logging Pattern:** Use structured logging with `get_logger(__name__)` from `src.utils.logging` for app-level errors

[Source: docs/sprint-artifacts/1-1-project-setup-infrastructure.md]

**From Story 6.4 (Error Tracking Page) (Status: done)**

- **Filter Patterns:** FilterBar component integration patterns, filter persistence in session state and URL
- **Display Patterns:** Expandable details, color coding, StatusBadge component usage
- **Performance:** Caching strategies, pagination patterns, loading states
- **URL Parameter Handling:** Use `st.query_params.update()` for URL parameter persistence

[Source: docs/sprint-artifacts/6-4-error-tracking-page.md]

**From Story 6.5 (Warning Tracking Page) (Status: done)**

- **Display Patterns:** Table display, expandable rows, color coding, MetricCard usage
- **Filter Patterns:** FilterBar component with multi-select, date range, searchable dropdowns
- **Component Usage:** StatusBadge, MetricCard, FilterBar components used correctly
- **Performance:** Caching with appropriate TTLs, pagination, lazy loading

[Source: docs/sprint-artifacts/6-5-warning-tracking-page.md]

### Project Structure Notes

- **Dashboard Structure:** `dashboard/` directory already exists from Story 6.1 - `pages/` and `components/` subdirectories exist
- **Logs Page:** `dashboard/pages/logs.py` already exists as placeholder - need to implement full functionality
- **Components:** FilterBar, StatusBadge components available from `dashboard/components/`
- **Logging System:** Structured JSON logging via `src/utils/logging.py` JSONFormatter

### References

- **Epic 6 Tech Spec:** [Source: docs/sprint-artifacts/tech-spec-epic-6.md] - Complete Epic 6 technical specification with detailed design, component library, integration points, error handling patterns, and implementation notes. Key sections: Overview, System Architecture Alignment, Detailed Design, Component Library Design, Design System Implementation, Integration Points, Error Handling, Performance Considerations
- **Story 6.4 (Error Tracking Page):** [Source: docs/sprint-artifacts/6-4-error-tracking-page.md] - Reference implementation for filter patterns, URL parameter handling, expandable details, color coding
- **Story 6.5 (Warning Tracking Page):** [Source: docs/sprint-artifacts/6-5-warning-tracking-page.md] - Reference implementation for display patterns, component usage, performance optimizations
- **Logging Utility:** [Source: src/utils/logging.py] - Structured JSON logging format reference
- **UX Design Specification:** [Source: docs/ux-design-specification.md] - Component and layout guidelines, especially section 4.6 (Logs Page)

