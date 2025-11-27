"""StatusBadge component - Display status with color coding.

This component provides:
- Color-coded status badges
- Multiple size variants
- Icon support
- Semantic status mappings
"""

import streamlit as st
from typing import Optional


def StatusBadge(
    status: str,
    type: Optional[str] = None,
    size: str = "md",
) -> None:
    """Display a status badge with color coding.
    
    Args:
        status: Status value to display.
        type: Optional type override ('success', 'warning', 'error', 'info', 'neutral').
               If not provided, inferred from status value.
        size: Badge size ('sm', 'md', 'lg').
    
    Status Mappings:
        - OK/Success → Green
        - Partial/Warning → Amber
        - Fail/Error → Red
        - Info → Blue
        - Neutral → Gray
    
    Example:
        >>> StatusBadge("OK", type="success")
        >>> StatusBadge("Partial", type="warning")
        >>> StatusBadge("Fail", type="error")
    """
    # Determine badge type from status if not provided
    if type is None:
        status_lower = status.lower()
        if status_lower in ["ok", "success", "active", "completed"]:
            type = "success"
        elif status_lower in ["partial", "warning", "pending"]:
            type = "warning"
        elif status_lower in ["fail", "error", "failed", "inactive"]:
            type = "error"
        elif status_lower in ["info", "information"]:
            type = "info"
        else:
            type = "neutral"
    
    # Map type to CSS class
    type_map = {
        "success": "status-badge-success",
        "warning": "status-badge-warning",
        "error": "status-badge-error",
        "info": "status-badge-info",
        "neutral": "status-badge-neutral",
    }
    
    css_class = type_map.get(type, "status-badge-neutral")
    
    # Render badge with HTML
    st.markdown(
        f'<span class="status-badge {css_class}">{status}</span>',
        unsafe_allow_html=True
    )

