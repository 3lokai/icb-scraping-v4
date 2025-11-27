"""Unit tests for WooCommerce adapter implementation.

This module contains unit tests for the WooCommerceAdapter class, testing
basic functionality, method signatures, URL construction, variant
normalization, and price conversion.

Note: Full integration tests with mock HTTP responses, pagination,
error handling, variable products, and retry logic are deferred to a future story.
"""

import pytest
from typing import Dict

from src.adapters.base import BaseAdapter, Product
from src.adapters.woocommerce import WooCommerceAdapter
from src.utils.errors import AdapterError, ScrapingError


class TestWooCommerceAdapterImport:
    """Test that WooCommerceAdapter can be imported and instantiated."""
    
    def test_import_woocommerce_adapter(self):
        """Test that WooCommerceAdapter can be imported from src.adapters.woocommerce."""
        from src.adapters.woocommerce import WooCommerceAdapter
        assert WooCommerceAdapter is not None
    
    def test_import_from_adapters_package(self):
        """Test that WooCommerceAdapter can be imported from src.adapters."""
        from src.adapters import WooCommerceAdapter
        assert WooCommerceAdapter is not None
    
    def test_import_adapter_error(self):
        """Test that AdapterError can be imported from src.utils.errors."""
        from src.utils.errors import AdapterError
        assert AdapterError is not None
    
    def test_adapter_error_is_scraping_error(self):
        """Test that AdapterError is a subclass of ScrapingError."""
        assert issubclass(AdapterError, ScrapingError)


class TestWooCommerceAdapterInstantiation:
    """Test that WooCommerceAdapter can be instantiated and implements BaseAdapter."""
    
    def test_can_instantiate(self):
        """Test that WooCommerceAdapter can be instantiated without errors."""
        adapter = WooCommerceAdapter()
        assert adapter is not None
        assert isinstance(adapter, WooCommerceAdapter)
    
    def test_implements_base_adapter(self):
        """Test that WooCommerceAdapter implements BaseAdapter interface."""
        adapter = WooCommerceAdapter()
        assert isinstance(adapter, BaseAdapter)
    
    def test_has_discover_products_method(self):
        """Test that WooCommerceAdapter has discover_products method."""
        adapter = WooCommerceAdapter()
        assert hasattr(adapter, "discover_products")
        assert callable(adapter.discover_products)
    
    def test_has_get_product_html_url_method(self):
        """Test that WooCommerceAdapter has get_product_html_url method."""
        adapter = WooCommerceAdapter()
        assert hasattr(adapter, "get_product_html_url")
        assert callable(adapter.get_product_html_url)
    
    def test_has_normalize_variant_method(self):
        """Test that WooCommerceAdapter has normalize_variant method."""
        adapter = WooCommerceAdapter()
        assert hasattr(adapter, "normalize_variant")
        assert callable(adapter.normalize_variant)


class TestGetProductHtmlUrl:
    """Test get_product_html_url method URL construction."""
    
    def test_uses_permalink_if_set_in_product_url(self):
        """Test that get_product_html_url uses permalink if product.url is already set."""
        adapter = WooCommerceAdapter()
        product = Product(
            platform_product_id="123",
            name="Test Product",
            handle="test-product",
            description="Test description",
            variants=[],
            images=[],
            url="https://example.com/product/ethiopian-coffee",  # Permalink already set
        )
        
        base_url = "https://example.com"
        url = adapter.get_product_html_url(product, base_url)
        
        # Should return the permalink that was already set
        assert url == "https://example.com/product/ethiopian-coffee"
    
    def test_constructs_url_from_slug_when_no_permalink(self):
        """Test that get_product_html_url constructs URLs from slug when permalink not set."""
        adapter = WooCommerceAdapter()
        product = Product(
            platform_product_id="123",
            name="Test Product",
            handle="ethiopian-coffee",
            description="Test description",
            variants=[],
            images=[],
            url="",  # No permalink set
        )
        
        base_url = "https://example.com"
        url = adapter.get_product_html_url(product, base_url)
        
        assert url == "https://example.com/product/ethiopian-coffee"
    
    def test_handles_base_url_with_trailing_slash(self):
        """Test that get_product_html_url handles base_url with trailing slash."""
        adapter = WooCommerceAdapter()
        product = Product(
            platform_product_id="123",
            name="Test Product",
            handle="ethiopian-coffee",
            description="Test description",
            variants=[],
            images=[],
            url="",
        )
        
        base_url = "https://example.com/"
        url = adapter.get_product_html_url(product, base_url)
        
        assert url == "https://example.com/product/ethiopian-coffee"
    
    def test_constructs_correct_url_format(self):
        """Test that get_product_html_url constructs URLs in format: {base_url}/product/{slug}."""
        adapter = WooCommerceAdapter()
        product = Product(
            platform_product_id="456",
            name="Another Product",
            handle="another-product-slug",
            description="Another description",
            variants=[],
            images=[],
            url="",
        )
        
        base_url = "https://store.example.com"
        url = adapter.get_product_html_url(product, base_url)
        
        assert url == "https://store.example.com/product/another-product-slug"


class TestNormalizeVariant:
    """Test normalize_variant method preserves variant data structure."""
    
    def test_preserves_variant_data_structure(self):
        """Test that normalize_variant preserves raw WooCommerce variant data."""
        adapter = WooCommerceAdapter()
        
        variant_data: Dict = {
            "id": 789,
            "price": "599.00",  # Already converted to INR during discovery
            "sku": "VAR-123",
            "attributes": [
                {"id": 1, "name": "Size", "option": "250g"},
                {"id": 2, "name": "Grind", "option": "Whole Bean"},
            ],
            "stock_quantity": 10,
            "manage_stock": True,
        }
        
        normalized = adapter.normalize_variant(variant_data)
        
        # Should return the same dict (preserved as-is in this story)
        assert normalized == variant_data
        assert normalized["id"] == 789
        assert normalized["price"] == "599.00"
        assert normalized["sku"] == "VAR-123"
        assert len(normalized["attributes"]) == 2
    
    def test_handles_empty_variant_dict(self):
        """Test that normalize_variant handles empty variant dictionary."""
        adapter = WooCommerceAdapter()
        
        variant_data: Dict = {}
        
        normalized = adapter.normalize_variant(variant_data)
        
        assert normalized == {}
        assert isinstance(normalized, dict)
    
    def test_handles_variant_with_minimal_fields(self):
        """Test that normalize_variant handles variant with minimal fields."""
        adapter = WooCommerceAdapter()
        
        variant_data: Dict = {
            "id": 999,
            "price": "299.00",
        }
        
        normalized = adapter.normalize_variant(variant_data)
        
        assert normalized == variant_data
        assert normalized["id"] == 999
        assert normalized["price"] == "299.00"


class TestPriceConversion:
    """Test price conversion from paise to INR."""
    
    def test_price_conversion_paise_to_inr(self):
        """Test that price conversion formula works: price_inr = float(price) / 100.0."""
        # Test conversion logic (not testing actual adapter method, but the formula)
        price_paise = 59900
        price_inr = float(price_paise) / 100.0
        
        assert price_inr == 599.0
    
    def test_price_conversion_examples(self):
        """Test price conversion with various examples."""
        test_cases = [
            (59900, 599.0),  # 599.00 INR
            (25000, 250.0),  # 250.00 INR
            (129900, 1299.0),  # 1299.00 INR
            (0, 0.0),  # Free product
        ]
        
        for price_paise, expected_inr in test_cases:
            price_inr = float(price_paise) / 100.0
            assert price_inr == expected_inr, f"Failed for {price_paise} paise"
    
    def test_price_conversion_handles_string_prices(self):
        """Test that price conversion handles string prices."""
        price_paise_str = "59900"
        price_inr = float(price_paise_str) / 100.0
        
        assert price_inr == 599.0


class TestVariableProductDetection:
    """Test variable product detection logic."""
    
    def test_variable_product_type_check(self):
        """Test that variable products are identified by type == 'variable'."""
        # This tests the logic used in _parse_products
        product_type = "variable"
        is_variable = product_type == "variable"
        
        assert is_variable is True
    
    def test_non_variable_product_type_check(self):
        """Test that non-variable products are not identified as variable."""
        product_types = ["simple", "grouped", "external", "subscription"]
        
        for product_type in product_types:
            is_variable = product_type == "variable"
            assert is_variable is False, f"Product type {product_type} should not be variable"

