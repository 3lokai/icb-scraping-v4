"""Component library for ICB Scraping Dashboard.

This package provides reusable UI components:
- MetricCard: Display key metrics with visual emphasis
- StatusBadge: Display status with color coding
- FilterBar: Consistent filtering interface
- ExpandableTableRow: Show details inline without navigation
- EditFormModal: Modal form for editing data

Components should be imported directly from their modules to avoid import deadlocks:
    from dashboard.components.filter_bar import FilterBar
    from dashboard.components.status_badge import StatusBadge
    from dashboard.components.tables import ExpandableTableRow
    from dashboard.components.metrics import MetricCard
    from dashboard.components.forms import EditFormModal
"""

# No eager imports to avoid deadlock issues in Streamlit
# All imports are done directly from module files in the pages

__all__ = [
    "MetricCard",
    "StatusBadge",
    "FilterBar",
    "ExpandableTableRow",
    "EditFormModal",
]
