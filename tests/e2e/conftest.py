"""Pytest configuration for E2E tests."""

import pytest


def pytest_configure(config):
    """Add custom marker for E2E tests."""
    config.addinivalue_line(
        "markers", "e2e: marks tests as end-to-end (requires real Supabase credentials)"
    )


def pytest_collection_modifyitems(config, items):
    """Skip E2E tests unless --run-e2e flag is provided."""
    if not config.getoption("--run-e2e", default=False):
        skip_e2e = pytest.mark.skip(reason="E2E tests require --run-e2e flag")
        for item in items:
            if "e2e" in item.keywords:
                item.add_marker(skip_e2e)


def pytest_addoption(parser):
    """Add --run-e2e option to pytest."""
    parser.addoption(
        "--run-e2e",
        action="store_true",
        default=False,
        help="run end-to-end tests that require Supabase credentials"
    )

