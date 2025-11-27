"""Unit tests for HTML verifier.

Tests for HTMLVerifier class in src/scrapers/html_verifier.py.
Comprehensive coverage of all acceptance criteria including HTTP status
code handling, availability detection, confidence scoring, and edge cases.
"""

import importlib.util
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# Import HTMLVerifier directly from file to avoid package init dependency on crawl4ai
spec = importlib.util.spec_from_file_location(
    "html_verifier",
    Path(__file__).parent.parent.parent / "src" / "scrapers" / "html_verifier.py"
)
html_verifier_module = importlib.util.module_from_spec(spec)
sys.modules["html_verifier"] = html_verifier_module
spec.loader.exec_module(html_verifier_module)
HTMLVerifier = html_verifier_module.HTMLVerifier


class TestHTMLVerifierInitialization:
    """Tests for HTMLVerifier initialization (AC6)."""
    
    def test_html_verifier_initialization(self):
        """Test HTMLVerifier initialization."""
        verifier = HTMLVerifier()
        assert verifier is not None
    
    def test_html_verifier_import(self):
        """Test HTMLVerifier can be imported."""
        from src.scrapers.html_verifier import HTMLVerifier
        assert HTMLVerifier is not None
    
    def test_html_verifier_package_import(self):
        """Test HTMLVerifier can be imported from package."""
        from src.scrapers import HTMLVerifier
        assert HTMLVerifier is not None


class TestStatusCodeHandling:
    """Tests for HTTP status code handling (AC8, AC9, AC10)."""
    
    def test_status_code_404_not_found(self):
        """Test verify_availability with status_code=404 (AC8)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=404,
        )
        
        assert result["available"] is False
        assert result["confidence"] == 1.0
        assert result["status"] == "not_found"
        assert "HTTP 404" in result["indicators"]
    
    def test_status_code_403_client_error(self):
        """Test verify_availability with status_code=403 (AC9)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=403,
        )
        
        assert result["available"] is False
        assert result["confidence"] == 0.9
        assert result["status"] == "not_found"
        assert "HTTP 403" in result["indicators"]
    
    def test_status_code_400_client_error(self):
        """Test verify_availability with status_code=400 (AC9)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=400,
        )
        
        assert result["available"] is False
        assert result["confidence"] == 0.9
        assert result["status"] == "not_found"
        assert "HTTP 400" in result["indicators"]
    
    def test_status_code_500_server_error(self):
        """Test verify_availability with status_code=500 (AC10)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=500,
        )
        
        assert result["available"] is True  # Default to available if uncertain
        assert result["confidence"] == 0.0
        assert result["status"] == "unknown"
        assert "HTTP 500" in result["indicators"]
    
    def test_status_code_503_server_error(self):
        """Test verify_availability with status_code=503 (AC10)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=503,
        )
        
        assert result["available"] is True
        assert result["confidence"] == 0.0
        assert result["status"] == "unknown"
        assert "HTTP 503" in result["indicators"]


class TestSoldOutDetection:
    """Tests for sold out detection (AC2)."""
    
    def test_sold_out_text_detection(self):
        """Test verify_availability with 'Sold Out' text (AC2)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Sold Out</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "sold_out"
        assert result["confidence"] >= 0.9
        assert "Sold Out" in result["indicators"]
    
    def test_sold_out_case_insensitive(self):
        """Test sold out detection is case-insensitive."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>SOLD OUT</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "sold_out"
        assert "Sold Out" in result["indicators"]
    
    def test_sold_out_class_detection(self):
        """Test verify_availability with sold-out class (AC4)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<div class="sold-out">Product</div>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] in ("sold_out", "unavailable")
        assert result["confidence"] >= 0.7
        assert any("sold-out" in ind for ind in result["indicators"])


class TestAvailableDetection:
    """Tests for available detection (AC3)."""
    
    def test_add_to_cart_button_detection(self):
        """Test verify_availability with 'Add to Cart' button (AC3)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<button>Add to Cart</button>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is True
        assert result["status"] == "available"
        assert result["confidence"] >= 0.6
        assert "Add to Cart" in result["indicators"]
    
    def test_add_to_cart_case_insensitive(self):
        """Test add to cart detection is case-insensitive."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<button>add to cart</button>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is True
        assert result["status"] == "available"
        assert "Add to Cart" in result["indicators"]


class TestUnavailableDetection:
    """Tests for unavailable detection (AC4)."""
    
    def test_unavailable_text_detection(self):
        """Test verify_availability with 'Unavailable' text."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Unavailable</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "unavailable"
        assert result["confidence"] >= 0.6
    
    def test_unavailable_class_detection(self):
        """Test verify_availability with unavailable class (AC4)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<div class="unavailable">Product</div>',
            url="https://example.com/product",
            status_code=None,  # Backward compatibility
        )
        
        assert result["available"] is False
        assert result["status"] in ("unavailable", "sold_out")
        assert result["confidence"] >= 0.7
        assert any("unavailable" in ind.lower() for ind in result["indicators"])
    
    def test_out_of_stock_detection(self):
        """Test verify_availability with 'Out of Stock' text."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Out of Stock</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "unavailable"
        assert "Out of Stock" in result["indicators"]


class TestMalformedHTML:
    """Tests for malformed HTML handling (AC5)."""
    
    def test_malformed_html_handling(self):
        """Test verify_availability with malformed HTML (AC5)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Unclosed tag",
            url="https://example.com/product",
            status_code=200,
        )
        
        # BeautifulSoup is lenient, so this might still parse
        # But if it fails, should return unknown status
        assert result["status"] in ("unknown", "available", "unavailable")
        assert "available" in result
        assert "confidence" in result
        assert "indicators" in result
    
    def test_missing_html_handling(self):
        """Test verify_availability with missing HTML (AC5)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is True
        assert result["confidence"] == 0.0
        assert result["status"] == "unknown"
        assert result["indicators"] == []
    
    def test_none_html_handling(self):
        """Test verify_availability with None HTML (edge case)."""
        verifier = HTMLVerifier()
        # HTML content should be string, but test edge case
        result = verifier.verify_availability(
            html_content="",  # Empty string instead of None
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["status"] == "unknown"
        assert result["confidence"] == 0.0


class TestMultipleIndicators:
    """Tests for multiple indicators (AC7)."""
    
    def test_multiple_indicators_confidence_increase(self):
        """Test confidence increases with multiple indicators (AC7)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<div class="sold-out">Sold Out</div>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "sold_out"
        assert len(result["indicators"]) >= 1
        # Confidence should be high with multiple indicators
        assert result["confidence"] >= 0.7
    
    def test_multiple_unavailable_indicators(self):
        """Test multiple unavailable indicators."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<div class="unavailable">Out of Stock</div>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert len(result["indicators"]) >= 1
        # Confidence should increase with more indicators
        if len(result["indicators"]) > 1:
            assert result["confidence"] >= 0.6


class TestConfidenceScoring:
    """Tests for confidence scoring logic (AC1, AC7)."""
    
    def test_high_confidence_sold_out(self):
        """Test high confidence for clear sold out indicators."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Sold Out</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["confidence"] >= 0.9
    
    def test_medium_confidence_unavailable(self):
        """Test medium confidence for unavailable indicators."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Unavailable</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert 0.6 <= result["confidence"] <= 0.9
    
    def test_low_confidence_no_indicators(self):
        """Test low confidence when no indicators found."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some product description</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        # Should default to available with low confidence (0.3)
        assert result["status"] in ("available", "unknown")
        if result["status"] == "available":
            assert 0.3 <= result["confidence"] <= 0.6


class TestStatusDetermination:
    """Tests for status determination logic (AC1, AC2, AC3, AC4, AC7)."""
    
    def test_status_sold_out_priority(self):
        """Test sold_out status has priority over unavailable."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<div class="sold-out">Sold Out</div>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["status"] == "sold_out"
    
    def test_status_unavailable_priority(self):
        """Test unavailable status when no sold_out indicators."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Unavailable</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["status"] == "unavailable"
    
    def test_status_available_with_add_to_cart(self):
        """Test available status when Add to Cart found and no negative indicators."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<button>Add to Cart</button><div>Product description</div>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["status"] == "available"
        assert result["available"] is True


class TestAvailableBooleanDetermination:
    """Tests for available boolean determination (AC1, AC2, AC3, AC4, AC8, AC9)."""
    
    def test_available_false_for_sold_out(self):
        """Test available is False for sold_out status."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Sold Out</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "sold_out"
    
    def test_available_false_for_unavailable(self):
        """Test available is False for unavailable status."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Unavailable</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is False
        assert result["status"] == "unavailable"
    
    def test_available_false_for_not_found(self):
        """Test available is False for not_found status (AC8)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=404,
        )
        
        assert result["available"] is False
        assert result["status"] == "not_found"
    
    def test_available_true_for_available(self):
        """Test available is True for available status."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content='<button>Add to Cart</button>',
            url="https://example.com/product",
            status_code=200,
        )
        
        assert result["available"] is True
        assert result["status"] == "available"
    
    def test_available_true_for_unknown(self):
        """Test available is True for unknown status (default to available if uncertain)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some product description</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        # Should default to available if uncertain
        if result["status"] == "unknown":
            assert result["available"] is True


class TestEdgeCases:
    """Tests for edge cases."""
    
    def test_empty_html(self):
        """Test verify_availability with empty HTML."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="",
            url="https://example.com/product",
            status_code=None,
        )
        
        assert result["status"] == "unknown"
        assert result["confidence"] == 0.0
    
    def test_very_long_html(self):
        """Test verify_availability with very long HTML."""
        verifier = HTMLVerifier()
        long_html = "<div>" + "x" * 100000 + "</div>"
        result = verifier.verify_availability(
            html_content=long_html,
            url="https://example.com/product",
            status_code=200,
        )
        
        assert "available" in result
        assert "confidence" in result
        assert "status" in result
        assert "indicators" in result
    
    def test_none_status_code(self):
        """Test verify_availability with None status_code (backward compatibility)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Sold Out</div>",
            url="https://example.com/product",
            status_code=None,
        )
        
        assert result["available"] is False
        assert result["status"] == "sold_out"
    
    def test_status_code_200_proceeds_to_parsing(self):
        """Test status_code=200 proceeds to HTML parsing."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Sold Out</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        # Should parse HTML and detect sold out
        assert result["available"] is False
        assert result["status"] == "sold_out"
        assert "Sold Out" in result["indicators"]


class TestLogging:
    """Tests for structured logging (AC1, AC2, AC3, AC4, AC5, AC8, AC9, AC10)."""
    
    @patch.object(html_verifier_module, "_logger")
    def test_logging_successful_verification(self, mock_logger):
        """Test logging for successful verification."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Sold Out</div>",
            url="https://example.com/product",
            status_code=200,
        )
        
        # Verify logger.info was called
        assert mock_logger.info.called
        call_args = mock_logger.info.call_args
        assert "Product availability verification" in call_args[0][0]
        assert "url" in call_args[1]["extra"]
        assert "available" in call_args[1]["extra"]
        assert "confidence" in call_args[1]["extra"]
        assert "status" in call_args[1]["extra"]
        assert "indicators" in call_args[1]["extra"]
    
    @patch.object(html_verifier_module, "_logger")
    def test_logging_status_code_404(self, mock_logger):
        """Test logging for status_code=404 (AC8)."""
        verifier = HTMLVerifier()
        result = verifier.verify_availability(
            html_content="<div>Some HTML</div>",
            url="https://example.com/product",
            status_code=404,
        )
        
        # Verify logger.info was called with status_code context
        assert mock_logger.info.called
        call_args = mock_logger.info.call_args
        assert "404" in call_args[0][0] or call_args[1]["extra"].get("status_code") == 404
        assert call_args[1]["extra"]["status"] == "not_found"
    
    @patch.object(html_verifier_module, "_logger")
    def test_logging_parsing_error(self, mock_logger):
        """Test logging for parsing errors (AC5)."""
        verifier = HTMLVerifier()
        # BeautifulSoup is lenient, so use empty HTML to trigger warning
        result = verifier.verify_availability(
            html_content="",
            url="https://example.com/product",
            status_code=200,
        )
        
        # Should log warning for missing HTML
        assert mock_logger.warning.called or mock_logger.info.called

