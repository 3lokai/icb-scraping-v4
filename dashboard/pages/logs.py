"""Logs page - Real-time and historical log viewing.

This page displays:
- Real-time log viewer
- Log filters (level, roaster, run ID, search)
- Auto-refresh functionality (using time.sleep() with st.rerun())
- Export functionality

Note: File-based logging only. Logs must be written to files (not database).
See find_log_files() for supported log file locations.
"""

import sys
from pathlib import Path

# Add project root to Python path so we can import from src
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import json
import streamlit as st
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import re
from pathlib import Path as PathLib

from src.database.supabase_client import get_client
from src.utils.logging import get_logger
from src.utils.errors import DatabaseError
from dashboard.components.filter_bar import FilterBar
from dashboard.components.status_badge import StatusBadge
from dashboard.components.tables import render_skeleton_table

# Initialize logger
logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Logs - ICB Dashboard",
    page_icon="📋",
    layout="wide",
)

# Initialize session state for filters and controls
if "logs_filters" not in st.session_state:
    st.session_state.logs_filters = {}
if "logs_applied_filters" not in st.session_state:
    st.session_state.logs_applied_filters = {}
if "logs_auto_refresh" not in st.session_state:
    st.session_state.logs_auto_refresh = False
if "logs_refresh_interval" not in st.session_state:
    st.session_state.logs_refresh_interval = 10
if "logs_follow_mode" not in st.session_state:
    st.session_state.logs_follow_mode = False
if "logs_displayed_logs" not in st.session_state:
    st.session_state.logs_displayed_logs = []
if "logs_expanded_context" not in st.session_state:
    st.session_state.logs_expanded_context = set()
if "logs_url_loaded" not in st.session_state:
    st.session_state.logs_url_loaded = False
if "logs_page" not in st.session_state:
    st.session_state.logs_page = 1
if "logs_per_page" not in st.session_state:
    st.session_state.logs_per_page = 50

# Log level color mapping
LOG_LEVEL_COLORS = {
    "DEBUG": "#757575",      # Gray
    "INFO": "#1E88E5",       # Blue
    "WARNING": "#FB8C00",    # Amber
    "ERROR": "#E53935",      # Red
    "CRITICAL": "#C62828",   # Dark red
}

# Log level badge type mapping
LOG_LEVEL_BADGE_TYPES = {
    "DEBUG": "neutral",
    "INFO": "info",
    "WARNING": "warning",
    "ERROR": "error",
    "CRITICAL": "error",
}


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


def extract_module_name(logger_name: str) -> str:
    """Extract module name from logger name.
    
    Args:
        logger_name: Full logger name (e.g., "src.adapters.shopify").
    
    Returns:
        Module name (e.g., "shopify").
    """
    if not logger_name:
        return "unknown"
    
    # Extract last part of module path
    parts = logger_name.split(".")
    if len(parts) > 1:
        return parts[-1]
    return logger_name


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
def fetch_recent_run_ids(limit: int = 50) -> List[Dict[str, Any]]:
    """Fetch recent run IDs for filter dropdown.
    
    Args:
        limit: Maximum number of run IDs to fetch.
    
    Returns:
        List of run records with id and started_at.
    """
    try:
        client = get_client()
        response = client.table("scrape_runs").select("id, started_at").order("started_at", desc=True).limit(limit).execute()
        if response.data:
            return [
                {
                    "id": run["id"],
                    "label": f"{run['id'][:8]}... ({format_datetime(run['started_at'])})",
                    "value": run["id"],
                }
                for run in response.data
            ]
        return []
    except Exception as e:
        logger.error(f"Failed to fetch recent run IDs: {str(e)}", exc_info=True)
        return []


def find_log_files() -> List[PathLib]:
    """Find log files in common locations.
    
    Note: This implementation supports file-based logging only. Logs are written
    to console via StreamHandler (from src/utils/logging.py JSONFormatter) and
    must be redirected to files by the logging configuration or environment.
    Database log storage is not currently supported.
    
    Log file locations checked (in order):
    1. Environment variable ICB_LOG_DIR (if set)
    2. logs/ (project root)
    3. log/ (project root)
    4. ~/.icb_scraping/logs/
    5. /var/log/icb_scraping/
    
    Returns:
        List of log file paths.
    """
    log_files = []
    
    # Check environment variable first
    import os
    env_log_dir = os.getenv("ICB_LOG_DIR")
    if env_log_dir:
        possible_locations = [PathLib(env_log_dir)]
    else:
        possible_locations = [
            project_root / "logs",
            project_root / "log",
            PathLib.home() / ".icb_scraping" / "logs",
            PathLib("/var/log/icb_scraping"),
        ]
    
    for location in possible_locations:
        if location.exists() and location.is_dir():
            # Look for JSON log files
            for log_file in location.glob("*.log"):
                if log_file.is_file():
                    log_files.append(log_file)
            for log_file in location.glob("*.json"):
                if log_file.is_file():
                    log_files.append(log_file)
    
    # Sort by modification time (newest first)
    log_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    
    return log_files


def parse_log_line(line: str) -> Optional[Dict[str, Any]]:
    """Parse a single JSON log line.
    
    Args:
        line: JSON log line string.
    
    Returns:
        Parsed log entry dictionary or None if parsing fails.
    """
    if not line or not line.strip():
        return None
    
    try:
        log_data = json.loads(line.strip())
        
        # Extract fields from JSON log
        return {
            "timestamp": log_data.get("timestamp", ""),
            "level": log_data.get("level", "INFO"),
            "logger": log_data.get("logger", ""),
            "module": extract_module_name(log_data.get("logger", "")),
            "message": log_data.get("message", ""),
            "roaster_id": log_data.get("roaster_id"),
            "product_id": log_data.get("product_id"),
            "run_id": log_data.get("run_id"),
            "exception": log_data.get("exception"),
            "extra_fields": {k: v for k, v in log_data.items() if k not in ["timestamp", "level", "logger", "message", "roaster_id", "product_id", "run_id", "exception"]},
        }
    except json.JSONDecodeError:
        # Skip malformed JSON lines
        return None
    except Exception as e:
        logger.warning(f"Failed to parse log line: {str(e)}")
        return None


@st.cache_data(ttl=60)
def fetch_logs_from_files(
    log_levels: Optional[List[str]] = None,
    roaster_ids: Optional[List[str]] = None,
    run_ids: Optional[List[str]] = None,
    search_text: Optional[str] = None,
    limit: int = 1000,
) -> List[Dict[str, Any]]:
    """Fetch logs from log files with filtering.
    
    Args:
        log_levels: List of log levels to filter by.
        roaster_ids: List of roaster IDs to filter by.
        run_ids: List of run IDs to filter by.
        search_text: Text to search for in log messages.
        limit: Maximum number of logs to return.
    
    Returns:
        List of parsed log entries.
    """
    log_files = find_log_files()
    
    if not log_files:
        # No log files found - return empty list
        return []
    
    all_logs = []
    
    # Read from log files (newest first)
    for log_file in log_files[:5]:  # Limit to 5 most recent files
        try:
            with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    log_entry = parse_log_line(line)
                    if log_entry:
                        all_logs.append(log_entry)
        except Exception as e:
            logger.warning(f"Failed to read log file {log_file}: {str(e)}")
            continue
    
    # Sort by timestamp (newest first)
    all_logs.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    
    # Apply filters
    filtered_logs = []
    for log in all_logs:
        # Filter by log level
        if log_levels and log.get("level") not in log_levels:
            continue
        
        # Filter by roaster_id
        if roaster_ids and log.get("roaster_id") not in roaster_ids:
            continue
        
        # Filter by run_id
        if run_ids and log.get("run_id") not in run_ids:
            continue
        
        # Filter by search text
        if search_text:
            search_lower = search_text.lower()
            message = log.get("message", "").lower()
            module = log.get("module", "").lower()
            logger_name = log.get("logger", "").lower()
            
            if search_lower not in message and search_lower not in module and search_lower not in logger_name:
                # Also search in context fields
                context_str = json.dumps(log.get("extra_fields", {})).lower()
                if search_lower not in context_str:
                    continue
        
        filtered_logs.append(log)
    
    # Limit results
    return filtered_logs[:limit]


def enrich_logs_with_roaster_names(logs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Enrich log entries with roaster names from database.
    
    Args:
        logs: List of log entries.
    
    Returns:
        List of log entries with roaster_name added.
    """
    # Get unique roaster IDs
    roaster_ids = set(log.get("roaster_id") for log in logs if log.get("roaster_id"))
    
    if not roaster_ids:
        return logs
    
    # Fetch roaster names
    roaster_map = {}
    try:
        client = get_client()
        for roaster_id in roaster_ids:
            try:
                response = client.table("roasters").select("id, name").eq("id", roaster_id).limit(1).execute()
                if response.data:
                    roaster_map[roaster_id] = response.data[0]["name"]
            except Exception:
                continue
    except Exception as e:
        logger.warning(f"Failed to fetch roaster names: {str(e)}")
    
    # Add roaster names to logs
    for log in logs:
        roaster_id = log.get("roaster_id")
        if roaster_id and roaster_id in roaster_map:
            log["roaster_name"] = roaster_map[roaster_id]
        else:
            log["roaster_name"] = None
    
    return logs


def highlight_search_text(text: str, search_text: str) -> str:
    """Highlight search text in message.
    
    Args:
        text: Text to highlight.
        search_text: Text to highlight.
    
    Returns:
        HTML with highlighted text.
    """
    if not search_text or not text:
        return text
    
    # Escape HTML in text
    text_escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    search_escaped = re.escape(search_text)
    
    # Case-insensitive highlight
    pattern = re.compile(re.escape(search_text), re.IGNORECASE)
    highlighted = pattern.sub(
        lambda m: f'<mark style="background-color: #FFF9C4;">{m.group()}</mark>',
        text_escaped
    )
    
    return highlighted


def format_context_json(context: Dict[str, Any]) -> str:
    """Format context as pretty-printed JSON.
    
    Args:
        context: Context dictionary.
    
    Returns:
        Formatted JSON string.
    """
    try:
        return json.dumps(context, indent=2, ensure_ascii=False)
    except Exception:
        return str(context)


def render_log_entry(log: Dict[str, Any], search_text: Optional[str] = None) -> None:
    """Render a single log entry.
    
    Args:
        log: Log entry dictionary.
        search_text: Optional search text for highlighting.
    """
    timestamp = log.get("timestamp", "")
    level = log.get("level", "INFO")
    module = log.get("module", "unknown")
    message = log.get("message", "")
    
    # Color for log level
    level_color = LOG_LEVEL_COLORS.get(level, "#757575")
    badge_type = LOG_LEVEL_BADGE_TYPES.get(level, "neutral")
    
    # Format timestamp (clickable)
    timestamp_display = format_datetime(timestamp)
    timestamp_relative = format_relative_time(timestamp)
    
    # Highlight search text in message
    if search_text:
        message_highlighted = highlight_search_text(message, search_text)
    else:
        message_highlighted = message
    
    # Log entry container
    st.markdown(
        f'<div style="font-family: \'SF Mono\', \'Monaco\', \'Consolas\', monospace; margin-bottom: 12px; padding: 8px; border-left: 3px solid {level_color}; background-color: #f5f5f5;">',
        unsafe_allow_html=True
    )
    
    # Log header: [TIMESTAMP] [LEVEL] [MODULE]
    header_cols = st.columns([2, 1, 1, 4])
    
    with header_cols[0]:
        # Clickable timestamp
        if st.button(f"🕐 {timestamp_display}", key=f"timestamp_{log.get('id', hash(str(log)))}", use_container_width=True):
            # Filter by this timestamp (set date range)
            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                st.session_state.logs_filters["date_start"] = dt.date()
                st.session_state.logs_filters["date_end"] = dt.date()
                st.session_state.logs_applied_filters = st.session_state.logs_filters.copy()
                st.rerun()
            except Exception:
                pass
    
    with header_cols[1]:
        StatusBadge(level, type=badge_type, size="sm")
    
    with header_cols[2]:
        st.markdown(f"**{module}**")
    
    with header_cols[3]:
        st.markdown(f'<div style="color: {level_color};">{message_highlighted}</div>', unsafe_allow_html=True)
    
    # Context section (collapsible)
    context_id = hash(str(log))
    is_expanded = context_id in st.session_state.logs_expanded_context
    
    # Build context dictionary
    context = {}
    if log.get("roaster_id"):
        context["roaster_id"] = log["roaster_id"]
    if log.get("product_id"):
        context["product_id"] = log["product_id"]
    if log.get("run_id"):
        context["run_id"] = log["run_id"]
    if log.get("exception"):
        context["exception"] = log["exception"]
    if log.get("extra_fields"):
        context.update(log["extra_fields"])
    
    if context:
        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button("Show Context" if not is_expanded else "Hide Context", key=f"context_{context_id}", use_container_width=True):
                if is_expanded:
                    st.session_state.logs_expanded_context.discard(context_id)
                else:
                    st.session_state.logs_expanded_context.add(context_id)
                st.rerun()
        
        if is_expanded:
            with col2:
                st.markdown("**Context:**")
                # Format context JSON
                context_json = format_context_json(context)
                st.code(context_json, language="json")
                
                # Clickable links for roaster_id, product_id, run_id
                link_cols = st.columns(3)
                if log.get("roaster_id"):
                    with link_cols[0]:
                        if st.button(f"🔗 Roaster: {log['roaster_id'][:8]}...", key=f"roaster_link_{context_id}", use_container_width=True):
                            st.switch_page("pages/roasters.py")
                if log.get("product_id"):
                    with link_cols[1]:
                        st.info(f"Product: {log['product_id'][:8]}...")  # Product page not implemented yet
                if log.get("run_id"):
                    with link_cols[2]:
                        if st.button(f"🔗 Run: {log['run_id'][:8]}...", key=f"run_link_{context_id}", use_container_width=True):
                            st.switch_page("pages/runs.py")
    
    st.markdown('</div>', unsafe_allow_html=True)


def update_url_params(filters: Dict[str, Any]) -> None:
    """Update URL query parameters with current filters.
    
    Args:
        filters: Dictionary of filter values.
    """
    try:
        params = {}
        if filters.get("log_level"):
            params["log_level"] = ",".join(filters["log_level"])
        if filters.get("roaster"):
            params["roaster"] = filters["roaster"]
        if filters.get("run_id"):
            params["run_id"] = filters["run_id"]
        if filters.get("search"):
            params["search"] = filters["search"]
        
        st.query_params.update(**params)
    except Exception as e:
        logger.error(f"Failed to update URL params: {str(e)}", exc_info=True)


def load_url_params() -> Dict[str, Any]:
    """Load filters from URL query parameters.
    
    Returns:
        Dictionary of filter values.
    """
    filters = {}
    try:
        query_params = st.query_params
        
        if "log_level" in query_params:
            filters["log_level"] = query_params["log_level"].split(",")
        
        if "roaster" in query_params:
            filters["roaster"] = query_params["roaster"]
        
        if "run_id" in query_params:
            filters["run_id"] = query_params["run_id"]
        
        if "search" in query_params:
            filters["search"] = query_params["search"]
        
    except Exception as e:
        logger.error(f"Failed to load URL params: {str(e)}", exc_info=True)
    
    return filters


# Add custom CSS for log viewer styling
st.markdown("""
<style>
    .log-entry-container {
        font-family: 'SF Mono', 'Monaco', 'Consolas', monospace;
        margin-bottom: 12px;
        padding: 8px;
        border-left: 3px solid;
        background-color: #f5f5f5;
        border-radius: 4px;
    }
    
    @media (max-width: 768px) {
        .log-entry-container {
            font-size: 0.9em;
            padding: 6px;
        }
    }
</style>
""", unsafe_allow_html=True)

# Main page content
st.title("📋 Logs")

st.markdown("Real-time and historical log viewing with search and filtering.")

# Load URL parameters on first load
if not st.session_state.logs_url_loaded:
    url_filters = load_url_params()
    if url_filters:
        st.session_state.logs_filters.update(url_filters)
        st.session_state.logs_applied_filters = st.session_state.logs_filters.copy()
    st.session_state.logs_url_loaded = True

# Fetch roasters and run IDs for filters
roasters_list = fetch_roasters_list()
roaster_options = [{"label": "All", "value": "all"}] + [
    {"label": roaster["name"], "value": roaster["id"]} for roaster in roasters_list
]

run_ids_list = fetch_recent_run_ids()
run_id_options = [{"label": "All", "value": "all"}] + run_ids_list

# Get applied filters from session state
applied_filters = st.session_state.logs_applied_filters

# Filter bar configuration
filter_configs = [
    {
        "key": "log_level",
        "label": "Log Level",
        "type": "multiselect",
        "options": [
            {"label": "DEBUG", "value": "DEBUG"},
            {"label": "INFO", "value": "INFO"},
            {"label": "WARNING", "value": "WARNING"},
            {"label": "ERROR", "value": "ERROR"},
            {"label": "CRITICAL", "value": "CRITICAL"},
        ],
        "defaultValue": applied_filters.get("log_level", []),
    },
    {
        "key": "roaster",
        "label": "Roaster",
        "type": "searchable_select",
        "options": roaster_options,
        "defaultValue": applied_filters.get("roaster", "all"),
    },
    {
        "key": "run_id",
        "label": "Run ID",
        "type": "searchable_select",
        "options": run_id_options,
        "defaultValue": applied_filters.get("run_id", "all"),
    },
    {
        "key": "search",
        "label": "Search",
        "type": "search",
        "defaultValue": applied_filters.get("search", ""),
    },
]

# Filter bar with Apply/Reset buttons
def handle_filter_apply(filter_values: Dict[str, Any]) -> None:
    """Handle filter apply action."""
    # Extract log level
    log_level_labels = filter_values.get("log_level", [])
    st.session_state.logs_filters["log_level"] = log_level_labels
    
    # Extract roaster selection
    roaster_value = filter_values.get("roaster", "all")
    if roaster_value == "all":
        st.session_state.logs_filters["roaster"] = ""
    else:
        st.session_state.logs_filters["roaster"] = roaster_value
    
    # Extract run ID selection
    run_id_value = filter_values.get("run_id", "all")
    if run_id_value == "all":
        st.session_state.logs_filters["run_id"] = ""
    else:
        st.session_state.logs_filters["run_id"] = run_id_value
    
    # Extract search text
    search_text = filter_values.get("search", "")
    st.session_state.logs_filters["search"] = search_text
    
    # Reset to first page when filters change
    st.session_state.logs_page = 1
    
    # Update applied filters
    st.session_state.logs_applied_filters = st.session_state.logs_filters.copy()
    
    # Update URL
    update_url_params(st.session_state.logs_applied_filters)


def handle_filter_reset() -> None:
    """Handle filter reset action."""
    st.session_state.logs_filters = {}
    st.session_state.logs_applied_filters = {}
    st.session_state.logs_page = 1
    update_url_params({})
    st.rerun()


# Display filter bar
filter_values = FilterBar(filter_configs, onApply=handle_filter_apply, onReset=handle_filter_reset)

# Calculate active filter count
active_filter_count = 0
if applied_filters.get("log_level"):
    active_filter_count += len(applied_filters["log_level"])
if applied_filters.get("roaster"):
    active_filter_count += 1
if applied_filters.get("run_id"):
    active_filter_count += 1
if applied_filters.get("search"):
    active_filter_count += 1

# Display active filter count badge
if active_filter_count > 0:
    st.info(f"🔍 {active_filter_count} active filter(s)")

# Controls row: Auto-refresh, Follow mode, Export, Clear
controls_col1, controls_col2, controls_col3, controls_col4 = st.columns(4)

with controls_col1:
    auto_refresh = st.checkbox("Auto-refresh", value=st.session_state.logs_auto_refresh, key="auto_refresh_checkbox")
    if auto_refresh:
        refresh_interval = st.selectbox("Interval", ["5s", "10s", "30s"], index=["5s", "10s", "30s"].index(f"{st.session_state.logs_refresh_interval}s") if f"{st.session_state.logs_refresh_interval}s" in ["5s", "10s", "30s"] else 1, key="refresh_interval_select")
        st.session_state.logs_auto_refresh = True
        st.session_state.logs_refresh_interval = int(refresh_interval.replace("s", ""))
    else:
        st.session_state.logs_auto_refresh = False

with controls_col2:
    follow_mode = st.checkbox("Follow mode (auto-scroll)", value=st.session_state.logs_follow_mode, key="follow_mode_checkbox")
    st.session_state.logs_follow_mode = follow_mode
    if follow_mode:
        st.caption("📌 Auto-scrolling to bottom")

with controls_col3:
    if st.button("📥 Export", key="export_button", use_container_width=True):
        st.session_state.logs_export_requested = True

with controls_col4:
    if st.button("🗑️ Clear", key="clear_button", use_container_width=True):
        if st.session_state.get("logs_clear_confirmed", False):
            st.session_state.logs_displayed_logs = []
            st.session_state.logs_clear_confirmed = False
            st.rerun()
        else:
            st.session_state.logs_clear_confirmed = True
            st.warning("Click Clear again to confirm clearing displayed logs.")

# Fetch logs with applied filters
log_levels = applied_filters.get("log_level", [])
roaster_filter = applied_filters.get("roaster", "")
run_id_filter = applied_filters.get("run_id", "")
search_text = applied_filters.get("search", "")

# Convert roaster filter to roaster IDs
roaster_ids = None
if roaster_filter and roaster_filter.strip() and roaster_filter != "all":
    if roaster_filter and len(roaster_filter) > 20:  # UUID
        roaster_ids = [roaster_filter]
    else:
        search_term = roaster_filter.lower().strip()
        matching_roasters = [r for r in roasters_list if search_term in r["name"].lower()]
        if matching_roasters:
            roaster_ids = [r["id"] for r in matching_roasters]

# Convert run ID filter
run_ids = None
if run_id_filter and run_id_filter.strip() and run_id_filter != "all":
    run_ids = [run_id_filter]

# Fetch logs with skeleton loading
logs_placeholder = st.empty()
with logs_placeholder.container():
    with st.spinner("Loading logs..."):
        render_skeleton_table(5)

# Fetch logs
logs = fetch_logs_from_files(
    log_levels=log_levels if log_levels else None,
    roaster_ids=roaster_ids,
    run_ids=run_ids,
    search_text=search_text if search_text else None,
    limit=1000,
)

# Enrich with roaster names
logs = enrich_logs_with_roaster_names(logs)

# Clear skeleton
logs_placeholder.empty()

# Handle export
if st.session_state.get("logs_export_requested", False):
    if logs:
        # Generate text file content
        export_lines = []
        for log in logs:
            timestamp = format_datetime(log.get("timestamp", ""))
            level = log.get("level", "INFO")
            module = log.get("module", "unknown")
            message = log.get("message", "")
            
            # Log entry line
            export_lines.append(f"[{timestamp}] [{level}] [{module}] {message}")
            
            # Context
            context = {}
            if log.get("roaster_id"):
                context["roaster_id"] = log["roaster_id"]
            if log.get("product_id"):
                context["product_id"] = log["product_id"]
            if log.get("run_id"):
                context["run_id"] = log["run_id"]
            if log.get("exception"):
                context["exception"] = log["exception"]
            if log.get("extra_fields"):
                context.update(log["extra_fields"])
            
            if context:
                export_lines.append(f"  Context: {json.dumps(context, indent=2)}")
            
            export_lines.append("")  # Blank line between entries
        
        export_content = "\n".join(export_lines)
        
        st.download_button(
            label="📥 Download Logs",
            data=export_content.encode("utf-8"),
            file_name=f"logs_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            mime="text/plain",
            key="download_logs",
        )
    st.session_state.logs_export_requested = False

# Search results count
if search_text:
    st.info(f"🔍 Found {len(logs)} log entries matching '{search_text}'")

# Display logs
log_files = find_log_files()
if not log_files:
    st.warning("⚠️ No log files found. Logs are written to console output via StreamHandler.")
    st.info("**File-Based Logging Only:** This dashboard supports file-based logs only. Database log storage is not currently supported.")
    st.info("**To view logs in the dashboard:**")
    st.markdown("""
    1. Configure logging to write to files (redirect StreamHandler output to file)
    2. Set environment variable `ICB_LOG_DIR` to your log directory, OR
    3. Place log files in one of these locations:
       - `logs/` (project root)
       - `log/` (project root)
       - `~/.icb_scraping/logs/`
       - `/var/log/icb_scraping/`
    """)
elif not logs:
    st.info("No logs found matching your filters. Try adjusting your filters or check if log files contain data.")
    if active_filter_count > 0:
        if st.button("Clear Filters", key="clear_filters_empty"):
            handle_filter_reset()
else:
    # Log viewer with pagination
    st.markdown("### Log Viewer")
    
    # Pagination controls
    total_logs = len(logs)
    logs_per_page = st.session_state.logs_per_page
    total_pages = (total_logs + logs_per_page - 1) // logs_per_page if total_logs > 0 else 1
    current_page = st.session_state.logs_page
    
    if total_pages > 1:
        pagination_col1, pagination_col2, pagination_col3 = st.columns([1, 2, 1])
        with pagination_col1:
            if st.button("◀ Previous", key="prev_page", disabled=(current_page <= 1)):
                st.session_state.logs_page = max(1, current_page - 1)
                st.rerun()
        with pagination_col2:
            page_num = st.number_input(
                "Page",
                min_value=1,
                max_value=total_pages,
                value=current_page,
                key="page_input",
            )
            if page_num != current_page:
                st.session_state.logs_page = page_num
                st.rerun()
            st.caption(f"Showing {((current_page - 1) * logs_per_page) + 1}-{min(current_page * logs_per_page, total_logs)} of {total_logs} logs")
        with pagination_col3:
            if st.button("Next ▶", key="next_page", disabled=(current_page >= total_pages)):
                st.session_state.logs_page = min(total_pages, current_page + 1)
                st.rerun()
    
    # Get current page logs
    start_idx = (current_page - 1) * logs_per_page
    end_idx = start_idx + logs_per_page
    current_logs = logs[start_idx:end_idx]
    
    # Display logs
    for log in current_logs:
        render_log_entry(log, search_text=search_text if search_text else None)
    
    # Follow mode: Visual indicator only
    # Note: Streamlit doesn't support arbitrary JavaScript execution, so true auto-scroll
    # cannot be implemented. This feature provides a visual indicator that follow mode is
    # enabled, but relies on browser's default scroll behavior when new content is added.
    # Users may need to manually scroll to bottom to see new logs.
    if st.session_state.logs_follow_mode:
        # Add a marker at the bottom to help with scrolling
        st.markdown('<div id="log-viewer-bottom"></div>', unsafe_allow_html=True)
        st.caption("📌 Follow mode: Visual indicator only - manual scroll may be required")

# Auto-refresh logic
# Uses time.sleep() with st.rerun() to refresh at specified interval
# Note: This blocks the script execution during sleep, but provides true auto-refresh
if st.session_state.logs_auto_refresh:
    interval_seconds = st.session_state.logs_refresh_interval
    # Show refresh indicator
    with st.spinner(f"🔄 Auto-refresh enabled ({interval_seconds}s interval)..."):
        time.sleep(interval_seconds)
        st.rerun()
