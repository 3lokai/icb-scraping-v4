"""Unit tests for variant normalization function.

Tests for normalize_variants() function in src/extractors/normalizers.py.
"""

import pytest
from unittest.mock import patch, MagicMock

from src.extractors.normalizers import normalize_variants


class TestNormalizeVariantsImports:
    """Tests for function imports."""
    
    def test_imports_from_module(self):
        """Test that function can be imported from module."""
        from src.extractors.normalizers import normalize_variants
        assert callable(normalize_variants)
    
    def test_imports_from_package(self):
        """Test that function can be imported from package."""
        from src.extractors import normalize_variants
        assert callable(normalize_variants)


class TestNormalizeVariantsShopifyFormat:
    """Tests for Shopify variant format extraction."""
    
    def test_shopify_basic_variant(self):
        """Test basic Shopify variant extraction."""
        variants = [
            {
                "id": 41710635548727,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True,
                "inventory_quantity": 10
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert len(result) == 1
        assert result[0]["weight_g"] == 250
        assert result[0]["grind"] == "whole"
        assert result[0]["price"] == 700.0
        assert result[0]["platform_variant_id"] == "41710635548727"
        assert result[0]["sku"] == ""
        assert result[0]["pack_count"] == 1
        assert result[0]["compare_at_price"] is None
        assert result[0]["in_stock"] is True
        assert result[0]["stock_qty"] == 10
    
    def test_shopify_variant_with_grams_field(self):
        """Test Shopify variant using grams field."""
        variants = [
            {
                "id": 41710635548727,
                "title": "Default Title",
                "grams": 250,
                "price": "700.00",
                "compare_at_price": None,
                "sku": "SKU-123",
                "available": True,
                "inventory_quantity": 5
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert len(result) == 1
        assert result[0]["weight_g"] == 250
        assert result[0]["price"] == 700.0
        assert result[0]["sku"] == "SKU-123"
    
    def test_shopify_variant_with_compare_at_price(self):
        """Test Shopify variant with compare-at-price."""
        variants = [
            {
                "id": 41710635548727,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": "800.00",
                "sku": None,
                "available": True,
                "inventory_quantity": 10
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert len(result) == 1
        assert result[0]["compare_at_price"] == 800.0
    
    def test_shopify_variant_different_grind(self):
        """Test Shopify variant with different grind types."""
        variants = [
            {
                "id": 1,
                "title": "250g / Espresso",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True,
                "inventory_quantity": 10
            },
            {
                "id": 2,
                "title": "250g / Aeropress",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True,
                "inventory_quantity": 10
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert len(result) == 2
        assert result[0]["grind"] == "espresso"
        assert result[1]["grind"] == "aeropress"
    
    def test_shopify_variant_missing_inventory_quantity(self):
        """Test Shopify variant without inventory_quantity."""
        variants = [
            {
                "id": 41710635548727,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert len(result) == 1
        assert result[0]["stock_qty"] is None


class TestNormalizeVariantsWooCommerceFormat:
    """Tests for WooCommerce variant format extraction."""
    
    def test_woocommerce_basic_variant(self):
        """Test basic WooCommerce variant extraction."""
        variants = [
            {
                "id": 3974,
                "name": "250g Whole Bean",
                "price": "70000",  # In paise (700.00 INR)
                "regular_price": "80000",  # In paise (800.00 INR)
                "sku": "SKU-123",
                "in_stock": True,
                "stock_quantity": 10
            }
        ]
        result = normalize_variants(variants, "woocommerce")
        
        assert len(result) == 1
        assert result[0]["weight_g"] == 250
        assert result[0]["grind"] == "whole"
        assert result[0]["price"] == 700.0
        assert result[0]["platform_variant_id"] == "3974"
        assert result[0]["sku"] == "SKU-123"
        assert result[0]["pack_count"] == 1
        assert result[0]["compare_at_price"] == 800.0
        assert result[0]["in_stock"] is True
        assert result[0]["stock_qty"] == 10
    
    def test_woocommerce_variant_missing_stock_quantity(self):
        """Test WooCommerce variant without stock_quantity."""
        variants = [
            {
                "id": 3974,
                "name": "250g Whole Bean",
                "price": "70000",
                "regular_price": None,
                "sku": None,
                "in_stock": True
            }
        ]
        result = normalize_variants(variants, "woocommerce")
        
        assert len(result) == 1
        assert result[0]["stock_qty"] is None
        assert result[0]["compare_at_price"] is None


class TestNormalizeVariantsWeightExtraction:
    """Tests for weight extraction and normalization."""
    
    def test_weight_from_title_string(self):
        """Test weight extraction from title string."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["weight_g"] == 250
    
    def test_weight_from_title_kilograms(self):
        """Test weight extraction from title with kilograms."""
        variants = [
            {
                "id": 1,
                "title": "1kg / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["weight_g"] == 1000
    
    def test_weight_from_title_ounces(self):
        """Test weight extraction from title with ounces."""
        variants = [
            {
                "id": 1,
                "title": "12 oz / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["weight_g"] == 340  # 12 * 28.3495 rounded
    
    def test_weight_from_grams_field(self):
        """Test weight extraction from grams field (Shopify)."""
        variants = [
            {
                "id": 1,
                "title": "Default Title",
                "grams": 500,
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["weight_g"] == 500
    
    def test_weight_missing(self):
        """Test variant with missing weight."""
        variants = [
            {
                "id": 1,
                "title": "Default Title",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["weight_g"] is None


class TestNormalizeVariantsGrindExtraction:
    """Tests for grind extraction and normalization."""
    
    def test_grind_whole_bean(self):
        """Test grind extraction for whole bean."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["grind"] == "whole"
    
    def test_grind_espresso(self):
        """Test grind extraction for espresso."""
        variants = [
            {
                "id": 1,
                "title": "250g / Espresso",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["grind"] == "espresso"
    
    def test_grind_aeropress(self):
        """Test grind extraction for aeropress."""
        variants = [
            {
                "id": 1,
                "title": "250g / Aeropress",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["grind"] == "aeropress"
    
    def test_grind_missing(self):
        """Test variant with missing grind."""
        variants = [
            {
                "id": 1,
                "title": "250g",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["grind"] is None


class TestNormalizeVariantsPriceNormalization:
    """Tests for price normalization."""
    
    def test_shopify_price_string(self):
        """Test Shopify price normalization (string format)."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "5799.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["price"] == 5799.0
    
    def test_woocommerce_price_paise(self):
        """Test WooCommerce price normalization (paise format)."""
        variants = [
            {
                "id": 1,
                "name": "250g Whole Bean",
                "price": "579900",  # In paise
                "regular_price": None,
                "sku": None,
                "in_stock": True
            }
        ]
        result = normalize_variants(variants, "woocommerce")
        
        assert result[0]["price"] == 5799.0
    
    def test_compare_at_price_shopify(self):
        """Test compare-at-price normalization for Shopify."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": "800.00",
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["compare_at_price"] == 800.0
    
    def test_compare_at_price_woocommerce(self):
        """Test compare-at-price normalization for WooCommerce."""
        variants = [
            {
                "id": 1,
                "name": "250g Whole Bean",
                "price": "70000",
                "regular_price": "80000",
                "sku": None,
                "in_stock": True
            }
        ]
        result = normalize_variants(variants, "woocommerce")
        
        assert result[0]["compare_at_price"] == 800.0
    
    def test_price_missing(self):
        """Test variant with missing price."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": None,
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["price"] == 0.0


class TestNormalizeVariantsStockStatus:
    """Tests for stock status extraction."""
    
    def test_shopify_stock_status_available(self):
        """Test Shopify stock status extraction."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True,
                "inventory_quantity": 10
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["in_stock"] is True
        assert result[0]["stock_qty"] == 10
    
    def test_woocommerce_stock_status_in_stock(self):
        """Test WooCommerce stock status extraction."""
        variants = [
            {
                "id": 1,
                "name": "250g Whole Bean",
                "price": "70000",
                "regular_price": None,
                "sku": None,
                "in_stock": True,
                "stock_quantity": 5
            }
        ]
        result = normalize_variants(variants, "woocommerce")
        
        assert result[0]["in_stock"] is True
        assert result[0]["stock_qty"] == 5
    
    def test_stock_status_missing_defaults_to_true(self):
        """Test stock status defaults to True if missing."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["in_stock"] is True


class TestNormalizeVariantsRequiredFieldValidation:
    """Tests for required field validation."""
    
    def test_weight_g_validation_required(self):
        """Test weight_g validation (must be > 0)."""
        variants = [
            {
                "id": 1,
                "title": "Default Title",  # No weight
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        # weight_g should be None if not found (validation will catch this)
        assert result[0]["weight_g"] is None
    
    def test_sku_validation_can_be_empty(self):
        """Test SKU validation (can be empty string)."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["sku"] == ""
    
    def test_data_type_validation(self):
        """Test data type validation."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True,
                "inventory_quantity": 10
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert isinstance(result[0]["weight_g"], (int, type(None)))
        assert isinstance(result[0]["grind"], (str, type(None)))
        assert isinstance(result[0]["price"], float)
        assert isinstance(result[0]["platform_variant_id"], (str, type(None)))
        assert isinstance(result[0]["sku"], str)
        assert isinstance(result[0]["pack_count"], int)
        assert isinstance(result[0]["compare_at_price"], (float, type(None)))
        assert isinstance(result[0]["in_stock"], bool)
        assert isinstance(result[0]["stock_qty"], (int, type(None)))


class TestNormalizeVariantsEdgeCases:
    """Tests for edge case handling."""
    
    def test_missing_variants_returns_empty_list(self):
        """Test missing variants returns empty list."""
        result = normalize_variants(None, "shopify")
        assert result == []
        
        result = normalize_variants([], "shopify")
        assert result == []
    
    def test_missing_fields_uses_defaults(self):
        """Test missing fields use defaults."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00"
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["sku"] == ""
        assert result[0]["pack_count"] == 1
        assert result[0]["in_stock"] is True
        assert result[0]["compare_at_price"] is None
        assert result[0]["stock_qty"] is None
    
    def test_invalid_weight_logs_warning(self):
        """Test invalid weight logs warning."""
        variants = [
            {
                "id": 1,
                "title": "invalid-weight / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        with patch('src.extractors.normalizers._logger') as mock_logger:
            result = normalize_variants(variants, "shopify")
            # Should log warning for invalid weight
            assert mock_logger.warning.called
    
    def test_invalid_price_logs_warning(self):
        """Test invalid price logs warning."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "invalid",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        with patch('src.extractors.normalizers._logger') as mock_logger:
            result = normalize_variants(variants, "shopify")
            # Should log warning for invalid price
            assert mock_logger.warning.called
            assert result[0]["price"] == 0.0
    
    def test_unrecognized_platform_logs_warning(self):
        """Test unrecognized platform logs warning."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        with patch('src.extractors.normalizers._logger') as mock_logger:
            result = normalize_variants(variants, "unknown_platform")
            # Should log warning for unrecognized platform
            assert mock_logger.warning.called
    
    def test_invalid_variant_type_skipped(self):
        """Test invalid variant type is skipped."""
        variants = [
            "not a dict",
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        # Should only process valid variant
        assert len(result) == 1
    
    def test_pack_count_defaults_to_one(self):
        """Test pack_count defaults to 1 if missing."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["pack_count"] == 1
    
    def test_pack_count_from_quantity_field(self):
        """Test pack_count extracted from quantity field."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True,
                "quantity": 3
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert result[0]["pack_count"] == 3


class TestNormalizeVariantsStructuredLogging:
    """Tests for structured logging."""
    
    def test_logs_normalization_results(self):
        """Test normalization results are logged."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        with patch('src.extractors.normalizers._logger') as mock_logger:
            result = normalize_variants(variants, "shopify")
            
            # Should log info with normalization results
            mock_logger.info.assert_called_once()
            call_args = mock_logger.info.call_args
            assert "variants_normalized" in call_args[1]["extra"]
            assert call_args[1]["extra"]["platform"] == "shopify"
    
    def test_logs_warnings_for_missing_fields(self):
        """Test warnings logged for missing required fields."""
        variants = [
            {
                "id": 1,
                "title": "Default Title",  # No weight
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            }
        ]
        with patch('src.extractors.normalizers._logger') as mock_logger:
            result = normalize_variants(variants, "shopify")
            
            # Should log warning for missing weight
            assert mock_logger.warning.called


class TestNormalizeVariantsMultipleVariants:
    """Tests for processing multiple variants."""
    
    def test_multiple_shopify_variants(self):
        """Test processing multiple Shopify variants."""
        variants = [
            {
                "id": 1,
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": None,
                "available": True
            },
            {
                "id": 2,
                "title": "500g / Espresso",
                "price": "1200.00",
                "compare_at_price": "1500.00",
                "sku": "SKU-123",
                "available": False,
                "inventory_quantity": 5
            }
        ]
        result = normalize_variants(variants, "shopify")
        
        assert len(result) == 2
        assert result[0]["weight_g"] == 250
        assert result[0]["grind"] == "whole"
        assert result[1]["weight_g"] == 500
        assert result[1]["grind"] == "espresso"
        assert result[1]["compare_at_price"] == 1500.0
        assert result[1]["sku"] == "SKU-123"
        assert result[1]["in_stock"] is False
        assert result[1]["stock_qty"] == 5

