"""Quick script to verify WooCommerceAdapter import and instantiation."""

from src.adapters.woocommerce import WooCommerceAdapter
from src.adapters.base import BaseAdapter

# Test import
print("✓ Import successful!")

# Test instantiation
adapter = WooCommerceAdapter()
print(f"✓ Adapter instantiated: {type(adapter).__name__}")

# Test BaseAdapter implementation
assert isinstance(adapter, BaseAdapter), "WooCommerceAdapter must implement BaseAdapter"
print("✓ Implements BaseAdapter interface")

# Test method existence
assert hasattr(adapter, "discover_products"), "Missing discover_products method"
assert hasattr(adapter, "get_product_html_url"), "Missing get_product_html_url method"
assert hasattr(adapter, "normalize_variant"), "Missing normalize_variant method"
print("✓ All abstract methods implemented")

print("\n✅ All verifications passed!")

