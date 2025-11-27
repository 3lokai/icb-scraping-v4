"""MetricCard component - Display key metrics with visual emphasis.

This component displays metrics with:
- Large number display
- Descriptive label
- Optional trend indicator
- Optional icon
- Color coding
- Clickable support
"""

import streamlit as st
from typing import Optional, Dict, Any, Callable


def MetricCard(
    value: str | int | float,
    label: str,
    trend: Optional[Dict[str, Any]] = None,
    color: Optional[str] = None,
    icon: Optional[str] = None,
    clickable: bool = False,
    on_click: Optional[Callable[[], None]] = None,
) -> None:
    """Display a metric card with value, label, and optional trend.
    
    Args:
        value: The metric value to display (number or string).
        label: Descriptive label for the metric.
        trend: Optional dict with 'direction' ('up'|'down'|'neutral') and 'value' (number or string).
        color: Optional color theme ('primary', 'success', 'warning', 'error').
        icon: Optional emoji or icon to display.
        clickable: Whether the card is clickable.
        on_click: Optional callback function when card is clicked.
    
    Example:
        >>> MetricCard(
        ...     value=150,
        ...     label="Active Roasters",
        ...     trend={"direction": "up", "value": 5},
        ...     color="primary"
        ... )
    """
    # Format value
    if isinstance(value, (int, float)):
        if value >= 1000:
            formatted_value = f"{value/1000:.1f}K" if value < 1000000 else f"{value/1000000:.1f}M"
        else:
            formatted_value = str(int(value))
    else:
        formatted_value = str(value)
    
    # Build trend indicator
    trend_html = ""
    if trend:
        direction = trend.get("direction", "neutral")
        trend_value = trend.get("value", "")
        
        if direction == "up":
            trend_html = f'<span class="metric-trend metric-trend-up">↑ {trend_value}%</span>'
        elif direction == "down":
            trend_html = f'<span class="metric-trend metric-trend-down">↓ {trend_value}%</span>'
        elif direction == "neutral":
            trend_html = f'<span class="metric-trend metric-trend-neutral">→ {trend_value}%</span>'
    
    # Map color to CSS class
    color_map = {
        "primary": "metric-card-primary",
        "success": "metric-card-success",
        "warning": "metric-card-warning",
        "error": "metric-card-error",
    }
    color_class = color_map.get(color, "metric-card-primary")
    
    # Build icon HTML
    icon_html = f'<span class="metric-icon">{icon}</span>' if icon else ""
    
    # Build card HTML
    clickable_class = "metric-card-clickable" if clickable else ""
    
    # Build HTML string without leading whitespace (Streamlit may treat indented HTML as code)
    card_html = (
        f'<div class="metric-card {color_class} {clickable_class}">'
        f'{icon_html}'
        f'<div class="metric-content">'
        f'<div class="metric-value">{formatted_value}</div>'
        f'<div class="metric-label">{label}</div>'
        f'{trend_html}'
        f'</div>'
        f'</div>'
    )
    
    # Render card
    st.markdown(card_html, unsafe_allow_html=True)
    
    # Note: Click handling is done via on_click callback in the calling code
    # The clickable class is added for styling purposes
