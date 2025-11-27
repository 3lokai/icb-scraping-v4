"""Errors page - Track and resolve errors with context.

This page displays:
- Error log table with filters
- Expandable error details
- Error grouping options
- Retry functionality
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
from typing import Dict, List, Optional, Any, Tuple, Callable
import pandas as pd
from urllib.parse import urlencode, parse_qs
import asyncio
import concurrent.futures
import yaml
from pathlib import Path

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
    page_title="Errors - ICB Dashboard",
    page_icon="❌",
    layout="wide",
)

# Initialize session state for filters and pagination
if "errors_filters" not in st.session_state:
    st.session_state.errors_filters = {}
if "errors_page" not in st.session_state:
    st.session_state.errors_page = 1
if "errors_sort_column" not in st.session_state:
    st.session_state.errors_sort_column = "created_at"
if "errors_sort_desc" not in st.session_state:
    st.session_state.errors_sort_desc = True
if "errors_applied_filters" not in st.session_state:
    st.session_state.errors_applied_filters = {}
if "errors_group_by" not in st.session_state:
    st.session_state.errors_group_by = "None"
if "errors_expanded_groups" not in st.session_state:
    st.session_state.errors_expanded_groups = set()
if "errors_expanded_rows" not in st.session_state:
    st.session_state.errors_expanded_rows = set()


def load_pattern_rules() -> Dict[str, Any]:
    """Load pattern rules from YAML configuration file.
    
    Loads pattern rules from `dashboard/config/error_patterns.yaml` and caches
    them in session state for performance. If the file is missing, uses default
    patterns and logs an error.
    
    Returns:
        Dictionary containing pattern rules with structure:
        {
            "patterns": {
                "api": [...],
                "parse": [...],
                "validation": [...],
                "database": [...],
                "network": [...]
            },
            "default": {...}
        }
    """
    # Check if rules are already cached in session state
    if "error_pattern_rules" in st.session_state:
        return st.session_state.error_pattern_rules
    
    # Default patterns (fallback if YAML file is missing)
    default_rules = {
        "patterns": {
            "api": [
                {
                    "name": "Connection Timeout",
                    "keywords": ["timeout", "timed out"],
                    "category": "API Error",
                    "severity": "Error",
                    "retryable": True
                }
            ],
            "parse": [
                {
                    "name": "JSON Decode",
                    "keywords": ["json", "decode"],
                    "category": "Parse Error",
                    "severity": "Error",
                    "retryable": False
                }
            ],
            "validation": [
                {
                    "name": "Enum Mismatch",
                    "keywords": ["enum", "mismatch"],
                    "category": "Validation Error",
                    "severity": "Error",
                    "retryable": False
                }
            ],
            "database": [
                {
                    "name": "Foreign Key Constraint",
                    "keywords": ["foreign key", "constraint"],
                    "category": "Database Error",
                    "severity": "Error",
                    "retryable": False
                }
            ],
            "network": [
                {
                    "name": "Connection Refused",
                    "keywords": ["connection", "refused"],
                    "category": "Network Error",
                    "severity": "Error",
                    "retryable": True
                }
            ]
        },
        "default": {
            "name": "Unknown Error",
            "category": "System Error",
            "severity": "Warning",
            "retryable": False
        }
    }
    
    # Try to load YAML file
    try:
        # Get project root (parent of dashboard)
        project_root = Path(__file__).parent.parent.parent
        yaml_path = project_root / "dashboard" / "config" / "error_patterns.yaml"
        
        if yaml_path.exists():
            with open(yaml_path, "r", encoding="utf-8") as f:
                rules = yaml.safe_load(f)
            
            # Validate structure
            if not isinstance(rules, dict) or "patterns" not in rules:
                logger.warning("Invalid pattern rules YAML structure, using defaults")
                rules = default_rules
            else:
                # Ensure default pattern exists
                if "default" not in rules:
                    rules["default"] = default_rules["default"]
        else:
            logger.warning(f"Pattern rules YAML file not found at {yaml_path}, using defaults")
            rules = default_rules
    except Exception as e:
        logger.error(f"Failed to load pattern rules YAML file: {str(e)}", exc_info=True)
        rules = default_rules
    
    # Cache rules in session state
    st.session_state.error_pattern_rules = rules
    
    return rules


def detect_error_pattern(error_message: str, pattern_rules: Dict[str, Any]) -> Dict[str, Any]:
    """Detect error pattern from error message using pattern rules.
    
    Normalizes error message (removes timestamps, IDs, case-insensitive) and
    matches against pattern keywords. More specific patterns are checked first
    (priority order). Returns pattern detection result with pattern name,
    category, severity, and retryable flag.
    
    Args:
        error_message: Raw error message to analyze.
        pattern_rules: Pattern rules dictionary from load_pattern_rules().
    
    Returns:
        Dictionary with keys:
        - pattern: Pattern name (e.g., "Connection Timeout")
        - category: Error category (e.g., "API Error")
        - severity: Severity level (Critical, Error, Warning)
        - retryable: Whether error can be retried (bool)
    """
    if not error_message:
        default = pattern_rules.get("default", {})
        return {
            "pattern": default.get("name", "Unknown Error"),
            "category": default.get("category", "System Error"),
            "severity": default.get("severity", "Warning"),
            "retryable": default.get("retryable", False)
        }
    
    # Normalize error message: remove timestamps, IDs, make case-insensitive
    normalized = error_message.lower()
    
    # Remove common timestamp patterns (ISO format, Unix timestamps, etc.)
    import re
    # Remove ISO timestamps (2025-01-27T10:30:00Z, etc.)
    normalized = re.sub(r'\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}[Z\+\-]?\d*', '', normalized)
    # Remove Unix timestamps (10+ digits)
    normalized = re.sub(r'\b\d{10,}\b', '', normalized)
    # Remove UUIDs
    normalized = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '', normalized, flags=re.IGNORECASE)
    # Remove common ID patterns (IDs, run IDs, etc.)
    normalized = re.sub(r'\b(id|run_id|product_id|artifact_id)[:\s=]+[a-z0-9\-]+\b', '', normalized, flags=re.IGNORECASE)
    # Clean up extra whitespace
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    
    # Get all patterns from rules, sorted by priority (more specific first)
    # Priority order: patterns with more keywords or longer keywords are checked first
    all_patterns = []
    patterns_dict = pattern_rules.get("patterns", {})
    
    for category_key, pattern_list in patterns_dict.items():
        for pattern in pattern_list:
            if isinstance(pattern, dict):
                # Calculate priority: number of keywords + average keyword length
                keywords = pattern.get("keywords", [])
                priority = len(keywords) + sum(len(kw) for kw in keywords) / max(len(keywords), 1)
                all_patterns.append((priority, pattern))
    
    # Sort by priority (descending - more specific first)
    all_patterns.sort(key=lambda x: x[0], reverse=True)
    
    # Match against patterns
    for priority, pattern in all_patterns:
        keywords = pattern.get("keywords", [])
        for keyword in keywords:
            # Case-insensitive keyword matching
            if keyword.lower() in normalized:
                return {
                    "pattern": pattern.get("name", "Unknown Pattern"),
                    "category": pattern.get("category", "System Error"),
                    "severity": pattern.get("severity", "Warning"),
                    "retryable": pattern.get("retryable", False)
                }
    
    # No pattern matched, use default
    default = pattern_rules.get("default", {})
    return {
        "pattern": default.get("name", "Unknown Error"),
        "category": default.get("category", "System Error"),
        "severity": default.get("severity", "Warning"),
        "retryable": default.get("retryable", False)
    }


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


def parse_validation_errors(validation_errors: Any) -> List[Dict[str, Any]]:
    """Parse validation_errors JSON field to extract structured error data.
    
    Args:
        validation_errors: JSON field from scrape_artifacts table (can be dict, list, or string).
    
    Returns:
        List of error dictionaries with structured data.
    """
    if not validation_errors:
        return []
    
    # Handle string JSON
    if isinstance(validation_errors, str):
        try:
            validation_errors = json.loads(validation_errors)
        except json.JSONDecodeError:
            return []
    
    # Handle single error object
    if isinstance(validation_errors, dict):
        validation_errors = [validation_errors]
    
    # Handle list of errors
    if isinstance(validation_errors, list):
        errors = []
        for error in validation_errors:
            if isinstance(error, dict):
                errors.append({
                    "error_type": error.get("error_type", "Unknown"),
                    "message": error.get("message", "Unknown error"),
                    "context": error.get("context", ""),
                    "traceback": error.get("traceback", ""),
                    "timestamp": error.get("timestamp", ""),
                    "run_id": error.get("run_id"),
                    "product_id": error.get("product_id"),
                })
        return errors
    
    return []


def enhance_error_parsing(validation_errors: Any, pattern_rules: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Enhance error parsing with pattern detection.
    
    Parses validation_errors JSON field and adds pattern detection metadata
    (pattern, category, severity, retryable) to each error. Also normalizes
    error messages for grouping.
    
    Args:
        validation_errors: JSON field from scrape_artifacts table (can be dict, list, or string).
        pattern_rules: Pattern rules dictionary from load_pattern_rules().
    
    Returns:
        List of enhanced error dictionaries with pattern metadata.
    """
    # Parse errors using existing function
    errors = parse_validation_errors(validation_errors)
    
    # Enhance each error with pattern detection
    enhanced_errors = []
    for error in errors:
        error_message = error.get("message", "Unknown error")
        
        # Detect pattern
        pattern_info = detect_error_pattern(error_message, pattern_rules)
        
        # Normalize error message for grouping (same normalization as in detect_error_pattern)
        import re
        normalized_message = error_message.lower()
        # Remove timestamps, IDs, etc.
        normalized_message = re.sub(r'\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}[Z\+\-]?\d*', '', normalized_message)
        normalized_message = re.sub(r'\b\d{10,}\b', '', normalized_message)
        normalized_message = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '', normalized_message, flags=re.IGNORECASE)
        normalized_message = re.sub(r'\b(id|run_id|product_id|artifact_id)[:\s=]+[a-z0-9\-]+\b', '', normalized_message, flags=re.IGNORECASE)
        normalized_message = re.sub(r'\s+', ' ', normalized_message).strip()
        
        # Add pattern metadata to error
        enhanced_error = {
            **error,  # Keep all original fields
            "pattern": pattern_info["pattern"],
            "category": pattern_info["category"],
            "severity": pattern_info["severity"],
            "retryable": pattern_info["retryable"],
            "normalized_message": normalized_message,  # For grouping
        }
        
        enhanced_errors.append(enhanced_error)
    
    return enhanced_errors


def calculate_pattern_summary(errors: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculate pattern summary from enhanced errors.
    
    Groups errors by category, pattern, and severity, and calculates counts
    for each group.
    
    Args:
        errors: List of enhanced error dictionaries with pattern metadata.
    
    Returns:
        Dictionary with keys:
        - by_category: Dict mapping category to list of (pattern, count) tuples
        - by_pattern: Dict mapping pattern to count
        - by_severity: Dict mapping severity to count
    """
    by_category = {}
    by_pattern = {}
    by_severity = {}
    
    for error in errors:
        category = error.get("category", "System Error")
        pattern = error.get("pattern", "Unknown Error")
        severity = error.get("severity", "Warning")
        
        # Group by category
        if category not in by_category:
            by_category[category] = {}
        if pattern not in by_category[category]:
            by_category[category][pattern] = 0
        by_category[category][pattern] += 1
        
        # Group by pattern
        if pattern not in by_pattern:
            by_pattern[pattern] = 0
        by_pattern[pattern] += 1
        
        # Group by severity
        if severity not in by_severity:
            by_severity[severity] = 0
        by_severity[severity] += 1
    
    # Convert category dict to list of tuples for easier display
    by_category_list = {}
    for category, patterns in by_category.items():
        # Sort patterns by count (descending)
        pattern_list = sorted(patterns.items(), key=lambda x: x[1], reverse=True)
        by_category_list[category] = pattern_list
    
    return {
        "by_category": by_category_list,
        "by_pattern": by_pattern,
        "by_severity": by_severity,
    }


def format_error_message(message: str) -> str:
    """Convert technical exception to human-readable message.
    
    Args:
        message: Raw error message.
    
    Returns:
        Human-readable error message.
    """
    # Common exception patterns to human-readable messages
    patterns = {
        "HTTPError": "API request failed",
        "ConnectionError": "Connection failed",
        "TimeoutError": "Request timed out",
        "JSONDecodeError": "Invalid response format",
        "KeyError": "Missing required data",
        "ValueError": "Invalid data format",
        "AttributeError": "Data structure mismatch",
    }
    
    for pattern, readable in patterns.items():
        if pattern in message:
            return readable
    
    # If no pattern matches, return first 100 chars of message
    return message[:100] if len(message) > 100 else message


def format_error_type(error_type: str) -> str:
    """Format error type for display.
    
    Args:
        error_type: Technical error type.
    
    Returns:
        Display name for error type.
    """
    type_map = {
        "API": "API",
        "Parse": "Parse",
        "Validation": "Validation",
        "Database": "Database",
        "Network": "Network",
        "Timeout": "Timeout",
    }
    return type_map.get(error_type, error_type)


def format_error_level(error_type: str) -> str:
    """Map error type to error level.
    
    Args:
        error_type: Error type.
    
    Returns:
        Error level (Critical, Error, Warning).
    """
    level_map = {
        "Database": "Critical",
        "API": "Error",
        "Network": "Error",
        "Timeout": "Error",
        "Parse": "Warning",
        "Validation": "Warning",
    }
    return level_map.get(error_type, "Error")


def get_error_type_color(error_type: str) -> str:
    """Get color for error type badge.
    
    Args:
        error_type: Error type.
    
    Returns:
        Color hex code.
    """
    color_map = {
        "API": "#1E88E5",  # Blue
        "Parse": "#FB8C00",  # Amber
        "Validation": "#E53935",  # Red
        "Database": "#C62828",  # Dark red
        "Network": "#FF9800",  # Orange
        "Timeout": "#E53935",  # Red
    }
    return color_map.get(error_type, "#757575")  # Default gray


@st.cache_data(ttl=60)
def fetch_errors(
    date_start: Optional[datetime] = None,
    date_end: Optional[datetime] = None,
    error_levels: Optional[List[str]] = None,
    roaster_ids: Optional[List[str]] = None,
    error_types: Optional[List[str]] = None,
    error_patterns: Optional[List[str]] = None,
    error_severities: Optional[List[str]] = None,
    show_resolved: bool = False,
    sort_column: str = "created_at",
    sort_desc: bool = True,
    limit: int = 1000,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Fetch errors from Supabase with filtering and sorting.
    
    Args:
        date_start: Start date for filtering.
        date_end: End date for filtering.
        error_levels: List of error levels to filter by (Critical, Error, Warning).
        roaster_ids: List of roaster IDs to filter by.
        error_types: List of error types to filter by (API, Parse, Validation, etc.).
        error_patterns: List of error patterns to filter by (e.g., "Connection Timeout").
        error_severities: List of error severities to filter by (Critical, Error, Warning).
        show_resolved: Whether to include resolved errors.
        sort_column: Column to sort by.
        sort_desc: Sort descending if True.
        limit: Maximum number of errors to fetch.
        offset: Offset for pagination.
    
    Returns:
        Tuple of (list of errors, total count).
    """
    try:
        client = get_client()
        
        # Query scrape_artifacts table with joins
        # Note: We'll filter in Python since Supabase OR syntax is complex
        # Fetch all artifacts with validation_status='invalid' OR validation_errors IS NOT NULL
        query1 = client.table("scrape_artifacts").select(
            "*, scrape_runs(*, product_sources(roasters(*)))",
            count="exact"
        ).eq("validation_status", "invalid")
        
        query2 = client.table("scrape_artifacts").select(
            "*, scrape_runs(*, product_sources(roasters(*)))",
            count="exact"
        ).not_.is_("validation_errors", "null")
        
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
        
        # Filter out resolved errors if not showing resolved
        if not show_resolved:
            all_artifacts = [a for a in all_artifacts if a.get("validation_status") != "resolved"]
        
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
        
        errors = []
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
            
            # Parse validation_errors JSON field with pattern detection
            validation_errors = artifact.get("validation_errors")
            # Load pattern rules for enhanced parsing
            pattern_rules = load_pattern_rules()
            parsed_errors = enhance_error_parsing(validation_errors, pattern_rules)
            
            # If no parsed errors but validation_status is invalid, create a default error
            if not parsed_errors and artifact.get("validation_status") == "invalid":
                default_error = {
                    "error_type": "Validation",
                    "message": "Validation failed",
                    "context": "",
                    "traceback": "",
                    "timestamp": artifact.get("created_at", ""),
                    "run_id": artifact.get("scrape_run_id"),
                    "product_id": artifact.get("product_id"),
                }
                # Enhance default error with pattern detection
                pattern_info = detect_error_pattern(default_error["message"], pattern_rules)
                default_error.update({
                    "pattern": pattern_info["pattern"],
                    "category": pattern_info["category"],
                    "severity": pattern_info["severity"],
                    "retryable": pattern_info["retryable"],
                    "normalized_message": default_error["message"].lower(),
                })
                parsed_errors = [default_error]
            
            # Create error record for each parsed error
            for error in parsed_errors:
                # Use detected category if available, otherwise use error_type
                category = error.get("category", format_error_type(error.get("error_type", "Unknown")))
                error_type = category.replace(" Error", "") if "Error" in category else category
                error_level = error.get("severity", format_error_level(error_type))
                pattern = error.get("pattern", "Unknown Error")
                
                # Apply filters
                if error_levels and error_level not in error_levels:
                    continue
                if error_types and error_type not in error_types:
                    continue
                if error_patterns and pattern not in error_patterns:
                    continue
                if error_severities and error_level not in error_severities:
                    continue
                if roaster_ids and roaster_id not in roaster_ids:
                    continue
                
                errors.append({
                    "id": artifact["id"],
                    "artifact_id": artifact["id"],
                    "run_id": error.get("run_id") or artifact.get("scrape_run_id"),
                    "product_id": error.get("product_id") or artifact.get("product_id"),
                    "roaster_id": roaster_id,
                    "roaster": roaster_name,
                    "error_type": error_type,
                    "error_level": error_level,
                    "message": format_error_message(error.get("message", "Unknown error")),
                    "full_message": error.get("message", "Unknown error"),
                    "context": error.get("context", ""),
                    "traceback": error.get("traceback", ""),
                    "timestamp": error.get("timestamp") or artifact.get("created_at", ""),
                    "created_at": artifact.get("created_at", ""),
                    "validation_status": artifact.get("validation_status", "invalid"),
                    # Pattern detection metadata
                    "pattern": pattern,
                    "category": category,
                    "severity": error_level,
                    "retryable": error.get("retryable", False),
                    "normalized_message": error.get("normalized_message", error.get("message", "").lower()),
                })
        
        # Sort errors by sort_column
        if sort_column == "created_at":
            errors.sort(key=lambda x: x.get("created_at", ""), reverse=sort_desc)
        elif sort_column == "roaster":
            errors.sort(key=lambda x: x.get("roaster", ""), reverse=sort_desc)
        elif sort_column == "error_type":
            errors.sort(key=lambda x: x.get("error_type", ""), reverse=sort_desc)
        
        total_count = len(errors)  # Approximate count
        
        return errors, total_count
    except Exception as e:
        logger.error(f"Failed to fetch errors: {str(e)}", exc_info=True)
        return [], 0


def trigger_manual_run_sync(roaster_id: str) -> str:
    """Synchronously trigger a manual run (wrapper for async function).
    
    Args:
        roaster_id: Roaster ID to trigger run for.
    
    Returns:
        Run ID.
    """
    try:
        from src.orchestrator.run_manager import trigger_manual_run
        # Run async function in event loop
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        if loop.is_running():
            # If loop is already running, use thread pool executor
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, trigger_manual_run(roaster_id))
                run_id = future.result()
        else:
            run_id = loop.run_until_complete(trigger_manual_run(roaster_id))
        
        return run_id
    except Exception as e:
        logger.error(f"Failed to trigger manual run: {str(e)}", exc_info=True)
        raise


def mark_error_resolved(artifact_id: str) -> bool:
    """Mark an error as resolved in the database.
    
    Args:
        artifact_id: Artifact ID to mark as resolved.
    
    Returns:
        True if successful, False otherwise.
    """
    try:
        client = get_client()
        response = client.table("scrape_artifacts").update({
            "validation_status": "resolved"
        }).eq("id", artifact_id).execute()
        
        return True
    except Exception as e:
        logger.error(f"Failed to mark error as resolved: {str(e)}", exc_info=True)
        return False


def render_pattern_summary(pattern_summary: Dict[str, Any], on_pattern_click: Optional[Callable[[str], None]] = None) -> None:
    """Render pattern summary at top of errors page.
    
    Displays counts by category, pattern, and severity with clickable filter links.
    
    Args:
        pattern_summary: Pattern summary dictionary from calculate_pattern_summary().
        on_pattern_click: Optional callback function called when pattern link is clicked.
    """
    by_category = pattern_summary.get("by_category", {})
    by_pattern = pattern_summary.get("by_pattern", {})
    by_severity = pattern_summary.get("by_severity", {})
    
    if not by_category and not by_pattern and not by_severity:
        return
    
    st.markdown("### 📊 Error Pattern Summary")
    
    # Display by category
    if by_category:
        st.markdown("**By Category:**")
        category_cols = st.columns(min(len(by_category), 3))
        for idx, (category, patterns) in enumerate(by_category.items()):
            with category_cols[idx % 3]:
                # Calculate total for category
                total = sum(count for _, count in patterns)
                category_display = f"{category}: {total}"
                
                # Build pattern breakdown string
                pattern_parts = []
                for pattern_name, count in patterns[:3]:  # Show top 3 patterns
                    if on_pattern_click:
                        # Make pattern clickable
                        pattern_key = f"pattern_link_{category}_{pattern_name}_{idx}"
                        if st.button(f"{pattern_name} ({count})", key=pattern_key, use_container_width=True):
                            on_pattern_click(pattern_name)
                    else:
                        pattern_parts.append(f"{pattern_name}: {count}")
                
                if not on_pattern_click and pattern_parts:
                    st.write(f"{category_display} ({', '.join(pattern_parts)})")
                elif on_pattern_click:
                    st.write(category_display)
    
    # Display by severity
    if by_severity:
        st.markdown("**By Severity:**")
        severity_cols = st.columns(min(len(by_severity), 3))
        for idx, (severity, count) in enumerate(sorted(by_severity.items(), key=lambda x: x[1], reverse=True)):
            with severity_cols[idx % 3]:
                # Color code severity
                if severity == "Critical":
                    st.error(f"🔴 {severity}: {count}")
                elif severity == "Error":
                    st.warning(f"🟠 {severity}: {count}")
                else:
                    st.info(f"🟡 {severity}: {count}")
    
    st.markdown("---")


def render_error_details(error_data: Dict[str, Any]) -> None:
    """Render expandable error details.
    
    Args:
        error_data: Error data dictionary.
    """
    st.markdown('<div class="expandable-details-container">', unsafe_allow_html=True)
    
    # Full error message
    st.write("**Error Message:**")
    st.write(error_data.get("full_message", error_data.get("message", "Unknown error")))
    
    # Context
    if error_data.get("context"):
        st.write("**Context:**")
        st.write(error_data.get("context"))
    
    # Traceback (collapsible)
    if error_data.get("traceback"):
        with st.expander("Show Traceback", expanded=False):
            st.code(error_data.get("traceback"), language="python")
    
    # Related entities
    st.write("**Related Entities:**")
    entity_cols = st.columns(3)
    with entity_cols[0]:
        if error_data.get("run_id"):
            st.write(f"**Run ID:** {str(error_data['run_id'])[:8]}...")
            if st.button("View Run", key=f"view_run_{error_data['id']}", use_container_width=True):
                st.switch_page("pages/runs.py")
    with entity_cols[1]:
        if error_data.get("product_id"):
            st.write(f"**Product ID:** {str(error_data['product_id'])[:8]}...")
            if st.button("View Product", key=f"view_product_{error_data['id']}", use_container_width=True):
                st.info("Product page coming soon")
    with entity_cols[2]:
        st.write(f"**Artifact ID:** {str(error_data['artifact_id'])[:8]}...")
    
    # Actions
    st.write("**Actions:**")
    action_cols = st.columns(4)
    
    # Retry button (only for transient errors)
    transient_errors = ["API", "Network", "Timeout"]
    if error_data.get("error_type") in transient_errors and error_data.get("roaster_id"):
        with action_cols[0]:
            retry_key = f"retry_{error_data['id']}"
            if st.button("🔄 Retry", key=retry_key, use_container_width=True):
                try:
                    with st.spinner("Triggering retry..."):
                        run_id = trigger_manual_run_sync(error_data["roaster_id"])
                        st.success(f"✅ Retry triggered! Run ID: {run_id[:8]}...")
                        st.rerun()
                except ValueError as e:
                    error_msg = str(e)
                    if "No product source found" in error_msg:
                        st.error("❌ **No Product Source Configured**")
                        st.warning(
                            "This roaster doesn't have a product source configured. "
                            "You need to create a `product_sources` record before you can trigger scraping runs.\n\n"
                            "**To fix this:**\n"
                            "1. Go to your Supabase database\n"
                            "2. Insert a record into the `product_sources` table:\n"
                            "   - `roaster_id`: The roaster's ID\n"
                            "   - `base_url`: The roaster's website URL\n"
                            "   - `platform`: 'shopify' or 'woocommerce'\n"
                            "   - `products_endpoint`: '/products.json' (Shopify) or '/wp-json/wc/v3/products' (WooCommerce)\n\n"
                            "See `docs/getting-started-scraping.md` for detailed instructions."
                        )
                    else:
                        st.error(f"❌ Failed to trigger retry: {error_msg}")
                    logger.error(f"Retry failed: {error_msg}", exc_info=True)
                except Exception as e:
                    st.error(f"❌ Failed to trigger retry: {str(e)}")
                    logger.error(f"Retry failed: {str(e)}", exc_info=True)
    
    # Mark as resolved button
    with action_cols[1]:
        resolve_key = f"resolve_{error_data['id']}"
        if st.button("✅ Mark Resolved", key=resolve_key, use_container_width=True):
            try:
                if mark_error_resolved(error_data["artifact_id"]):
                    st.success("✅ Error marked as resolved!")
                    st.rerun()
                else:
                    st.error("❌ Failed to mark error as resolved")
            except Exception as e:
                st.error(f"❌ Failed to mark error as resolved: {str(e)}")
                logger.error(f"Mark resolved failed: {str(e)}", exc_info=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_pagination_controls(total_pages: int, current_page: int, page_key: str = "errors_page_input") -> None:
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
                st.session_state.errors_page = page_num
                st.rerun()


def render_error_row(error: Dict[str, Any]) -> None:
    """Render a single error row in the table.
    
    Args:
        error: Error data dictionary with pattern metadata.
    """
    row_cols = st.columns([1, 1, 1.5, 2, 1])
    
    with row_cols[0]:
        st.write(format_relative_time(error["created_at"]))
    
    with row_cols[1]:
        if error.get("roaster_id"):
            if st.button(error["roaster"], key=f"roaster_{error['id']}", use_container_width=True):
                st.switch_page("pages/roasters.py")
        else:
            st.write(error["roaster"])
    
    with row_cols[2]:
        # Display error type badge (using detected category if available)
        category = error.get("category", error.get("error_type", "Unknown"))
        # Map categories to badge types
        badge_type_map = {
            "API Error": "info",
            "Parse Error": "warning",
            "Validation Error": "error",
            "Database Error": "error",
            "Network Error": "warning",
            "System Error": "neutral",
        }
        badge_type = badge_type_map.get(category, "neutral")
        StatusBadge(category.replace(" Error", ""), type=badge_type, size="sm")
        
        # Display pattern badge if available
        pattern = error.get("pattern")
        if pattern and pattern != "Unknown Error":
            st.write("")  # Small spacing
            StatusBadge(pattern, type="neutral", size="sm")
        
        # Display severity badge
        severity = error.get("severity", "Warning")
        severity_badge_map = {
            "Critical": "error",
            "Error": "error",
            "Warning": "warning",
        }
        severity_badge_type = severity_badge_map.get(severity, "neutral")
        st.write("")  # Small spacing
        StatusBadge(severity, type=severity_badge_type, size="sm")
    
    with row_cols[3]:
        message = error["message"]
        if len(message) > 100:
            message = message[:100] + "..."
        st.write(message)
    
    with row_cols[4]:
        row_id = error["id"]
        is_expanded = row_id in st.session_state.errors_expanded_rows
        
        if st.button("View Details" if not is_expanded else "Hide Details", key=f"toggle_{row_id}"):
            if is_expanded:
                st.session_state.errors_expanded_rows.discard(row_id)
            else:
                st.session_state.errors_expanded_rows.add(row_id)
            st.rerun()
    
    # Display expanded details if row is expanded
    if row_id in st.session_state.errors_expanded_rows:
        st.markdown("---")
        render_error_details(error)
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
        if filters.get("error_level"):
            params["error_level"] = ",".join(filters["error_level"])
        if filters.get("roaster"):
            params["roaster"] = filters["roaster"]
        if filters.get("error_type"):
            params["error_type"] = ",".join(filters["error_type"])
        if filters.get("group_by"):
            params["group_by"] = filters["group_by"]
        if filters.get("show_resolved"):
            params["show_resolved"] = str(filters["show_resolved"]).lower()
        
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
        
        if "error_level" in query_params:
            filters["error_level"] = query_params["error_level"].split(",")
        
        if "roaster" in query_params:
            filters["roaster"] = query_params["roaster"]
        
        if "error_type" in query_params:
            filters["error_type"] = query_params["error_type"].split(",")
        
        if "group_by" in query_params:
            filters["group_by"] = query_params["group_by"]
        
        if "show_resolved" in query_params:
            filters["show_resolved"] = query_params["show_resolved"].lower() == "true"
        
    except Exception as e:
        logger.error(f"Failed to load URL params: {str(e)}", exc_info=True)
    
    return filters


# Main page content
st.title("❌ Errors")

st.markdown("Track and resolve errors with context and actionable information.")

# Load URL parameters on first load
if "errors_url_loaded" not in st.session_state:
    url_filters = load_url_params()
    if url_filters:
        st.session_state.errors_filters.update(url_filters)
        st.session_state.errors_applied_filters = st.session_state.errors_filters.copy()
    st.session_state.errors_url_loaded = True

# Fetch roasters list for filter
roasters_list = fetch_roasters_list()
roaster_options = [{"label": "All", "value": "all"}] + [
    {"label": roaster["name"], "value": roaster["id"]} for roaster in roasters_list
]

# Load pattern rules for pattern filter options
pattern_rules = load_pattern_rules()
# Extract unique patterns from all categories for filter options
pattern_options = []
pattern_counts = {}  # Will be populated after fetching errors
for category_key, pattern_list in pattern_rules.get("patterns", {}).items():
    for pattern in pattern_list:
        if isinstance(pattern, dict):
            pattern_name = pattern.get("name", "Unknown")
            if pattern_name not in pattern_counts:
                pattern_options.append({"label": pattern_name, "value": pattern_name})
                pattern_counts[pattern_name] = 0

# Update filter config with pattern options
for filter_config in filter_configs:
    if filter_config["key"] == "error_pattern":
        filter_config["options"] = pattern_options

# Default date range: Last 7 days
default_date_end = datetime.now().date()
default_date_start = (datetime.now() - timedelta(days=7)).date()

# Get applied filters from session state
applied_filters = st.session_state.errors_applied_filters

# Filter bar configuration
filter_configs = [
    {
        "key": "error_level",
        "label": "Error Level",
        "type": "multiselect",
        "options": [
            {"label": "Critical", "value": "Critical"},
            {"label": "Error", "value": "Error"},
            {"label": "Warning", "value": "Warning"},
        ],
        "defaultValue": applied_filters.get("error_level", []),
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
        "key": "error_type",
        "label": "Error Type",
        "type": "multiselect",
        "options": [
            {"label": "API", "value": "API"},
            {"label": "Parse", "value": "Parse"},
            {"label": "Validation", "value": "Validation"},
            {"label": "Database", "value": "Database"},
            {"label": "Network", "value": "Network"},
            {"label": "Timeout", "value": "Timeout"},
        ],
        "defaultValue": applied_filters.get("error_type", []),
    },
    {
        "key": "error_pattern",
        "label": "Error Pattern",
        "type": "multiselect",
        "options": [],  # Will be populated dynamically based on detected patterns
        "defaultValue": applied_filters.get("error_pattern", []),
    },
    {
        "key": "error_severity",
        "label": "Error Severity",
        "type": "multiselect",
        "options": [
            {"label": "Critical", "value": "Critical"},
            {"label": "Error", "value": "Error"},
            {"label": "Warning", "value": "Warning"},
        ],
        "defaultValue": applied_filters.get("error_severity", []),
    },
    {
        "key": "group_by",
        "label": "Group By",
        "type": "select",
        "options": [
            {"label": "None", "value": "None"},
            {"label": "Type", "value": "Type"},
            {"label": "Roaster", "value": "Roaster"},
            {"label": "Pattern", "value": "Pattern"},
            {"label": "Time Window", "value": "Time Window"},
        ],
        "defaultValue": applied_filters.get("group_by", "None"),
    },
    {
        "key": "show_resolved",
        "label": "Show Resolved",
        "type": "checkbox",
        "defaultValue": applied_filters.get("show_resolved", False),
    },
]

# Filter bar with Apply/Reset buttons
def handle_filter_apply(filter_values: Dict[str, Any]) -> None:
    """Handle filter apply action."""
    # Extract date range
    date_range = filter_values.get("date_range")
    if date_range and isinstance(date_range, tuple) and len(date_range) == 2:
        st.session_state.errors_filters["date_start"] = date_range[0]
        st.session_state.errors_filters["date_end"] = date_range[1]
    elif date_range:
        # Single date selected
        st.session_state.errors_filters["date_start"] = date_range
        st.session_state.errors_filters["date_end"] = date_range
    
    # Extract error level
    error_level_labels = filter_values.get("error_level", [])
    st.session_state.errors_filters["error_level"] = error_level_labels
    
    # Extract roaster selection (searchable select returns roaster ID or "all")
    roaster_value = filter_values.get("roaster", "all")
    if roaster_value == "all":
        st.session_state.errors_filters["roaster"] = ""
    else:
        st.session_state.errors_filters["roaster"] = roaster_value
    
    # Extract error type
    error_type_labels = filter_values.get("error_type", [])
    st.session_state.errors_filters["error_type"] = error_type_labels
    
    # Extract error pattern
    error_pattern_labels = filter_values.get("error_pattern", [])
    st.session_state.errors_filters["error_pattern"] = error_pattern_labels
    
    # Extract error severity
    error_severity_labels = filter_values.get("error_severity", [])
    st.session_state.errors_filters["error_severity"] = error_severity_labels
    
    # Extract group by
    group_by = filter_values.get("group_by", "None")
    st.session_state.errors_filters["group_by"] = group_by
    st.session_state.errors_group_by = group_by
    
    # Extract show resolved
    show_resolved = filter_values.get("show_resolved", False)
    st.session_state.errors_filters["show_resolved"] = show_resolved
    
    # Reset to first page when filters change
    st.session_state.errors_page = 1
    
    # Update applied filters
    st.session_state.errors_applied_filters = st.session_state.errors_filters.copy()
    
    # Update URL
    update_url_params(st.session_state.errors_applied_filters)


def handle_filter_reset() -> None:
    """Handle filter reset action."""
    st.session_state.errors_filters = {}
    st.session_state.errors_applied_filters = {}
    st.session_state.errors_page = 1
    st.session_state.errors_group_by = "None"
    update_url_params({})
    st.rerun()


# Display filter bar
filter_values = FilterBar(filter_configs, onApply=handle_filter_apply, onReset=handle_filter_reset)

# Note: Pattern summary will be displayed after errors are fetched (see below)

# Calculate active filter count
active_filter_count = 0
if applied_filters.get("error_level"):
    active_filter_count += len(applied_filters["error_level"])
if applied_filters.get("date_start") or applied_filters.get("date_end"):
    active_filter_count += 1
if applied_filters.get("roaster"):
    active_filter_count += 1
if applied_filters.get("error_type"):
    active_filter_count += len(applied_filters["error_type"])
if applied_filters.get("error_pattern"):
    active_filter_count += len(applied_filters["error_pattern"])
if applied_filters.get("error_severity"):
    active_filter_count += len(applied_filters["error_severity"])
if applied_filters.get("group_by") and applied_filters["group_by"] != "None":
    active_filter_count += 1
if applied_filters.get("show_resolved"):
    active_filter_count += 1

# Display active filter count badge
if active_filter_count > 0:
    st.info(f"🔍 {active_filter_count} active filter(s)")

# Export button (top right)
col1, col2 = st.columns([1, 4])
with col1:
    if st.button("📥 Export CSV", key="export_csv", use_container_width=True):
        # Export will be handled after data is fetched
        st.session_state.errors_export_requested = True

# Fetch errors with applied filters
date_start = applied_filters.get("date_start")
date_end = applied_filters.get("date_end")
error_levels = applied_filters.get("error_level", [])
error_types = applied_filters.get("error_type", [])
error_patterns = applied_filters.get("error_pattern", [])
error_severities = applied_filters.get("error_severity", [])
group_by = applied_filters.get("group_by", "None")

# Convert roaster filter to roaster IDs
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

# Fetch errors with skeleton loading
errors_placeholder = st.empty()
with errors_placeholder.container():
    render_skeleton_table(5)

# Fetch errors (this will replace skeleton)
errors, total_count = fetch_errors(
    date_start=date_start,
    date_end=date_end,
    error_levels=error_levels if error_levels else None,
    roaster_ids=roaster_ids,
    error_types=error_types if error_types else None,
    error_patterns=error_patterns if error_patterns else None,
    error_severities=error_severities if error_severities else None,
    show_resolved=applied_filters.get("show_resolved", False),
    sort_column=st.session_state.errors_sort_column,
    sort_desc=st.session_state.errors_sort_desc,
    limit=1000,
    offset=0,
)

# Update pattern filter options with counts
if errors:
    # Count patterns in current error set
    pattern_counts = {}
    for error in errors:
        pattern = error.get("pattern", "Unknown Error")
        pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1
    
    # Update filter config with counts
    for filter_config in filter_configs:
        if filter_config["key"] == "error_pattern":
            # Update options with counts
            updated_options = []
            for opt in filter_config["options"]:
                pattern_name = opt["value"]
                count = pattern_counts.get(pattern_name, 0)
                if count > 0:
                    updated_options.append({
                        "label": f"{opt['label']} ({count})",
                        "value": opt["value"]
                    })
            filter_config["options"] = updated_options

# Clear skeleton
errors_placeholder.empty()

# Calculate and display pattern summary
if errors:
    pattern_summary = calculate_pattern_summary(errors)
    
    # Define callback for pattern link clicks
    def handle_pattern_click(pattern_name: str):
        """Handle pattern link click - add pattern to filters."""
        if "error_pattern" not in st.session_state.errors_filters:
            st.session_state.errors_filters["error_pattern"] = []
        if pattern_name not in st.session_state.errors_filters["error_pattern"]:
            st.session_state.errors_filters["error_pattern"].append(pattern_name)
            st.session_state.errors_applied_filters = st.session_state.errors_filters.copy()
            st.rerun()
    
    # Display pattern summary
    render_pattern_summary(pattern_summary, on_pattern_click=handle_pattern_click)

# Handle export
if st.session_state.get("errors_export_requested", False):
    if errors:
        # Create DataFrame for export
        export_data = []
        for error in errors:
            export_data.append({
                "Time": format_datetime(error["created_at"]),
                "Roaster": error["roaster"],
                "Error Type": error["error_type"],
                "Message": error["full_message"],
                "Context": error.get("context", ""),
                "Traceback": error.get("traceback", ""),
                "Run ID": str(error.get("run_id", "")),
                "Product ID": str(error.get("product_id", "")),
            })
        
        df = pd.DataFrame(export_data)
        csv = df.to_csv(index=False)
        
        st.download_button(
            label="📥 Download CSV",
            data=csv,
            file_name=f"errors_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            key="download_csv",
        )
    st.session_state.errors_export_requested = False

# Group errors if group_by is set
grouped_errors = {}
if group_by == "Type" and errors:
    # Group by error category (detected category from pattern detection)
    for error in errors:
        category = error.get("category", error.get("error_type", "Unknown"))
        if category not in grouped_errors:
            grouped_errors[category] = []
        grouped_errors[category].append(error)
    # Sort groups by error count (descending)
    grouped_errors = dict(sorted(grouped_errors.items(), key=lambda x: len(x[1]), reverse=True))
elif group_by == "Roaster" and errors:
    for error in errors:
        roaster = error["roaster"]
        if roaster not in grouped_errors:
            grouped_errors[roaster] = []
        grouped_errors[roaster].append(error)
    # Sort groups by error count (descending)
    grouped_errors = dict(sorted(grouped_errors.items(), key=lambda x: len(x[1]), reverse=True))
elif group_by == "Pattern" and errors:
    # Group by normalized message pattern (similar errors grouped together)
    for error in errors:
        # Use normalized message for grouping
        normalized = error.get("normalized_message", error.get("message", "").lower())
        # Also group by pattern name for better organization
        pattern = error.get("pattern", "Unknown Error")
        group_key = f"{pattern}: {normalized[:50]}"  # Use pattern + first 50 chars of normalized message
        
        if group_key not in grouped_errors:
            grouped_errors[group_key] = []
        grouped_errors[group_key].append(error)
    # Sort groups by error count (descending)
    grouped_errors = dict(sorted(grouped_errors.items(), key=lambda x: len(x[1]), reverse=True))
elif group_by == "Time Window" and errors:
    # Group by time window (within 1 hour)
    from collections import defaultdict
    time_groups = defaultdict(list)
    
    for error in errors:
        try:
            timestamp = error.get("created_at", "")
            if timestamp:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                # Round down to nearest hour
                hour_key = dt.replace(minute=0, second=0, microsecond=0)
                time_groups[hour_key].append(error)
        except Exception:
            # If timestamp parsing fails, put in "Unknown" group
            if "Unknown" not in grouped_errors:
                grouped_errors["Unknown"] = []
            grouped_errors["Unknown"].append(error)
    
    # Convert time groups to string keys for display
    for hour_key, error_list in time_groups.items():
        group_name = hour_key.strftime("%Y-%m-%d %H:00")
        grouped_errors[group_name] = error_list
    
    # Sort groups by time (most recent first)
    grouped_errors = dict(sorted(grouped_errors.items(), key=lambda x: x[0] if isinstance(x[0], str) and x[0] != "Unknown" else "", reverse=True))

# Pagination
items_per_page = 50
if grouped_errors:
    # Paginate groups
    total_items = len(grouped_errors)
    total_pages = (total_items + items_per_page - 1) // items_per_page
    current_page = st.session_state.errors_page
    
    # Get current page groups
    group_items = list(grouped_errors.items())
    start_idx = (current_page - 1) * items_per_page
    end_idx = start_idx + items_per_page
    current_groups = group_items[start_idx:end_idx]
    
    # Expand/collapse all toggle
    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("Expand All", key="expand_all_groups"):
            st.session_state.errors_expanded_groups = set(grouped_errors.keys())
            st.rerun()
        if st.button("Collapse All", key="collapse_all_groups"):
            st.session_state.errors_expanded_groups = set()
            st.rerun()
    
    # Display grouped errors
    if not current_groups:
        st.info("No errors found. Try adjusting your filters.")
    else:
        for group_name, group_errors in current_groups:
            error_count = len(group_errors)
            group_key = f"{group_by}_{group_name}"
            is_expanded = group_key in st.session_state.errors_expanded_groups
            
            # Group header with expand/collapse
            with st.expander(
                f"{group_name} ({error_count})",
                expanded=is_expanded
            ):
                # Display errors in group
                for error in group_errors:
                    render_error_row(error)
    
    # Pagination controls
    render_pagination_controls(total_pages, current_page, "errors_page_input_groups")
else:
    # No grouping - display errors directly
    total_items = len(errors)
    total_pages = (total_items + items_per_page - 1) // items_per_page
    current_page = st.session_state.errors_page
    
    # Get current page errors
    start_idx = (current_page - 1) * items_per_page
    end_idx = start_idx + items_per_page
    current_errors = errors[start_idx:end_idx]
    
    # Display errors table
    if not current_errors:
        st.info("No errors found. Try adjusting your filters.")
        if active_filter_count > 0:
            if st.button("Clear Filters", key="clear_filters"):
                handle_filter_reset()
                st.rerun()
    else:
        # Table header with sortable columns
        header_cols = st.columns([1, 1, 1, 2, 1])
        with header_cols[0]:
            # Make Time header clickable for sorting
            sort_icon = " ▼" if (st.session_state.errors_sort_column == "created_at" and st.session_state.errors_sort_desc) else " ▲"
            if st.button(f"**Time**{sort_icon if st.session_state.errors_sort_column == 'created_at' else ''}", key="sort_time", use_container_width=True):
                st.session_state.errors_sort_column = "created_at"
                st.session_state.errors_sort_desc = not st.session_state.errors_sort_desc
                st.rerun()
        with header_cols[1]:
            st.markdown("**Roaster**")
        with header_cols[2]:
            st.markdown("**Error Type**")
        with header_cols[3]:
            st.markdown("**Message**")
        with header_cols[4]:
            st.markdown("**Actions**")
        
        st.markdown("---")
        
        # Display errors
        for error in current_errors:
            render_error_row(error)
        
        # Pagination controls
        render_pagination_controls(total_pages, current_page, "errors_page_input")
