"""Audit Trail page - View and report on audit trails of manual corrections.

This page displays:
- Audit trail table with filters
- Expandable correction details
- Grouping functionality
- CSV export
- Revert functionality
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
import csv
import io
from urllib.parse import urlencode, parse_qs

from src.database.supabase_client import get_client
from src.database.rpc_calls import upsert_coffee
from src.utils.logging import get_logger
from src.utils.errors import DatabaseError
from dashboard.components.filter_bar import FilterBar
from dashboard.components.status_badge import StatusBadge
from dashboard.components.tables import ExpandableTableRow, render_skeleton_table

# Initialize logger
logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Audit Trail - ICB Dashboard",
    page_icon="📋",
    layout="wide",
)

# Initialize session state for filters and pagination
if "audit_filters" not in st.session_state:
    st.session_state.audit_filters = {}
if "audit_page" not in st.session_state:
    st.session_state.audit_page = 1
if "audit_sort_column" not in st.session_state:
    st.session_state.audit_sort_column = "timestamp"
if "audit_sort_desc" not in st.session_state:
    st.session_state.audit_sort_desc = True
if "audit_applied_filters" not in st.session_state:
    st.session_state.audit_applied_filters = {}
if "audit_group_by" not in st.session_state:
    st.session_state.audit_group_by = "None"
if "audit_expanded_groups" not in st.session_state:
    st.session_state.audit_expanded_groups = set()
if "audit_expanded_rows" not in st.session_state:
    st.session_state.audit_expanded_rows = set()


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


@st.cache_data(ttl=60)
def extract_unique_users() -> List[str]:
    """Extract unique users from manual_corrections in all coffees.
    
    Returns:
        List of unique user names.
    """
    try:
        client = get_client()
        response = client.table("coffees").select("notes_raw").not_.is_("notes_raw->>'manual_corrections'", "null").execute()
        
        users = set()
        for coffee in response.data:
            notes_raw = coffee.get("notes_raw", {})
            if isinstance(notes_raw, dict):
                corrections = notes_raw.get("manual_corrections", [])
                if isinstance(corrections, list):
                    for correction in corrections:
                        if isinstance(correction, dict):
                            user = correction.get("user")
                            if user:
                                users.add(user)
        
        return sorted(list(users))
    except Exception as e:
        logger.error(f"Failed to extract unique users: {str(e)}", exc_info=True)
        return []


@st.cache_data(ttl=60)
def extract_unique_fields() -> List[str]:
    """Extract unique field names from manual_corrections changes.
    
    Returns:
        List of unique field names.
    """
    try:
        client = get_client()
        response = client.table("coffees").select("notes_raw").not_.is_("notes_raw->>'manual_corrections'", "null").execute()
        
        fields = set()
        for coffee in response.data:
            notes_raw = coffee.get("notes_raw", {})
            if isinstance(notes_raw, dict):
                corrections = notes_raw.get("manual_corrections", [])
                if isinstance(corrections, list):
                    for correction in corrections:
                        if isinstance(correction, dict):
                            changes = correction.get("changes", {})
                            if isinstance(changes, dict):
                                fields.update(changes.keys())
        
        return sorted(list(fields))
    except Exception as e:
        logger.error(f"Failed to extract unique fields: {str(e)}", exc_info=True)
        return []


def fetch_audit_trail(filters: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Fetch audit trail entries with filters.
    
    Args:
        filters: Dictionary of filter values. Supports:
            - date_range: Tuple of (start_date, end_date)
            - user: User name string
            - roaster: Roaster ID
            - coffee: Coffee name substring (case-insensitive)
            - field_changed: List of field names
            - coffee_id: Coffee ID (for related corrections filter)
    
    Returns:
        List of flattened audit trail entries.
    """
    try:
        client = get_client()
        
        # Query coffees with manual corrections
        query = client.table("coffees").select(
            "id, name, notes_raw, roasters(id, name)"
        ).not_.is_("notes_raw->>'manual_corrections'", "null")
        
        response = query.execute()
        
        # Flatten corrections (each correction becomes one row)
        audit_entries = []
        for coffee in response.data:
            notes_raw = coffee.get("notes_raw", {})
            if not isinstance(notes_raw, dict):
                continue
            
            corrections = notes_raw.get("manual_corrections", [])
            if not isinstance(corrections, list):
                continue
            
            roaster_data = coffee.get("roasters")
            roaster_name = "Unknown"
            roaster_id = None
            if isinstance(roaster_data, dict):
                roaster_name = roaster_data.get("name", "Unknown")
                roaster_id = roaster_data.get("id")
            elif isinstance(roaster_data, list) and len(roaster_data) > 0:
                roaster_name = roaster_data[0].get("name", "Unknown")
                roaster_id = roaster_data[0].get("id")
            
            for correction in corrections:
                if not isinstance(correction, dict):
                    continue
                
                timestamp = correction.get("timestamp", "")
                user = correction.get("user", "")
                changes = correction.get("changes", {})
                
                if not isinstance(changes, dict):
                    continue
                
                # Apply filters
                # Date range filter
                if filters.get("date_range"):
                    date_range = filters["date_range"]
                    if isinstance(date_range, tuple) and len(date_range) == 2:
                        start_date, end_date = date_range
                        try:
                            correction_dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                            correction_date = correction_dt.date()
                            if correction_date < start_date or correction_date > end_date:
                                continue
                        except Exception:
                            pass
                
                # User filter
                if filters.get("user"):
                    if user != filters["user"]:
                        continue
                
                # Roaster filter
                if filters.get("roaster"):
                    if roaster_id != filters["roaster"]:
                        continue
                
                # Coffee name filter
                if filters.get("coffee"):
                    coffee_name = coffee.get("name", "").lower()
                    if filters["coffee"].lower() not in coffee_name:
                        continue
                
                # Coffee ID filter (for related corrections) - apply before field loop
                if filters.get("coffee_id"):
                    if coffee.get("id") != filters["coffee_id"]:
                        continue
                
                # Field changed filter
                if filters.get("field_changed"):
                    field_list = filters["field_changed"]
                    if isinstance(field_list, list):
                        if not any(field in changes for field in field_list):
                            continue
                
                # Create one row per field changed in this correction
                for field_name, field_change in changes.items():
                    if not isinstance(field_change, dict):
                        continue
                    
                    old_value = field_change.get("old", "")
                    new_value = field_change.get("new", "")
                    
                    audit_entry = {
                        "coffee_id": coffee.get("id"),
                        "coffee_name": coffee.get("name", ""),
                        "roaster_id": roaster_id,
                        "roaster_name": roaster_name,
                        "timestamp": timestamp,
                        "user": user,
                        "field_changed": field_name,
                        "old_value": old_value,
                        "new_value": new_value,
                        "full_correction": correction,  # Store full correction object
                        "all_changes": changes,  # Store all changes in this correction
                    }
                    audit_entries.append(audit_entry)
        
        # Sort by timestamp (newest first)
        audit_entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return audit_entries
    except Exception as e:
        logger.error(f"Failed to fetch audit trail: {str(e)}", exc_info=True)
        st.error(f"Failed to fetch audit trail: {str(e)}")
        return []


def export_audit_trail_csv(audit_entries: List[Dict[str, Any]]) -> bytes:
    """Generate CSV from filtered audit entries.
    
    Args:
        audit_entries: List of audit trail entries.
    
    Returns:
        CSV content as bytes.
    """
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        "Timestamp",
        "User",
        "Roaster",
        "Coffee",
        "Field Changed",
        "Old Value",
        "New Value",
        "Full Correction JSON"
    ])
    
    # Write rows
    for entry in audit_entries:
        writer.writerow([
            entry.get("timestamp", ""),
            entry.get("user", ""),
            entry.get("roaster_name", ""),
            entry.get("coffee_name", ""),
            entry.get("field_changed", ""),
            str(entry.get("old_value", "")),
            str(entry.get("new_value", "")),
            json.dumps(entry.get("full_correction", {}))
        ])
    
    return output.getvalue().encode('utf-8')


def revert_correction(audit_entry: Dict[str, Any], username: str) -> bool:
    """Revert correction by restoring old value from audit entry.
    
    Args:
        audit_entry: Audit trail entry with coffee_id, field_changed, old_value, etc.
        username: Username performing the revert.
    
    Returns:
        True if successful, False otherwise.
    """
    try:
        coffee_id = audit_entry.get("coffee_id")
        roaster_id = audit_entry.get("roaster_id")
        field_changed = audit_entry.get("field_changed")
        old_value = audit_entry.get("old_value")
        
        if not coffee_id:
            st.error("Missing required information for revert: coffee_id is required")
            return False
        if not roaster_id:
            st.error("Missing required information for revert: roaster_id is required")
            return False
        if not field_changed:
            st.error("Missing required information for revert: field_changed is required")
            return False
        
        # Fetch current coffee record to get all current values
        client = get_client()
        coffee_response = client.table("coffees").select("*").eq("id", coffee_id).execute()
        
        if not coffee_response.data or len(coffee_response.data) == 0:
            st.error("Coffee record not found")
            return False
        
        current_coffee = coffee_response.data[0]
        
        # Build coffee_data dictionary with current values, updating only the reverted field
        coffee_data = {
            "p_roaster_id": roaster_id,
            "p_platform_product_id": current_coffee.get("platform_product_id", ""),
            "p_name": current_coffee.get("name", ""),
            "p_slug": current_coffee.get("slug", ""),
            "p_description_md": current_coffee.get("description_md", ""),
            "p_direct_buy_url": current_coffee.get("direct_buy_url", ""),
            "p_bean_species": current_coffee.get("bean_species", ""),
            "p_process": current_coffee.get("process", ""),
            "p_roast_level": current_coffee.get("roast_level", ""),
            "p_process_raw": current_coffee.get("process_raw", ""),
            "p_roast_level_raw": current_coffee.get("roast_level_raw", ""),
            "p_roast_style_raw": current_coffee.get("roast_style_raw", ""),
        }
        
        # Update the reverted field with old value
        # Map field names to RPC parameter names
        # Note: Only coffee-level fields can be reverted via rpc_upsert_coffee.
        # Variant-level fields (price, weight, grind, etc.) require separate RPC calls
        # and are not supported in this implementation.
        field_mapping = {
            "roast_level": "p_roast_level",
            "process": "p_process",
            "bean_species": "p_bean_species",
            "name": "p_name",
            "description": "p_description_md",
            "slug": "p_slug",
            "direct_buy_url": "p_direct_buy_url",
            "process_raw": "p_process_raw",
            "roast_level_raw": "p_roast_level_raw",
            "roast_style_raw": "p_roast_style_raw",
        }
        
        rpc_param = field_mapping.get(field_changed)
        if rpc_param:
            coffee_data[rpc_param] = old_value
        else:
            st.warning(
                f"Field '{field_changed}' cannot be reverted via this interface. "
                f"Only coffee-level fields are supported. Variant-level fields "
                f"(price, weight, grind, etc.) require separate handling."
            )
            return False
        
        # Call RPC function to update coffee
        updated_coffee_id = upsert_coffee(coffee_data)
        
        if not updated_coffee_id:
            st.error("Failed to revert correction: RPC call returned no coffee_id")
            return False
        
        # Add revert entry to audit trail
        notes_raw = current_coffee.get("notes_raw", {})
        if not isinstance(notes_raw, dict):
            notes_raw = {}
        
        manual_corrections = notes_raw.get("manual_corrections", [])
        if not isinstance(manual_corrections, list):
            manual_corrections = []
        
        # Create revert entry
        revert_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "user": username,
            "changes": {
                field_changed: {
                    "old": audit_entry.get("new_value"),  # Current value becomes old
                    "new": old_value  # Old value becomes new (reverted)
                }
            },
            "reverted_from": audit_entry.get("timestamp"),  # Track what was reverted
        }
        
        manual_corrections.append(revert_entry)
        notes_raw["manual_corrections"] = manual_corrections
        
        # Update notes_raw in database
        update_response = client.table("coffees").update({
            "notes_raw": notes_raw
        }).eq("id", coffee_id).execute()
        
        if not update_response.data:
            st.error("Failed to update audit trail")
            return False
        
        logger.info(
            f"Correction reverted successfully",
            extra={
                "coffee_id": coffee_id,
                "field_changed": field_changed,
                "user": username,
            }
        )
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to revert correction: {str(e)}", exc_info=True)
        st.error(f"Failed to revert correction: {str(e)}")
        return False


def render_audit_details(audit_entry: Dict[str, Any]) -> None:
    """Render expandable details for an audit entry.
    
    Args:
        audit_entry: Audit trail entry dictionary.
    """
    st.markdown("### Correction Details")
    
    # Full correction object (JSON formatted)
    st.markdown("**Full Correction Object:**")
    st.json(audit_entry.get("full_correction", {}))
    
    # All fields changed in this correction
    all_changes = audit_entry.get("all_changes", {})
    if len(all_changes) > 1:
        st.markdown("**All Fields Changed in This Correction:**")
        for field_name, field_change in all_changes.items():
            if isinstance(field_change, dict):
                old_val = field_change.get("old", "")
                new_val = field_change.get("new", "")
                st.write(f"- **{field_name}**: `{old_val}` → `{new_val}`")
    
    # Coffee ID and Variant IDs
    st.markdown("**Identifiers:**")
    st.write(f"- **Coffee ID**: `{audit_entry.get('coffee_id', 'N/A')}`")
    st.write(f"- **Roaster ID**: `{audit_entry.get('roaster_id', 'N/A')}`")
    
    # Related corrections link
    coffee_id = audit_entry.get("coffee_id")
    if coffee_id:
        st.markdown("**Related Corrections:**")
        if st.button("View All Corrections for This Coffee", key=f"related_{coffee_id}"):
            # Apply filter for this coffee
            st.session_state.audit_applied_filters["coffee_id"] = coffee_id
            st.session_state.audit_page = 1
            st.rerun()
    
    # Actions
    st.markdown("**Actions:**")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("View Coffee", key=f"view_coffee_{coffee_id}"):
            st.info("Navigate to roasters page to view coffee details")
    with col2:
        revert_key = f"revert_{coffee_id}_{audit_entry.get('field_changed')}_{audit_entry.get('timestamp', '')}"
        confirm_key = f"confirm_revert_{revert_key}"
        
        if st.button("Revert This Change", key=revert_key):
            if st.session_state.get(confirm_key, False):
                # Second click - perform revert
                username = st.text_input("Enter your username for audit trail:", key=f"username_{revert_key}")
                if username:
                    with st.spinner("Reverting correction..."):
                        success = revert_correction(audit_entry, username)
                        if success:
                            st.success("Correction reverted successfully")
                            st.session_state[confirm_key] = False
                            st.rerun()
                        else:
                            st.error("Failed to revert correction. See error above.")
                else:
                    st.warning("Please enter your username to proceed with revert")
            else:
                # First click - show confirmation
                st.session_state[confirm_key] = True
                st.warning("⚠️ Click 'Revert This Change' again to confirm. This will restore the old value.")


# Main page content
st.title("📋 Audit Trail")

# Add table styling CSS
st.markdown("""
<style>
.audit-table-header {
    background-color: #F5F5F5;
    font-weight: 600;
    padding: 12px 16px;
    border-radius: 4px;
}
.audit-table-row {
    padding: 12px 16px;
    transition: background-color 0.2s;
}
.audit-table-row:nth-child(even) {
    background-color: #FAFAFA;
}
.audit-table-row:hover {
    background-color: #E3F2FD;
}
</style>
""", unsafe_allow_html=True)

# Parse URL query parameters for filter persistence
query_params = st.query_params
if query_params:
    # Restore filters from URL
    if "date_start" in query_params and "date_end" in query_params:
        try:
            start_date = datetime.fromisoformat(query_params["date_start"]).date()
            end_date = datetime.fromisoformat(query_params["date_end"]).date()
            st.session_state.audit_filters["date_range"] = (start_date, end_date)
        except Exception:
            pass
    
    if "user" in query_params:
        st.session_state.audit_filters["user"] = query_params["user"]
    
    if "roaster" in query_params:
        st.session_state.audit_filters["roaster"] = query_params["roaster"]
    
    if "coffee" in query_params:
        st.session_state.audit_filters["coffee"] = query_params["coffee"]
    
    if "field_changed" in query_params:
        fields = query_params["field_changed"].split(",")
        st.session_state.audit_filters["field_changed"] = fields

# Fetch filter options
roasters_list = fetch_roasters_list()
users_list = extract_unique_users()
fields_list = extract_unique_fields()

# Prepare filter configurations
roaster_options = [{"label": "All Roasters", "value": ""}] + [
    {"label": r["name"], "value": r["id"]} for r in roasters_list
]

user_options = [{"label": "All Users", "value": ""}] + [
    {"label": user, "value": user} for user in users_list
]

field_options = [{"label": field, "value": field} for field in fields_list]

# Default date range: Last 30 days
default_date_end = datetime.now().date()
default_date_start = default_date_end - timedelta(days=30)
default_date_range = (default_date_start, default_date_end)

# Apply default date range if no filters exist
if not st.session_state.audit_filters.get("date_range") and not st.session_state.audit_applied_filters.get("date_range"):
    st.session_state.audit_filters["date_range"] = default_date_range
    st.session_state.audit_applied_filters["date_range"] = default_date_range

# Filter bar
filter_configs = [
    {
        "key": "date_range",
        "label": "Date Range",
        "type": "date",
        "defaultValue": st.session_state.audit_filters.get("date_range", default_date_range),
    },
    {
        "key": "user",
        "label": "User",
        "type": "searchable_select",
        "options": user_options,
        "defaultValue": st.session_state.audit_filters.get("user", ""),
    },
    {
        "key": "roaster",
        "label": "Roaster",
        "type": "searchable_select",
        "options": roaster_options,
        "defaultValue": st.session_state.audit_filters.get("roaster", ""),
    },
    {
        "key": "coffee",
        "label": "Coffee",
        "type": "search",
        "defaultValue": st.session_state.audit_filters.get("coffee", ""),
    },
    {
        "key": "field_changed",
        "label": "Field Changed",
        "type": "multiselect",
        "options": [{"label": f, "value": f} for f in field_options],
        "defaultValue": st.session_state.audit_filters.get("field_changed", []),
    },
]

def handle_filter_apply(filter_values: Dict[str, Any]) -> None:
    """Handle filter apply action."""
    st.session_state.audit_applied_filters = filter_values.copy()
    st.session_state.audit_page = 1  # Reset to first page
    
    # Update URL query parameters (Streamlit 1.28+)
    params = {}
    if filter_values.get("date_range") and isinstance(filter_values["date_range"], tuple):
        start_date, end_date = filter_values["date_range"]
        params["date_start"] = start_date.isoformat()
        params["date_end"] = end_date.isoformat()
    if filter_values.get("user"):
        params["user"] = filter_values["user"]
    if filter_values.get("roaster"):
        params["roaster"] = filter_values["roaster"]
    if filter_values.get("coffee"):
        params["coffee"] = filter_values["coffee"]
    if filter_values.get("field_changed"):
        params["field_changed"] = ",".join(filter_values["field_changed"])
    
    # Update URL query parameters if supported
    try:
        if hasattr(st, 'query_params') and hasattr(st.query_params, 'update'):
            # Streamlit 1.28+ supports query_params.update()
            st.query_params.update(**params)
        else:
            # Fallback: Store in session state for manual URL construction
            st.session_state.audit_url_params = params
    except Exception as e:
        logger.warning(f"Failed to update URL query parameters: {str(e)}")
        # Store in session state as fallback
        st.session_state.audit_url_params = params

def handle_filter_reset() -> None:
    """Handle filter reset action."""
    st.session_state.audit_applied_filters = {}
    st.session_state.audit_filters = {}
    st.session_state.audit_page = 1
    
    # Clear URL query parameters if supported
    try:
        if hasattr(st, 'query_params') and hasattr(st.query_params, 'clear'):
            st.query_params.clear()
    except Exception:
        pass

# Display filter bar
filter_values = FilterBar(
    filters=filter_configs,
    onApply=handle_filter_apply,
    onReset=handle_filter_reset,
)

# Count active filters
active_filter_count = sum(1 for v in st.session_state.audit_applied_filters.values() if v)
if active_filter_count > 0:
    st.caption(f"Active filters: {active_filter_count}")

# Fetch audit trail data with loading state
audit_entries_placeholder = st.empty()
with audit_entries_placeholder.container():
    render_skeleton_table(num_rows=5)

with st.spinner("Loading audit trail..."):
    audit_entries = fetch_audit_trail(st.session_state.audit_applied_filters)

# Clear skeleton
audit_entries_placeholder.empty()

# Grouping option
col_group1, col_group2 = st.columns([2, 1])
with col_group1:
    group_by_options = ["None", "User", "Field", "Roaster"]
    selected_group_by = st.selectbox(
        "Group by",
        options=group_by_options,
        index=group_by_options.index(st.session_state.audit_group_by),
        key="audit_group_by_select"
    )
    st.session_state.audit_group_by = selected_group_by

# Expand/Collapse All toggle for grouped view
if st.session_state.audit_group_by != "None" and audit_entries:
    with col_group2:
        st.markdown("<br>", unsafe_allow_html=True)  # Spacing
        col_expand, col_collapse = st.columns(2)
        with col_expand:
            if st.button("Expand All", key="expand_all_groups"):
                # Will be populated after grouping
                st.session_state.audit_expand_all = True
                st.rerun()
        with col_collapse:
            if st.button("Collapse All", key="collapse_all_groups"):
                st.session_state.audit_expanded_groups = set()
                st.session_state.audit_expand_all = False
                st.rerun()

# Export CSV button
if audit_entries:
    csv_data = export_audit_trail_csv(audit_entries)
    st.download_button(
        label="Export CSV",
        data=csv_data,
        file_name=f"audit_trail_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
        key="export_csv_button"
    )

# Display audit trail table
if not audit_entries:
    st.info("No audit entries found. Try adjusting your filters.")
    if active_filter_count > 0:
        if st.button("Clear Filters"):
            handle_filter_reset()
            st.rerun()
else:
    # Apply grouping if selected
    if st.session_state.audit_group_by != "None":
        # Group entries
        grouped_entries = {}
        for entry in audit_entries:
            if st.session_state.audit_group_by == "User":
                group_key = entry.get("user", "Unknown")
            elif st.session_state.audit_group_by == "Field":
                group_key = entry.get("field_changed", "Unknown")
            elif st.session_state.audit_group_by == "Roaster":
                group_key = entry.get("roaster_name", "Unknown")
            else:
                group_key = "Unknown"
            
            if group_key not in grouped_entries:
                grouped_entries[group_key] = []
            grouped_entries[group_key].append(entry)
        
        # Handle expand all
        if st.session_state.get("audit_expand_all", False):
            st.session_state.audit_expanded_groups = set(grouped_entries.keys())
            st.session_state.audit_expand_all = False
        
        # Pagination for grouped view (paginate groups, not individual entries)
        items_per_page = 50
        total_groups = len(grouped_entries)
        total_pages = (total_groups + items_per_page - 1) // items_per_page if total_groups > 0 else 1
        current_page = st.session_state.audit_page
        
        # Ensure page is within valid range
        if current_page > total_pages:
            current_page = 1
            st.session_state.audit_page = 1
        
        # Calculate pagination range for groups
        start_idx = (current_page - 1) * items_per_page
        end_idx = min(start_idx + items_per_page, total_groups)
        sorted_groups = sorted(grouped_entries.items())
        paginated_groups = sorted_groups[start_idx:end_idx]
        
        # Display pagination controls for grouped view
        if total_pages > 1:
            st.caption(f"Showing groups {start_idx + 1}-{min(end_idx, total_groups)} of {total_groups} groups")
            col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
            with col1:
                if st.button("◀ Previous", disabled=(current_page == 1), key="prev_page_audit_grouped"):
                    st.session_state.audit_page = max(1, current_page - 1)
                    st.rerun()
            with col2:
                page_num = st.number_input(
                    "Page",
                    min_value=1,
                    max_value=total_pages,
                    value=current_page,
                    key="page_input_audit_grouped",
                    label_visibility="collapsed",
                )
                if page_num != current_page:
                    st.session_state.audit_page = page_num
                    st.rerun()
            with col3:
                st.markdown(f"<div style='text-align: center; padding-top: 8px;'>{current_page} / {total_pages}</div>", unsafe_allow_html=True)
            with col4:
                if st.button("Next ▶", disabled=(current_page >= total_pages), key="next_page_audit_grouped"):
                    st.session_state.audit_page = min(total_pages, current_page + 1)
                    st.rerun()
        
        # Display grouped table
        for group_key, group_entries in paginated_groups:
            group_count = len(group_entries)
            is_expanded = group_key in st.session_state.audit_expanded_groups
            with st.expander(f"{group_key} ({group_count})", expanded=is_expanded):
                if not is_expanded and group_key not in st.session_state.audit_expanded_groups:
                    st.session_state.audit_expanded_groups.add(group_key)
                
                # Display table for this group
                st.markdown("### Audit Entries")
                
                # Table header with styling
                st.markdown('<div class="audit-table-header">', unsafe_allow_html=True)
                header_cols = st.columns([1.5, 1, 1.5, 1.5, 1, 2, 1])
                headers = ["Timestamp", "User", "Roaster", "Coffee", "Field Changed", "Old Value → New Value", "Actions"]
                for col, header in zip(header_cols, headers):
                    with col:
                        st.markdown(f"**{header}**")
                st.markdown('</div>', unsafe_allow_html=True)
                st.markdown("---")
                
                # Display rows with styling
                for idx, entry in enumerate(group_entries):
                    st.markdown('<div class="audit-table-row">', unsafe_allow_html=True)
                    row_cols = st.columns([1.5, 1, 1.5, 1.5, 1, 2, 1])
                    with row_cols[0]:
                        st.write(format_relative_time(entry.get("timestamp", "")))
                    with row_cols[1]:
                        st.write(entry.get("user", ""))
                    with row_cols[2]:
                        roaster_name = entry.get("roaster_name", "")
                        st.markdown(f'<a href="#" class="link">{roaster_name}</a>', unsafe_allow_html=True)
                    with row_cols[3]:
                        coffee_name = entry.get("coffee_name", "")
                        st.markdown(f'<a href="#" class="link">{coffee_name}</a>', unsafe_allow_html=True)
                    with row_cols[4]:
                        StatusBadge(entry.get("field_changed", ""), size="sm")
                    with row_cols[5]:
                        old_val = str(entry.get("old_value", ""))[:50]  # Truncate long values
                        new_val = str(entry.get("new_value", ""))[:50]
                        st.write(f"`{old_val}` → `{new_val}`")
                    with row_cols[6]:
                        ExpandableTableRow(
                            row_data=entry,
                            details_component=render_audit_details,
                            is_expanded=entry.get("id") in st.session_state.audit_expanded_rows
                        )
                    st.markdown('</div>', unsafe_allow_html=True)
                    st.markdown("---")
    else:
        # Display ungrouped table
        st.markdown("### Audit Trail Entries")
        
        # Pagination
        items_per_page = 50
        total_items = len(audit_entries)
        total_pages = (total_items + items_per_page - 1) // items_per_page if total_items > 0 else 1
        current_page = st.session_state.audit_page
        
        # Ensure page is within valid range
        if current_page > total_pages:
            current_page = 1
            st.session_state.audit_page = 1
        
        # Calculate pagination range
        start_idx = (current_page - 1) * items_per_page
        end_idx = min(start_idx + items_per_page, total_items)
        paginated_entries = audit_entries[start_idx:end_idx]
        
        # Display pagination controls
        if total_pages > 1:
            col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
            with col1:
                if st.button("◀ Previous", disabled=(current_page == 1), key="prev_page_audit"):
                    st.session_state.audit_page = max(1, current_page - 1)
                    st.rerun()
            with col2:
                page_num = st.number_input(
                    "Page",
                    min_value=1,
                    max_value=total_pages,
                    value=current_page,
                    key="page_input_audit",
                    label_visibility="collapsed",
                )
                if page_num != current_page:
                    st.session_state.audit_page = page_num
                    st.rerun()
            with col3:
                st.markdown(f"<div style='text-align: center; padding-top: 8px;'>{current_page} / {total_pages}</div>", unsafe_allow_html=True)
            with col4:
                if st.button("Next ▶", disabled=(current_page >= total_pages), key="next_page_audit"):
                    st.session_state.audit_page = min(total_pages, current_page + 1)
                    st.rerun()
            st.caption(f"Showing {start_idx + 1}-{min(end_idx, total_items)} of {total_items} entries")
        
        # Table header with styling
        st.markdown('<div class="audit-table-header">', unsafe_allow_html=True)
        header_cols = st.columns([1.5, 1, 1.5, 1.5, 1, 2, 1])
        headers = ["Timestamp", "User", "Roaster", "Coffee", "Field Changed", "Old Value → New Value", "Actions"]
        for col, header in zip(header_cols, headers):
            with col:
                # Make timestamp header clickable for sorting
                if header == "Timestamp":
                    sort_icon = " ▼" if (st.session_state.audit_sort_column == "timestamp" and st.session_state.audit_sort_desc) else " ▲"
                    if st.button(f"**{header}**{sort_icon}", key="sort_timestamp_audit", use_container_width=True):
                        st.session_state.audit_sort_column = "timestamp"
                        st.session_state.audit_sort_desc = not st.session_state.audit_sort_desc
                        st.rerun()
                else:
                    st.markdown(f"**{header}**")
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown("---")
        
        # Display rows with styling
        for idx, entry in enumerate(paginated_entries):
            st.markdown('<div class="audit-table-row">', unsafe_allow_html=True)
            row_cols = st.columns([1.5, 1, 1.5, 1.5, 1, 2, 1])
            with row_cols[0]:
                st.write(format_relative_time(entry.get("timestamp", "")))
            with row_cols[1]:
                st.write(entry.get("user", ""))
            with row_cols[2]:
                roaster_name = entry.get("roaster_name", "")
                st.markdown(f'<a href="#" class="link">{roaster_name}</a>', unsafe_allow_html=True)
            with row_cols[3]:
                coffee_name = entry.get("coffee_name", "")
                st.markdown(f'<a href="#" class="link">{coffee_name}</a>', unsafe_allow_html=True)
            with row_cols[4]:
                StatusBadge(entry.get("field_changed", ""), size="sm")
            with row_cols[5]:
                old_val = str(entry.get("old_value", ""))[:50]  # Truncate long values
                new_val = str(entry.get("new_value", ""))[:50]
                st.write(f"`{old_val}` → `{new_val}`")
            with row_cols[6]:
                ExpandableTableRow(
                    row_data=entry,
                    details_component=render_audit_details,
                    is_expanded=entry.get("id") in st.session_state.audit_expanded_rows
                )
            st.markdown('</div>', unsafe_allow_html=True)
            st.markdown("---")

