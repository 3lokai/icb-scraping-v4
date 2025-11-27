"""Unit tests for grind normalization function.

Tests for normalize_grind() function in src/extractors/normalizers.py.
"""

import pytest
from unittest.mock import patch

from src.extractors.normalizers import normalize_grind


class TestNormalizeGrindImports:
    """Tests for function imports."""
    
    def test_imports_from_module(self):
        """Test that function can be imported from module."""
        from src.extractors.normalizers import normalize_grind
        assert callable(normalize_grind)
    
    def test_imports_from_package(self):
        """Test that function can be imported from package."""
        from src.extractors import normalize_grind
        assert callable(normalize_grind)


class TestNormalizeGrindNoneAndEmpty:
    """Tests for None and empty string handling."""
    
    def test_none_input_returns_none(self):
        """Test None input returns None."""
        assert normalize_grind(None) is None
    
    def test_empty_string_returns_none(self):
        """Test empty string returns None."""
        assert normalize_grind("") is None
    
    def test_whitespace_only_returns_none(self):
        """Test whitespace-only string returns None."""
        assert normalize_grind("   ") is None
        assert normalize_grind("\t\n") is None


class TestNormalizeGrindShopifyFormat:
    """Tests for Shopify format variations."""
    
    def test_whole_beans_variations(self):
        """Test whole bean variations."""
        assert normalize_grind("Whole Beans") == "whole"
        assert normalize_grind("whole bean") == "whole"
        assert normalize_grind("whole-bean") == "whole"
        assert normalize_grind("wholebean") == "whole"
    
    def test_espresso_variations(self):
        """Test espresso variations."""
        assert normalize_grind("Espresso") == "espresso"
        assert normalize_grind("espresso") == "espresso"
    
    def test_moka_pot_variations(self):
        """Test moka pot variations."""
        assert normalize_grind("Mokapot") == "moka pot"
        assert normalize_grind("Moka Pot") == "moka pot"
        assert normalize_grind("moka pot") == "moka pot"
    
    def test_aeropress_variations(self):
        """Test aeropress variations."""
        assert normalize_grind("Aeropress") == "aeropress"
        assert normalize_grind("aeropress") == "aeropress"
        assert normalize_grind("Inverted Aeropress") == "aeropress"
    
    def test_south_indian_filter(self):
        """Test South Indian filter."""
        assert normalize_grind("South Indian Filter") == "south indian filter"
        assert normalize_grind("south indian filter") == "south indian filter"
    
    def test_chemex_maps_to_pour_over(self):
        """Test Chemex maps to pour over."""
        assert normalize_grind("Chemex") == "pour over"
        assert normalize_grind("chemex") == "pour over"
    
    def test_drip_machine_maps_to_filter(self):
        """Test Drip Machine maps to filter."""
        assert normalize_grind("Drip Machine") == "filter"
        assert normalize_grind("drip") == "filter"


class TestNormalizeGrindWooCommerceFormat:
    """Tests for WooCommerce format (kebab-case)."""
    
    def test_aero_press(self):
        """Test aero-press maps to aeropress."""
        assert normalize_grind("aero-press") == "aeropress"
    
    def test_cold_brew(self):
        """Test cold-brew maps to cold_brew."""
        assert normalize_grind("cold-brew") == "cold_brew"
    
    def test_espresso(self):
        """Test espresso."""
        assert normalize_grind("espresso") == "espresso"
    
    def test_french_press(self):
        """Test french-press maps to french press."""
        assert normalize_grind("french-press") == "french press"
    
    def test_mocha_pot(self):
        """Test mocha-pot maps to moka pot."""
        assert normalize_grind("mocha-pot") == "moka pot"


class TestNormalizeGrindCommonVariations:
    """Tests for common variations."""
    
    def test_filter_variations(self):
        """Test filter variations."""
        assert normalize_grind("filter") == "filter"
        assert normalize_grind("filter grind") == "filter"
        assert normalize_grind("drip") == "filter"
        assert normalize_grind("drip grind") == "filter"
    
    def test_coffee_filter_variations(self):
        """Test coffee filter variations."""
        assert normalize_grind("coffee filter") == "coffee filter"
        assert normalize_grind("coffee filter grind") == "coffee filter"
    
    def test_espresso_variants_consolidate(self):
        """Test all espresso variants map to single value."""
        assert normalize_grind("home espresso") == "espresso"
        assert normalize_grind("commercial espresso") == "espresso"
        assert normalize_grind("espresso") == "espresso"
    
    def test_omni_variations(self):
        """Test omni variations."""
        assert normalize_grind("omni") == "omni"
        assert normalize_grind("omni grind") == "omni"
        assert normalize_grind("universal") == "omni"
        assert normalize_grind("multi-purpose") == "omni"
        assert normalize_grind("multipurpose") == "omni"
    
    def test_turkish_variations(self):
        """Test turkish variations including typo."""
        assert normalize_grind("turkish") == "turkish"
        assert normalize_grind("turkish grind") == "turkish"
        assert normalize_grind("turksh") == "turkish"  # Handle typo
    
    def test_pour_over_variations(self):
        """Test pour over variations."""
        assert normalize_grind("pour over") == "pour over"
        assert normalize_grind("pour over grind") == "pour over"
        assert normalize_grind("pourover") == "pour over"
        assert normalize_grind("v60") == "pour over"
        assert normalize_grind("v 60") == "pour over"
        assert normalize_grind("chemex") == "pour over"
    
    def test_syphon_variations(self):
        """Test syphon variations."""
        assert normalize_grind("syphon") == "syphon"
        assert normalize_grind("syphon grind") == "syphon"
        assert normalize_grind("siphon") == "syphon"
        assert normalize_grind("vacuum") == "syphon"
    
    def test_channi_variations(self):
        """Test channi variations."""
        assert normalize_grind("channi") == "channi"
        assert normalize_grind("channi grind") == "channi"
    
    def test_other_variations(self):
        """Test other variations."""
        assert normalize_grind("other") == "other"
        assert normalize_grind("custom") == "other"
        assert normalize_grind("specialty") == "other"


class TestNormalizeGrindWhitespaceAndPunctuation:
    """Tests for whitespace and punctuation handling."""
    
    def test_whitespace_stripping(self):
        """Test whitespace is stripped."""
        assert normalize_grind("  whole  ") == "whole"
        assert normalize_grind(" filter ") == "filter"
        assert normalize_grind(" espresso ") == "espresso"
    
    def test_hyphen_handling(self):
        """Test hyphen handling."""
        assert normalize_grind("aero-press") == "aeropress"
        assert normalize_grind("cold-brew") == "cold_brew"
        assert normalize_grind("french-press") == "french press"
        assert normalize_grind("mocha-pot") == "moka pot"
    
    def test_multiple_spaces(self):
        """Test multiple spaces are handled."""
        assert normalize_grind("pour  over") == "pour over"
        assert normalize_grind("french   press") == "french press"


class TestNormalizeGrindCaseInsensitive:
    """Tests for case-insensitive matching."""
    
    def test_uppercase(self):
        """Test uppercase input."""
        assert normalize_grind("WHOLE") == "whole"
        assert normalize_grind("ESPRESSO") == "espresso"
        assert normalize_grind("AEROPRESS") == "aeropress"
    
    def test_mixed_case(self):
        """Test mixed case input."""
        assert normalize_grind("WhOlE") == "whole"
        assert normalize_grind("EsPrEsSo") == "espresso"
        assert normalize_grind("AeRoPrEsS") == "aeropress"
    
    def test_title_case(self):
        """Test title case input."""
        assert normalize_grind("Whole Bean") == "whole"
        assert normalize_grind("Moka Pot") == "moka pot"
        assert normalize_grind("French Press") == "french press"


class TestNormalizeGrindMultipleMethods:
    """Tests for multiple methods separated by '/'."""
    
    @patch("src.extractors.normalizers._logger")
    def test_multiple_methods_takes_first(self, mock_logger):
        """Test multiple methods separated by '/' takes first."""
        result = normalize_grind("Cold Brew / Channi / French Press")
        assert result == "cold_brew"
        mock_logger.warning.assert_called_once()
        assert "Multiple grind methods detected" in mock_logger.warning.call_args[0][0]
    
    @patch("src.extractors.normalizers._logger")
    def test_inverted_aeropress_pourover(self, mock_logger):
        """Test 'Inverted Aeropress / Pourover' takes first method."""
        result = normalize_grind("Inverted Aeropress / Pourover")
        assert result == "aeropress"
        mock_logger.warning.assert_called_once()
    
    def test_single_method_no_warning(self):
        """Test single method doesn't trigger warning."""
        with patch("src.extractors.normalizers._logger") as mock_logger:
            result = normalize_grind("whole")
            assert result == "whole"
            mock_logger.warning.assert_not_called()
    
    def test_multiple_methods_with_spaces(self):
        """Test multiple methods with spaces around '/'."""
        result = normalize_grind("filter / espresso")
        assert result == "filter"


class TestNormalizeGrindTypeValidation:
    """Tests for input type validation."""
    
    def test_invalid_type_list(self):
        """Test TypeError for list input."""
        with pytest.raises(TypeError) as exc_info:
            normalize_grind(["whole"])
        assert "grind_value must be str or None" in str(exc_info.value)
        assert "list" in str(exc_info.value)
    
    def test_invalid_type_dict(self):
        """Test TypeError for dict input."""
        with pytest.raises(TypeError) as exc_info:
            normalize_grind({"grind": "whole"})
        assert "grind_value must be str or None" in str(exc_info.value)
        assert "dict" in str(exc_info.value)
    
    def test_invalid_type_int(self):
        """Test TypeError for int input."""
        with pytest.raises(TypeError) as exc_info:
            normalize_grind(123)
        assert "grind_value must be str or None" in str(exc_info.value)
        assert "int" in str(exc_info.value)
    
    def test_invalid_type_bool(self):
        """Test TypeError for bool input."""
        with pytest.raises(TypeError) as exc_info:
            normalize_grind(True)
        assert "grind_value must be str or None" in str(exc_info.value)


class TestNormalizeGrindUnrecognizedValues:
    """Tests for unrecognized value handling."""
    
    @patch("src.extractors.normalizers._logger")
    def test_unrecognized_value_logs_warning_and_returns_none(self, mock_logger):
        """Test unrecognized value logs warning and returns None."""
        result = normalize_grind("invalid_grind")
        
        assert result is None
        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args
        assert "Unrecognized grind value" in call_args[0][0]
        assert call_args[1]["extra"]["grind_value"] == "invalid_grind"
    
    @patch("src.extractors.normalizers._logger")
    def test_unrecognized_value_structured_logging(self, mock_logger):
        """Test unrecognized value uses structured logging."""
        result = normalize_grind("unknown_method")
        
        assert result is None
        call_args = mock_logger.warning.call_args
        assert "extra" in call_args[1]
        assert call_args[1]["extra"]["grind_value"] == "unknown_method"


class TestNormalizeGrindEnumValues:
    """Tests for exact enum value mapping."""
    
    def test_all_enum_values(self):
        """Test all enum values map correctly."""
        enum_values = [
            "whole",
            "filter",
            "espresso",
            "omni",
            "other",
            "turkish",
            "moka pot",
            "cold_brew",
            "aeropress",
            "channi",
            "coffee filter",
            "french press",
            "south indian filter",
            "pour over",
            "syphon",
        ]
        
        for enum_value in enum_values:
            assert normalize_grind(enum_value) == enum_value
    
    def test_consolidated_variants(self):
        """Test consolidated variants map to correct enum values."""
        # Espresso variants consolidate
        assert normalize_grind("home espresso") == "espresso"
        assert normalize_grind("commercial espresso") == "espresso"
        
        # Aeropress variants consolidate
        assert normalize_grind("inverted aeropress") == "aeropress"
        assert normalize_grind("inverted aero-press") == "aeropress"
        
        # Moka variants consolidate
        assert normalize_grind("moka") == "moka pot"
        assert normalize_grind("mokapot") == "moka pot"
        assert normalize_grind("mocha pot") == "moka pot"
        
        # Cold brew variants consolidate
        assert normalize_grind("cold brew") == "cold_brew"
        assert normalize_grind("cold-brew") == "cold_brew"
    
    def test_exact_enum_value_format(self):
        """Test exact enum value format (not variations)."""
        # Should return exact enum values, not variations
        assert normalize_grind("whole") == "whole"  # Not "whole_bean"
        assert normalize_grind("turkish") == "turkish"  # Not "turksh"
        assert normalize_grind("moka pot") == "moka pot"  # Not "moka"
        assert normalize_grind("cold_brew") == "cold_brew"  # Not "cold brew"


class TestNormalizeGrindEdgeCases:
    """Tests for edge cases."""
    
    def test_very_long_string(self):
        """Test very long string."""
        long_string = "whole" * 100
        assert normalize_grind(long_string) is None
    
    def test_special_characters(self):
        """Test special characters."""
        assert normalize_grind("whole@#$") is None
        assert normalize_grind("filter!@#") is None
    
    def test_numbers_in_string(self):
        """Test numbers in string."""
        assert normalize_grind("whole123") is None
        assert normalize_grind("filter456") is None
    
    def test_unicode_characters(self):
        """Test unicode characters."""
        assert normalize_grind("wholé") is None
        assert normalize_grind("filte®") is None

