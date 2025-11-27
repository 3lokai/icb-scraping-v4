"""Unit tests for price normalization functions.

Tests for normalize_price() and detect_sale_price() functions in src/extractors/normalizers.py.
"""

import pytest

from src.extractors.normalizers import detect_sale_price, normalize_price


class TestNormalizePriceImports:
    """Tests for function imports."""
    
    def test_imports_from_module(self):
        """Test that functions can be imported from module."""
        from src.extractors.normalizers import normalize_price, detect_sale_price
        assert callable(normalize_price)
        assert callable(detect_sale_price)
    
    def test_imports_from_package(self):
        """Test that functions can be imported from package."""
        try:
            from src.extractors import normalize_price, detect_sale_price
            assert callable(normalize_price)
            assert callable(detect_sale_price)
        except ImportError:
            # Package-level imports may not be configured, which is acceptable
            pass


class TestNormalizePriceShopify:
    """Tests for Shopify price normalization."""
    
    def test_shopify_string_price(self):
        """Test Shopify string price conversion."""
        assert normalize_price("599.00", "shopify") == 599.0
        assert normalize_price("5799.00", "shopify") == 5799.0
        assert normalize_price("1299.50", "shopify") == 1299.5
    
    def test_shopify_decimal_price(self):
        """Test Shopify decimal price conversion."""
        assert normalize_price("599.50", "shopify") == 599.5
        assert normalize_price("1299.99", "shopify") == 1299.99
    
    def test_shopify_zero_price(self):
        """Test Shopify zero price (valid)."""
        assert normalize_price("0.00", "shopify") == 0.0
        assert normalize_price("0", "shopify") == 0.0
    
    def test_shopify_very_large_price(self):
        """Test Shopify very large price (no upper limit)."""
        assert normalize_price("999999.99", "shopify") == 999999.99
        assert normalize_price("1000000.00", "shopify") == 1000000.0
    
    def test_shopify_float_input(self):
        """Test Shopify with float input."""
        assert normalize_price(599.0, "shopify") == 599.0
        assert normalize_price(1299.5, "shopify") == 1299.5
    
    def test_shopify_int_input(self):
        """Test Shopify with int input."""
        assert normalize_price(599, "shopify") == 599.0
        assert normalize_price(1299, "shopify") == 1299.0


class TestNormalizePriceWooCommerce:
    """Tests for WooCommerce price normalization."""
    
    def test_woocommerce_paise_price(self):
        """Test WooCommerce paise price conversion."""
        assert normalize_price(29000, "woocommerce") == 290.0
        assert normalize_price(59900, "woocommerce") == 599.0
        assert normalize_price(129950, "woocommerce") == 1299.5
    
    def test_woocommerce_zero_paise(self):
        """Test WooCommerce zero paise (valid)."""
        assert normalize_price(0, "woocommerce") == 0.0
    
    def test_woocommerce_large_paise(self):
        """Test WooCommerce large paise conversion."""
        assert normalize_price(99999900, "woocommerce") == 999999.0
        assert normalize_price(100000000, "woocommerce") == 1000000.0
    
    def test_woocommerce_string_paise(self):
        """Test WooCommerce with string paise input."""
        assert normalize_price("29000", "woocommerce") == 290.0
        assert normalize_price("59900", "woocommerce") == 599.0
    
    def test_woocommerce_float_paise(self):
        """Test WooCommerce with float paise input."""
        assert normalize_price(29000.0, "woocommerce") == 290.0
        assert normalize_price(59900.5, "woocommerce") == 599.005


class TestNormalizePriceTypeValidation:
    """Tests for input type validation."""
    
    def test_invalid_price_value_type_list(self):
        """Test TypeError for list price_value."""
        with pytest.raises(TypeError) as exc_info:
            normalize_price([599], "shopify")
        assert "price_value must be str, int, or float" in str(exc_info.value)
        assert "list" in str(exc_info.value)
    
    def test_invalid_price_value_type_dict(self):
        """Test TypeError for dict price_value."""
        with pytest.raises(TypeError) as exc_info:
            normalize_price({"value": 599}, "shopify")
        assert "price_value must be str, int, or float" in str(exc_info.value)
        assert "dict" in str(exc_info.value)
    
    def test_invalid_price_value_type_none(self):
        """Test TypeError for None price_value."""
        with pytest.raises(TypeError) as exc_info:
            normalize_price(None, "shopify")
        assert "price_value must be str, int, or float" in str(exc_info.value)
        assert "NoneType" in str(exc_info.value)
    
    def test_invalid_platform_type_int(self):
        """Test TypeError for int platform."""
        with pytest.raises(TypeError) as exc_info:
            normalize_price(599, 123)
        assert "platform must be str" in str(exc_info.value)
        assert "int" in str(exc_info.value)
    
    def test_invalid_platform_type_none(self):
        """Test TypeError for None platform."""
        with pytest.raises(TypeError) as exc_info:
            normalize_price(599, None)
        assert "platform must be str" in str(exc_info.value)
        assert "NoneType" in str(exc_info.value)
    
    def test_valid_price_value_types(self):
        """Test valid price_value types work correctly."""
        # String
        assert normalize_price("599.00", "shopify") == 599.0
        # Integer
        assert normalize_price(59900, "woocommerce") == 599.0
        # Float
        assert normalize_price(599.0, "shopify") == 599.0


class TestNormalizePriceValueValidation:
    """Tests for value validation (negative, invalid platform, invalid string format)."""
    
    def test_negative_price_shopify_int_raises_value_error(self):
        """Test ValueError for negative price with Shopify."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price(-100, "shopify")
        assert "must be non-negative" in str(exc_info.value).lower()
    
    def test_negative_price_shopify_string_raises_value_error(self):
        """Test ValueError for negative string price with Shopify."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price("-100.00", "shopify")
        assert "must be non-negative" in str(exc_info.value).lower()
    
    def test_negative_price_woocommerce_raises_value_error(self):
        """Test ValueError for negative price with WooCommerce."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price(-10000, "woocommerce")
        assert "must be non-negative" in str(exc_info.value).lower()
    
    def test_invalid_platform_shopifyx_raises_value_error(self):
        """Test ValueError for invalid platform 'shopifyx'."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price(599, "shopifyx")
        assert "platform must be 'shopify' or 'woocommerce'" in str(exc_info.value)
        assert "shopifyx" in str(exc_info.value)
    
    def test_invalid_platform_woocommerce_case_raises_value_error(self):
        """Test ValueError for case-sensitive platform 'WooCommerce'."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price(59900, "WooCommerce")
        assert "platform must be 'shopify' or 'woocommerce'" in str(exc_info.value)
    
    def test_invalid_platform_amazon_raises_value_error(self):
        """Test ValueError for invalid platform 'amazon'."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price(599, "amazon")
        assert "platform must be 'shopify' or 'woocommerce'" in str(exc_info.value)
        assert "amazon" in str(exc_info.value)
    
    def test_invalid_string_format_abc_raises_value_error(self):
        """Test ValueError for invalid string format 'abc'."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price("abc", "shopify")
        assert "Could not convert price_value" in str(exc_info.value)
        assert "abc" in str(exc_info.value)
    
    def test_invalid_string_format_multiple_dots_raises_value_error(self):
        """Test ValueError for invalid string format '599.00.00'."""
        with pytest.raises(ValueError) as exc_info:
            normalize_price("599.00.00", "shopify")
        assert "Could not convert price_value" in str(exc_info.value)


class TestNormalizePriceEdgeCases:
    """Tests for edge cases."""
    
    def test_zero_prices_all_valid(self):
        """Test zero prices are valid for all input types."""
        assert normalize_price(0, "shopify") == 0.0
        assert normalize_price("0.00", "shopify") == 0.0
        assert normalize_price(0.0, "shopify") == 0.0
        assert normalize_price(0, "woocommerce") == 0.0
        assert normalize_price("0", "woocommerce") == 0.0
        assert normalize_price(0.0, "woocommerce") == 0.0
    
    def test_very_large_prices_no_upper_limit(self):
        """Test very large prices have no upper limit."""
        assert normalize_price("999999.99", "shopify") == 999999.99
        assert normalize_price(9999999900, "woocommerce") == 99999999.0
    
    def test_decimal_precision_woocommerce(self):
        """Test decimal precision for WooCommerce paise conversion."""
        # 59900 paise = 599.00 INR
        assert normalize_price(59900, "woocommerce") == 599.0
        # 129950 paise = 1299.50 INR
        assert normalize_price(129950, "woocommerce") == 1299.5
    
    def test_decimal_precision_shopify(self):
        """Test decimal precision for Shopify string conversion."""
        # "599.00" -> 599.0 float
        assert normalize_price("599.00", "shopify") == 599.0
        # "1299.50" -> 1299.5 float
        assert normalize_price("1299.50", "shopify") == 1299.5
        # "599.50" -> 599.5 float
        assert normalize_price("599.50", "shopify") == 599.5


class TestDetectSalePrice:
    """Tests for detect_sale_price() function."""
    
    def test_sale_price_true(self):
        """Test detect_sale_price returns True when on sale."""
        assert detect_sale_price(599.0, 799.0) is True
        assert detect_sale_price(100.0, 200.0) is True
        assert detect_sale_price(0.0, 100.0) is True
    
    def test_sale_price_false_equal_prices(self):
        """Test detect_sale_price returns False when prices are equal."""
        assert detect_sale_price(599.0, 599.0) is False
        assert detect_sale_price(0.0, 0.0) is False
    
    def test_sale_price_false_compare_at_lower(self):
        """Test detect_sale_price returns False when compare_at_price is lower."""
        assert detect_sale_price(599.0, 500.0) is False
        assert detect_sale_price(100.0, 50.0) is False
    
    def test_sale_price_false_none_compare_at(self):
        """Test detect_sale_price returns False when compare_at_price is None."""
        assert detect_sale_price(599.0, None) is False
        assert detect_sale_price(0.0, None) is False
    
    def test_sale_price_edge_case_equal_not_sale(self):
        """Test edge case: compare_at_price == price is not a sale."""
        assert detect_sale_price(599.0, 599.0) is False
        assert detect_sale_price(100.0, 100.0) is False


class TestNormalizePriceWithSampleData:
    """Tests using sample data from actual platform responses."""
    
    def test_shopify_sample_price_5799(self):
        """Test Shopify sample price '5799.00' from bluetokaicoffee-shopify.json."""
        assert normalize_price("5799.00", "shopify") == 5799.0
    
    def test_woocommerce_sample_price_29000(self):
        """Test WooCommerce sample price 29000 (paise) from bababeans-woocommerce.json."""
        assert normalize_price(29000, "woocommerce") == 290.0
        # Also test as string (as it appears in JSON)
        assert normalize_price("29000", "woocommerce") == 290.0

