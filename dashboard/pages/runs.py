"""Runs page - Detailed run history with filters and expandable details.

This page displays:
- Run history table with filters
- Expandable run details
- Statistics and metrics
- Export functionality
"""

import sys
from pathlib import Path

# Add project root to Python path so we can import from src
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import json
import streamlit as st
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
from urllib.parse import urlencode, parse_qs

from src.database.supabase_client import get_client
from src.utils.logging import get_logger
from src.utils.errors import DatabaseError
from dashboard.components.filter_bar import FilterBar
from dashboard.components.status_badge import StatusBadge
from dashboard.components.tables import ExpandableTableRow, render_skeleton_table

# Initialize logger
logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Runs - ICB Dashboard",
    page_icon="🔄",
    layout="wide",
)

# Initialize session state for filters and pagination
if "runs_filters" not in st.session_state:
    st.session_state.runs_filters = {}
if "runs_page" not in st.session_state:
    st.session_state.runs_page = 1
if "runs_sort_column" not in st.session_state:
    st.session_state.runs_sort_column = "started_at"
if "runs_sort_desc" not in st.session_state:
    st.session_state.runs_sort_desc = True
if "runs_applied_filters" not in st.session_state:
    st.session_state.runs_applied_filters = {}


def format_duration(started_at: str, finished_at: Optional[str]) -> str:
    """Format duration from start and finish timestamps.
    
    Args:
        started_at: Start timestamp (ISO format).
        finished_at: Finish timestamp (ISO format) or None.
    
    Returns:
        Formatted duration string (e.g., "2h 30m").
    """
    try:
        start = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
        if finished_at:
            finish = datetime.fromisoformat(finished_at.replace("Z", "+00:00"))
        else:
            finish = datetime.now(start.tzinfo) if start.tzinfo else datetime.now()
        
        duration = finish - start
        total_seconds = int(duration.total_seconds())
        
        if total_seconds < 60:
            return f"{total_seconds}s"
        elif total_seconds < 3600:
            minutes = total_seconds // 60
            return f"{minutes}m"
        else:
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            if minutes > 0:
                return f"{hours}h {minutes}m"
            else:
                return f"{hours}h"
    except Exception as e:
        logger.error(f"Failed to format duration: {str(e)}", exc_info=True)
        return "N/A"


def format_datetime(timestamp: str) -> str:
    """Format timestamp for display.
    
    Args:
        timestamp: ISO format timestamp.
    
    Returns:
        Formatted datetime string.
    """
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return timestamp


def format_relative_time(timestamp: str) -> str:
    """Format timestamp as relative time.
    
    Args:
        timestamp: ISO format timestamp.
    
    Returns:
        Relative time string (e.g., "2h ago").
    """
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
        diff = now - dt
        
        if diff.days > 0:
            return f"{diff.days}d ago"
        elif diff.seconds >= 3600:
            hours = diff.seconds // 3600
            return f"{hours}h ago"
        elif diff.seconds >= 60:
            minutes = diff.seconds // 60
            return f"{minutes}m ago"
        else:
            return "Just now"
    except Exception:
        return timestamp


@st.cache_data(ttl=300)
def fetch_roasters_list() -> List[Dict[str, Any]]:
    """Fetch list of active roasters for filter dropdown.
    
    Returns:
        List of roaster records with id and name.
    """
    try:
        client = get_client()
        response = client.table("roasters").select("id, name").eq("is_active", True).order("name").execute()
        return response.data if response.data else []
    except Exception as e:
        logger.error(f"Failed to fetch roasters list: {str(e)}", exc_info=True)
        return []


@st.cache_data(ttl=300)
def fetch_runs(
    date_start: Optional[datetime] = None,
    date_end: Optional[datetime] = None,
    statuses: Optional[List[str]] = None,
    roaster_ids: Optional[List[str]] = None,
    run_types: Optional[List[str]] = None,
    sort_column: str = "started_at",
    sort_desc: bool = True,
    limit: int = 1000,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Fetch runs from Supabase with filtering and sorting.
    
    Args:
        date_start: Start date for filtering.
        date_end: End date for filtering.
        statuses: List of status values to filter by.
        roaster_ids: List of roaster IDs to filter by.
        run_types: List of run types to filter by.
        sort_column: Column to sort by.
        sort_desc: Sort descending if True.
        limit: Maximum number of runs to fetch.
        offset: Offset for pagination.
    
    Returns:
        Tuple of (list of runs, total count).
    """
    try:
        client = get_client()
        query = client.table("scrape_runs").select(
            "*, product_sources(roasters(*))",
            count="exact"
        )
        
        # Apply date filters
        if date_start:
            query = query.gte("started_at", date_start.isoformat())
        if date_end:
            # Add one day to include the entire end date
            end_date = date_end + timedelta(days=1)
            query = query.lt("started_at", end_date.isoformat())
        
        # Apply status filter
        if statuses:
            query = query.in_("status", statuses)
        
        # Apply run type filter
        if run_types:
            query = query.in_("run_type", run_types)
        
        # Apply sorting
        if sort_desc:
            query = query.order(sort_column, desc=True)
        else:
            query = query.order(sort_column, desc=False)
        
        # Apply limit and offset
        query = query.range(offset, offset + limit - 1)
        
        response = query.execute()
        
        runs = []
        for run in response.data:
            # Extract roaster name from nested structure
            roaster_name = "Unknown"
            roaster_id = None
            if run.get("product_sources") and isinstance(run["product_sources"], list) and len(run["product_sources"]) > 0:
                roaster_data = run["product_sources"][0].get("roasters")
                if roaster_data and isinstance(roaster_data, list) and len(roaster_data) > 0:
                    roaster_name = roaster_data[0].get("name", "Unknown")
                    roaster_id = roaster_data[0].get("id")
            
            # Extract stats from stats_json
            stats = run.get("stats_json", {})
            if isinstance(stats, str):
                try:
                    stats = json.loads(stats)
                except json.JSONDecodeError:
                    stats = {}
            
            # Map run type enum to display name
            run_type = run.get("run_type", "unknown")
            run_type_map = {
                "full_cadence": "Full Cadence",
                "price_cadence": "Price Cadence",
                "single_roaster": "Single Roaster",
                "manual": "Manual",
            }
            run_type_display = run_type_map.get(run_type, run_type)
            
            # Map status enum to display name
            status = run.get("status", "unknown")
            status_map = {
                "ok": "OK",
                "partial": "Partial",
                "fail": "Fail",
            }
            status_display = status_map.get(status, status)
            
            runs.append({
                "id": run["id"],
                "roaster_id": roaster_id,
                "roaster": roaster_name,
                "run_type": run_type,
                "run_type_display": run_type_display,
                "status": status,
                "status_display": status_display,
                "started_at": run["started_at"],
                "finished_at": run.get("finished_at"),
                "products_discovered": stats.get("products_discovered", stats.get("products_found", 0)),
                "products_processed": stats.get("coffee_products", stats.get("products_classified_coffee", 0)),
                "non_coffee_filtered": stats.get("non_coffee_filtered", stats.get("products_classified_non_coffee", 0)),
                "errors": stats.get("errors", stats.get("errors_count", 0)),
                "warnings": stats.get("warnings", stats.get("warnings_count", 0)),
                "stats": stats,
            })
        
        # Filter by roaster if specified (after fetching, since we need to join)
        if roaster_ids:
            runs = [r for r in runs if r["roaster_id"] in roaster_ids]
        
        total_count = len(runs)  # Approximate count (we filtered after fetch)
        
        return runs, total_count
    except Exception as e:
        logger.error(f"Failed to fetch runs: {str(e)}", exc_info=True)
        return [], 0


def render_run_details(run_data: Dict[str, Any]) -> None:
    """Render expandable run details.
    
    Args:
        run_data: Run data dictionary.
    """
    st.markdown('<div class="expandable-details">', unsafe_allow_html=True)
    
    # Start/Finish timestamps
    col1, col2 = st.columns(2)
    with col1:
        st.write("**Started At:**")
        st.write(format_datetime(run_data["started_at"]))
    with col2:
        st.write("**Finished At:**")
        if run_data.get("finished_at"):
            st.write(format_datetime(run_data["finished_at"]))
        else:
            st.write("In Progress")
    
    # Duration
    st.write("**Duration:**")
    duration = format_duration(run_data["started_at"], run_data.get("finished_at"))
    st.write(duration)
    
    # Statistics
    st.write("**Statistics:**")
    stats = run_data.get("stats", {})
    stats_cols = st.columns(2)
    with stats_cols[0]:
        st.write(f"• Products Discovered: {run_data.get('products_discovered', 0)}")
        st.write(f"• Products Processed: {run_data.get('products_processed', 0)}")
        st.write(f"• Non-Coffee Filtered: {run_data.get('non_coffee_filtered', 0)}")
    with stats_cols[1]:
        st.write(f"• Errors: {run_data.get('errors', 0)}")
        st.write(f"• Warnings: {run_data.get('warnings', 0)}")
    
    # Action links
    st.write("**Actions:**")
    action_cols = st.columns(3)
    with action_cols[0]:
        if st.button("📦 View Artifacts", key=f"artifacts_{run_data['id']}", use_container_width=True):
            st.info("Artifacts page coming soon")
    with action_cols[1]:
        if st.button("📋 View Logs", key=f"logs_{run_data['id']}", use_container_width=True):
            st.switch_page("pages/logs.py")
    with action_cols[2]:
        if st.button("⚠️ View Errors", key=f"errors_{run_data['id']}", use_container_width=True):
            st.switch_page("pages/errors.py")
    
    st.markdown('</div>', unsafe_allow_html=True)


def update_url_params(filters: Dict[str, Any]) -> None:
    """Update URL query parameters with current filters.
    
    Args:
        filters: Dictionary of filter values.
    """
    params = {}
    for key, value in filters.items():
        if value:
            if isinstance(value, list):
                params[f"filter_{key}"] = ",".join(str(v) for v in value)
            else:
                params[f"filter_{key}"] = str(value)
    
    # Update query parameters
    st.query_params.update(**params)


def restore_filters_from_url() -> Dict[str, Any]:
    """Restore filters from URL query parameters.
    
    Returns:
        Dictionary of filter values.
    """
    filters = {}
    query_params = st.query_params
    
    # Date range
    if "filter_date_start" in query_params and "filter_date_end" in query_params:
        try:
            filters["date_start"] = datetime.fromisoformat(query_params["filter_date_start"])
            filters["date_end"] = datetime.fromisoformat(query_params["filter_date_end"])
        except (ValueError, KeyError):
            pass
    
    # Status
    if "filter_status" in query_params:
        statuses = query_params["filter_status"].split(",")
        filters["status"] = [s.strip() for s in statuses if s.strip()]
    
    # Roaster
    if "filter_roaster" in query_params:
        filters["roaster"] = query_params["filter_roaster"].split(",")
    
    # Run type
    if "filter_run_type" in query_params:
        run_types = query_params["filter_run_type"].split(",")
        filters["run_type"] = [t.strip() for t in run_types if t.strip()]
    
    return filters


# Main page content
st.title("🔄 Runs")

st.markdown("Detailed view of all scraping runs with filters and statistics.")

# Restore filters from URL on initial load
if not st.session_state.runs_applied_filters:
    url_filters = restore_filters_from_url()
    if url_filters:
        st.session_state.runs_filters = url_filters
        st.session_state.runs_applied_filters = url_filters

# Filter bar configuration
roasters_list = fetch_roasters_list()
roaster_options = [{"label": "All", "value": "all"}] + [
    {"label": roaster["name"], "value": roaster["id"]}
    for roaster in roasters_list
]

# Default date range: Last 7 days
default_date_end = datetime.now().date()
default_date_start = default_date_end - timedelta(days=7)

# Get current filter values from session state
current_filters = st.session_state.runs_filters.copy()
if "date_start" not in current_filters or not current_filters.get("date_start"):
    current_filters["date_start"] = default_date_start
if "date_end" not in current_filters or not current_filters.get("date_end"):
    current_filters["date_end"] = default_date_end

filter_configs = [
    {
        "key": "date_range",
        "label": "Date Range",
        "type": "date",
        "defaultValue": (current_filters.get("date_start"), current_filters.get("date_end")),
    },
    {
        "key": "status",
        "label": "Status",
        "type": "multiselect",
        "options": [
            {"label": "OK", "value": "OK"},
            {"label": "Partial", "value": "Partial"},
            {"label": "Fail", "value": "Fail"},
        ],
        "defaultValue": [{"OK": "OK", "partial": "Partial", "fail": "Fail"}.get(s, s.title()) for s in current_filters.get("status", [])],
    },
    {
        "key": "roaster",
        "label": "Roaster",
        "type": "searchable_select",
        "options": roaster_options,
        "defaultValue": current_filters.get("roaster", "all"),
    },
    {
        "key": "run_type",
        "label": "Run Type",
        "type": "multiselect",
        "options": [
            {"label": "Full Cadence", "value": "Full Cadence"},
            {"label": "Price Cadence", "value": "Price Cadence"},
            {"label": "Manual", "value": "Manual"},
            {"label": "Single Roaster", "value": "Single Roaster"},
        ],
        "defaultValue": [
            {"full_cadence": "Full Cadence", "price_cadence": "Price Cadence", "manual": "Manual", "single_roaster": "Single Roaster"}.get(rt, rt.title())
            for rt in current_filters.get("run_type", [])
        ],
    },
]

# Filter bar with Apply/Reset buttons
def handle_filter_apply(filter_values: Dict[str, Any]) -> None:
    """Handle filter apply action."""
    # Extract date range
    date_range = filter_values.get("date_range")
    if date_range and isinstance(date_range, tuple) and len(date_range) == 2:
        st.session_state.runs_filters["date_start"] = date_range[0]
        st.session_state.runs_filters["date_end"] = date_range[1]
    elif date_range:
        # Single date selected
        st.session_state.runs_filters["date_start"] = date_range
        st.session_state.runs_filters["date_end"] = date_range
    
    # Map status labels back to values
    status_labels = filter_values.get("status", [])
    status_map = {"OK": "ok", "Partial": "partial", "Fail": "fail"}
    st.session_state.runs_filters["status"] = [status_map.get(label, label.lower()) for label in status_labels]
    
    # Extract roaster selection (searchable select returns roaster ID or "all")
    roaster_value = filter_values.get("roaster", "all")
    if roaster_value == "all":
        st.session_state.runs_filters["roaster"] = ""
    else:
        st.session_state.runs_filters["roaster"] = roaster_value
    
    # Map run type labels back to values
    run_type_labels = filter_values.get("run_type", [])
    run_type_map = {
        "Full Cadence": "full_cadence",
        "Price Cadence": "price_cadence",
        "Manual": "manual",
        "Single Roaster": "single_roaster",
    }
    st.session_state.runs_filters["run_type"] = [run_type_map.get(label, label.lower()) for label in run_type_labels]
    
    # Reset to first page when filters change
    st.session_state.runs_page = 1
    
    # Update applied filters
    st.session_state.runs_applied_filters = st.session_state.runs_filters.copy()
    
    # Update URL
    update_url_params(st.session_state.runs_applied_filters)


def handle_filter_reset() -> None:
    """Handle filter reset action."""
    st.session_state.runs_filters = {
        "date_start": default_date_start,
        "date_end": default_date_end,
        "status": [],
        "roaster": "",
        "run_type": [],
    }
    st.session_state.runs_applied_filters = {}
    st.session_state.runs_page = 1
    st.query_params.clear()


# Display filter bar
filter_values = FilterBar(
    filters=filter_configs,
    onApply=handle_filter_apply,
    onReset=handle_filter_reset,
)

# Count active filters
active_filter_count = 0
applied = st.session_state.runs_applied_filters
if applied.get("status"):
    active_filter_count += len(applied["status"])
if applied.get("roaster"):
    active_filter_count += 1
if applied.get("run_type"):
    active_filter_count += len(applied["run_type"])
if applied.get("date_start") or applied.get("date_end"):
    active_filter_count += 1

# Show active filter count badge
if active_filter_count > 0:
    st.markdown(f'<span class="status-badge status-badge-info">Active Filters: {active_filter_count}</span>', unsafe_allow_html=True)

# Export button (top right)
col_left, col_right = st.columns([3, 1])
with col_right:
    st.markdown("<br>", unsafe_allow_html=True)  # Spacing
    export_button = st.button("📥 Export CSV", key="export_csv", use_container_width=True)

# Fetch runs with loading state
runs_placeholder = st.empty()
with runs_placeholder.container():
    render_skeleton_table(5)

# Prepare filter parameters
applied_filters = st.session_state.runs_applied_filters
date_start = applied_filters.get("date_start")
if date_start:
    if isinstance(date_start, str):
        date_start = datetime.fromisoformat(date_start)
    elif isinstance(date_start, datetime):
        pass
    else:
        date_start = datetime.combine(date_start, datetime.min.time())
else:
    date_start = datetime.combine(default_date_start, datetime.min.time())

date_end = applied_filters.get("date_end")
if date_end:
    if isinstance(date_end, str):
        date_end = datetime.fromisoformat(date_end)
    elif isinstance(date_end, datetime):
        pass
    else:
        date_end = datetime.combine(date_end, datetime.max.time())
else:
    date_end = datetime.combine(default_date_end, datetime.max.time())

statuses = applied_filters.get("status", [])
roaster_filter = applied_filters.get("roaster", "")
roaster_ids = None
if roaster_filter and roaster_filter.strip() and roaster_filter != "all":
    # roaster_filter is now a roaster ID from searchable_select
    # If it's a UUID, use it directly; otherwise treat as search term (backward compatibility)
    if roaster_filter and len(roaster_filter) > 20:  # UUIDs are typically 36 chars
        # Likely a UUID, use directly
        roaster_ids = [roaster_filter]
    else:
        # Legacy: treat as search term
        search_term = roaster_filter.lower().strip()
        matching_roasters = [r for r in roasters_list if search_term in r["name"].lower()]
        if matching_roasters:
            roaster_ids = [r["id"] for r in matching_roasters]

run_types = applied_filters.get("run_type", [])

# Fetch runs
runs, total_count = fetch_runs(
    date_start=date_start,
    date_end=date_end,
    statuses=statuses if statuses else None,
    roaster_ids=roaster_ids,
    run_types=run_types if run_types else None,
    sort_column=st.session_state.runs_sort_column,
    sort_desc=st.session_state.runs_sort_desc,
    limit=1000,  # Fetch all for filtering, then paginate
    offset=0,
)

# Clear skeleton
runs_placeholder.empty()

# Handle CSV export
if export_button:
    if runs:
        # Create DataFrame for export
        export_data = []
        for run in runs:
            export_data.append({
                "Run ID": run["id"],
                "Roaster": run["roaster"],
                "Type": run["run_type_display"],
                "Status": run["status_display"],
                "Products Processed": run["products_processed"],
                "Coffee Products": run["products_processed"],
                "Non-Coffee Filtered": run["non_coffee_filtered"],
                "Errors Count": run["errors"],
                "Warnings Count": run["warnings"],
                "Started At": format_datetime(run["started_at"]),
                "Finished At": format_datetime(run["finished_at"]) if run.get("finished_at") else "In Progress",
                "Duration": format_duration(run["started_at"], run.get("finished_at")),
                "Products Discovered": run["products_discovered"],
            })
        
        df = pd.DataFrame(export_data)
        csv = df.to_csv(index=False)
        
        st.download_button(
            label="Download CSV",
            data=csv,
            file_name=f"runs_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            key="download_csv",
        )
    else:
        st.warning("No runs to export")

# Pagination: 50 items per page
items_per_page = 50
total_pages = (len(runs) + items_per_page - 1) // items_per_page if runs else 1
current_page = st.session_state.runs_page

# Ensure page is within valid range
if current_page > total_pages:
    current_page = 1
    st.session_state.runs_page = 1

# Get runs for current page
start_idx = (current_page - 1) * items_per_page
end_idx = start_idx + items_per_page
page_runs = runs[start_idx:end_idx]

# Display empty state
if not runs:
    st.info("No runs match your filters.")
    if st.button("Clear Filters", key="clear_filters_empty"):
        handle_filter_reset()
        st.rerun()
else:
    # Pagination controls
    if total_pages > 1:
        col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
        with col1:
            if st.button("◀ Previous", disabled=(current_page == 1), key="prev_page"):
                st.session_state.runs_page = max(1, current_page - 1)
                st.rerun()
        with col2:
            page_num = st.number_input(
                "Page",
                min_value=1,
                max_value=total_pages,
                value=current_page,
                key="page_input",
                label_visibility="collapsed",
            )
            if page_num != current_page:
                st.session_state.runs_page = page_num
                st.rerun()
        with col3:
            st.markdown(f"<div style='text-align: center; padding-top: 8px;'>{current_page} / {total_pages}</div>", unsafe_allow_html=True)
        with col4:
            if st.button("Next ▶", disabled=(current_page >= total_pages), key="next_page"):
                st.session_state.runs_page = min(total_pages, current_page + 1)
                st.rerun()
        st.caption(f"Showing {start_idx + 1}-{min(end_idx, len(runs))} of {len(runs)} runs")
    
    # Display runs table
    st.markdown("### Run History")
    
    # Table header
    header_cols = st.columns([1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1.5, 1])
    headers = ["Run ID", "Roaster", "Type", "Status", "Products", "Coffee", "Non-Coffee", "Errors", "Warnings", "Started At", "Duration"]
    
    for i, (col, header) in enumerate(zip(header_cols, headers)):
        with col:
            # Make headers clickable for sorting
            if header in ["Started At", "Run ID", "Roaster"]:
                sort_icon = " ▼" if (st.session_state.runs_sort_column == "started_at" and st.session_state.runs_sort_desc) else " ▲"
                if st.button(f"**{header}**{sort_icon if header == 'Started At' else ''}", key=f"sort_{header}", use_container_width=True):
                    if header == "Started At":
                        st.session_state.runs_sort_column = "started_at"
                        st.session_state.runs_sort_desc = not st.session_state.runs_sort_desc
                        st.rerun()
            else:
                st.markdown(f"**{header}**")
    
    st.markdown("---")
    
    # Display rows
    for run in page_runs:
        row_cols = st.columns([1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1.5, 1])
        
        with row_cols[0]:
            # Run ID as link (truncated for display)
            run_id_short = str(run["id"])[:8]
            st.markdown(f'<a href="#" class="link">{run_id_short}...</a>', unsafe_allow_html=True)
        
        with row_cols[1]:
            # Roaster as link
            st.markdown(f'<a href="#" class="link">{run["roaster"]}</a>', unsafe_allow_html=True)
        
        with row_cols[2]:
            StatusBadge(run["run_type_display"], size="sm")
        
        with row_cols[3]:
            StatusBadge(run["status_display"], size="sm")
        
        with row_cols[4]:
            st.write(str(run["products_discovered"]))
        
        with row_cols[5]:
            st.write(str(run["products_processed"]))
        
        with row_cols[6]:
            st.write(str(run["non_coffee_filtered"]))
        
        with row_cols[7]:
            st.write(str(run["errors"]))
        
        with row_cols[8]:
            st.write(str(run["warnings"]))
        
        with row_cols[9]:
            st.write(format_relative_time(run["started_at"]))
        
        with row_cols[10]:
            st.write(format_duration(run["started_at"], run.get("finished_at")))
        
        # Expandable details
        ExpandableTableRow(
            row_data=run,
            details_component=render_run_details,
            is_expanded=False,
        )
        
        st.markdown("---")
