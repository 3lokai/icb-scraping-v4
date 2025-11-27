"""Unit tests for weight normalization function.

Tests for normalize_weight() function in src/extractors/normalizers.py.
"""

import pytest
from unittest.mock import patch

from src.extractors.normalizers import normalize_weight


class TestNormalizeWeightImports:
    """Tests for function imports."""
    
    def test_imports_from_module(self):
        """Test that function can be imported from module."""
        from src.extractors.normalizers import normalize_weight
        assert callable(normalize_weight)
    
    def test_imports_from_package(self):
        """Test that function can be imported from package."""
        from src.extractors import normalize_weight
        assert callable(normalize_weight)


class TestNormalizeWeightSuccessCases:
    """Tests for successful weight normalization."""
    
    def test_grams_no_conversion(self):
        """Test grams (no conversion needed)."""
        assert normalize_weight(250, "g") == 250
        assert normalize_weight("250g", "") == 250
        assert normalize_weight("250", "g") == 250
    
    def test_kilograms_conversion(self):
        """Test kilograms conversion (multiply by 1000)."""
        assert normalize_weight(1, "kg") == 1000
        assert normalize_weight(1.5, "kg") == 1500
        assert normalize_weight("1.5kg", "") == 1500
        assert normalize_weight("2", "kg") == 2000
    
    def test_ounces_conversion(self):
        """Test ounces conversion (multiply by 28.3495, rounded)."""
        assert normalize_weight(1, "oz") == 28
        assert normalize_weight(12, "oz") == 340  # 12 * 28.3495 = 340.194, rounded to 340
        assert normalize_weight("12 oz", "") == 340
        assert normalize_weight(1.5, "oz") == 43  # 1.5 * 28.3495 = 42.52425, rounded to 43
    
    def test_pounds_conversion(self):
        """Test pounds conversion (multiply by 453.592, rounded)."""
        assert normalize_weight(1, "lb") == 454  # 1 * 453.592 = 453.592, rounded to 454
        assert normalize_weight(1, "lbs") == 454
        assert normalize_weight("2", "lb") == 907  # 2 * 453.592 = 907.184, rounded to 907
        assert normalize_weight(0.5, "lb") == 227  # 0.5 * 453.592 = 226.796, rounded to 227
    
    def test_unit_variations_grams(self):
        """Test gram unit variations."""
        assert normalize_weight(250, "gram") == 250
        assert normalize_weight(250, "grams") == 250
        assert normalize_weight(250, "G") == 250  # Case insensitive
        assert normalize_weight(250, "GRAM") == 250
    
    def test_unit_variations_kilograms(self):
        """Test kilogram unit variations."""
        assert normalize_weight(1, "kilogram") == 1000
        assert normalize_weight(1, "kilograms") == 1000
        assert normalize_weight(1, "KG") == 1000
        assert normalize_weight(1, "KILOGRAM") == 1000
    
    def test_unit_variations_ounces(self):
        """Test ounce unit variations."""
        assert normalize_weight(1, "ounce") == 28
        assert normalize_weight(1, "ounces") == 28
        assert normalize_weight(1, "OZ") == 28
        assert normalize_weight(1, "OUNCE") == 28
    
    def test_unit_variations_pounds(self):
        """Test pound unit variations."""
        assert normalize_weight(1, "pound") == 454
        assert normalize_weight(1, "pounds") == 454
        assert normalize_weight(1, "LB") == 454
        assert normalize_weight(1, "POUND") == 454
        assert normalize_weight(1, "lbs") == 454
    
    def test_string_inputs_with_unit(self):
        """Test string inputs with unit embedded."""
        assert normalize_weight("250g", "") == 250
        assert normalize_weight("1.5kg", "") == 1500
        assert normalize_weight("12 oz", "") == 340
        assert normalize_weight("2lb", "") == 907
    
    def test_string_inputs_with_whitespace(self):
        """Test string inputs with whitespace."""
        assert normalize_weight(" 250g ", "") == 250
        assert normalize_weight(" 1.5 kg ", "") == 1500
        assert normalize_weight(" 12  oz  ", "") == 340
    
    def test_numeric_inputs_with_separate_unit(self):
        """Test numeric inputs with separate unit parameter."""
        assert normalize_weight(250, "g") == 250
        assert normalize_weight(1.5, "kg") == 1500
        assert normalize_weight(12, "oz") == 340
        assert normalize_weight(2, "lb") == 907
    
    def test_missing_unit_assumes_grams(self):
        """Test missing unit assumes grams."""
        assert normalize_weight(250, "") == 250
        assert normalize_weight(250, "   ") == 250
        assert normalize_weight("250", "") == 250
    
    def test_decimal_values_rounding(self):
        """Test decimal values are rounded correctly."""
        # 1.5 kg = 1500 grams (exact)
        assert normalize_weight(1.5, "kg") == 1500
        # 1.5 oz = 42.52425 grams, rounded to 43
        assert normalize_weight(1.5, "oz") == 43
        # 0.5 lb = 226.796 grams, rounded to 227
        assert normalize_weight(0.5, "lb") == 227


class TestNormalizeWeightTypeValidation:
    """Tests for input type validation."""
    
    def test_invalid_weight_value_type_list(self):
        """Test TypeError for list weight_value."""
        with pytest.raises(TypeError) as exc_info:
            normalize_weight([250], "g")
        assert "weight_value must be str, int, or float" in str(exc_info.value)
        assert "list" in str(exc_info.value)
    
    def test_invalid_weight_value_type_dict(self):
        """Test TypeError for dict weight_value."""
        with pytest.raises(TypeError) as exc_info:
            normalize_weight({"value": 250}, "g")
        assert "weight_value must be str, int, or float" in str(exc_info.value)
        assert "dict" in str(exc_info.value)
    
    def test_invalid_weight_value_type_none(self):
        """Test TypeError for None weight_value."""
        with pytest.raises(TypeError) as exc_info:
            normalize_weight(None, "g")
        assert "weight_value must be str, int, or float" in str(exc_info.value)
        assert "NoneType" in str(exc_info.value)
    
    def test_invalid_unit_type_int(self):
        """Test TypeError for int unit."""
        with pytest.raises(TypeError) as exc_info:
            normalize_weight(250, 123)
        assert "unit must be str" in str(exc_info.value)
        assert "int" in str(exc_info.value)
    
    def test_invalid_unit_type_list(self):
        """Test TypeError for list unit."""
        with pytest.raises(TypeError) as exc_info:
            normalize_weight(250, ["g"])
        assert "unit must be str" in str(exc_info.value)
        assert "list" in str(exc_info.value)


class TestNormalizeWeightValueValidation:
    """Tests for value validation (negative, zero, invalid strings)."""
    
    def test_negative_weight_raises_value_error(self):
        """Test ValueError for negative weight."""
        with pytest.raises(ValueError) as exc_info:
            normalize_weight(-100, "g")
        assert "must be positive" in str(exc_info.value).lower()
    
    def test_zero_weight_raises_value_error(self):
        """Test ValueError for zero weight."""
        with pytest.raises(ValueError) as exc_info:
            normalize_weight(0, "g")
        assert "must be positive" in str(exc_info.value).lower()
    
    def test_negative_string_weight_raises_value_error(self):
        """Test ValueError for negative string weight."""
        with pytest.raises(ValueError) as exc_info:
            normalize_weight("-100g", "")
        assert "must be positive" in str(exc_info.value).lower()
    
    def test_invalid_string_format_raises_value_error(self):
        """Test ValueError for invalid string format."""
        with pytest.raises(ValueError) as exc_info:
            normalize_weight("invalid", "")
        assert "Could not parse" in str(exc_info.value)


class TestNormalizeWeightStringParsing:
    """Tests for string parsing functionality."""
    
    def test_string_with_number_and_unit(self):
        """Test parsing string with number and unit."""
        assert normalize_weight("250g", "") == 250
        assert normalize_weight("1.5kg", "") == 1500
        assert normalize_weight("12oz", "") == 340
    
    def test_string_with_whitespace_between_number_and_unit(self):
        """Test parsing string with whitespace between number and unit."""
        assert normalize_weight("250 g", "") == 250
        assert normalize_weight("1.5 kg", "") == 1500
        assert normalize_weight("12 oz", "") == 340
    
    def test_string_with_whitespace_around(self):
        """Test parsing string with whitespace around."""
        assert normalize_weight("  250g  ", "") == 250
        assert normalize_weight("  1.5kg  ", "") == 1500
    
    def test_case_insensitive_unit_matching(self):
        """Test case-insensitive unit matching."""
        assert normalize_weight("250G", "") == 250
        assert normalize_weight("1.5KG", "") == 1500
        assert normalize_weight("12OZ", "") == 340
        assert normalize_weight("2LB", "") == 907
    
    def test_string_with_only_number(self):
        """Test string with only number (no unit in string)."""
        assert normalize_weight("250", "g") == 250
        assert normalize_weight("1.5", "kg") == 1500


class TestNormalizeWeightUnrecognizedUnits:
    """Tests for unrecognized unit handling."""
    
    @patch("src.extractors.normalizers._logger")
    def test_unrecognized_unit_logs_warning_and_defaults_to_grams(self, mock_logger):
        """Test unrecognized unit logs warning and defaults to grams."""
        result = normalize_weight(250, "invalid_unit")
        
        # Should default to grams (no conversion)
        assert result == 250
        
        # Should log warning
        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args
        assert "Unrecognized unit" in call_args[0][0]
        assert call_args[1]["extra"]["unit"] == "invalid_unit"
        assert call_args[1]["extra"]["weight_value"] == 250.0
    
    @patch("src.extractors.normalizers._logger")
    def test_unrecognized_unit_in_string_logs_warning(self, mock_logger):
        """Test unrecognized unit in string logs warning."""
        result = normalize_weight("250xyz", "")
        
        # Should default to grams
        assert result == 250
        
        # Should log warning
        mock_logger.warning.assert_called_once()


class TestNormalizeWeightEdgeCases:
    """Tests for edge cases."""
    
    def test_very_small_decimal(self):
        """Test very small decimal value."""
        # 0.001 kg = 1 gram
        assert normalize_weight(0.001, "kg") == 1
    
    def test_large_value(self):
        """Test large value."""
        # 100 kg = 100000 grams
        assert normalize_weight(100, "kg") == 100000
    
    def test_unit_with_mixed_case(self):
        """Test unit with mixed case."""
        assert normalize_weight(250, "Kg") == 250000
        assert normalize_weight(250, "Oz") == 7087  # 250 * 28.3495 = 7087.375, rounded to 7087
    
    def test_string_with_multiple_spaces(self):
        """Test string with multiple spaces."""
        assert normalize_weight("250   g", "") == 250
        assert normalize_weight("  1.5   kg  ", "") == 1500

