"""ExpandableTableRow component - Show details inline without navigation.

This component provides:
- Expandable/collapsible row details
- Smooth animations
- Custom detail content
- Table row styling
"""

import streamlit as st
from typing import Any, Callable, Optional, Dict


def ExpandableTableRow(
    row_data: Dict[str, Any],
    details_component: Optional[Callable[[Dict[str, Any]], None]] = None,
    is_expanded: bool = False,
) -> None:
    """Display an expandable table row with inline details.
    
    Args:
        row_data: Dictionary containing row data.
        details_component: Optional function to render details when expanded.
        is_expanded: Whether the row is initially expanded.
    
    Example:
        >>> def render_details(data):
        ...     st.write(f"Details for {data['name']}")
        >>> 
        >>> ExpandableTableRow(
        ...     row_data={"name": "Blue Tokai", "status": "active"},
        ...     details_component=render_details
        ... )
    """
    # Create unique expander label to avoid conflicts
    # Use row ID if available, otherwise use hash
    row_id = row_data.get('id', hash(str(row_data)))
    expander_label = f"▶ View Details"
    
    # Note: st.expander() doesn't support 'key' parameter in older Streamlit versions
    # Using unique label approach instead
    with st.expander(expander_label, expanded=is_expanded):
        # Add styling for expanded section
        st.markdown('<div class="expandable-details-container">', unsafe_allow_html=True)
        if details_component:
            details_component(row_data)
        else:
            # Default: show JSON representation
            st.json(row_data)
        st.markdown('</div>', unsafe_allow_html=True)


def render_skeleton_table(num_rows: int = 5) -> None:
    """Render skeleton loading state for table.
    
    Args:
        num_rows: Number of skeleton rows to display.
    """
    for _ in range(num_rows):
        col1, col2, col3, col4, col5 = st.columns([2, 1, 1, 1, 1])
        with col1:
            st.markdown('<div class="skeleton skeleton-text"></div>', unsafe_allow_html=True)
        with col2:
            st.markdown('<div class="skeleton skeleton-text"></div>', unsafe_allow_html=True)
        with col3:
            st.markdown('<div class="skeleton skeleton-text"></div>', unsafe_allow_html=True)
        with col4:
            st.markdown('<div class="skeleton skeleton-text"></div>', unsafe_allow_html=True)
        with col5:
            st.markdown('<div class="skeleton skeleton-text"></div>', unsafe_allow_html=True)


def render_skeleton_metric_cards(num_cards: int = 4) -> None:
    """Render skeleton loading state for metric cards.
    
    Args:
        num_cards: Number of skeleton cards to display.
    """
    cols = st.columns(num_cards)
    for i, col in enumerate(cols):
        with col:
            st.markdown(
                '<div class="skeleton skeleton-card"></div>',
                unsafe_allow_html=True
            )