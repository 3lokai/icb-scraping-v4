"""Main Streamlit app entry point for ICB Scraping Dashboard.

This module provides the main app entry point with:
- Streamlit page configuration
- Sidebar navigation
- Session state management
- Error handling wrapper
- Loading state management
- CSS design system loading
"""

import sys
from pathlib import Path

# Add project root to Python path so we can import from src
# This is needed because Streamlit runs from dashboard/ directory
project_root = Path(__file__).parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import streamlit as st
from typing import Callable, Any
import traceback

# Import logging utility
from src.utils.logging import get_logger

# Initialize logger
logger = get_logger(__name__)

# Page configuration - must be first Streamlit command
st.set_page_config(
    page_title="ICB Scraping Dashboard",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Load CSS design system
def load_css() -> None:
    """Load custom CSS design system."""
    css_file = Path(__file__).parent / "styles" / "main.css"
    if css_file.exists():
        with open(css_file, "r", encoding="utf-8") as f:
            css = f.read()
            st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    else:
        logger.warning(f"CSS file not found: {css_file}")


# Initialize session state
def init_session_state() -> None:
    """Initialize session state variables for filters and selections."""
    if "filters" not in st.session_state:
        st.session_state.filters = {}
    
    if "selected_roaster" not in st.session_state:
        st.session_state.selected_roaster = None
    
    if "selected_run" not in st.session_state:
        st.session_state.selected_run = None
    
    if "page" not in st.session_state:
        st.session_state.page = "overview"
    
    # Query parameters for shareable URLs
    query_params = st.query_params
    if query_params:
        # Sync query params to session state
        for key, value in query_params.items():
            if key.startswith("filter_"):
                filter_key = key.replace("filter_", "")
                st.session_state.filters[filter_key] = value


# Error handling wrapper
def error_boundary(func: Callable[[], Any]) -> Any:
    """Wrap page functions with error handling.
    
    Shows user-friendly error messages with retry buttons.
    """
    try:
        return func()
    except Exception as e:
        logger.error(
            f"Error in {func.__name__}: {str(e)}",
            exc_info=True,
            extra={"error_type": type(e).__name__}
        )
        
        st.error("An error occurred while loading this page.")
        st.markdown(
            f"""
            <div class="error-container">
                <div class="error-message">Error: {type(e).__name__}</div>
                <div class="error-details">{str(e)}</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        
        # Show retry button
        if st.button("🔄 Retry", key="error_retry"):
            st.rerun()
        
        # Show expandable traceback for debugging
        with st.expander("Show technical details"):
            st.code(traceback.format_exc())
        
        return None


# Loading state utility
def show_loading_state(message: str = "Loading...") -> None:
    """Show loading state with skeleton screens."""
    st.markdown(
        f"""
        <div class="skeleton-card">
            <div class="skeleton skeleton-title"></div>
            <div class="skeleton skeleton-text"></div>
            <div class="skeleton skeleton-text"></div>
        </div>
        """,
        unsafe_allow_html=True
    )
    st.info(message)


# Sidebar navigation
def render_sidebar() -> None:
    """Render sidebar with system status and quick actions.
    
    Note: Streamlit automatically creates page navigation from the pages/ directory.
    This function adds additional sidebar content (system status, quick actions).
    """
    st.sidebar.markdown("---")
    st.sidebar.markdown("**System Status**")
    st.sidebar.info("🟢 System Healthy")
    
    # Quick actions
    st.sidebar.markdown("---")
    st.sidebar.markdown("**Quick Actions**")
    if st.sidebar.button("🔄 Refresh Data", use_container_width=True):
        # Clear cache and rerun
        st.cache_data.clear()
        st.rerun()


# Main app
def main() -> None:
    """Main app entry point."""
    # Load CSS design system
    load_css()
    
    # Initialize session state
    init_session_state()
    
    # Render sidebar navigation
    render_sidebar()
    
    # Main content area
    # Streamlit's pages/ directory handles routing automatically
    # This main file serves as the entry point and provides shared functionality
    st.markdown('<a href="#main-content" class="skip-link">Skip to main content</a>', unsafe_allow_html=True)
    st.markdown('<div id="main-content" class="aria-live" aria-live="polite" aria-atomic="true"></div>', unsafe_allow_html=True)


# Run main app
if __name__ == "__main__":
    main()

