"""Unit tests for Shopify adapter implementation.

This module contains unit tests for the ShopifyAdapter class, testing
basic functionality, method signatures, URL construction, and variant
normalization.

Note: Full integration tests with mock HTTP responses, pagination,
error handling, and retry logic are deferred to a future story.
"""

import pytest
from typing import Dict

from src.adapters.base import BaseAdapter, Product
from src.adapters.shopify import ShopifyAdapter
from src.utils.errors import AdapterError, ScrapingError


class TestShopifyAdapterImport:
    """Test that ShopifyAdapter can be imported and instantiated."""
    
    def test_import_shopify_adapter(self):
        """Test that ShopifyAdapter can be imported from src.adapters.shopify."""
        from src.adapters.shopify import ShopifyAdapter
        assert ShopifyAdapter is not None
    
    def test_import_adapter_error(self):
        """Test that AdapterError can be imported from src.utils.errors."""
        from src.utils.errors import AdapterError
        assert AdapterError is not None
    
    def test_adapter_error_is_scraping_error(self):
        """Test that AdapterError is a subclass of ScrapingError."""
        assert issubclass(AdapterError, ScrapingError)


class TestShopifyAdapterInstantiation:
    """Test that ShopifyAdapter can be instantiated and implements BaseAdapter."""
    
    def test_can_instantiate(self):
        """Test that ShopifyAdapter can be instantiated without errors."""
        adapter = ShopifyAdapter()
        assert adapter is not None
        assert isinstance(adapter, ShopifyAdapter)
    
    def test_implements_base_adapter(self):
        """Test that ShopifyAdapter implements BaseAdapter interface."""
        adapter = ShopifyAdapter()
        assert isinstance(adapter, BaseAdapter)
    
    def test_has_discover_products_method(self):
        """Test that ShopifyAdapter has discover_products method."""
        adapter = ShopifyAdapter()
        assert hasattr(adapter, "discover_products")
        assert callable(adapter.discover_products)
    
    def test_has_get_product_html_url_method(self):
        """Test that ShopifyAdapter has get_product_html_url method."""
        adapter = ShopifyAdapter()
        assert hasattr(adapter, "get_product_html_url")
        assert callable(adapter.get_product_html_url)
    
    def test_has_normalize_variant_method(self):
        """Test that ShopifyAdapter has normalize_variant method."""
        adapter = ShopifyAdapter()
        assert hasattr(adapter, "normalize_variant")
        assert callable(adapter.normalize_variant)


class TestGetProductHtmlUrl:
    """Test get_product_html_url method URL construction."""
    
    def test_constructs_correct_url_format(self):
        """Test that get_product_html_url constructs URLs in format: {base_url}/products/{handle}."""
        adapter = ShopifyAdapter()
        product = Product(
            platform_product_id="123",
            name="Test Product",
            handle="test-product",
            description="Test description",
            variants=[],
            images=[],
            url="",  # Will be set by method
        )
        
        base_url = "https://example.com"
        url = adapter.get_product_html_url(product, base_url)
        
        assert url == "https://example.com/products/test-product"
    
    def test_handles_base_url_with_trailing_slash(self):
        """Test that get_product_html_url handles base_url with trailing slash."""
        adapter = ShopifyAdapter()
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
        
        assert url == "https://example.com/products/ethiopian-coffee"
        assert not url.startswith("https://example.com//")  # No double slash
    
    def test_handles_complex_handle(self):
        """Test that get_product_html_url handles complex product handles."""
        adapter = ShopifyAdapter()
        product = Product(
            platform_product_id="456",
            name="Complex Product Name",
            handle="complex-product-name-with-dashes-123",
            description="Test description",
            variants=[],
            images=[],
            url="",
        )
        
        base_url = "https://shop.example.com"
        url = adapter.get_product_html_url(product, base_url)
        
        assert url == "https://shop.example.com/products/complex-product-name-with-dashes-123"


class TestNormalizeVariant:
    """Test normalize_variant method preserves variant data structure."""
    
    def test_preserves_variant_data_structure(self):
        """Test that normalize_variant preserves raw Shopify variant data."""
        adapter = ShopifyAdapter()
        
        # Sample Shopify variant data structure
        variant_data: Dict = {
            "id": 789,
            "product_id": 123,
            "title": "250g / Whole Bean",
            "price": "12.99",
            "sku": "COFFEE-250-WB",
            "position": 1,
            "compare_at_price": None,
            "option1": "250g",
            "option2": "Whole Bean",
            "option3": None,
            "taxable": True,
            "barcode": "123456789",
            "grams": 250,
            "weight": 0.25,
            "weight_unit": "kg",
            "inventory_quantity": 100,
            "requires_shipping": True,
        }
        
        normalized = adapter.normalize_variant(variant_data)
        
        # Should return the same dict (preserved as-is)
        assert normalized == variant_data
        # Note: normalize_variant returns the dict as-is (same reference is fine)
        assert isinstance(normalized, dict)
    
    def test_preserves_all_variant_fields(self):
        """Test that normalize_variant preserves all variant fields."""
        adapter = ShopifyAdapter()
        
        variant_data: Dict = {
            "id": 999,
            "title": "Test Variant",
            "price": "9.99",
            "custom_field": "custom_value",
            "nested": {"key": "value"},
        }
        
        normalized = adapter.normalize_variant(variant_data)
        
        assert normalized["id"] == 999
        assert normalized["title"] == "Test Variant"
        assert normalized["price"] == "9.99"
        assert normalized["custom_field"] == "custom_value"
        assert normalized["nested"] == {"key": "value"}


# Note: Integration tests for the following are deferred to a future story:
# - discover_products() with mock HTTP responses
# - Pagination handling (>250 products)
# - Products with >250 variants
# - Empty product lists
# - Network timeout retry logic
# - Invalid JSON response handling
# - HTTP error retry logic with exponential backoff
# - Rate limiting (2 requests/second)

