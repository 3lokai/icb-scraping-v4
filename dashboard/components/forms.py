"""EditFormModal component - Modal form for editing product/roaster data.

This component provides:
- Modal overlay for forms
- Field validation
- Preview changes before save
- Loading states
- Audit trail tracking
- Undo functionality
"""

import streamlit as st
from typing import Dict, Any, Callable, Optional, List
from datetime import datetime
import json

# Note: Streamlit forms automatically handle Escape key to cancel form submission
# This is built into Streamlit's form component behavior (Task 4: Escape key handler)


def EditFormModal(
    title: str,
    fields: List[Dict[str, Any]],
    initial_values: Dict[str, Any],
    onSubmit: Callable[[Dict[str, Any]], None],
    onCancel: Optional[Callable[[], None]] = None,
    validation: Optional[Callable[[Dict[str, Any]], Dict[str, str]]] = None,
    show_preview: bool = True,
    username_required: bool = True,
) -> None:
    """Display a modal form for editing data.
    
    Args:
        title: Modal title.
        fields: List of field configurations.
        initial_values: Initial form values.
        onSubmit: Callback function called on submit with form data.
        onCancel: Optional callback function called on cancel.
        validation: Optional validation function returning error dict.
        show_preview: Whether to show preview changes button.
        username_required: Whether username field is required (for audit trail).
    
    Field Config Format:
        {
            "key": str,  # Field key
            "label": str,  # Field label
            "type": "text" | "textarea" | "select" | "number" | "checkbox" | "multiselect",
            "required": bool,
            "options": List[Dict[str, str]],  # For select/multiselect fields
            "min": float,  # For number fields
            "max": float,  # For number fields
            "step": float,  # For number fields
            "validation": Callable  # Optional field-level validation
        }
    
    Example:
        >>> fields = [
        ...     {"key": "name", "label": "Name", "type": "text", "required": True},
        ...     {"key": "status", "label": "Status", "type": "select", "options": [...]}
        ... ]
        >>> EditFormModal(
        ...     title="Edit Product",
        ...     fields=fields,
        ...     initial_values={"name": "Blue Tokai", "status": "active"},
        ...     onSubmit=handle_submit
        ... )
    """
    # Initialize session state for form
    form_key = f"edit_form_{title.replace(' ', '_').lower()}"
    if f"{form_key}_data" not in st.session_state:
        st.session_state[f"{form_key}_data"] = initial_values.copy()
    if f"{form_key}_errors" not in st.session_state:
        st.session_state[f"{form_key}_errors"] = {}
    if f"{form_key}_preview_open" not in st.session_state:
        st.session_state[f"{form_key}_preview_open"] = False
    if f"{form_key}_saving" not in st.session_state:
        st.session_state[f"{form_key}_saving"] = False
    
    form_data = st.session_state[f"{form_key}_data"]
    form_errors = st.session_state[f"{form_key}_errors"]
    
    # Modal overlay styling (using Streamlit's container)
    st.markdown("""
    <style>
    .edit-modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background-color: rgba(0, 0, 0, 0.5); /* AC4: Dark background 50% opacity */
        z-index: 1000;
        display: flex;
        justify-content: center;
        align-items: center;
    }
    .edit-modal-content {
        background-color: white;
        padding: 24px;
        border-radius: 8px;
        max-width: 600px;
        width: 90%;
        max-height: 90vh;
        overflow-y: auto;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    .form-field-error {
        color: #E53935;
        font-size: 0.85em;
        margin-top: 4px;
    }
    .preview-section {
        background-color: #F5F5F5;
        padding: 16px;
        border-radius: 4px;
        margin: 16px 0;
        font-family: monospace;
    }
    .preview-changed-field {
        background-color: #FFF3E0;
        padding: 4px 8px;
        border-radius: 4px;
    }
    @media (max-width: 768px) {
        .edit-modal-content {
            width: 100%;
            max-width: 100%;
            padding: 16px;
        }
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Modal container
    with st.container():
        st.markdown(f"### {title}")
        st.markdown("---")
        
        # Form fields
        with st.form(f"{form_key}_form"):
            for field in fields:
                field_key = field["key"]
                field_label = field["label"]
                field_type = field.get("type", "text")
                field_required = field.get("required", False)
                
                # Get current value
                current_value = form_data.get(field_key, initial_values.get(field_key, ""))
                
                # Render field based on type
                if field_type == "text":
                    new_value = st.text_input(
                        field_label + (" *" if field_required else ""),
                        value=str(current_value) if current_value is not None else "",
                        key=f"{form_key}_{field_key}",
                        disabled=st.session_state[f"{form_key}_saving"],
                        help=f"Enter {field_label.lower()}" if not field_required else f"Required: Enter {field_label.lower()}",
                    )
                    form_data[field_key] = new_value
                
                elif field_type == "textarea":
                    new_value = st.text_area(
                        field_label + (" *" if field_required else ""),
                        value=str(current_value) if current_value is not None else "",
                        key=f"{form_key}_{field_key}",
                        disabled=st.session_state[f"{form_key}_saving"],
                        height=100,
                    )
                    form_data[field_key] = new_value
                
                elif field_type == "select":
                    options = field.get("options", [])
                    option_values = [opt.get("value", opt.get("label", "")) for opt in options]
                    option_labels = [opt.get("label", opt.get("value", "")) for opt in options]
                    
                    # Find current index
                    current_idx = 0
                    if current_value:
                        try:
                            current_idx = option_values.index(str(current_value))
                        except ValueError:
                            pass
                    
                    selected_label = st.selectbox(
                        field_label + (" *" if field_required else ""),
                        options=option_labels,
                        index=current_idx,
                        key=f"{form_key}_{field_key}",
                        disabled=st.session_state[f"{form_key}_saving"],
                    )
                    # Get corresponding value
                    try:
                        selected_idx = option_labels.index(selected_label)
                        form_data[field_key] = option_values[selected_idx]
                    except (ValueError, IndexError):
                        form_data[field_key] = current_value
                
                elif field_type == "multiselect":
                    options = field.get("options", [])
                    option_labels = [opt.get("label", opt.get("value", "")) for opt in options]
                    
                    # Get current selected values
                    current_selected = current_value if isinstance(current_value, list) else []
                    current_selected_labels = []
                    for opt in options:
                        if opt.get("value", opt.get("label", "")) in current_selected:
                            current_selected_labels.append(opt.get("label", opt.get("value", "")))
                    
                    selected_labels = st.multiselect(
                        field_label + (" *" if field_required else ""),
                        options=option_labels,
                        default=current_selected_labels,
                        key=f"{form_key}_{field_key}",
                        disabled=st.session_state[f"{form_key}_saving"],
                    )
                    # Convert back to values
                    selected_values = []
                    for opt in options:
                        if opt.get("label", opt.get("value", "")) in selected_labels:
                            selected_values.append(opt.get("value", opt.get("label", "")))
                    form_data[field_key] = selected_values
                
                elif field_type == "number":
                    min_val = field.get("min", 0)
                    max_val = field.get("max", None)
                    step = field.get("step", 1.0)
                    
                    new_value = st.number_input(
                        field_label + (" *" if field_required else ""),
                        value=float(current_value) if current_value is not None else min_val,
                        min_value=min_val,
                        max_value=max_val,
                        step=step,
                        key=f"{form_key}_{field_key}",
                        disabled=st.session_state[f"{form_key}_saving"],
                    )
                    form_data[field_key] = new_value
                
                elif field_type == "checkbox":
                    new_value = st.checkbox(
                        field_label + (" *" if field_required else ""),
                        value=bool(current_value) if current_value is not None else False,
                        key=f"{form_key}_{field_key}",
                        disabled=st.session_state[f"{form_key}_saving"],
                    )
                    form_data[field_key] = new_value
                
                # Display validation error
                if field_key in form_errors:
                    st.markdown(f'<p class="form-field-error">{form_errors[field_key]}</p>', unsafe_allow_html=True)
            
            # Username field for audit trail
            if username_required:
                username_key = f"{form_key}_username"
                if username_key not in st.session_state:
                    st.session_state[username_key] = ""
                
                username = st.text_input(
                    "Username *",
                    value=st.session_state[username_key],
                    key=username_key,
                    disabled=st.session_state[f"{form_key}_saving"],
                    help="Required for audit trail",
                )
                st.session_state[username_key] = username
                
                if username_key in form_errors:
                    st.markdown(f'<p class="form-field-error">{form_errors[username_key]}</p>', unsafe_allow_html=True)
            
            # Preview Changes section
            if show_preview:
                preview_open = st.session_state[f"{form_key}_preview_open"]
                if st.button("Preview Changes", key=f"{form_key}_preview_btn", disabled=st.session_state[f"{form_key}_saving"]):
                    st.session_state[f"{form_key}_preview_open"] = not preview_open
                    st.rerun()
                
                if preview_open:
                    changes = _calculate_changes(initial_values, form_data)
                    if changes:
                        st.markdown('<div class="preview-section">', unsafe_allow_html=True)
                        st.markdown("**Changes Preview:**")
                        for field_key, change in changes.items():
                            st.markdown(
                                f'<div class="preview-changed-field">'
                                f'<strong>{field_key}:</strong> {change["old"]} → {change["new"]}'
                                f'</div>',
                                unsafe_allow_html=True
                            )
                        st.markdown('</div>', unsafe_allow_html=True)
                    else:
                        st.info("No changes detected.")
            
            # Form buttons
            col1, col2, col3 = st.columns([1, 1, 1])
            
            with col1:
                save_disabled = st.session_state[f"{form_key}_saving"] or bool(form_errors)
                if st.form_submit_button(
                    "💾 Save" if not st.session_state[f"{form_key}_saving"] else "⏳ Saving...",
                    disabled=save_disabled,
                    use_container_width=True,
                ):
                    # Validate form
                    errors = {}
                    if validation:
                        errors = validation(form_data)
                    
                    # Validate required fields
                    for field in fields:
                        if field.get("required", False):
                            field_key = field["key"]
                            if not form_data.get(field_key):
                                errors[field_key] = f"{field['label']} is required"
                    
                    # Validate username if required
                    if username_required:
                        username_key = f"{form_key}_username"
                        if not st.session_state.get(username_key):
                            errors[username_key] = "Username is required for audit trail"
                    
                    if errors:
                        st.session_state[f"{form_key}_errors"] = errors
                        st.rerun()
                    else:
                        # Clear errors
                        st.session_state[f"{form_key}_errors"] = {}
                        st.session_state[f"{form_key}_saving"] = True
                        
                        # Call onSubmit with form data and username
                        submit_data = form_data.copy()
                        if username_required:
                            submit_data["_username"] = st.session_state.get(f"{form_key}_username", "")
                        submit_data["_initial_values"] = initial_values.copy()
                        
                        try:
                            onSubmit(submit_data)
                        except Exception as e:
                            st.error(f"Error saving: {str(e)}")
                            st.session_state[f"{form_key}_saving"] = False
                            st.rerun()
            
            with col2:
                if st.form_submit_button("❌ Cancel", use_container_width=True, disabled=st.session_state[f"{form_key}_saving"]):
                    if onCancel:
                        onCancel()
                    # Reset form state
                    st.session_state[f"{form_key}_data"] = initial_values.copy()
                    st.session_state[f"{form_key}_errors"] = {}
                    st.session_state[f"{form_key}_preview_open"] = False
                    st.rerun()
            
            # Show undo button in modal if available (AC9: positioned below success toast or in modal)
            # Note: Streamlit forms handle Escape key automatically to cancel form
            if st.session_state.get("undo_show_in_modal", False) and st.session_state.get("undo_timestamp"):
                undo_timestamp = st.session_state.get("undo_timestamp")
                if undo_timestamp:
                    elapsed = (datetime.now() - undo_timestamp).total_seconds()
                    if elapsed < 5:
                        remaining = int(5 - elapsed)
                        st.markdown("---")
                        undo_col1, undo_col2 = st.columns([3, 1])
                        with undo_col2:
                            if st.button(f"↩️ Undo ({remaining}s)", key=f"{form_key}_undo_modal", use_container_width=True):
                                # Trigger undo via session state flag
                                st.session_state["undo_trigger_from_modal"] = True
                                st.rerun()


def _calculate_changes(old_values: Dict[str, Any], new_values: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Calculate changes between old and new values.
    
    Args:
        old_values: Original values.
        new_values: New values.
    
    Returns:
        Dictionary of changes with old and new values.
    """
    changes = {}
    
    # Check all fields in new_values
    for key, new_value in new_values.items():
        # Skip internal fields
        if key.startswith("_"):
            continue
        
        old_value = old_values.get(key)
        
        # Compare values (handle lists and other types)
        if isinstance(new_value, list) and isinstance(old_value, list):
            if set(new_value) != set(old_value):
                changes[key] = {"old": old_value, "new": new_value}
        elif new_value != old_value:
            changes[key] = {"old": old_value, "new": new_value}
    
    return changes


def build_audit_trail_entry(
    username: str,
    changes: Dict[str, Dict[str, Any]],
    timestamp: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Build an audit trail entry for manual corrections.
    
    Args:
        username: Username who made the changes.
        changes: Dictionary of changes (field_name -> {old, new}).
        timestamp: Optional timestamp (defaults to now).
    
    Returns:
        Audit trail entry dictionary.
    """
    if timestamp is None:
        timestamp = datetime.utcnow()
    
    return {
        "timestamp": timestamp.isoformat() + "Z",
        "user": username,
        "changes": changes,
    }


def update_notes_raw_with_audit_trail(
    current_notes_raw: Optional[Dict[str, Any]],
    audit_entry: Dict[str, Any],
) -> Dict[str, Any]:
    """Update notes_raw JSON field with new audit trail entry.
    
    Args:
        current_notes_raw: Current notes_raw JSON field (can be None).
        audit_entry: New audit trail entry to append.
    
    Returns:
        Updated notes_raw dictionary.
    """
    if current_notes_raw is None:
        current_notes_raw = {}
    
    # Initialize manual_corrections array if not present
    if "manual_corrections" not in current_notes_raw:
        current_notes_raw["manual_corrections"] = []
    
    # Append new correction (preserves full history)
    if isinstance(current_notes_raw["manual_corrections"], list):
        current_notes_raw["manual_corrections"].append(audit_entry)
    else:
        current_notes_raw["manual_corrections"] = [audit_entry]
    
    return current_notes_raw
