"""Warnings page - Review data quality warnings and extraction confidence.

This page displays:
- Warning log table with filters
- Data quality summary
- Expandable warning details
- Action buttons (Accept, Correct, Flag)
"""

import sys
from pathlib import Path

# Add project root to Python path so we can import from src
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import json
import streamlit as st
from datetime import datetime, timedelta, date as date_type
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd
from urllib.parse import urlencode, parse_qs

from src.database.supabase_client import get_client
from src.utils.logging import get_logger
from src.utils.errors import DatabaseError
from dashboard.components.filter_bar import FilterBar
from dashboard.components.status_badge import StatusBadge
from dashboard.components.metrics import MetricCard
from dashboard.components.tables import ExpandableTableRow, render_skeleton_table

# Initialize logger
logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Warnings - ICB Dashboard",
    page_icon="⚠️",
    layout="wide",
)

# Initialize session state for filters and pagination
if "warnings_filters" not in st.session_state:
    st.session_state.warnings_filters = {}
if "warnings_page" not in st.session_state:
    st.session_state.warnings_page = 1
if "warnings_sort_column" not in st.session_state:
    st.session_state.warnings_sort_column = "created_at"
if "warnings_sort_desc" not in st.session_state:
    st.session_state.warnings_sort_desc = True
if "warnings_applied_filters" not in st.session_state:
    st.session_state.warnings_applied_filters = {}
if "warnings_expanded_rows" not in st.session_state:
    st.session_state.warnings_expanded_rows = set()
if "warnings_show_summary" not in st.session_state:
    st.session_state.warnings_show_summary = False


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


def normalize_date_to_datetime(date_value: Any) -> Optional[datetime]:
    """Normalize date or datetime object to datetime.
    
    Args:
        date_value: Date, datetime, or None value.
    
    Returns:
        Datetime object (start of day if date) or None.
    """
    if date_value is None:
        return None
    
    if isinstance(date_value, datetime):
        return date_value
    
    if isinstance(date_value, str):
        try:
            # Try parsing as ISO format
            return datetime.fromisoformat(date_value.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return None
    
    # Handle date objects
    if isinstance(date_value, date_type):
        return datetime.combine(date_value, datetime.min.time())
    
    return None


@st.cache_data(ttl=60)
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
def fetch_coffees_list() -> Dict[str, str]:
    """Fetch mapping of coffee IDs to coffee names.
    
    Returns:
        Dictionary mapping coffee_id to coffee name.
    """
    try:
        client = get_client()
        response = client.table("coffees").select("id, name").execute()
        if response.data:
            return {coffee["id"]: coffee["name"] for coffee in response.data}
        return {}
    except Exception as e:
        logger.error(f"Failed to fetch coffees list: {str(e)}", exc_info=True)
        return {}


def parse_validation_warnings(validation_warnings: Any) -> List[Dict[str, Any]]:
    """Parse validation_warnings JSON field to extract structured warning data.
    
    Args:
        validation_warnings: JSON field from scrape_artifacts table (can be dict, list, or string).
    
    Returns:
        List of warning dictionaries with structured data.
    """
    if not validation_warnings:
        return []
    
    # Handle string JSON
    if isinstance(validation_warnings, str):
        try:
            validation_warnings = json.loads(validation_warnings)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse validation_warnings JSON: {validation_warnings}")
            return []
    
    # Handle single warning object
    if isinstance(validation_warnings, dict):
        validation_warnings = [validation_warnings]
    
    # Handle list of warnings
    if isinstance(validation_warnings, list):
        warnings = []
        for warning in validation_warnings:
            if isinstance(warning, dict):
                warnings.append({
                    "warning_type": warning.get("warning_type", "Unknown"),
                    "message": warning.get("message", "Unknown warning"),
                    "confidence": warning.get("confidence", 0.0),
                    "field": warning.get("field", ""),
                    "extracted_value": warning.get("extracted_value", ""),
                    "product_id": warning.get("product_id"),
                    "run_id": warning.get("run_id"),
                    "timestamp": warning.get("timestamp", ""),
                })
        return warnings
    
    return []


def format_warning_message(message: str) -> str:
    """Convert technical warning to human-readable message.
    
    Args:
        message: Raw warning message.
    
    Returns:
        Human-readable warning message.
    """
    # Common warning patterns to human-readable messages
    patterns = {
        "low_confidence": "Low confidence extraction",
        "missing_field": "Missing required field",
        "validation": "Validation warning",
        "extraction_issue": "Extraction issue",
        "confidence": "Confidence score below threshold",
    }
    
    message_lower = message.lower()
    for pattern, readable in patterns.items():
        if pattern in message_lower:
            return readable
    
    # If no pattern matches, return first 100 chars of message
    return message[:100] if len(message) > 100 else message


def format_warning_type(warning_type: str) -> str:
    """Format warning type for display.
    
    Args:
        warning_type: Technical warning type.
    
    Returns:
        Display name for warning type.
    """
    type_map = {
        "Low Confidence": "Low Confidence",
        "Missing Field": "Missing Field",
        "Validation": "Validation",
        "Extraction Issue": "Extraction Issue",
        "low_confidence": "Low Confidence",
        "missing_field": "Missing Field",
        "validation": "Validation",
        "extraction_issue": "Extraction Issue",
    }
    return type_map.get(warning_type, warning_type)


def get_warning_type_color(warning_type: str) -> str:
    """Get color for warning type badge.
    
    Args:
        warning_type: Warning type.
    
    Returns:
        Color hex code (amber for warnings).
    """
    # All warnings use amber color scheme (distinct from red for errors)
    return "#FB8C00"  # Amber


def get_confidence_color(confidence: float) -> str:
    """Get color for confidence score based on threshold.
    
    Args:
        confidence: Confidence score (0.0-1.0).
    
    Returns:
        Color hex code (red < 0.7, amber 0.7-0.9, green > 0.9).
    """
    if confidence < 0.7:
        return "#E53935"  # Red
    elif confidence < 0.9:
        return "#FB8C00"  # Amber
    else:
        return "#43A047"  # Green


def get_confidence_badge_type(confidence: float) -> str:
    """Get badge type for confidence score.
    
    Args:
        confidence: Confidence score (0.0-1.0).
    
    Returns:
        Badge type ('error', 'warning', 'success').
    """
    if confidence < 0.7:
        return "error"
    elif confidence < 0.9:
        return "warning"
    else:
        return "success"


@st.cache_data(ttl=300)
def fetch_warnings(
    date_start: Optional[datetime] = None,
    date_end: Optional[datetime] = None,
    warning_types: Optional[List[str]] = None,
    roaster_ids: Optional[List[str]] = None,
    confidence_threshold: float = 0.0,
    show_accepted: bool = False,
    show_flagged: bool = True,
    sort_column: str = "created_at",
    sort_desc: bool = True,
    limit: int = 1000,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Fetch warnings from Supabase with filtering and sorting.
    
    Args:
        date_start: Start date for filtering.
        date_end: End date for filtering.
        warning_types: List of warning types to filter by.
        roaster_ids: List of roaster IDs to filter by.
        confidence_threshold: Minimum confidence score (0.0-1.0).
        show_accepted: Whether to include accepted warnings.
        show_flagged: Whether to include flagged warnings.
        sort_column: Column to sort by.
        sort_desc: Sort descending if True.
        limit: Maximum number of warnings to fetch.
        offset: Offset for pagination.
    
    Returns:
        Tuple of (list of warnings, total count).
    """
    try:
        client = get_client()
        
        # Query scrape_artifacts table with joins
        # Fetch all artifacts with validation_status='warning' OR validation_warnings IS NOT NULL
        query1 = client.table("scrape_artifacts").select(
            "*, scrape_runs(*, product_sources(roasters(*)))",
            count="exact"
        ).eq("validation_status", "warning")
        
        query2 = client.table("scrape_artifacts").select(
            "*, scrape_runs(*, product_sources(roasters(*)))",
            count="exact"
        ).not_.is_("validation_warnings", "null")
        
        # Execute both queries and merge results
        response1 = query1.execute()
        response2 = query2.execute()
        
        # Combine results and remove duplicates
        artifacts_dict = {}
        for artifact in response1.data:
            artifacts_dict[artifact["id"]] = artifact
        for artifact in response2.data:
            if artifact["id"] not in artifacts_dict:
                artifacts_dict[artifact["id"]] = artifact
        
        # Convert back to list
        all_artifacts = list(artifacts_dict.values())
        
        # Filter out accepted warnings if not showing accepted
        if not show_accepted:
            # Check if artifact has valid status (accepted warnings are marked as 'valid')
            all_artifacts = [a for a in all_artifacts if a.get("validation_status") != "valid"]
        
        # Apply date filters in Python (after fetching)
        if date_start:
            all_artifacts = [a for a in all_artifacts if a.get("created_at") and datetime.fromisoformat(a["created_at"].replace("Z", "+00:00")) >= date_start]
        if date_end:
            end_date = date_end + timedelta(days=1)
            all_artifacts = [a for a in all_artifacts if a.get("created_at") and datetime.fromisoformat(a["created_at"].replace("Z", "+00:00")) < end_date]
        
        # Sort artifacts
        if sort_column == "created_at":
            all_artifacts.sort(key=lambda x: x.get("created_at", ""), reverse=sort_desc)
        
        # Apply limit and offset
        paginated_artifacts = all_artifacts[offset:offset + limit]
        
        # Get coffee names mapping
        coffees_map = fetch_coffees_list()
        
        warnings = []
        for artifact in paginated_artifacts:
            # Extract roaster name from nested structure
            roaster_name = "Unknown"
            roaster_id = None
            if artifact.get("scrape_runs") and isinstance(artifact["scrape_runs"], dict):
                run_data = artifact["scrape_runs"]
                if run_data.get("product_sources") and isinstance(run_data["product_sources"], list) and len(run_data["product_sources"]) > 0:
                    roaster_data = run_data["product_sources"][0].get("roasters")
                    if roaster_data and isinstance(roaster_data, list) and len(roaster_data) > 0:
                        roaster_name = roaster_data[0].get("name", "Unknown")
                        roaster_id = roaster_data[0].get("id")
            
            # Parse validation_warnings JSON field
            validation_warnings = artifact.get("validation_warnings")
            parsed_warnings = parse_validation_warnings(validation_warnings)
            
            # If no parsed warnings but validation_status is warning, create a default warning
            if not parsed_warnings and artifact.get("validation_status") == "warning":
                parsed_warnings = [{
                    "warning_type": "Validation",
                    "message": "Validation warning",
                    "confidence": 0.0,
                    "field": "",
                    "extracted_value": "",
                    "timestamp": artifact.get("created_at", ""),
                    "run_id": artifact.get("scrape_run_id"),
                    "product_id": artifact.get("product_id"),
                }]
            
            # Create warning record for each parsed warning
            for warning in parsed_warnings:
                warning_type = format_warning_type(warning.get("warning_type", "Unknown"))
                confidence = float(warning.get("confidence", 0.0))
                
                # Apply filters
                if warning_types and warning_type not in warning_types:
                    continue
                if roaster_ids and roaster_id not in roaster_ids:
                    continue
                if confidence < confidence_threshold:
                    continue
                
                # Get product name
                product_id = warning.get("product_id") or artifact.get("product_id")
                product_name = coffees_map.get(str(product_id), "Unknown Product") if product_id else "Unknown Product"
                
                warnings.append({
                    "id": f"{artifact['id']}_{warning.get('field', 'default')}",
                    "artifact_id": artifact["id"],
                    "run_id": warning.get("run_id") or artifact.get("scrape_run_id"),
                    "product_id": product_id,
                    "product_name": product_name,
                    "roaster_id": roaster_id,
                    "roaster": roaster_name,
                    "warning_type": warning_type,
                    "message": format_warning_message(warning.get("message", "Unknown warning")),
                    "full_message": warning.get("message", "Unknown warning"),
                    "confidence": confidence,
                    "field": warning.get("field", ""),
                    "extracted_value": warning.get("extracted_value", ""),
                    "timestamp": warning.get("timestamp") or artifact.get("created_at", ""),
                    "created_at": artifact.get("created_at", ""),
                    "validation_status": artifact.get("validation_status", "warning"),
                })
        
        # Sort warnings by sort_column
        if sort_column == "created_at":
            warnings.sort(key=lambda x: x.get("created_at", ""), reverse=sort_desc)
        elif sort_column == "roaster":
            warnings.sort(key=lambda x: x.get("roaster", ""), reverse=sort_desc)
        elif sort_column == "warning_type":
            warnings.sort(key=lambda x: x.get("warning_type", ""), reverse=sort_desc)
        elif sort_column == "confidence":
            warnings.sort(key=lambda x: x.get("confidence", 0.0), reverse=sort_desc)
        
        total_count = len(warnings)  # Approximate count
        
        return warnings, total_count
    except Exception as e:
        logger.error(f"Failed to fetch warnings: {str(e)}", exc_info=True)
        return [], 0


def aggregate_warning_metrics(warnings: List[Dict[str, Any]]) -> Dict[str, int]:
    """Aggregate warnings by type for summary metrics.
    
    Args:
        warnings: List of warning dictionaries.
    
    Returns:
        Dictionary with counts by warning type.
    """
    metrics = {
        "Low Confidence": 0,
        "Missing Field": 0,
        "Extraction Issue": 0,
        "Validation": 0,
    }
    
    for warning in warnings:
        warning_type = warning.get("warning_type", "Unknown")
        if warning_type in metrics:
            metrics[warning_type] += 1
        elif "confidence" in warning_type.lower() or "low" in warning_type.lower():
            metrics["Low Confidence"] += 1
        elif "missing" in warning_type.lower() or "field" in warning_type.lower():
            metrics["Missing Field"] += 1
        elif "extraction" in warning_type.lower():
            metrics["Extraction Issue"] += 1
        else:
            metrics["Validation"] += 1
    
    return metrics


def mark_warning_accepted(artifact_id: str) -> bool:
    """Mark a warning as accepted in the database.
    
    Args:
        artifact_id: Artifact ID to mark as accepted.
    
    Returns:
        True if successful, False otherwise.
    """
    try:
        client = get_client()
        # Update validation_status to 'valid' (aligned with database documentation)
        response = client.table("scrape_artifacts").update({
            "validation_status": "valid"
        }).eq("id", artifact_id).execute()
        
        return True
    except Exception as e:
        logger.error(f"Failed to mark warning as accepted: {str(e)}", exc_info=True)
        return False


def mark_warning_flagged(artifact_id: str) -> bool:
    """Mark a warning for review in the database.
    
    Args:
        artifact_id: Artifact ID to mark for review.
    
    Returns:
        True if successful, False otherwise.
    """
    try:
        client = get_client()
        # Update validation_status to 'pending_review'
        response = client.table("scrape_artifacts").update({
            "validation_status": "pending_review"
        }).eq("id", artifact_id).execute()
        
        return True
    except Exception as e:
        logger.error(f"Failed to mark warning for review: {str(e)}", exc_info=True)
        return False


def render_warning_details(warning_data: Dict[str, Any]) -> None:
    """Render expandable warning details.
    
    Args:
        warning_data: Warning data dictionary.
    """
    st.markdown('<div class="expandable-details-container">', unsafe_allow_html=True)
    
    # Warning type and description
    st.write("**Warning Type:**")
    StatusBadge(warning_data.get("warning_type", "Unknown"), type="warning", size="md")
    
    st.write("**Description:**")
    st.write(warning_data.get("full_message", warning_data.get("message", "Unknown warning")))
    
    # Affected product
    st.write("**Affected Product:**")
    if warning_data.get("product_id"):
        st.write(f"{warning_data.get('product_name', 'Unknown Product')} (ID: {str(warning_data['product_id'])[:8]}...)")
    else:
        st.write("Unknown Product")
    
    # Confidence score
    st.write("**Confidence Score:**")
    confidence = warning_data.get("confidence", 0.0)
    confidence_badge_type = get_confidence_badge_type(confidence)
    StatusBadge(f"{confidence:.2f}", type=confidence_badge_type, size="md")
    
    # Field(s) affected
    if warning_data.get("field"):
        st.write("**Field(s) Affected:**")
        st.write(warning_data.get("field"))
    
    # Extracted value
    if warning_data.get("extracted_value"):
        st.write("**Extracted Value:**")
        st.write(warning_data.get("extracted_value"))
    
    # Source data reference
    st.write("**Source Data Reference:**")
    st.write(f"Artifact ID: {str(warning_data.get('artifact_id', ''))[:8]}...")
    
    # Run ID
    if warning_data.get("run_id"):
        st.write("**Run ID:**")
        st.write(f"{str(warning_data['run_id'])[:8]}...")
    
    # Actions
    st.write("**Actions:**")
    action_cols = st.columns(4)
    
    # View Product button
    with action_cols[0]:
        if warning_data.get("product_id"):
            if st.button("View Product", key=f"view_product_{warning_data['id']}", use_container_width=True):
                st.info("Product page coming soon")
    
    # Accept button
    with action_cols[1]:
        accept_key = f"accept_{warning_data['id']}"
        if st.button("✅ Accept", key=accept_key, use_container_width=True):
            try:
                with st.spinner("Marking as accepted..."):
                    if mark_warning_accepted(warning_data["artifact_id"]):
                        st.success("✅ Warning marked as accepted!")
                        st.rerun()
                    else:
                        st.error("❌ Failed to mark warning as accepted")
            except Exception as e:
                st.error(f"❌ Failed to mark warning as accepted: {str(e)}")
                logger.error(f"Accept warning failed: {str(e)}", exc_info=True)
    
    # Correct button (opens edit form modal - Story 6.6)
    with action_cols[2]:
        correct_key = f"correct_{warning_data['id']}"
        if st.button("✏️ Correct", key=correct_key, use_container_width=True):
            st.info("Edit form modal coming in Story 6.6")
    
    # Flag for Review button
    with action_cols[3]:
        flag_key = f"flag_{warning_data['id']}"
        if st.button("🚩 Flag for Review", key=flag_key, use_container_width=True):
            try:
                with st.spinner("Flagging for review..."):
                    if mark_warning_flagged(warning_data["artifact_id"]):
                        st.success("✅ Warning flagged for review!")
                        st.rerun()
                    else:
                        st.error("❌ Failed to flag warning for review")
            except Exception as e:
                st.error(f"❌ Failed to flag warning for review: {str(e)}")
                logger.error(f"Flag warning failed: {str(e)}", exc_info=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_pagination_controls(total_pages: int, current_page: int, page_key: str = "warnings_page_input") -> None:
    """Render pagination controls.
    
    Args:
        total_pages: Total number of pages.
        current_page: Current page number.
        page_key: Unique key for the page input widget.
    """
    if total_pages > 1:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            page_num = st.number_input(
                "Page",
                min_value=1,
                max_value=total_pages,
                value=current_page,
                key=page_key,
            )
            if page_num != current_page:
                st.session_state.warnings_page = page_num
                st.rerun()


def render_warning_row(warning: Dict[str, Any]) -> None:
    """Render a single warning row in the table.
    
    Args:
        warning: Warning data dictionary.
    """
    row_cols = st.columns([1, 1, 1, 2, 1])
    
    with row_cols[0]:
        st.write(format_relative_time(warning["created_at"]))
    
    with row_cols[1]:
        if warning.get("roaster_id"):
            if st.button(warning["roaster"], key=f"roaster_{warning['id']}", use_container_width=True):
                st.switch_page("pages/roasters.py")
        else:
            st.write(warning["roaster"])
    
    with row_cols[2]:
        warning_type = warning["warning_type"]
        StatusBadge(warning_type, type="warning", size="sm")
    
    with row_cols[3]:
        product_name = warning.get("product_name", "Unknown Product")
        if len(product_name) > 50:
            product_name = product_name[:50] + "..."
        if warning.get("product_id"):
            if st.button(product_name, key=f"product_{warning['id']}", use_container_width=True):
                st.info("Product page coming soon")
        else:
            st.write(product_name)
    
    with row_cols[4]:
        confidence = warning.get("confidence", 0.0)
        confidence_badge_type = get_confidence_badge_type(confidence)
        StatusBadge(f"{confidence:.2f}", type=confidence_badge_type, size="sm")
    
    # Expandable details
    row_id = warning["id"]
    is_expanded = row_id in st.session_state.warnings_expanded_rows
    
    # Add expand/collapse button
    st.markdown("---")
    col1, col2 = st.columns([5, 1])
    with col2:
        chevron = "▼" if is_expanded else "▶"
        if st.button(f"{chevron} Details", key=f"toggle_{row_id}", use_container_width=True):
            if is_expanded:
                st.session_state.warnings_expanded_rows.discard(row_id)
            else:
                st.session_state.warnings_expanded_rows.add(row_id)
            st.rerun()
    
    # Display expanded details if row is expanded
    if row_id in st.session_state.warnings_expanded_rows:
        render_warning_details(warning)
        st.markdown("---")


def update_url_params(filters: Dict[str, Any]) -> None:
    """Update URL query parameters with current filters.
    
    Args:
        filters: Dictionary of filter values.
    """
    try:
        # Build query string
        params = {}
        if filters.get("date_start"):
            params["date_start"] = filters["date_start"].isoformat()
        if filters.get("date_end"):
            params["date_end"] = filters["date_end"].isoformat()
        if filters.get("warning_type"):
            params["warning_type"] = ",".join(filters["warning_type"])
        if filters.get("roaster"):
            params["roaster"] = filters["roaster"]
        if filters.get("confidence_threshold") is not None:
            params["confidence_threshold"] = str(filters["confidence_threshold"])
        if filters.get("show_accepted"):
            params["show_accepted"] = str(filters["show_accepted"]).lower()
        if filters.get("show_flagged"):
            params["show_flagged"] = str(filters["show_flagged"]).lower()
        
        # Update URL query parameters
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
        
        if "date_start" in query_params:
            try:
                filters["date_start"] = datetime.fromisoformat(query_params["date_start"])
            except (ValueError, TypeError) as e:
                logger.warning(f"Failed to parse date_start from URL: {str(e)}")
        
        if "date_end" in query_params:
            try:
                filters["date_end"] = datetime.fromisoformat(query_params["date_end"])
            except (ValueError, TypeError) as e:
                logger.warning(f"Failed to parse date_end from URL: {str(e)}")
        
        if "warning_type" in query_params:
            filters["warning_type"] = query_params["warning_type"].split(",")
        
        if "roaster" in query_params:
            filters["roaster"] = query_params["roaster"]
        
        if "confidence_threshold" in query_params:
            try:
                filters["confidence_threshold"] = float(query_params["confidence_threshold"])
            except (ValueError, TypeError):
                pass
        
        if "show_accepted" in query_params:
            filters["show_accepted"] = query_params["show_accepted"].lower() == "true"
        
        if "show_flagged" in query_params:
            filters["show_flagged"] = query_params["show_flagged"].lower() == "true"
        
    except Exception as e:
        logger.error(f"Failed to load URL params: {str(e)}", exc_info=True)
    
    return filters


# Main page content
st.title("⚠️ Warnings")

st.markdown("Review data quality warnings and extraction confidence issues.")

# Load URL parameters on first load
if "warnings_url_loaded" not in st.session_state:
    url_filters = load_url_params()
    if url_filters:
        st.session_state.warnings_filters.update(url_filters)
        st.session_state.warnings_applied_filters = st.session_state.warnings_filters.copy()
    st.session_state.warnings_url_loaded = True

# Fetch roasters list for filter
roasters_list = fetch_roasters_list()
roaster_options = [{"label": "All", "value": "all"}] + [
    {"label": roaster["name"], "value": roaster["id"]} for roaster in roasters_list
]

# Default date range: Last 7 days
default_date_end = datetime.now().date()
default_date_start = (datetime.now() - timedelta(days=7)).date()

# Get applied filters from session state
applied_filters = st.session_state.warnings_applied_filters

# Data quality summary (collapsible, hidden by default)
st.markdown("### Data Quality Summary")
summary_col1, summary_col2 = st.columns([1, 4])
with summary_col1:
    if st.button("Show Summary" if not st.session_state.warnings_show_summary else "Hide Summary", key="toggle_summary"):
        st.session_state.warnings_show_summary = not st.session_state.warnings_show_summary
        st.rerun()

if st.session_state.warnings_show_summary:
    # Fetch warnings for summary (without pagination)
    # Normalize date objects to datetime
    summary_date_start = normalize_date_to_datetime(applied_filters.get("date_start"))
    summary_date_end = normalize_date_to_datetime(applied_filters.get("date_end"))
    
    summary_warnings, _ = fetch_warnings(
        date_start=summary_date_start,
        date_end=summary_date_end,
        warning_types=applied_filters.get("warning_type"),
        roaster_ids=None,  # Get all for summary
        confidence_threshold=applied_filters.get("confidence_threshold", 0.0),
        show_accepted=applied_filters.get("show_accepted", False),
        show_flagged=applied_filters.get("show_flagged", True),
        limit=10000,  # Large limit for summary
        offset=0,
    )
    
    # Aggregate metrics
    metrics = aggregate_warning_metrics(summary_warnings)
    
    # Display metric cards
    metric_cols = st.columns(4)
    with metric_cols[0]:
        MetricCard(metrics["Low Confidence"], "Low Confidence", color="warning")
    with metric_cols[1]:
        MetricCard(metrics["Missing Field"], "Missing Fields", color="warning")
    with metric_cols[2]:
        MetricCard(metrics["Extraction Issue"], "Extraction Issues", color="warning")
    with metric_cols[3]:
        MetricCard(metrics["Validation"], "Validation Warnings", color="warning")

# Filter bar configuration
filter_configs = [
    {
        "key": "warning_type",
        "label": "Warning Type",
        "type": "multiselect",
        "options": [
            {"label": "Low Confidence", "value": "Low Confidence"},
            {"label": "Missing Field", "value": "Missing Field"},
            {"label": "Validation", "value": "Validation"},
            {"label": "Extraction Issue", "value": "Extraction Issue"},
        ],
        "defaultValue": applied_filters.get("warning_type", []),
    },
    {
        "key": "date_range",
        "label": "Date Range",
        "type": "date",
        "defaultValue": (
            applied_filters.get("date_start", default_date_start),
            applied_filters.get("date_end", default_date_end),
        ) if applied_filters.get("date_start") else (default_date_start, default_date_end),
    },
    {
        "key": "roaster",
        "label": "Roaster",
        "type": "searchable_select",
        "options": roaster_options,
        "defaultValue": applied_filters.get("roaster", "all"),
    },
    {
        "key": "confidence_threshold",
        "label": "Confidence Threshold",
        "type": "slider",
        "min": 0.0,
        "max": 1.0,
        "step": 0.1,
        "defaultValue": applied_filters.get("confidence_threshold", 0.0),
    },
    {
        "key": "show_accepted",
        "label": "Show Accepted",
        "type": "checkbox",
        "defaultValue": applied_filters.get("show_accepted", False),
    },
    {
        "key": "show_flagged",
        "label": "Show Flagged",
        "type": "checkbox",
        "defaultValue": applied_filters.get("show_flagged", True),
    },
]

# Filter bar with Apply/Reset buttons
def handle_filter_apply(filter_values: Dict[str, Any]) -> None:
    """Handle filter apply action."""
    # Extract date range
    date_range = filter_values.get("date_range")
    if date_range and isinstance(date_range, tuple) and len(date_range) == 2:
        st.session_state.warnings_filters["date_start"] = date_range[0]
        st.session_state.warnings_filters["date_end"] = date_range[1]
    elif date_range:
        # Single date selected
        st.session_state.warnings_filters["date_start"] = date_range
        st.session_state.warnings_filters["date_end"] = date_range
    
    # Extract warning type
    warning_type_labels = filter_values.get("warning_type", [])
    st.session_state.warnings_filters["warning_type"] = warning_type_labels
    
    # Extract roaster selection
    roaster_value = filter_values.get("roaster", "all")
    if roaster_value == "all":
        st.session_state.warnings_filters["roaster"] = ""
    else:
        st.session_state.warnings_filters["roaster"] = roaster_value
    
    # Extract confidence threshold
    confidence_threshold = filter_values.get("confidence_threshold", 0.0)
    st.session_state.warnings_filters["confidence_threshold"] = confidence_threshold
    
    # Extract show accepted
    show_accepted = filter_values.get("show_accepted", False)
    st.session_state.warnings_filters["show_accepted"] = show_accepted
    
    # Extract show flagged
    show_flagged = filter_values.get("show_flagged", True)
    st.session_state.warnings_filters["show_flagged"] = show_flagged
    
    # Reset to first page when filters change
    st.session_state.warnings_page = 1
    
    # Update applied filters
    st.session_state.warnings_applied_filters = st.session_state.warnings_filters.copy()
    
    # Update URL
    update_url_params(st.session_state.warnings_applied_filters)


def handle_filter_reset() -> None:
    """Handle filter reset action."""
    st.session_state.warnings_filters = {}
    st.session_state.warnings_applied_filters = {}
    st.session_state.warnings_page = 1
    update_url_params({})
    st.rerun()


# Display filter bar
filter_values = FilterBar(filter_configs, onApply=handle_filter_apply, onReset=handle_filter_reset)

# Calculate active filter count
active_filter_count = 0
if applied_filters.get("warning_type"):
    active_filter_count += len(applied_filters["warning_type"])
if applied_filters.get("date_start") or applied_filters.get("date_end"):
    active_filter_count += 1
if applied_filters.get("roaster"):
    active_filter_count += 1
if applied_filters.get("confidence_threshold", 0.0) > 0.0:
    active_filter_count += 1
if applied_filters.get("show_accepted"):
    active_filter_count += 1
if not applied_filters.get("show_flagged", True):
    active_filter_count += 1

# Display active filter count badge
if active_filter_count > 0:
    st.info(f"🔍 {active_filter_count} active filter(s)")

# Export button (top right)
col1, col2 = st.columns([1, 4])
with col1:
    if st.button("📥 Export CSV", key="export_csv", use_container_width=True):
        st.session_state.warnings_export_requested = True

# Fetch warnings with applied filters
# Normalize date objects to datetime
date_start = normalize_date_to_datetime(applied_filters.get("date_start"))
date_end = normalize_date_to_datetime(applied_filters.get("date_end"))
warning_types = applied_filters.get("warning_type", [])
confidence_threshold = applied_filters.get("confidence_threshold", 0.0)

# Convert roaster filter to roaster IDs
roaster_filter = applied_filters.get("roaster", "")
roaster_ids = None
if roaster_filter and roaster_filter.strip() and roaster_filter != "all":
    if roaster_filter and len(roaster_filter) > 20:  # UUIDs are typically 36 chars
        roaster_ids = [roaster_filter]
    else:
        search_term = roaster_filter.lower().strip()
        matching_roasters = [r for r in roasters_list if search_term in r["name"].lower()]
        if matching_roasters:
            roaster_ids = [r["id"] for r in matching_roasters]

# Fetch warnings with skeleton loading
warnings_placeholder = st.empty()
with warnings_placeholder.container():
    render_skeleton_table(5)

# Fetch warnings (this will replace skeleton)
warnings, total_count = fetch_warnings(
    date_start=date_start,
    date_end=date_end,
    warning_types=warning_types if warning_types else None,
    roaster_ids=roaster_ids,
    confidence_threshold=confidence_threshold,
    show_accepted=applied_filters.get("show_accepted", False),
    show_flagged=applied_filters.get("show_flagged", True),
    sort_column=st.session_state.warnings_sort_column,
    sort_desc=st.session_state.warnings_sort_desc,
    limit=1000,
    offset=0,
)

# Clear skeleton
warnings_placeholder.empty()

# Handle export
if st.session_state.get("warnings_export_requested", False):
    if warnings:
        # Create DataFrame for export
        export_data = []
        for warning in warnings:
            export_data.append({
                "Time": format_datetime(warning["created_at"]),
                "Roaster": warning["roaster"],
                "Warning Type": warning["warning_type"],
                "Product": warning.get("product_name", "Unknown Product"),
                "Confidence Score": warning.get("confidence", 0.0),
                "Field(s)": warning.get("field", ""),
                "Extracted Value": warning.get("extracted_value", ""),
                "Run ID": str(warning.get("run_id", "")),
                "Product ID": str(warning.get("product_id", "")),
            })
        
        df = pd.DataFrame(export_data)
        csv = df.to_csv(index=False)
        
        st.download_button(
            label="📥 Download CSV",
            data=csv,
            file_name=f"warnings_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            key="download_csv",
        )
    st.session_state.warnings_export_requested = False

# Pagination
items_per_page = 50
total_items = len(warnings)
total_pages = (total_items + items_per_page - 1) // items_per_page if total_items > 0 else 1
current_page = st.session_state.warnings_page

# Get current page warnings
start_idx = (current_page - 1) * items_per_page
end_idx = start_idx + items_per_page
current_warnings = warnings[start_idx:end_idx]

# Display warnings table
if not current_warnings:
    st.info("No warnings found. Try adjusting your filters.")
    if active_filter_count > 0:
        if st.button("Clear Filters", key="clear_filters"):
            handle_filter_reset()
            st.rerun()
else:
    # Table header with sortable columns
    header_cols = st.columns([1, 1, 1, 2, 1])
    with header_cols[0]:
        # Make Time header clickable for sorting
        sort_icon = " ▼" if (st.session_state.warnings_sort_column == "created_at" and st.session_state.warnings_sort_desc) else " ▲"
        if st.button(f"**Time**{sort_icon if st.session_state.warnings_sort_column == 'created_at' else ''}", key="sort_time", use_container_width=True):
            st.session_state.warnings_sort_column = "created_at"
            st.session_state.warnings_sort_desc = not st.session_state.warnings_sort_desc
            st.rerun()
    with header_cols[1]:
        st.markdown("**Roaster**")
    with header_cols[2]:
        st.markdown("**Warning Type**")
    with header_cols[3]:
        st.markdown("**Product**")
    with header_cols[4]:
        # Make Confidence header clickable for sorting
        sort_icon = " ▼" if (st.session_state.warnings_sort_column == "confidence" and st.session_state.warnings_sort_desc) else " ▲"
        if st.button(f"**Confidence**{sort_icon if st.session_state.warnings_sort_column == 'confidence' else ''}", key="sort_confidence", use_container_width=True):
            st.session_state.warnings_sort_column = "confidence"
            st.session_state.warnings_sort_desc = not st.session_state.warnings_sort_desc
            st.rerun()
    
    st.markdown("---")
    
    # Display warnings
    for warning in current_warnings:
        render_warning_row(warning)
    
    # Pagination controls
    render_pagination_controls(total_pages, current_page, "warnings_page_input")
