"""Overview page - System health summary and key metrics.

This page displays:
- Key metrics cards (roasters, products, runs, errors)
- Recent runs table
- System status indicators
- Quick actions
"""

import sys
from pathlib import Path

# Add project root to Python path so we can import from src
# This is needed because Streamlit runs from dashboard/ directory
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import asyncio
import streamlit as st
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from src.database.supabase_client import get_client
from src.utils.logging import get_logger
from src.utils.errors import DatabaseError
from dashboard.components.metrics import MetricCard
from dashboard.components.status_badge import StatusBadge
from dashboard.components.tables import ExpandableTableRow, render_skeleton_table, render_skeleton_metric_cards

# Initialize logger
logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Overview - ICB Dashboard",
    page_icon="📊",
    layout="wide",
)

# Initialize session state for auto-refresh
if "auto_refresh_enabled" not in st.session_state:
    st.session_state.auto_refresh_enabled = True
if "auto_refresh_interval" not in st.session_state:
    st.session_state.auto_refresh_interval = 30


@st.cache_data(ttl=300)
def fetch_active_roasters_count() -> int:
    """Fetch count of active roasters from Supabase.
    
    Returns:
        Count of active roasters.
    """
    try:
        client = get_client()
        response = client.table("roasters").select("id", count="exact").eq("is_active", True).execute()
        return response.count if response.count is not None else 0
    except Exception as e:
        logger.error(f"Failed to fetch active roasters count: {str(e)}", exc_info=True)
        return 0


@st.cache_data(ttl=300)
def fetch_active_products_count() -> int:
    """Fetch count of active products from Supabase.
    
    Returns:
        Count of active products.
    """
    try:
        client = get_client()
        response = client.table("coffees").select("id", count="exact").eq("status", "active").execute()
        return response.count if response.count is not None else 0
    except Exception as e:
        logger.error(f"Failed to fetch active products count: {str(e)}", exc_info=True)
        return 0


@st.cache_data(ttl=300)
def fetch_runs_today_count() -> int:
    """Fetch count of runs today from Supabase.
    
    Returns:
        Count of runs started today.
    """
    try:
        client = get_client()
        today = datetime.now().date()
        response = client.table("scrape_runs").select(
            "id", count="exact"
        ).gte("started_at", f"{today}T00:00:00").lte("started_at", f"{today}T23:59:59").execute()
        return response.count if response.count is not None else 0
    except Exception as e:
        logger.error(f"Failed to fetch runs today count: {str(e)}", exc_info=True)
        return 0


@st.cache_data(ttl=300)
def fetch_errors_today_count() -> int:
    """Fetch count of errors today from Supabase.
    
    Returns:
        Count of errors (invalid validation_status) today.
    """
    try:
        client = get_client()
        today = datetime.now().date()
        response = client.table("scrape_artifacts").select(
            "id", count="exact"
        ).eq("validation_status", "invalid").gte(
            "created_at", f"{today}T00:00:00"
        ).lte("created_at", f"{today}T23:59:59").execute()
        return response.count if response.count is not None else 0
    except Exception as e:
        logger.error(f"Failed to fetch errors today count: {str(e)}", exc_info=True)
        return 0


@st.cache_data(ttl=60)
def fetch_recent_runs(limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch recent runs from Supabase with roaster information.
    
    Args:
        limit: Maximum number of runs to fetch.
    
    Returns:
        List of run records with roaster information.
    """
    try:
        client = get_client()
        response = client.table("scrape_runs").select(
            "*, product_sources(roasters(*))"
        ).order("started_at", desc=True).limit(limit).execute()
        
        runs = []
        for run in response.data:
            # Extract roaster name from nested structure
            roaster_name = "Unknown"
            if run.get("product_sources") and isinstance(run["product_sources"], list) and len(run["product_sources"]) > 0:
                roaster_data = run["product_sources"][0].get("roasters")
                if roaster_data and isinstance(roaster_data, list) and len(roaster_data) > 0:
                    roaster_name = roaster_data[0].get("name", "Unknown")
            
            # Calculate relative time
            started_at = datetime.fromisoformat(run["started_at"].replace("Z", "+00:00"))
            now = datetime.now(started_at.tzinfo) if started_at.tzinfo else datetime.now()
            time_diff = now - started_at
            
            if time_diff.days > 0:
                relative_time = f"{time_diff.days}d ago"
            elif time_diff.seconds >= 3600:
                hours = time_diff.seconds // 3600
                relative_time = f"{hours}h ago"
            elif time_diff.seconds >= 60:
                minutes = time_diff.seconds // 60
                relative_time = f"{minutes}m ago"
            else:
                relative_time = "Just now"
            
            # Extract stats from stats_json field
            stats = run.get("stats_json", {})
            products_processed = stats.get("coffee_products", 0)
            errors = stats.get("errors", 0)
            
            runs.append({
                "id": run["id"],
                "roaster": roaster_name,
                "status": run.get("status", "unknown"),
                "products_processed": products_processed,
                "errors": errors,
                "time": relative_time,
                "started_at": run["started_at"],
                "run_type": run.get("run_type", "unknown"),
                "stats": stats,  # Keep as "stats" for internal use, but source from "stats_json"
            })
        
        return runs
    except Exception as e:
        logger.error(f"Failed to fetch recent runs: {str(e)}", exc_info=True)
        return []


@st.cache_data(ttl=300)
def fetch_roasters_list() -> List[Dict[str, Any]]:
    """Fetch list of active roasters for dropdown selection.
    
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
def fetch_previous_period_roasters_count() -> int:
    """Fetch count of active roasters from previous period (yesterday) for trend calculation.
    
    Returns:
        Count of active roasters from yesterday.
    """
    try:
        client = get_client()
        # For simplicity, we'll compare to yesterday's count
        # In a real scenario, you might want to compare to last week/month
        response = client.table("roasters").select("id", count="exact").eq("is_active", True).execute()
        # Since roasters don't change daily, we'll use a simple approach:
        # Compare current count to a cached previous count
        # For now, return 0 to indicate no previous data
        return 0
    except Exception as e:
        logger.error(f"Failed to fetch previous period roasters count: {str(e)}", exc_info=True)
        return 0


@st.cache_data(ttl=300)
def fetch_previous_period_products_count() -> int:
    """Fetch count of active products from previous period for trend calculation.
    
    Returns:
        Count of active products from previous period.
    """
    try:
        # Similar to roasters, compare to previous period
        # For now, return 0 to indicate no previous data
        return 0
    except Exception as e:
        logger.error(f"Failed to fetch previous period products count: {str(e)}", exc_info=True)
        return 0


def calculate_trend(current: int, previous: int) -> Optional[Dict[str, Any]]:
    """Calculate trend indicator from current and previous values.
    
    Args:
        current: Current period value.
        previous: Previous period value.
    
    Returns:
        Trend dictionary with direction and value, or None if no previous data.
    """
    if previous == 0:
        return None
    
    change = current - previous
    percent_change = (change / previous) * 100 if previous > 0 else 0
    
    if abs(percent_change) < 0.1:  # Less than 0.1% change is neutral
        return {"direction": "neutral", "value": f"{abs(percent_change):.1f}"}
    elif percent_change > 0:
        return {"direction": "up", "value": f"{percent_change:.1f}"}
    else:
        return {"direction": "down", "value": f"{abs(percent_change):.1f}"}


@st.cache_data(ttl=300)
def fetch_last_full_cadence() -> Optional[Dict[str, Any]]:
    """Fetch last full cadence run from Supabase.
    
    Returns:
        Last full cadence run record or None.
    """
    try:
        client = get_client()
        response = client.table("scrape_runs").select("*").eq(
            "run_type", "full_cadence"
        ).order("started_at", desc=True).limit(1).execute()
        
        if response.data and len(response.data) > 0:
            return response.data[0]
        return None
    except Exception as e:
        logger.error(f"Failed to fetch last full cadence: {str(e)}", exc_info=True)
        return None


def format_datetime(dt_str: str) -> str:
    """Format datetime string for display.
    
    Args:
        dt_str: ISO format datetime string.
    
    Returns:
        Formatted datetime string.
    """
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return dt_str


def calculate_system_health() -> str:
    """Calculate system health based on recent errors.
    
    Returns:
        System health status: "healthy", "warning", or "error".
    """
    try:
        # Check errors in last 24 hours
        client = get_client()
        yesterday = datetime.now() - timedelta(days=1)
        response = client.table("scrape_artifacts").select(
            "id", count="exact"
        ).eq("validation_status", "invalid").gte(
            "created_at", yesterday.isoformat()
        ).execute()
        
        error_count = response.count if response.count is not None else 0
        
        if error_count == 0:
            return "healthy"
        elif error_count < 10:
            return "warning"
        else:
            return "error"
    except Exception as e:
        logger.error(f"Failed to calculate system health: {str(e)}", exc_info=True)
        return "warning"


def render_run_details(run_data: Dict[str, Any]) -> None:
    """Render expandable run details.
    
    Args:
        run_data: Run data dictionary.
    """
    st.write("**Run Details**")
    st.write(f"**Run ID:** {run_data['id']}")
    st.write(f"**Run Type:** {run_data.get('run_type', 'unknown')}")
    st.write(f"**Started At:** {format_datetime(run_data['started_at'])}")
    
    stats = run_data.get("stats_json", {})
    if stats:
        st.write("**Statistics:**")
        st.json(stats)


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
            # If loop is already running, we need to use a different approach
            # For Streamlit, we'll use a thread pool executor
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, trigger_manual_run(roaster_id))
                run_id = future.result()
        else:
            run_id = loop.run_until_complete(trigger_manual_run(roaster_id))
        
        return run_id
    except Exception as e:
        logger.error(f"Failed to trigger manual run: {str(e)}", exc_info=True)
        raise


# Main page content
st.title("📊 Overview")

# Fetch metrics with skeleton loading
metrics_placeholder = st.empty()
with metrics_placeholder.container():
    render_skeleton_metric_cards(4)

# Fetch metrics (this will replace skeleton)
active_roasters = fetch_active_roasters_count()
active_products = fetch_active_products_count()
runs_today = fetch_runs_today_count()
errors_today = fetch_errors_today_count()

# Calculate trends
previous_roasters = fetch_previous_period_roasters_count()
previous_products = fetch_previous_period_products_count()
roasters_trend = calculate_trend(active_roasters, previous_roasters)
products_trend = calculate_trend(active_products, previous_products)

# Clear skeleton and display metrics cards in responsive grid
metrics_placeholder.empty()

# Use responsive columns - Streamlit will handle stacking on mobile
col1, col2, col3, col4 = st.columns(4)

with col1:
    MetricCard(
        value=active_roasters,
        label="Active Roasters",
        color="primary",
        trend=roasters_trend,
    )

with col2:
    MetricCard(
        value=active_products,
        label="Active Products",
        color="primary",
        trend=products_trend,
    )

with col3:
    MetricCard(
        value=runs_today,
        label="Runs Today",
        color="primary",
    )

with col4:
    # Errors Today - red color if > 0, clickable to navigate to errors page
    MetricCard(
        value=errors_today,
        label="Errors Today",
        color="error" if errors_today > 0 else "success",
        clickable=errors_today > 0,
    )
    # Add clickable button below card if errors > 0 (Streamlit-friendly approach)
    if errors_today > 0:
        if st.button("⚠️ View Errors", key="errors_card_button", use_container_width=True, type="primary"):
            st.switch_page("pages/errors.py")

# Quick actions section (top right)
st.markdown("---")
col_left, col_right = st.columns([3, 1])

with col_right:
    st.markdown("### Quick Actions")
    
    # Manual run trigger with roaster selection
    roasters_list = fetch_roasters_list()
    if roasters_list:
        # Create roaster selection dropdown
        roaster_options = {roaster["name"]: roaster["id"] for roaster in roasters_list}
        selected_roaster_name = st.selectbox(
            "Select Roaster",
            options=list(roaster_options.keys()),
            key="roaster_selection",
            help="Select a roaster to trigger a manual run"
        )
        
        # Manual run trigger button with loading state
        trigger_key = "trigger_run"
        
        if st.button("🚀 Trigger Manual Run", key=trigger_key, use_container_width=True):
            selected_roaster_id = roaster_options[selected_roaster_name]
            
            try:
                with st.spinner("Triggering manual run..."):
                    run_id = trigger_manual_run_sync(selected_roaster_id)
                    st.success(f"✅ Manual run triggered! Run ID: {run_id[:8]}...")
                    st.info("The run is executing in the background. Check the Runs page for progress.")
                    # Rerun to refresh the page
                    import time
                    time.sleep(1)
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
                    st.error(f"❌ Failed to trigger run: {error_msg}")
                logger.error(f"Manual run trigger failed: {error_msg}", exc_info=True)
            except Exception as e:
                st.error(f"❌ Failed to trigger manual run: {str(e)}")
                logger.error(f"Manual run trigger failed: {str(e)}", exc_info=True)
    else:
        st.warning("No active roasters found. Please add roasters first.")
    
    st.markdown("---")
    # Use proper Streamlit page navigation
    if st.button("📋 View All Runs", key="nav_runs", use_container_width=True):
        st.switch_page("pages/runs.py")
    
    if errors_today > 0:
        if st.button("⚠️ View Errors", key="nav_errors", use_container_width=True):
            st.switch_page("pages/errors.py")

# Recent runs table
st.markdown("---")
st.markdown("### Recent Runs")

# Fetch recent runs with skeleton loading
runs_placeholder = st.empty()
with runs_placeholder.container():
    render_skeleton_table(5)

# Fetch recent runs (this will replace skeleton)
recent_runs = fetch_recent_runs(limit=10)

# Clear skeleton
runs_placeholder.empty()

if not recent_runs:
    st.info("No runs yet. Trigger your first run to get started!")
    roasters_list = fetch_roasters_list()
    if roasters_list:
        roaster_options = {roaster["name"]: roaster["id"] for roaster in roasters_list}
        selected_roaster_name = st.selectbox(
            "Select Roaster",
            options=list(roaster_options.keys()),
            key="first_run_roaster_selection",
        )
        if st.button("🚀 Trigger First Run", key="trigger_first_run"):
            selected_roaster_id = roaster_options[selected_roaster_name]
            try:
                with st.spinner("Triggering manual run..."):
                    run_id = trigger_manual_run_sync(selected_roaster_id)
                    st.success(f"✅ Manual run triggered! Run ID: {run_id[:8]}...")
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
                    st.error(f"❌ Failed to trigger run: {error_msg}")
                logger.error(f"Manual run trigger failed: {error_msg}", exc_info=True)
            except Exception as e:
                st.error(f"❌ Failed to trigger manual run: {str(e)}")
                logger.error(f"Manual run trigger failed: {str(e)}", exc_info=True)
    else:
        st.warning("No active roasters found. Please add roasters first.")
else:
    # Display table with proper styling
    # Create header row
    header_cols = st.columns([2, 1, 1, 1, 1])
    with header_cols[0]:
        st.markdown("**Roaster**")
    with header_cols[1]:
        st.markdown("**Status**")
    with header_cols[2]:
        st.markdown("**Products**")
    with header_cols[3]:
        st.markdown("**Errors**")
    with header_cols[4]:
        st.markdown("**Time**")
    
    st.markdown("---")
    
    # Display rows with expandable details
    for i, run in enumerate(recent_runs):
        row_cols = st.columns([2, 1, 1, 1, 1])
        
        with row_cols[0]:
            st.write(run["roaster"])
        with row_cols[1]:
            StatusBadge(run["status"], size="sm")
        with row_cols[2]:
            st.write(str(run["products_processed"]))
        with row_cols[3]:
            st.write(str(run["errors"]))
        with row_cols[4]:
            st.write(run["time"])
        
        # Expandable details using ExpandableTableRow component
        ExpandableTableRow(
            row_data=run,
            details_component=render_run_details,
            is_expanded=False
        )
        
        if i < len(recent_runs) - 1:
            st.markdown("---")

# System status section
st.markdown("---")
st.markdown("### System Status")

col1, col2, col3 = st.columns(3)

with col1:
    last_full = fetch_last_full_cadence()
    if last_full:
        st.write("**Last Full Cadence:**")
        st.write(format_datetime(last_full["started_at"]))
    else:
        st.write("**Last Full Cadence:**")
        st.write("N/A")

with col2:
    st.write("**Next Price Cadence:**")
    st.write("N/A (Scheduler integration pending)")

with col3:
    health = calculate_system_health()
    st.write("**System Health:**")
    if health == "healthy":
        StatusBadge("🟢 Healthy", type="success")
    elif health == "warning":
        StatusBadge("🟡 Warning", type="warning")
    else:
        StatusBadge("🔴 Error", type="error")

# Auto-refresh toggle
st.markdown("---")
col1, col2 = st.columns([3, 1])
with col2:
    auto_refresh = st.checkbox(
        "Auto-refresh (30s)",
        value=st.session_state.auto_refresh_enabled,
        key="auto_refresh_checkbox"
    )
    st.session_state.auto_refresh_enabled = auto_refresh

# Auto-refresh logic
if st.session_state.auto_refresh_enabled:
    import time
    time.sleep(st.session_state.auto_refresh_interval)
    st.rerun()
