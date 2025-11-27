"""Unit tests for base adapter interface.

Tests verify that BaseAdapter abstract base class cannot be instantiated
directly, that incomplete subclasses raise TypeError, and that Product
dataclass can be created with all required fields.
"""

import pytest
from typing import Dict, List

from src.adapters.base import BaseAdapter, Product


class TestBaseAdapter:
    """Test cases for BaseAdapter abstract base class."""
    
    def test_base_adapter_cannot_be_instantiated(self):
        """Test that BaseAdapter() cannot be instantiated directly (AC3)."""
        with pytest.raises(TypeError):
            BaseAdapter()
    
    def test_incomplete_subclass_raises_typeerror(self):
        """Test that incomplete subclass raises TypeError when instantiating (AC4)."""
        class IncompleteAdapter(BaseAdapter):
            """Incomplete adapter missing abstract methods."""
            pass
        
        with pytest.raises(TypeError):
            IncompleteAdapter()
    
    def test_complete_subclass_can_be_instantiated(self):
        """Test that complete subclass (implements all abstract methods) can be instantiated (AC4)."""
        class CompleteAdapter(BaseAdapter):
            """Complete adapter implementing all abstract methods."""
            
            def discover_products(self, base_url: str, products_endpoint: str) -> List[Product]:
                """Discover products implementation."""
                return []
            
            def get_product_html_url(self, product: Product, base_url: str) -> str:
                """Get product HTML URL implementation."""
                return f"{base_url}/{product.handle}"
            
            def normalize_variant(self, variant_data: Dict) -> Dict:
                """Normalize variant implementation."""
                return variant_data
        
        # Should not raise TypeError
        adapter = CompleteAdapter()
        assert adapter is not None
        assert isinstance(adapter, BaseAdapter)


class TestProduct:
    """Test cases for Product dataclass."""
    
    def test_product_can_be_created_with_all_fields(self):
        """Test that Product dataclass can be created with all required fields (AC1, AC2)."""
        product = Product(
            platform_product_id="12345",
            name="Test Coffee",
            handle="test-coffee",
            description="A delicious test coffee",
            variants=[{"id": "var1", "price": "10.00"}],
            images=["https://example.com/image1.jpg"],
            url="https://example.com/products/test-coffee"
        )
        
        assert product.platform_product_id == "12345"
        assert product.name == "Test Coffee"
        assert product.handle == "test-coffee"
        assert product.description == "A delicious test coffee"
        assert len(product.variants) == 1
        assert len(product.images) == 1
        assert product.url == "https://example.com/products/test-coffee"
    
    def test_product_field_types(self):
        """Test that Product dataclass field types are correct (AC1)."""
        product = Product(
            platform_product_id="12345",
            name="Test Coffee",
            handle="test-coffee",
            description="Description",
            variants=[{"id": "var1"}],
            images=["https://example.com/image.jpg"],
            url="https://example.com/product"
        )
        
        assert isinstance(product.platform_product_id, str)
        assert isinstance(product.name, str)
        assert isinstance(product.handle, str)
        assert isinstance(product.description, str)
        assert isinstance(product.variants, list)
        assert isinstance(product.images, list)
        assert isinstance(product.url, str)
        assert all(isinstance(v, dict) for v in product.variants)
        assert all(isinstance(img, str) for img in product.images)


class TestImports:
    """Test cases for module imports."""
    
    def test_base_adapter_can_be_imported(self):
        """Test that BaseAdapter can be imported (AC2)."""
        from src.adapters.base import BaseAdapter
        assert BaseAdapter is not None
    
    def test_product_can_be_imported(self):
        """Test that Product can be imported (AC2)."""
        from src.adapters.base import Product
        assert Product is not None
    
    def test_both_can_be_imported_together(self):
        """Test that both BaseAdapter and Product can be imported together (AC2)."""
        from src.adapters.base import BaseAdapter, Product
        assert BaseAdapter is not None
        assert Product is not None
    
    def test_import_from_package_init(self):
        """Test that BaseAdapter and Product can be imported from package __init__."""
        from src.adapters import BaseAdapter, Product
        assert BaseAdapter is not None
        assert Product is not None

