"""Roasters page - Manage roasters, view products, trigger manual runs.

This page displays:
- Roaster list table
- Roaster details (expandable)
- Product list (per roaster)
- Manual run trigger
- Configuration editing
"""

import sys
from pathlib import Path

# Add project root to Python path so we can import from src
project_root = Path(__file__).parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import streamlit as st
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import asyncio
import concurrent.futures
import time

from src.database.supabase_client import get_client
from src.utils.logging import get_logger
from src.utils.errors import DatabaseError
from dashboard.components.filter_bar import FilterBar
from dashboard.components.status_badge import StatusBadge
from dashboard.components.tables import ExpandableTableRow, render_skeleton_table
from dashboard.components.forms import (
    EditFormModal,
    build_audit_trail_entry,
    update_notes_raw_with_audit_trail,
)
from src.database.rpc_calls import upsert_coffee, upsert_variant, insert_price

# Initialize logger
logger = get_logger(__name__)

# Page configuration
st.set_page_config(
    page_title="Roasters - ICB Dashboard",
    page_icon="🏪",
    layout="wide",
)

# Initialize session state for filters, pagination, and view state
if "roasters_filters" not in st.session_state:
    st.session_state.roasters_filters = {}
if "roasters_page" not in st.session_state:
    st.session_state.roasters_page = 1
if "roasters_sort_column" not in st.session_state:
    st.session_state.roasters_sort_column = "name"
if "roasters_sort_desc" not in st.session_state:
    st.session_state.roasters_sort_desc = False
if "roasters_applied_filters" not in st.session_state:
    st.session_state.roasters_applied_filters = {}
if "roasters_expanded_rows" not in st.session_state:
    st.session_state.roasters_expanded_rows = set()
if "roasters_view_mode" not in st.session_state:
    st.session_state.roasters_view_mode = "list"  # "list" or "products"
if "roasters_selected_roaster_id" not in st.session_state:
    st.session_state.roasters_selected_roaster_id = None
if "roasters_search_debounce" not in st.session_state:
    st.session_state.roasters_search_debounce = {"last_input": None, "pending_value": None}
if "products_search_debounce" not in st.session_state:
    st.session_state.products_search_debounce = {"last_input": None, "pending_value": None}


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


@st.cache_data(ttl=60)
def fetch_roasters(
    search_term: Optional[str] = None,
    status_filter: Optional[List[str]] = None,
    platform_filter: Optional[List[str]] = None,
    sort_column: str = "name",
    sort_desc: bool = False,
    limit: int = 1000,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Fetch roasters from Supabase with filtering and sorting.
    
    Args:
        search_term: Search term for roaster name (case-insensitive).
        status_filter: List of status values to filter by (active, inactive).
        platform_filter: List of platform values to filter by (shopify, woocommerce).
        sort_column: Column to sort by.
        sort_desc: Sort descending if True.
        limit: Maximum number of roasters to fetch.
        offset: Offset for pagination.
    
    Returns:
        Tuple of (list of roasters, total count).
    """
    try:
        client = get_client()
        
        # Query roasters with joins
        # Note: scrape_runs is nested under product_sources since scrape_runs.source_id → product_sources.id
        query = client.table("roasters").select(
            "*, product_sources(*, scrape_runs(*)), coffees(id, status)",
            count="exact"
        )
        
        # Apply status filter
        if status_filter:
            if "active" in status_filter and "inactive" not in status_filter:
                query = query.eq("is_active", True)
            elif "inactive" in status_filter and "active" not in status_filter:
                query = query.eq("is_active", False)
        
        # Apply sorting
        if sort_desc:
            query = query.order(sort_column, desc=True)
        else:
            query = query.order(sort_column, desc=False)
        
        # Apply limit and offset
        query = query.range(offset, offset + limit - 1)
        
        response = query.execute()
        
        roasters = []
        for roaster in response.data:
            # Extract platform from product_sources
            platform = "Unknown"
            platform_color = "#E0E0E0"
            base_url = ""
            products_endpoint = ""
            if roaster.get("product_sources") and isinstance(roaster["product_sources"], list) and len(roaster["product_sources"]) > 0:
                product_source = roaster["product_sources"][0]
                platform_raw = product_source.get("platform", "")
                if platform_raw:
                    platform = platform_raw.capitalize()
                    if platform_raw.lower() == "shopify":
                        platform_color = "#1E88E5"
                    elif platform_raw.lower() == "woocommerce":
                        platform_color = "#43A047"
                base_url = product_source.get("base_url", "")
                products_endpoint = product_source.get("products_endpoint", "")
            
            # Extract last run from scrape_runs (nested under product_sources)
            last_run = None
            last_run_time = None
            all_runs = []
            if roaster.get("product_sources") and isinstance(roaster["product_sources"], list):
                for product_source in roaster["product_sources"]:
                    if product_source.get("scrape_runs") and isinstance(product_source["scrape_runs"], list):
                        all_runs.extend(product_source["scrape_runs"])
            
            if all_runs:
                runs = sorted(
                    [r for r in all_runs if r.get("started_at")],
                    key=lambda x: x.get("started_at", ""),
                    reverse=True
                )
                if runs:
                    last_run = runs[0]
                    last_run_time = last_run.get("started_at")
            
            # Calculate product counts from coffees
            active_count = 0
            discontinued_count = 0
            if roaster.get("coffees") and isinstance(roaster["coffees"], list):
                for coffee in roaster["coffees"]:
                    coffee_status = coffee.get("status", "").lower()
                    if coffee_status == "active":
                        active_count += 1
                    elif coffee_status == "discontinued":
                        discontinued_count += 1
            
            # Apply search filter
            if search_term:
                search_lower = search_term.lower()
                if search_lower not in roaster.get("name", "").lower():
                    continue
            
            # Apply platform filter
            if platform_filter:
                platform_lower = platform.lower()
                if platform_lower not in [p.lower() for p in platform_filter]:
                    continue
            
            roasters.append({
                "id": roaster["id"],
                "name": roaster.get("name", "Unknown"),
                "platform": platform,
                "platform_color": platform_color,
                "status": "Active" if roaster.get("is_active", False) else "Inactive",
                "products_count": active_count + discontinued_count,
                "active_count": active_count,
                "discontinued_count": discontinued_count,
                "last_run": last_run_time,
                "last_run_relative": format_relative_time(last_run_time) if last_run_time else "Never",
                "base_url": base_url,
                "products_endpoint": products_endpoint,
                "product_source_id": roaster["product_sources"][0]["id"] if roaster.get("product_sources") and len(roaster["product_sources"]) > 0 else None,
            })
        
        # Apply search and platform filters in Python (after fetching)
        # Note: Search and platform filters are already applied above
        
        # Sort roasters
        if sort_column == "name":
            roasters.sort(key=lambda x: x.get("name", "").lower(), reverse=sort_desc)
        elif sort_column == "platform":
            roasters.sort(key=lambda x: x.get("platform", "").lower(), reverse=sort_desc)
        elif sort_column == "status":
            roasters.sort(key=lambda x: x.get("status", "").lower(), reverse=sort_desc)
        elif sort_column == "products_count":
            roasters.sort(key=lambda x: x.get("products_count", 0), reverse=sort_desc)
        elif sort_column == "last_run":
            roasters.sort(key=lambda x: x.get("last_run", ""), reverse=sort_desc)
        
        total_count = len(roasters)  # Approximate count
        
        return roasters, total_count
    except Exception as e:
        logger.error(f"Failed to fetch roasters: {str(e)}", exc_info=True)
        return [], 0


@st.cache_data(ttl=60)
def fetch_products(
    roaster_id: str,
    search_term: Optional[str] = None,
    status_filter: Optional[List[str]] = None,
    limit: int = 1000,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Fetch products (coffees) for a roaster with filtering.
    
    Args:
        roaster_id: Roaster ID to fetch products for.
        search_term: Search term for product name (case-insensitive).
        status_filter: List of status values to filter by (active, discontinued).
        limit: Maximum number of products to fetch.
        offset: Offset for pagination.
    
    Returns:
        Tuple of (list of products, total count).
    """
    try:
        client = get_client()
        
        # Query coffees with variants and prices joined
        query = client.table("coffees").select(
            "*, variants(*, prices(*))",
            count="exact"
        ).eq("roaster_id", roaster_id)
        
        # Apply status filter
        if status_filter:
            if "active" in status_filter and "discontinued" not in status_filter:
                query = query.eq("status", "active")
            elif "discontinued" in status_filter and "active" not in status_filter:
                query = query.eq("status", "discontinued")
            elif "active" in status_filter and "discontinued" in status_filter:
                query = query.in_("status", ["active", "discontinued"])
        
        # Apply limit and offset
        query = query.range(offset, offset + limit - 1)
        
        response = query.execute()
        
        products = []
        for coffee in response.data:
            # Extract variant count and price range
            variants_list = coffee.get("variants", []) if isinstance(coffee.get("variants"), list) else []
            variant_count = len(variants_list)
            
            # Calculate price range from variants
            prices = []
            for variant in variants_list:
                if variant.get("price_current"):
                    prices.append(float(variant["price_current"]))
                # Also check prices table
                if variant.get("prices") and isinstance(variant["prices"], list):
                    for price_record in variant["prices"]:
                        if price_record.get("price"):
                            prices.append(float(price_record["price"]))
            
            price_min = min(prices) if prices else None
            price_max = max(prices) if prices else None
            price_range = f"₹{price_min:.2f} - ₹{price_max:.2f}" if price_min and price_max else "N/A"
            if price_min == price_max:
                price_range = f"₹{price_min:.2f}"
            
            # Get last updated time
            last_updated = coffee.get("updated_at", coffee.get("created_at", ""))
            
            # Apply search filter
            if search_term:
                search_lower = search_term.lower()
                if search_lower not in coffee.get("name", "").lower():
                    continue
            
            products.append({
                "id": coffee["id"],
                "name": coffee.get("name", "Unknown"),
                "description": coffee.get("description_md", ""),
                "roast_level": coffee.get("roast_level"),
                "process": coffee.get("process"),
                "bean_species": coffee.get("bean_species"),
                "status": coffee.get("status", "active"),
                "tags": coffee.get("tags", []),
                "variant_count": variant_count,
                "price_range": price_range,
                "last_updated": last_updated,
                "last_updated_relative": format_relative_time(last_updated) if last_updated else "Never",
                "variants": variants_list,
                "full_data": coffee,  # Store full coffee data for detail view
            })
        
        # Sort by name by default
        products.sort(key=lambda x: x.get("name", "").lower())
        
        total_count = len(products)
        
        return products, total_count
    except Exception as e:
        logger.error(f"Failed to fetch products: {str(e)}", exc_info=True)
        return [], 0


@st.cache_data(ttl=300)
def fetch_enum_options() -> Dict[str, List[str]]:
    """Fetch enum options from database schema.
    
    Returns:
        Dictionary mapping enum type to list of values.
    """
    # Enum values from docs/db/enums.md
    # These match the database enum definitions
    return {
        "roast_level": ["light", "light_medium", "medium", "medium_dark", "dark"],
        "process": [
            "washed", "natural", "honey", "pulped_natural", "monsooned",
            "wet_hulled", "anaerobic", "carbonic_maceration", "double_fermented",
            "experimental", "other"
        ],
        "bean_species": [
            "arabica", "robusta", "liberica", "blend",
            "arabica_80_robusta_20", "arabica_70_robusta_30",
            "arabica_60_robusta_40", "arabica_50_robusta_50",
            "robusta_80_arabica_20", "arabica_chicory",
            "robusta_chicory", "blend_chicory", "filter_coffee_mix"
        ],
        "grind": [
            "whole", "filter", "espresso", "omni", "other",
            "turkish", "moka pot", "cold_brew", "aeropress", "channi",
            "coffee filter", "french press", "south indian filter",
            "pour over", "syphon"
        ],
        "status": ["active", "seasonal", "discontinued", "draft", "hidden", "coming_soon", "archived"]
    }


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
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, trigger_manual_run(roaster_id))
                run_id = future.result()
        else:
            run_id = loop.run_until_complete(trigger_manual_run(roaster_id))
        
        return run_id
    except Exception as e:
        logger.error(f"Failed to trigger manual run: {str(e)}", exc_info=True)
        raise


def render_roaster_details(roaster_data: Dict[str, Any]) -> None:
    """Render expandable roaster details.
    
    Args:
        roaster_data: Roaster data dictionary.
    """
    st.markdown('<div class="expandable-details-container">', unsafe_allow_html=True)
    
    # Configuration section
    st.write("**Configuration:**")
    st.write(f"Base URL: {roaster_data.get('base_url', 'N/A')}")
    st.write(f"Products Endpoint: {roaster_data.get('products_endpoint', 'N/A')}")
    
    # Statistics section
    st.write("**Statistics:**")
    st.write(f"Last Run: {roaster_data.get('last_run_relative', 'Never')}")
    st.write(f"Active Products: {roaster_data.get('active_count', 0)}")
    st.write(f"Discontinued Products: {roaster_data.get('discontinued_count', 0)}")
    st.write(f"Total Products: {roaster_data.get('products_count', 0)}")
    
    # Actions section
    st.write("**Actions:**")
    action_cols = st.columns(3)
    
    # View Products button
    with action_cols[0]:
        if st.button("View Products", key=f"view_products_{roaster_data['id']}", use_container_width=True):
            st.session_state.roasters_view_mode = "products"
            st.session_state.roasters_selected_roaster_id = roaster_data["id"]
            st.rerun()
    
    # Edit Config button (placeholder for future story)
    with action_cols[1]:
        if st.button("Edit Config", key=f"edit_config_{roaster_data['id']}", use_container_width=True):
            st.info("Config edit modal coming in future story")
    
    # Trigger Run button
    with action_cols[2]:
        trigger_key = f"trigger_run_{roaster_data['id']}"
        has_product_source = roaster_data.get("product_source_id") is not None
        
        if not has_product_source:
            st.button(
                "Trigger Run",
                key=trigger_key,
                use_container_width=True,
                disabled=True,
                help="⚠️ No product source configured. Please create a product_sources record for this roaster first."
            )
            st.caption("⚠️ Product source required")
        else:
            if st.button("Trigger Run", key=trigger_key, use_container_width=True):
                try:
                    with st.spinner("Triggering manual run..."):
                        run_id = trigger_manual_run_sync(roaster_data["id"])
                        st.success(f"✅ Run triggered! Run ID: {str(run_id)[:8]}...")
                        st.rerun()
                except ValueError as e:
                    error_msg = str(e)
                    if "No product source found" in error_msg:
                        roaster_name = roaster_data.get("name", "Unknown")
                        roaster_id = roaster_data.get("id", "N/A")
                        st.error("❌ **No Product Source Configured**")
                        st.warning(
                            f"**Roaster:** {roaster_name}\n"
                            f"**Roaster ID:** `{roaster_id}`\n\n"
                            "This roaster doesn't have a product source configured. "
                            "You need to create a `product_sources` record before you can trigger scraping runs.\n\n"
                            "**To fix this:**\n"
                            "1. Go to your Supabase database\n"
                            "2. Insert a record into the `product_sources` table:\n"
                            f"   - `roaster_id`: `{roaster_id}` (use this exact ID)\n"
                            f"   - `base_url`: The roaster's website URL (e.g., 'https://example.com')\n"
                            "   - `platform`: 'shopify' or 'woocommerce'\n"
                            "   - `products_endpoint`: '/products.json' (Shopify) or '/wp-json/wc/v3/products' (WooCommerce)\n\n"
                            "**Example SQL:**\n"
                            f"```sql\n"
                            f"INSERT INTO product_sources (\n"
                            f"    id, roaster_id, base_url, platform, products_endpoint\n"
                            f") VALUES (\n"
                            f"    gen_random_uuid(),\n"
                            f"    '{roaster_id}',\n"
                            f"    'https://example.com',\n"
                            f"    'shopify',\n"
                            f"    '/products.json'\n"
                            f");\n"
                            f"```\n\n"
                            "After adding the product source, click the 🔄 refresh button above to update the list.\n\n"
                            "See `docs/getting-started-scraping.md` for detailed instructions."
                        )
                    else:
                        st.error(f"❌ Failed to trigger run: {error_msg}")
                    logger.error(f"Trigger run failed: {error_msg}", exc_info=True)
                except Exception as e:
                    st.error(f"❌ Failed to trigger run: {str(e)}")
                    logger.error(f"Trigger run failed: {str(e)}", exc_info=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_roaster_row(roaster: Dict[str, Any]) -> None:
    """Render a single roaster row in the table.
    
    Args:
        roaster: Roaster data dictionary.
    """
    row_cols = st.columns([2, 1, 1, 1, 1])
    
    with row_cols[0]:
        st.write(roaster["name"])
    
    with row_cols[1]:
        # Platform badge with custom color
        platform = roaster["platform"]
        platform_color = roaster.get("platform_color", "#E0E0E0")
        st.markdown(
            f'<span class="status-badge" style="background-color: {platform_color}; color: white; padding: 4px 8px; border-radius: 4px; font-size: 0.85em;">{platform}</span>',
            unsafe_allow_html=True
        )
    
    with row_cols[2]:
        status = roaster["status"]
        status_type = "success" if status == "Active" else "error"
        StatusBadge(status, type=status_type, size="sm")
    
    with row_cols[3]:
        st.write(str(roaster["products_count"]))
    
    with row_cols[4]:
        st.write(roaster["last_run_relative"])
    
    # Expandable details
    row_id = roaster["id"]
    is_expanded = row_id in st.session_state.roasters_expanded_rows
    
    # Add expand/collapse button
    st.markdown("---")
    col1, col2 = st.columns([5, 1])
    with col2:
        chevron = "▼" if is_expanded else "▶"
        if st.button(f"{chevron} Details", key=f"toggle_{row_id}", use_container_width=True):
            if is_expanded:
                st.session_state.roasters_expanded_rows.discard(row_id)
            else:
                st.session_state.roasters_expanded_rows.add(row_id)
            st.rerun()
    
    # Display expanded details if row is expanded
    if row_id in st.session_state.roasters_expanded_rows:
        render_roaster_details(roaster)
        st.markdown("---")


def render_product_detail_view(coffee_data: Dict[str, Any]) -> None:
    """Render product detail view (expandable or modal).
    
    Args:
        coffee_data: Coffee data dictionary.
    """
    st.markdown("### Product Details")
    
    # Coffee fields
    st.write("**Coffee Information:**")
    st.write(f"**Name:** {coffee_data.get('name', 'N/A')}")
    st.write(f"**Description:** {coffee_data.get('description', 'N/A')}")
    st.write(f"**Roast Level:** {coffee_data.get('roast_level', 'N/A')}")
    st.write(f"**Process:** {coffee_data.get('process', 'N/A')}")
    st.write(f"**Bean Species:** {coffee_data.get('bean_species', 'N/A')}")
    st.write(f"**Status:** {coffee_data.get('status', 'N/A')}")
    
    tags = coffee_data.get('tags', [])
    if tags:
        st.write(f"**Tags:** {', '.join(tags)}")
    
    # Variant list
    variants = coffee_data.get('variants', [])
    if variants:
        st.write("**Variants:**")
        for variant in variants:
            st.write(f"- Weight: {variant.get('weight_g', 'N/A')}g, "
                    f"Grind: {variant.get('grind', 'N/A')}, "
                    f"Price: ₹{variant.get('price_current', 'N/A')}, "
                    f"In Stock: {'Yes' if variant.get('in_stock') else 'No'}")


def render_products_view(roaster_id: str) -> None:
    """Render products view for a roaster.
    
    Args:
        roaster_id: Roaster ID to display products for.
    """
    st.title("📦 Products")
    
    # Back button
    if st.button("← Back to Roasters", key="back_to_roasters"):
        st.session_state.roasters_view_mode = "list"
        st.session_state.roasters_selected_roaster_id = None
        st.session_state.products_page = 1
        st.session_state.products_filters = {}
        st.session_state.products_applied_filters = {}
        st.rerun()
    
    # Search bar
    search_term = st.text_input(
        "Search products",
        key="products_search_input",
        placeholder="Search by name...",
        value=st.session_state.products_filters.get("search", "")
    )
    if search_term != st.session_state.products_filters.get("search"):
        st.session_state.products_filters["search"] = search_term
        st.session_state.products_page = 1
        st.rerun()
    
    # Filter bar configuration
    filter_configs = [
        {
            "key": "status",
            "label": "Status",
            "type": "multiselect",
            "options": [
                {"label": "Active", "value": "active"},
                {"label": "Discontinued", "value": "discontinued"},
            ],
            "defaultValue": st.session_state.products_applied_filters.get("status", []),
        },
    ]
    
    def handle_products_filter_apply(filter_values: Dict[str, Any]) -> None:
        """Handle product filter apply action."""
        status_labels = filter_values.get("status", [])
        status_values = []
        for label in status_labels:
            if label == "Active":
                status_values.append("active")
            elif label == "Discontinued":
                status_values.append("discontinued")
        st.session_state.products_filters["status"] = status_values
        st.session_state.products_page = 1
        st.session_state.products_applied_filters = st.session_state.products_filters.copy()
    
    def handle_products_filter_reset() -> None:
        """Handle product filter reset action."""
        st.session_state.products_filters = {}
        st.session_state.products_applied_filters = {}
        st.session_state.products_page = 1
        st.rerun()
    
    # Display filter bar
    filter_values = FilterBar(filter_configs, onApply=handle_products_filter_apply, onReset=handle_products_filter_reset)
    
    # Get applied filters
    applied_filters = st.session_state.products_applied_filters
    search_term_applied = applied_filters.get("search") or st.session_state.products_filters.get("search", "")
    status_filter = applied_filters.get("status", [])
    
    # Fetch products with skeleton loading
    products_placeholder = st.empty()
    with products_placeholder.container():
        render_skeleton_table(5)
    
    # Fetch products
    products, total_count = fetch_products(
        roaster_id=roaster_id,
        search_term=search_term_applied if search_term_applied else None,
        status_filter=status_filter if status_filter else None,
        limit=1000,
        offset=0,
    )
    
    # Clear skeleton
    products_placeholder.empty()
    
    # Pagination
    items_per_page = 50
    total_items = len(products)
    total_pages = (total_items + items_per_page - 1) // items_per_page if total_items > 0 else 1
    current_page = st.session_state.products_page
    
    # Get current page products
    start_idx = (current_page - 1) * items_per_page
    end_idx = start_idx + items_per_page
    current_products = products[start_idx:end_idx]
    
    # Display products table
    if not current_products:
        st.info("No products found. Try adjusting your filters.")
        active_filter_count = len(status_filter) + (1 if search_term_applied else 0)
        if active_filter_count > 0:
            if st.button("Clear Filters", key="clear_products_filters"):
                handle_products_filter_reset()
                st.rerun()
    else:
        # Table header
        header_cols = st.columns([2, 1, 1, 1, 1, 1])
        with header_cols[0]:
            st.markdown("**Name**")
        with header_cols[1]:
            st.markdown("**Variants**")
        with header_cols[2]:
            st.markdown("**Price Range**")
        with header_cols[3]:
            st.markdown("**Status**")
        with header_cols[4]:
            st.markdown("**Last Updated**")
        with header_cols[5]:
            st.markdown("**Actions**")
        
        st.markdown("---")
        
        # Display products
        for product in current_products:
            row_cols = st.columns([2, 1, 1, 1, 1, 1])
            
            with row_cols[0]:
                st.write(product["name"])
            
            with row_cols[1]:
                st.write(str(product["variant_count"]))
            
            with row_cols[2]:
                st.write(product["price_range"])
            
            with row_cols[3]:
                status = product["status"]
                status_type = "success" if status == "active" else "error"
                StatusBadge(status.capitalize(), type=status_type, size="sm")
            
            with row_cols[4]:
                st.write(product["last_updated_relative"])
            
            with row_cols[5]:
                # Edit button
                if st.button("Edit", key=f"edit_product_{product['id']}", use_container_width=True):
                    st.session_state.edit_modal_open = True
                    st.session_state.edit_modal_coffee_id = product["id"]
                    st.rerun()
            
            # Expandable product details
            product_id = product["id"]
            is_expanded = product_id in st.session_state.products_expanded_rows
            
            st.markdown("---")
            col1, col2 = st.columns([5, 1])
            with col2:
                chevron = "▼" if is_expanded else "▶"
                if st.button(f"{chevron} Details", key=f"toggle_product_{product_id}", use_container_width=True):
                    if is_expanded:
                        st.session_state.products_expanded_rows.discard(product_id)
                    else:
                        st.session_state.products_expanded_rows.add(product_id)
                    st.rerun()
            
            # Display expanded details if row is expanded
            if product_id in st.session_state.products_expanded_rows:
                render_product_detail_view(product)
                st.markdown("---")
        
        # Pagination controls
        if total_pages > 1:
            col1, col2, col3 = st.columns([1, 2, 1])
            with col2:
                page_num = st.number_input(
                    "Page",
                    min_value=1,
                    max_value=total_pages,
                    value=current_page,
                    key="products_page_input",
                )
                if page_num != current_page:
                    st.session_state.products_page = page_num
                    st.rerun()


# Main page content
st.title("🏪 Roasters")

st.markdown("Manage roasters, view products, and trigger manual runs.")

# Initialize session state for product view
if "products_filters" not in st.session_state:
    st.session_state.products_filters = {}
if "products_page" not in st.session_state:
    st.session_state.products_page = 1
if "products_applied_filters" not in st.session_state:
    st.session_state.products_applied_filters = {}
if "products_expanded_rows" not in st.session_state:
    st.session_state.products_expanded_rows = set()
if "products_selected_coffee_id" not in st.session_state:
    st.session_state.products_selected_coffee_id = None
if "edit_modal_open" not in st.session_state:
    st.session_state.edit_modal_open = False
if "edit_modal_coffee_id" not in st.session_state:
    st.session_state.edit_modal_coffee_id = None

# Check if edit modal is open
if st.session_state.edit_modal_open and st.session_state.edit_modal_coffee_id:
    # Fetch coffee data for editing
    try:
        client = get_client()
        coffee_response = client.table("coffees").select(
            "*, variants(*, prices(*))"
        ).eq("id", st.session_state.edit_modal_coffee_id).execute()
        
        if coffee_response.data and len(coffee_response.data) > 0:
            coffee_data = coffee_response.data[0]
            roaster_id = coffee_data.get("roaster_id")
            
            # Get enum options
            enum_options = fetch_enum_options()
            
            # Build form fields
            fields = []
            
            # Coffee fields
            fields.append({
                "key": "name",
                "label": "Name",
                "type": "text",
                "required": True,
            })
            fields.append({
                "key": "description",
                "label": "Description",
                "type": "textarea",
                "required": False,
            })
            fields.append({
                "key": "roast_level",
                "label": "Roast Level",
                "type": "select",
                "required": True,
                "options": [{"label": opt.replace("_", " ").title(), "value": opt} for opt in enum_options["roast_level"]],
            })
            fields.append({
                "key": "process",
                "label": "Process",
                "type": "select",
                "required": True,
                "options": [{"label": opt.replace("_", " ").title(), "value": opt} for opt in enum_options["process"]],
            })
            fields.append({
                "key": "bean_species",
                "label": "Bean Species",
                "type": "select",
                "required": True,
                "options": [{"label": opt.replace("_", " ").title(), "value": opt} for opt in enum_options["bean_species"]],
            })
            fields.append({
                "key": "status",
                "label": "Status",
                "type": "select",
                "required": True,
                "options": [{"label": opt.replace("_", " ").title(), "value": opt} for opt in enum_options["status"]],
            })
            fields.append({
                "key": "tags",
                "label": "Tags",
                "type": "multiselect",
                "required": False,
                "options": [{"label": tag, "value": tag} for tag in (coffee_data.get("tags", []) or [])],
            })
            
            # Add variant fields
            variants = coffee_data.get("variants", []) or []
            variant_initial_values = {}
            for idx, variant in enumerate(variants):
                variant_prefix = f"variant_{idx}_"
                variant_initial_values[f"{variant_prefix}weight_g"] = variant.get("weight_g", 0)
                variant_initial_values[f"{variant_prefix}grind"] = variant.get("grind", "")
                variant_initial_values[f"{variant_prefix}price"] = variant.get("price_current", 0.0)
                variant_initial_values[f"{variant_prefix}in_stock"] = variant.get("in_stock", False)
                variant_initial_values[f"{variant_prefix}variant_id"] = variant.get("id", "")
            
            # Build initial values
            initial_values = {
                "name": coffee_data.get("name", ""),
                "description": coffee_data.get("description_md", ""),
                "roast_level": coffee_data.get("roast_level", ""),
                "process": coffee_data.get("process", ""),
                "bean_species": coffee_data.get("bean_species", ""),
                "status": coffee_data.get("status", "active"),
                "tags": coffee_data.get("tags", []) or [],
            }
            initial_values.update(variant_initial_values)
            
            # Store variants data for reference
            if "edit_modal_variants_data" not in st.session_state:
                st.session_state.edit_modal_variants_data = variants
            
            # Store coffee data and variants for save
            if "edit_modal_coffee_full_data" not in st.session_state:
                st.session_state.edit_modal_coffee_full_data = coffee_data
            if "edit_modal_roaster_id" not in st.session_state:
                st.session_state.edit_modal_roaster_id = roaster_id
            
            def validate_form(form_data: Dict[str, Any]) -> Dict[str, str]:
                """Validate form data including enum validation.
                
                Args:
                    form_data: Form data dictionary.
                
                Returns:
                    Dictionary of validation errors (field -> error message).
                """
                errors = {}
                enum_options = fetch_enum_options()
                
                # Validate required coffee fields
                if not form_data.get("name"):
                    errors["name"] = "Name is required"
                
                if not form_data.get("roast_level"):
                    errors["roast_level"] = "Roast level is required"
                elif form_data.get("roast_level") not in enum_options["roast_level"]:
                    errors["roast_level"] = f"Invalid roast level. Must be one of: {', '.join(enum_options['roast_level'])}"
                
                if not form_data.get("process"):
                    errors["process"] = "Process is required"
                elif form_data.get("process") not in enum_options["process"]:
                    errors["process"] = f"Invalid process. Must be one of: {', '.join(enum_options['process'])}"
                
                if not form_data.get("bean_species"):
                    errors["bean_species"] = "Bean species is required"
                elif form_data.get("bean_species") not in enum_options["bean_species"]:
                    errors["bean_species"] = f"Invalid bean species. Must be one of: {', '.join(enum_options['bean_species'])}"
                
                if not form_data.get("status"):
                    errors["status"] = "Status is required"
                elif form_data.get("status") not in enum_options["status"]:
                    errors["status"] = f"Invalid status. Must be one of: {', '.join(enum_options['status'])}"
                
                # Validate variant fields
                variants_data = st.session_state.get("edit_modal_variants_data", [])
                for idx, variant in enumerate(variants_data):
                    variant_prefix = f"variant_{idx}_"
                    
                    weight_g = form_data.get(f"{variant_prefix}weight_g", 0)
                    if not weight_g or weight_g <= 0:
                        errors[f"{variant_prefix}weight_g"] = "Weight must be greater than 0"
                    
                    grind = form_data.get(f"{variant_prefix}grind", "")
                    if grind and grind not in enum_options["grind"]:
                        errors[f"{variant_prefix}grind"] = f"Invalid grind. Must be one of: {', '.join(enum_options['grind'])}"
                    
                    price = form_data.get(f"{variant_prefix}price", 0.0)
                    if not price or price <= 0:
                        errors[f"{variant_prefix}price"] = "Price must be greater than 0"
                
                return errors
            
            def handle_save(form_data: Dict[str, Any]) -> None:
                """Handle form submission with audit trail."""
                try:
                    username = form_data.get("_username", "")
                    initial_vals = form_data.get("_initial_values", {})
                    
                    # Collect variant field values from session state (they're stored separately)
                    variants_data = st.session_state.get("edit_modal_variants_data", [])
                    for idx, variant in enumerate(variants_data):
                        variant_prefix = f"variant_{idx}_"
                        # Get values from session state
                        form_data[f"{variant_prefix}weight_g"] = st.session_state.get(f"{variant_prefix}weight_g", variant.get("weight_g", 0))
                        form_data[f"{variant_prefix}grind"] = st.session_state.get(f"{variant_prefix}grind", variant.get("grind", ""))
                        form_data[f"{variant_prefix}price"] = st.session_state.get(f"{variant_prefix}price", variant.get("price_current", 0.0))
                        form_data[f"{variant_prefix}in_stock"] = st.session_state.get(f"{variant_prefix}in_stock", variant.get("in_stock", False))
                        form_data[f"{variant_prefix}variant_id"] = st.session_state.get(f"{variant_prefix}variant_id", variant.get("id", ""))
                    
                    # Calculate changes
                    changes = {}
                    for key, new_value in form_data.items():
                        if key.startswith("_") or key.startswith("variant_"):
                            continue
                        old_value = initial_vals.get(key)
                        if new_value != old_value:
                            changes[key] = {"old": old_value, "new": new_value}
                    
                    # Get current notes_raw
                    coffee_full_data = st.session_state.get("edit_modal_coffee_full_data", {})
                    current_notes_raw = coffee_full_data.get("notes_raw")
                    
                    # Build audit trail entry
                    if changes:
                        audit_entry = build_audit_trail_entry(username, changes)
                        updated_notes_raw = update_notes_raw_with_audit_trail(current_notes_raw, audit_entry)
                    else:
                        updated_notes_raw = current_notes_raw
                    
                    # Prepare coffee data for RPC call
                    coffee_rpc_data = {
                        "p_roaster_id": st.session_state.edit_modal_roaster_id,
                        "p_platform_product_id": coffee_full_data.get("platform_product_id", ""),
                        "p_name": form_data["name"],
                        "p_slug": coffee_full_data.get("slug", form_data["name"].lower().replace(" ", "-")),
                        "p_description_md": form_data.get("description", ""),
                        "p_direct_buy_url": coffee_full_data.get("direct_buy_url", ""),
                        "p_bean_species": form_data["bean_species"],
                        "p_process": form_data["process"],
                        "p_roast_level": form_data["roast_level"],
                        "p_process_raw": coffee_full_data.get("process_raw", ""),
                        "p_roast_level_raw": coffee_full_data.get("roast_level_raw", ""),
                        "p_roast_style_raw": coffee_full_data.get("roast_style_raw", ""),
                        "p_status": form_data["status"],
                        "p_tags": form_data.get("tags", []),
                        "p_notes_raw": updated_notes_raw,
                    }
                    
                    # Update coffee
                    coffee_id = upsert_coffee(coffee_rpc_data)
                    
                    # Update variants if changed
                    variants_data = st.session_state.get("edit_modal_variants_data", [])
                    original_variants = {v.get("id"): v for v in variants_data}
                    
                    for idx, variant in enumerate(variants_data):
                        variant_prefix = f"variant_{idx}_"
                        variant_id = variant.get("id", "")
                        
                        # Get form values for this variant
                        new_weight_g = form_data.get(f"{variant_prefix}weight_g")
                        new_grind = form_data.get(f"{variant_prefix}grind")
                        new_price = form_data.get(f"{variant_prefix}price")
                        new_in_stock = form_data.get(f"{variant_prefix}in_stock", False)
                        
                        # Check if variant changed
                        original_weight = variant.get("weight_g", 0)
                        original_grind = variant.get("grind", "")
                        original_price = variant.get("price_current", 0.0)
                        original_in_stock = variant.get("in_stock", False)
                        
                        variant_changed = (
                            new_weight_g != original_weight or
                            new_grind != original_grind or
                            new_price != original_price or
                            new_in_stock != original_in_stock
                        )
                        
                        if variant_changed:
                            # Update variant
                            variant_rpc_data = {
                                "p_coffee_id": coffee_id,
                                "p_sku": variant.get("sku", ""),
                                "p_weight_g": int(new_weight_g) if new_weight_g else original_weight,
                                "p_platform_variant_id": variant.get("platform_variant_id"),
                                "p_grind": new_grind if new_grind else None,
                                "p_in_stock": new_in_stock,
                                "p_currency": variant.get("currency", "INR"),
                            }
                            
                            # Add optional fields if present
                            if variant.get("pack_count"):
                                variant_rpc_data["p_pack_count"] = variant.get("pack_count")
                            if variant.get("compare_at_price"):
                                variant_rpc_data["p_compare_at_price"] = variant.get("compare_at_price")
                            
                            updated_variant_id = upsert_variant(variant_rpc_data)
                            
                            # Update price if changed
                            if new_price and new_price != original_price:
                                price_rpc_data = {
                                    "p_variant_id": updated_variant_id,
                                    "p_price": float(new_price),
                                    "p_currency": variant.get("currency", "INR"),
                                }
                                if variant.get("compare_at_price"):
                                    price_rpc_data["p_compare_at_price"] = variant.get("compare_at_price")
                                
                                insert_price(price_rpc_data)
                                
                                # Track price change in audit trail
                                if "price" not in changes:
                                    changes["price"] = {}
                                if variant_id not in changes["price"]:
                                    changes["price"][variant_id] = {}
                                changes["price"][variant_id] = {
                                    "old": original_price,
                                    "new": new_price
                                }
                            
                            # Track variant changes in audit trail
                            variant_changes = {}
                            if new_weight_g != original_weight:
                                variant_changes["weight_g"] = {"old": original_weight, "new": new_weight_g}
                            if new_grind != original_grind:
                                variant_changes["grind"] = {"old": original_grind, "new": new_grind}
                            if new_in_stock != original_in_stock:
                                variant_changes["in_stock"] = {"old": original_in_stock, "new": new_in_stock}
                            
                            if variant_changes:
                                if "variants" not in changes:
                                    changes["variants"] = {}
                                changes["variants"][variant_id] = variant_changes
                    
                    # Update audit trail with variant changes if any
                    if changes and ("variants" in changes or "price" in changes):
                        # Rebuild audit trail entry with all changes including variants
                        audit_entry = build_audit_trail_entry(username, changes)
                        # Get updated notes_raw (coffee was already updated, but we need to update again with variant changes)
                        updated_notes_raw = update_notes_raw_with_audit_trail(updated_notes_raw, audit_entry)
                        
                        # Update coffee again with complete audit trail
                        coffee_rpc_data["p_notes_raw"] = updated_notes_raw
                        upsert_coffee(coffee_rpc_data)
                    
                    # Success
                    st.success("✅ Product updated successfully!")
                    
                    # Store previous values for undo (store full coffee data for restoration)
                    st.session_state["undo_previous_values"] = initial_vals.copy()
                    st.session_state["undo_coffee_id"] = coffee_id
                    st.session_state["undo_timestamp"] = datetime.now()
                    st.session_state["undo_roaster_id"] = st.session_state.edit_modal_roaster_id
                    st.session_state["undo_coffee_full_data"] = coffee_full_data.copy()
                    # Store undo state flag to show undo button in modal if still open (AC9)
                    st.session_state["undo_show_in_modal"] = True
                    
                    # Add undo entry to audit trail
                    undo_changes = {f"undo_{k}": {"old": new_value, "new": old_value} for k, (old_value, new_value) in changes.items()}
                    if undo_changes:
                        undo_audit_entry = build_audit_trail_entry(username, undo_changes)
                        # Note: We don't update notes_raw here - undo will restore previous notes_raw
                    
                    # Don't close modal immediately - show undo button in modal first (AC9)
                    # Modal will close after undo button expires or is clicked
                    # Keep modal open to show undo button
                    st.session_state.edit_modal_coffee_id = coffee_id  # Keep ID for undo
                    # Keep edit_modal_coffee_full_data for undo functionality
                    st.rerun()
                    
                except Exception as e:
                    logger.error(f"Failed to save product: {str(e)}", exc_info=True)
                    st.error(f"❌ Failed to save: {str(e)}")
                    raise
            
            def handle_cancel() -> None:
                """Handle form cancellation."""
                st.session_state.edit_modal_open = False
                st.session_state.edit_modal_coffee_id = None
                st.session_state.edit_modal_coffee_full_data = {}
                st.rerun()
            
            # Handle undo trigger from modal (AC9)
            if st.session_state.get("undo_trigger_from_modal", False):
                st.session_state["undo_trigger_from_modal"] = False
                # Trigger undo logic (same as products page undo)
                try:
                    prev_vals = st.session_state.get("undo_previous_values", {})
                    coffee_full_data = st.session_state.get("undo_coffee_full_data", {})
                    roaster_id = st.session_state.get("undo_roaster_id")
                    
                    # Build undo changes for audit trail
                    undo_changes = {}
                    for key, old_value in prev_vals.items():
                        new_value = coffee_full_data.get(key, "")
                        if old_value != new_value:
                            undo_changes[key] = {"old": new_value, "new": old_value}
                    
                    # Get current notes_raw (before the change we're undoing)
                    current_notes_raw = coffee_full_data.get("notes_raw")
                    if current_notes_raw and isinstance(current_notes_raw, dict):
                        manual_corrections = current_notes_raw.get("manual_corrections", [])
                        if manual_corrections and len(manual_corrections) > 0:
                            manual_corrections = manual_corrections[:-1]
                            current_notes_raw["manual_corrections"] = manual_corrections
                    
                    # Add undo entry to audit trail
                    if undo_changes:
                        undo_username = "system"
                        undo_audit_entry = build_audit_trail_entry(undo_username, undo_changes)
                        updated_notes_raw = update_notes_raw_with_audit_trail(current_notes_raw, undo_audit_entry)
                    else:
                        updated_notes_raw = current_notes_raw
                    
                    # Restore coffee
                    coffee_rpc_data = {
                        "p_roaster_id": roaster_id,
                        "p_platform_product_id": coffee_full_data.get("platform_product_id", ""),
                        "p_name": prev_vals.get("name", ""),
                        "p_slug": coffee_full_data.get("slug", ""),
                        "p_description_md": prev_vals.get("description", ""),
                        "p_direct_buy_url": coffee_full_data.get("direct_buy_url", ""),
                        "p_bean_species": prev_vals.get("bean_species", ""),
                        "p_process": prev_vals.get("process", ""),
                        "p_roast_level": prev_vals.get("roast_level", ""),
                        "p_process_raw": coffee_full_data.get("process_raw", ""),
                        "p_roast_level_raw": coffee_full_data.get("roast_level_raw", ""),
                        "p_roast_style_raw": coffee_full_data.get("roast_style_raw", ""),
                        "p_status": prev_vals.get("status", "active"),
                        "p_tags": prev_vals.get("tags", []),
                        "p_notes_raw": updated_notes_raw,
                    }
                    
                    upsert_coffee(coffee_rpc_data)
                    st.success("✅ Changes undone!")
                    
                    # Clear undo state and close modal
                    st.session_state.pop("undo_previous_values", None)
                    st.session_state.pop("undo_coffee_id", None)
                    st.session_state.pop("undo_timestamp", None)
                    st.session_state.pop("undo_roaster_id", None)
                    st.session_state.pop("undo_coffee_full_data", None)
                    st.session_state.pop("undo_show_in_modal", None)
                    st.session_state.edit_modal_open = False
                    st.session_state.edit_modal_coffee_id = None
                    st.rerun()
                except Exception as e:
                    logger.error(f"Failed to undo: {str(e)}", exc_info=True)
                    st.error(f"❌ Failed to undo: {str(e)}")
            
            # Display modal with coffee fields
            EditFormModal(
                title=f"Edit Product: {coffee_data.get('name', 'Unknown')}",
                fields=fields,
                initial_values=initial_values,
                onSubmit=handle_save,
                onCancel=handle_cancel,
                validation=validate_form,
                show_preview=True,
                username_required=True,
            )
            
            # Display variant fields separately (after coffee fields)
            # Note: Variant fields are collected in handle_save from session state
            variants = st.session_state.get("edit_modal_variants_data", [])
            if variants:
                st.markdown("### Variants")
                enum_options = fetch_enum_options()
                
                # Initialize variant values in session state if not present
                for idx, variant in enumerate(variants):
                    variant_prefix = f"variant_{idx}_"
                    if f"{variant_prefix}weight_g" not in st.session_state:
                        st.session_state[f"{variant_prefix}weight_g"] = int(variant.get("weight_g", 0))
                    if f"{variant_prefix}grind" not in st.session_state:
                        st.session_state[f"{variant_prefix}grind"] = variant.get("grind", "")
                    if f"{variant_prefix}price" not in st.session_state:
                        st.session_state[f"{variant_prefix}price"] = float(variant.get("price_current", 0.0))
                    if f"{variant_prefix}in_stock" not in st.session_state:
                        st.session_state[f"{variant_prefix}in_stock"] = bool(variant.get("in_stock", False))
                    if f"{variant_prefix}variant_id" not in st.session_state:
                        st.session_state[f"{variant_prefix}variant_id"] = variant.get("id", "")
                
                for idx, variant in enumerate(variants):
                    variant_id = variant.get("id", "")
                    variant_prefix = f"variant_{idx}_"
                    
                    with st.expander(f"Variant {idx + 1}: {variant.get('weight_g', 0)}g - {variant.get('grind', 'N/A')}", expanded=False):
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            weight_g = st.number_input(
                                "Weight (g) *",
                                min_value=0,
                                value=st.session_state.get(f"{variant_prefix}weight_g", int(variant.get("weight_g", 0))),
                                key=f"{variant_prefix}weight_g",
                            )
                            st.session_state[f"{variant_prefix}weight_g"] = weight_g
                            
                            grind_options = [{"label": opt.replace("_", " ").title(), "value": opt} for opt in enum_options["grind"]]
                            current_grind = st.session_state.get(f"{variant_prefix}grind", variant.get("grind", ""))
                            grind_idx = 0
                            if current_grind:
                                try:
                                    grind_values = [opt["value"] for opt in grind_options]
                                    grind_idx = grind_values.index(current_grind)
                                except ValueError:
                                    pass
                            
                            grind_label = st.selectbox(
                                "Grind *",
                                options=[opt["label"] for opt in grind_options],
                                index=grind_idx,
                                key=f"{variant_prefix}grind_label",
                            )
                            # Get corresponding value
                            try:
                                selected_idx = [opt["label"] for opt in grind_options].index(grind_label)
                                grind_value = grind_options[selected_idx]["value"]
                            except (ValueError, IndexError):
                                grind_value = current_grind
                            st.session_state[f"{variant_prefix}grind"] = grind_value
                        
                        with col2:
                            price = st.number_input(
                                "Price (₹) *",
                                min_value=0.0,
                                step=0.01,
                                value=st.session_state.get(f"{variant_prefix}price", float(variant.get("price_current", 0.0))),
                                key=f"{variant_prefix}price",
                            )
                            st.session_state[f"{variant_prefix}price"] = price
                            
                            in_stock = st.checkbox(
                                "In Stock",
                                value=st.session_state.get(f"{variant_prefix}in_stock", bool(variant.get("in_stock", False))),
                                key=f"{variant_prefix}in_stock",
                            )
                            st.session_state[f"{variant_prefix}in_stock"] = in_stock
                            
                            # Store variant ID
                            st.session_state[f"{variant_prefix}variant_id"] = variant_id
            
        else:
            st.error("Product not found")
            if st.button("Close", key="close_error"):
                st.session_state.edit_modal_open = False
                st.session_state.edit_modal_coffee_id = None
                st.rerun()
    except Exception as e:
        logger.error(f"Failed to load product for editing: {str(e)}", exc_info=True)
        st.error(f"❌ Failed to load product: {str(e)}")
        if st.button("Close", key="close_error_2"):
            st.session_state.edit_modal_open = False
            st.session_state.edit_modal_coffee_id = None
            st.rerun()

# Check if we're in products view
if st.session_state.roasters_view_mode == "products" and st.session_state.roasters_selected_roaster_id:
    # Show undo button if available (after successful save)
    if "undo_coffee_id" in st.session_state and "undo_timestamp" in st.session_state:
        undo_timestamp = st.session_state.get("undo_timestamp")
        if undo_timestamp:
            elapsed = (datetime.now() - undo_timestamp).total_seconds()
            if elapsed < 5:
                remaining = int(5 - elapsed)
                undo_col1, undo_col2 = st.columns([4, 1])
                with undo_col2:
                    if st.button(f"↩️ Undo ({remaining}s)", key="undo_button", use_container_width=True):
                        # Restore previous values
                        try:
                            prev_vals = st.session_state.get("undo_previous_values", {})
                            coffee_full_data = st.session_state.get("undo_coffee_full_data", {})
                            roaster_id = st.session_state.get("undo_roaster_id")
                            
                            # Build undo changes for audit trail
                            undo_changes = {}
                            for key, old_value in prev_vals.items():
                                new_value = coffee_full_data.get(key, "")
                                if old_value != new_value:
                                    undo_changes[key] = {"old": new_value, "new": old_value}
                            
                            # Get current notes_raw (before the change we're undoing)
                            # We need to remove the last correction entry
                            current_notes_raw = coffee_full_data.get("notes_raw")
                            if current_notes_raw and isinstance(current_notes_raw, dict):
                                manual_corrections = current_notes_raw.get("manual_corrections", [])
                                if manual_corrections and len(manual_corrections) > 0:
                                    # Remove the last correction (the one we're undoing)
                                    manual_corrections = manual_corrections[:-1]
                                    current_notes_raw["manual_corrections"] = manual_corrections
                            
                            # Add undo entry to audit trail
                            if undo_changes:
                                undo_username = "system"  # Could get from session if available
                                undo_audit_entry = build_audit_trail_entry(undo_username, undo_changes)
                                updated_notes_raw = update_notes_raw_with_audit_trail(current_notes_raw, undo_audit_entry)
                            else:
                                updated_notes_raw = current_notes_raw
                            
                            # Restore coffee
                            coffee_rpc_data = {
                                "p_roaster_id": roaster_id,
                                "p_platform_product_id": coffee_full_data.get("platform_product_id", ""),
                                "p_name": prev_vals.get("name", ""),
                                "p_slug": coffee_full_data.get("slug", ""),
                                "p_description_md": prev_vals.get("description", ""),
                                "p_direct_buy_url": coffee_full_data.get("direct_buy_url", ""),
                                "p_bean_species": prev_vals.get("bean_species", ""),
                                "p_process": prev_vals.get("process", ""),
                                "p_roast_level": prev_vals.get("roast_level", ""),
                                "p_process_raw": coffee_full_data.get("process_raw", ""),
                                "p_roast_level_raw": coffee_full_data.get("roast_level_raw", ""),
                                "p_roast_style_raw": coffee_full_data.get("roast_style_raw", ""),
                                "p_status": prev_vals.get("status", "active"),
                                "p_tags": prev_vals.get("tags", []),
                                "p_notes_raw": updated_notes_raw,
                            }
                            
                            upsert_coffee(coffee_rpc_data)
                            st.success("✅ Changes undone!")
                            
                            # Clear undo state
                            st.session_state.pop("undo_previous_values", None)
                            st.session_state.pop("undo_coffee_id", None)
                            st.session_state.pop("undo_timestamp", None)
                            st.session_state.pop("undo_roaster_id", None)
                            st.session_state.pop("undo_coffee_full_data", None)
                            
                            st.rerun()
                        except Exception as e:
                            logger.error(f"Failed to undo: {str(e)}", exc_info=True)
                            st.error(f"❌ Failed to undo: {str(e)}")
            else:
                # Clear undo state if expired
                st.session_state.pop("undo_previous_values", None)
                st.session_state.pop("undo_coffee_id", None)
                st.session_state.pop("undo_timestamp", None)
                st.session_state.pop("undo_roaster_id", None)
                st.session_state.pop("undo_coffee_full_data", None)
    
    render_products_view(st.session_state.roasters_selected_roaster_id)
    st.stop()

# Search bar (real-time filtering, debounced via session state)
search_col1, search_col2 = st.columns([3, 1])
with search_col1:
    search_term = st.text_input(
        "Search roasters",
        key="roasters_search_input",
        placeholder="Search by name...",
        value=st.session_state.roasters_filters.get("search", "")
    )
    if search_term != st.session_state.roasters_filters.get("search"):
        st.session_state.roasters_filters["search"] = search_term
        st.session_state.roasters_page = 1
        st.rerun()

# Filter bar configuration
filter_configs = [
    {
        "key": "status",
        "label": "Status",
        "type": "multiselect",
        "options": [
            {"label": "Active", "value": "active"},
            {"label": "Inactive", "value": "inactive"},
        ],
        "defaultValue": st.session_state.roasters_applied_filters.get("status", []),
    },
    {
        "key": "platform",
        "label": "Platform",
        "type": "multiselect",
        "options": [
            {"label": "Shopify", "value": "shopify"},
            {"label": "WooCommerce", "value": "woocommerce"},
        ],
        "defaultValue": st.session_state.roasters_applied_filters.get("platform", []),
    },
]

# Filter bar with Apply/Reset buttons
def handle_filter_apply(filter_values: Dict[str, Any]) -> None:
    """Handle filter apply action."""
    # Extract status filter
    status_labels = filter_values.get("status", [])
    status_values = []
    for label in status_labels:
        if label == "Active":
            status_values.append("active")
        elif label == "Inactive":
            status_values.append("inactive")
    st.session_state.roasters_filters["status"] = status_values
    
    # Extract platform filter
    platform_labels = filter_values.get("platform", [])
    platform_values = []
    for label in platform_labels:
        if label == "Shopify":
            platform_values.append("shopify")
        elif label == "WooCommerce":
            platform_values.append("woocommerce")
    st.session_state.roasters_filters["platform"] = platform_values
    
    # Reset to first page when filters change
    st.session_state.roasters_page = 1
    
    # Update applied filters
    st.session_state.roasters_applied_filters = st.session_state.roasters_filters.copy()


def handle_filter_reset() -> None:
    """Handle filter reset action."""
    st.session_state.roasters_filters = {}
    st.session_state.roasters_applied_filters = {}
    st.session_state.roasters_page = 1
    st.rerun()


# Refresh button to clear cache
col_filter, col_refresh = st.columns([10, 1])
with col_filter:
    # Display filter bar
    filter_values = FilterBar(filter_configs, onApply=handle_filter_apply, onReset=handle_filter_reset)

with col_refresh:
    if st.button("🔄", key="refresh_roasters", help="Refresh roasters list (clears cache)"):
        fetch_roasters.clear()
        fetch_products.clear()
        st.rerun()

# Calculate active filter count
active_filter_count = 0
if st.session_state.roasters_applied_filters.get("status"):
    active_filter_count += len(st.session_state.roasters_applied_filters["status"])
if st.session_state.roasters_applied_filters.get("platform"):
    active_filter_count += len(st.session_state.roasters_applied_filters["platform"])
if st.session_state.roasters_applied_filters.get("search"):
    active_filter_count += 1

# Display active filter count badge
if active_filter_count > 0:
    st.info(f"🔍 {active_filter_count} active filter(s)")

# Get applied filters from session state
applied_filters = st.session_state.roasters_applied_filters
search_term_applied = applied_filters.get("search") or st.session_state.roasters_filters.get("search", "")
status_filter = applied_filters.get("status", [])
platform_filter = applied_filters.get("platform", [])

# Fetch roasters with skeleton loading
roasters_placeholder = st.empty()
with roasters_placeholder.container():
    render_skeleton_table(5)

# Fetch roasters (this will replace skeleton)
roasters, total_count = fetch_roasters(
    search_term=search_term_applied if search_term_applied else None,
    status_filter=status_filter if status_filter else None,
    platform_filter=platform_filter if platform_filter else None,
    sort_column=st.session_state.roasters_sort_column,
    sort_desc=st.session_state.roasters_sort_desc,
    limit=1000,
    offset=0,
)

# Clear skeleton
roasters_placeholder.empty()

# Pagination
items_per_page = 50
total_items = len(roasters)
total_pages = (total_items + items_per_page - 1) // items_per_page if total_items > 0 else 1
current_page = st.session_state.roasters_page

# Get current page roasters
start_idx = (current_page - 1) * items_per_page
end_idx = start_idx + items_per_page
current_roasters = roasters[start_idx:end_idx]

# Display roasters table
if not current_roasters:
    st.info("No roasters found. Try adjusting your filters.")
    if active_filter_count > 0:
        if st.button("Clear Filters", key="clear_filters"):
            handle_filter_reset()
            st.rerun()
else:
    # Table header with sortable columns
    header_cols = st.columns([2, 1, 1, 1, 1])
    with header_cols[0]:
        # Make Name header clickable for sorting
        sort_icon = " ▼" if (st.session_state.roasters_sort_column == "name" and st.session_state.roasters_sort_desc) else " ▲"
        if st.button(f"**Name**{sort_icon if st.session_state.roasters_sort_column == 'name' else ''}", key="sort_name", use_container_width=True):
            if st.session_state.roasters_sort_column == "name":
                st.session_state.roasters_sort_desc = not st.session_state.roasters_sort_desc
            else:
                st.session_state.roasters_sort_column = "name"
                st.session_state.roasters_sort_desc = False
            st.rerun()
    with header_cols[1]:
        st.markdown("**Platform**")
    with header_cols[2]:
        st.markdown("**Status**")
    with header_cols[3]:
        st.markdown("**Products**")
    with header_cols[4]:
        # Make Last Run header clickable for sorting
        sort_icon = " ▼" if (st.session_state.roasters_sort_column == "last_run" and st.session_state.roasters_sort_desc) else " ▲"
        if st.button(f"**Last Run**{sort_icon if st.session_state.roasters_sort_column == 'last_run' else ''}", key="sort_last_run", use_container_width=True):
            if st.session_state.roasters_sort_column == "last_run":
                st.session_state.roasters_sort_desc = not st.session_state.roasters_sort_desc
            else:
                st.session_state.roasters_sort_column = "last_run"
                st.session_state.roasters_sort_desc = True
            st.rerun()
    
    st.markdown("---")
    
    # Display roasters
    for roaster in current_roasters:
        render_roaster_row(roaster)
    
    # Pagination controls
    if total_pages > 1:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            page_num = st.number_input(
                "Page",
                min_value=1,
                max_value=total_pages,
                value=current_page,
                key="roasters_page_input",
            )
            if page_num != current_page:
                st.session_state.roasters_page = page_num
                st.rerun()
