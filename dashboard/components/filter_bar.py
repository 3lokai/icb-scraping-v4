"""FilterBar component - Consistent filtering interface across pages.

This component provides:
- Horizontal filter layout
- Multiple filter types (select, multiselect, date, search, slider, searchable_select)
- Apply/Reset buttons
- Active filter count badge
- 300ms debouncing for searchable_select type (reduces performance impact with large option lists)
"""

import streamlit as st
from typing import Dict, Any, List, Callable, Optional


def FilterBar(
    filters: List[Dict[str, Any]],
    onApply: Optional[Callable[[Dict[str, Any]], None]] = None,
    onReset: Optional[Callable[[], None]] = None,
) -> Dict[str, Any]:
    """Display a filter bar with multiple filter controls.
    
    Args:
        filters: List of filter configurations.
        onApply: Optional callback function called when Apply is clicked.
        onReset: Optional callback function called when Reset is clicked.
    
    Returns:
        Dictionary of current filter values.
    
    Filter Config Format:
        {
            "key": str,  # Filter key
            "label": str,  # Filter label
            "type": "select" | "multiselect" | "date" | "search" | "slider",
            "options": List[Dict[str, str]],  # For select/multiselect
            "defaultValue": Any  # Default value
        }
    
    Example:
        >>> filters = [
        ...     {
        ...         "key": "status",
        ...         "label": "Status",
        ...         "type": "multiselect",
        ...         "options": [{"label": "OK", "value": "ok"}, ...]
        ...     },
        ...     {
        ...         "key": "date_range",
        ...         "label": "Date Range",
        ...         "type": "date"
        ...     }
        ... ]
        >>> filter_values = FilterBar(filters, onApply=handle_apply)
    """
    filter_values = {}
    
    # Create filter controls
    num_filters = len(filters)
    cols = st.columns(min(num_filters, 4))  # Max 4 columns
    
    for idx, filter_config in enumerate(filters):
        filter_key = filter_config["key"]
        filter_label = filter_config["label"]
        filter_type = filter_config.get("type", "select")
        default_value = filter_config.get("defaultValue")
        
        # Get column for this filter
        col_idx = idx % 4
        with cols[col_idx]:
            if filter_type == "select":
                options = filter_config.get("options", [])
                option_values = [opt["value"] for opt in options]
                option_labels = [opt["label"] for opt in options]
                
                selected_idx = 0
                if default_value:
                    try:
                        selected_idx = option_values.index(default_value)
                    except ValueError:
                        pass
                
                filter_values[filter_key] = st.selectbox(
                    filter_label,
                    options=option_labels,
                    index=selected_idx,
                    key=f"filter_{filter_key}"
                )
            
            elif filter_type == "multiselect":
                options = filter_config.get("options", [])
                option_labels = [opt["label"] for opt in options]
                
                filter_values[filter_key] = st.multiselect(
                    filter_label,
                    options=option_labels,
                    default=default_value or [],
                    key=f"filter_{filter_key}"
                )
            
            elif filter_type == "date":
                # Support date range if default_value is a tuple
                if isinstance(default_value, tuple) and len(default_value) == 2:
                    # Date range selection
                    filter_values[filter_key] = st.date_input(
                        filter_label,
                        value=default_value,
                        key=f"filter_{filter_key}"
                    )
                else:
                    # Single date selection
                    filter_values[filter_key] = st.date_input(
                        filter_label,
                        value=default_value,
                        key=f"filter_{filter_key}"
                    )
            
            elif filter_type == "search":
                filter_values[filter_key] = st.text_input(
                    filter_label,
                    value=default_value or "",
                    key=f"filter_{filter_key}",
                    placeholder=f"Search {filter_label.lower()}..."
                )
            
            elif filter_type == "searchable_select":
                # Searchable dropdown with filtering and debouncing
                options = filter_config.get("options", [])
                search_key = f"filter_{filter_key}_search"
                debounce_key = f"{search_key}_debounce"
                last_update_key = f"{search_key}_last_update"
                
                # Initialize session state
                if search_key not in st.session_state:
                    st.session_state[search_key] = default_value or ""
                if debounce_key not in st.session_state:
                    st.session_state[debounce_key] = default_value or ""
                if last_update_key not in st.session_state:
                    st.session_state[last_update_key] = 0
                
                # Search input for filtering
                search_term = st.text_input(
                    f"Search {filter_label.lower()}...",
                    value=st.session_state[search_key],
                    key=f"{search_key}_input",
                    placeholder=f"Type to search {filter_label.lower()}..."
                )
                
                # Update session state immediately for visual feedback
                st.session_state[search_key] = search_term
                
                # Debouncing: Track time since last update and only update debounced value
                # after 300ms has passed. Note: In Streamlit, true debouncing without blocking
                # requires user interaction (like clicking Apply), so we use a time-based check.
                import time
                current_time = time.time()
                
                # If search term changed, reset the timer
                if search_term != st.session_state[debounce_key]:
                    time_since_last_update = current_time - st.session_state[last_update_key]
                    if time_since_last_update >= 0.3:  # 300ms debounce threshold
                        # Enough time has passed, update debounced value
                        st.session_state[debounce_key] = search_term
                        st.session_state[last_update_key] = current_time
                    else:
                        # Not enough time has passed, keep old debounced value
                        # The debounced value will update on next interaction after 300ms
                        pass
                
                # Use debounced value for filtering (reduces filtering operations)
                search_term = st.session_state[debounce_key]
                
                # Filter options based on search term
                if search_term:
                    search_lower = search_term.lower()
                    filtered_options = [
                        opt for opt in options
                        if search_lower in opt.get("label", "").lower() or search_lower in opt.get("value", "").lower()
                    ]
                else:
                    filtered_options = options
                
                # Selectbox with filtered options
                if filtered_options:
                    option_labels = [opt["label"] for opt in filtered_options]
                    option_values = [opt["value"] for opt in filtered_options]
                    
                    # Find default index
                    selected_idx = 0
                    if default_value:
                        try:
                            selected_idx = option_values.index(default_value)
                        except ValueError:
                            pass
                    
                    selected_label = st.selectbox(
                        filter_label,
                        options=option_labels,
                        index=selected_idx,
                        key=f"filter_{filter_key}_select"
                    )
                    
                    # Get corresponding value
                    try:
                        selected_idx = option_labels.index(selected_label)
                        filter_values[filter_key] = option_values[selected_idx]
                    except (ValueError, IndexError):
                        filter_values[filter_key] = default_value or ""
                else:
                    st.info(f"No {filter_label.lower()} found matching '{search_term}'")
                    filter_values[filter_key] = default_value or ""
            
            elif filter_type == "slider":
                min_val = filter_config.get("min", 0)
                max_val = filter_config.get("max", 100)
                step = filter_config.get("step", 1)
                
                filter_values[filter_key] = st.slider(
                    filter_label,
                    min_value=min_val,
                    max_value=max_val,
                    value=default_value or min_val,
                    step=step,
                    key=f"filter_{filter_key}"
                )
            
            elif filter_type == "checkbox":
                filter_values[filter_key] = st.checkbox(
                    filter_label,
                    value=default_value if default_value is not None else False,
                    key=f"filter_{filter_key}"
                )
    
    # Apply/Reset buttons
    col1, col2 = st.columns([1, 4])
    with col1:
        apply_clicked = st.button("Apply", key="filter_apply")
        if apply_clicked:
            # Show loading spinner
            with st.spinner("Applying filters..."):
                if onApply:
                    onApply(filter_values)
                st.rerun()
    
    with col2:
        if st.button("Reset", key="filter_reset"):
            if onReset:
                onReset()
            # Clear filter values
            for filter_config in filters:
                filter_key = filter_config["key"]
                if f"filter_{filter_key}" in st.session_state:
                    del st.session_state[f"filter_{filter_key}"]
            st.rerun()
    
    return filter_values

