"""HTML verifier for product availability detection.

This module provides rule-based HTML parsing to verify product availability
from HTML content. It checks HTTP status codes first (404, 4xx, 5xx) before
parsing HTML, then uses BeautifulSoup4 to detect availability indicators
(text content, HTML attributes, button text) with confidence scoring.

The verifier returns structured dictionaries with availability status,
confidence scores, and detected indicators for downstream processing.
"""

from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


class HTMLVerifier:
    """Verifies product availability from HTML content.
    
    This class provides synchronous HTML parsing to detect product
    availability indicators. It checks HTTP status codes first (if provided)
    before parsing HTML, then searches for availability indicators using
    BeautifulSoup4.
    
    Attributes:
        None (stateless class)
    
    Example:
        >>> verifier = HTMLVerifier()
        >>> result = verifier.verify_availability(
        ...     html_content="<div>Sold Out</div>",
        ...     url="https://example.com/product",
        ...     status_code=200
        ... )
        >>> print(result["available"])  # False
        >>> print(result["status"])  # "sold_out"
        >>> print(result["confidence"])  # 0.9
    """
    
    def __init__(self) -> None:
        """Initialize HTMLVerifier instance."""
        pass
    
    def verify_availability(
        self,
        html_content: str,
        url: Optional[str] = None,
        status_code: Optional[int] = None,
    ) -> Dict:
        """Verify product availability from HTML content.
        
        Checks HTTP status code first (if provided) before parsing HTML.
        If status_code indicates an error (404, 4xx, 5xx), returns immediately
        without parsing HTML. Otherwise, parses HTML using BeautifulSoup4 and
        searches for availability indicators.
        
        Args:
            html_content: HTML content to verify (string).
            url: Optional URL for logging context (string).
            status_code: Optional HTTP status code (integer).
        
        Returns:
            Dictionary with keys:
                - available: boolean (True if available, False if sold out/unavailable/not_found)
                - confidence: float (0.0-1.0, confidence score)
                - indicators: list of strings (found indicators)
                - status: string ("available", "sold_out", "unavailable", "not_found", "unknown")
        
        Example:
            >>> verifier = HTMLVerifier()
            >>> result = verifier.verify_availability(
            ...     html_content="<div>Sold Out</div>",
            ...     url="https://example.com/product",
            ...     status_code=200
            ... )
            >>> print(result)
            {
                "available": False,
                "confidence": 0.9,
                "indicators": ["Sold Out"],
                "status": "sold_out"
            }
        """
        # Check status_code first (if provided) - AC8, AC9, AC10
        if status_code is not None:
            if status_code == 404:
                # AC8: 404 Not Found - product page doesn't exist
                result = {
                    "available": False,
                    "confidence": 1.0,
                    "indicators": ["HTTP 404"],
                    "status": "not_found",
                }
                _logger.info(
                    "Product availability verification (404)",
                    extra={
                        "url": url,
                        "status_code": 404,
                        "available": False,
                        "confidence": 1.0,
                        "status": "not_found",
                    },
                )
                return result
            elif 400 <= status_code < 500:
                # AC9: 4xx client errors (except 404) - invalid URL or access denied
                result = {
                    "available": False,
                    "confidence": 0.9,
                    "indicators": [f"HTTP {status_code}"],
                    "status": "not_found",
                }
                _logger.info(
                    "Product availability verification (4xx)",
                    extra={
                        "url": url,
                        "status_code": status_code,
                        "available": False,
                        "confidence": 0.9,
                        "status": "not_found",
                    },
                )
                return result
            elif 500 <= status_code < 600:
                # AC10: 5xx server errors - transient, can't determine availability
                result = {
                    "available": True,
                    "confidence": 0.0,
                    "indicators": [f"HTTP {status_code}"],
                    "status": "unknown",
                }
                _logger.info(
                    "Product availability verification (5xx)",
                    extra={
                        "url": url,
                        "status_code": status_code,
                        "available": True,
                        "confidence": 0.0,
                        "status": "unknown",
                    },
                )
                return result
            # status_code is 200 or other success code - proceed to HTML parsing
        
        # Handle missing/empty HTML - AC1, AC5
        if not html_content or not html_content.strip():
            result = {
                "available": True,
                "confidence": 0.0,
                "indicators": [],
                "status": "unknown",
            }
            _logger.warning(
                "Product availability verification (missing HTML)",
                extra={
                    "url": url,
                    "error": "HTML content is missing or empty",
                    "status": "unknown",
                },
            )
            return result
        
        # Parse HTML using BeautifulSoup4 - AC1, AC5
        try:
            soup = BeautifulSoup(html_content, "html.parser")
        except Exception as e:
            # AC5: Malformed HTML - handle gracefully
            result = {
                "available": True,
                "confidence": 0.0,
                "indicators": [],
                "status": "unknown",
            }
            _logger.warning(
                "Product availability verification (parsing error)",
                extra={
                    "url": url,
                    "error": str(e),
                    "status": "unknown",
                },
            )
            return result
        
        # Find availability indicators - AC1
        text_indicators = self._find_text_indicators(soup)
        attribute_indicators = self._find_attribute_indicators(soup)
        button_indicators = self._find_button_indicators(soup)
        
        # Combine all indicators
        all_indicators = text_indicators + attribute_indicators + button_indicators
        
        # Determine status from indicators - AC1, AC2, AC3, AC4, AC7
        status = self._determine_status(all_indicators)
        
        # Calculate confidence score - AC1, AC7
        confidence = self._calculate_confidence(all_indicators, status)
        
        # Determine available boolean - AC1, AC2, AC3, AC4, AC8, AC9
        available = self._determine_available(status, all_indicators)
        
        # Build result dictionary
        result = {
            "available": available,
            "confidence": confidence,
            "indicators": all_indicators,
            "status": status,
        }
        
        # Log verification results - AC1, AC2, AC3, AC4
        _logger.info(
            "Product availability verification",
            extra={
                "url": url,
                "status_code": status_code,
                "available": available,
                "confidence": confidence,
                "status": status,
                "indicators": all_indicators,
            },
        )
        
        return result
    
    def _find_text_indicators(self, soup: BeautifulSoup) -> List[str]:
        """Find availability indicators in text content.
        
        Searches for case-insensitive text indicators:
        - "Sold Out", "Unavailable", "Out of Stock", "Currently unavailable", "Not available"
        
        Args:
            soup: BeautifulSoup parsed HTML object.
        
        Returns:
            List of found text indicators (strings).
        
        Example:
            >>> soup = BeautifulSoup("<div>Sold Out</div>", "html.parser")
            >>> verifier = HTMLVerifier()
            >>> indicators = verifier._find_text_indicators(soup)
            >>> print(indicators)  # ["Sold Out"]
        """
        indicators: List[str] = []
        
        # Text indicators to search for (case-insensitive)
        text_patterns = [
            "Sold Out",
            "Unavailable",
            "Out of Stock",
            "Currently unavailable",
            "Not available",
        ]
        
        # Get all text content from soup
        text_content = soup.get_text().lower()
        
        # Search for each pattern (case-insensitive)
        for pattern in text_patterns:
            if pattern.lower() in text_content:
                indicators.append(pattern)
        
        return indicators
    
    def _find_attribute_indicators(self, soup: BeautifulSoup) -> List[str]:
        """Find availability indicators in HTML attributes (class, id).
        
        Searches for classes/IDs containing:
        - sold-out, unavailable, out-of-stock, outofstock, out_of_stock
        
        Args:
            soup: BeautifulSoup parsed HTML object.
        
        Returns:
            List of found attribute indicators (strings, e.g., ["class: sold-out"]).
        
        Example:
            >>> soup = BeautifulSoup('<div class="sold-out">Product</div>', "html.parser")
            >>> verifier = HTMLVerifier()
            >>> indicators = verifier._find_attribute_indicators(soup)
            >>> print(indicators)  # ["class: sold-out"]
        """
        indicators: List[str] = []
        
        # Attribute patterns to search for (case-insensitive)
        attribute_patterns = [
            "sold-out",
            "unavailable",
            "out-of-stock",
            "outofstock",
            "out_of_stock",
        ]
        
        # Search for classes
        for element in soup.find_all(class_=True):
            classes = element.get("class", [])
            if isinstance(classes, list):
                for class_name in classes:
                    class_lower = str(class_name).lower()
                    for pattern in attribute_patterns:
                        if pattern in class_lower:
                            indicators.append(f"class: {class_name}")
                            break
        
        # Search for IDs
        for element in soup.find_all(id=True):
            element_id = element.get("id", "")
            if element_id:
                id_lower = str(element_id).lower()
                for pattern in attribute_patterns:
                    if pattern in id_lower:
                        indicators.append(f"id: {element_id}")
                        break
        
        return indicators
    
    def _find_button_indicators(self, soup: BeautifulSoup) -> List[str]:
        """Find availability indicators in button text.
        
        Analyzes button elements and link elements with button-like classes:
        - "Add to Cart" → available indicator
        - "Notify Me", "Pre-order", "Back in Stock" → unavailable indicator
        
        Args:
            soup: BeautifulSoup parsed HTML object.
        
        Returns:
            List of found button indicators (strings).
        
        Example:
            >>> soup = BeautifulSoup('<button>Add to Cart</button>', "html.parser")
            >>> verifier = HTMLVerifier()
            >>> indicators = verifier._find_button_indicators(soup)
            >>> print(indicators)  # ["Add to Cart"]
        """
        indicators: List[str] = []
        
        # Find all button and link elements
        buttons = soup.find_all(["button", "a"])
        
        # Button text patterns
        available_patterns = ["Add to Cart", "Add to cart", "add to cart"]
        unavailable_patterns = ["Notify Me", "Pre-order", "Back in Stock"]
        
        for button in buttons:
            button_text = button.get_text().strip()
            
            # Check for available indicators
            for pattern in available_patterns:
                if pattern.lower() in button_text.lower():
                    indicators.append("Add to Cart")
                    break
            
            # Check for unavailable indicators
            for pattern in unavailable_patterns:
                if pattern.lower() in button_text.lower():
                    indicators.append(pattern)
                    break
        
        return indicators
    
    def _calculate_confidence(
        self, indicators: List[str], status: str
    ) -> float:
        """Calculate confidence score based on indicators and status.
        
        Confidence scoring logic:
        - High confidence (0.9+): Multiple indicators, clear "Sold Out" text, or explicit unavailable class
        - Medium confidence (0.6-0.9): Single strong indicator
        - Low confidence (0.3-0.6): Ambiguous indicators
        - Unknown (0.0-0.3): No indicators found
        
        Multiple indicators: base confidence + (0.1 * additional_indicators), capped at 1.0
        
        Args:
            indicators: List of found indicators (strings).
            status: Status value ("available", "sold_out", "unavailable", "not_found", "unknown").
        
        Returns:
            Confidence score (float, 0.0-1.0).
        
        Example:
            >>> verifier = HTMLVerifier()
            >>> confidence = verifier._calculate_confidence(["Sold Out"], "sold_out")
            >>> print(confidence)  # 0.9
        """
        if not indicators:
            # No indicators found - default to low confidence (0.3) if status is available/unknown
            if status in ("available", "unknown"):
                return 0.3
            return 0.0
        
        # Determine base confidence based on status and indicator strength
        base_confidence = 0.0
        
        # Check for strong indicators
        has_sold_out_text = any("Sold Out" in ind for ind in indicators)
        has_unavailable_class = any("class:" in ind and "sold-out" in ind.lower() or "unavailable" in ind.lower() for ind in indicators)
        has_add_to_cart = any("Add to Cart" in ind for ind in indicators)
        
        if status == "sold_out":
            if has_sold_out_text or has_unavailable_class:
                base_confidence = 0.9
            else:
                base_confidence = 0.7
        elif status == "unavailable":
            if has_unavailable_class:
                base_confidence = 0.8
            else:
                base_confidence = 0.6
        elif status == "available":
            if has_add_to_cart:
                base_confidence = 0.7
            else:
                base_confidence = 0.5
        else:
            # unknown or not_found
            base_confidence = 0.0
        
        # Apply multiplier for multiple indicators: base + (0.1 * additional_indicators), capped at 1.0
        additional_indicators = len(indicators) - 1
        if additional_indicators > 0:
            confidence = base_confidence + (0.1 * additional_indicators)
            return min(confidence, 1.0)
        
        return base_confidence
    
    def _determine_status(self, indicators: List[str]) -> str:
        """Determine status based on indicators.
        
        Status determination logic:
        - If "Sold Out" text or sold-out class found → "sold_out"
        - If "Unavailable" text or unavailable class found → "unavailable"
        - If "Add to Cart" button found and no negative indicators → "available"
        - Otherwise → "unknown"
        
        Priority: not_found > sold_out > unavailable > available > unknown
        Note: not_found status is determined by status_code check, not by HTML parsing.
        
        Args:
            indicators: List of found indicators (strings).
        
        Returns:
            Status string ("available", "sold_out", "unavailable", "not_found", "unknown").
        
        Example:
            >>> verifier = HTMLVerifier()
            >>> status = verifier._determine_status(["Sold Out"])
            >>> print(status)  # "sold_out"
        """
        if not indicators:
            return "unknown"
        
        # Check for sold_out indicators
        sold_out_indicators = [
            "Sold Out",
            "class: sold-out",
            "id: sold-out",
        ]
        for indicator in indicators:
            if any(pattern in indicator for pattern in sold_out_indicators):
                return "sold_out"
        
        # Check for unavailable indicators
        unavailable_indicators = [
            "Unavailable",
            "Out of Stock",
            "Currently unavailable",
            "Not available",
            "class: unavailable",
            "id: unavailable",
            "Notify Me",
            "Pre-order",
        ]
        for indicator in indicators:
            if any(pattern in indicator for pattern in unavailable_indicators):
                return "unavailable"
        
        # Check for available indicators
        available_indicators = ["Add to Cart"]
        has_available = any("Add to Cart" in ind for ind in indicators)
        has_unavailable = any(
            pattern in ind
            for ind in indicators
            for pattern in unavailable_indicators + sold_out_indicators
        )
        
        if has_available and not has_unavailable:
            return "available"
        
        # Default to unknown if no clear indicators
        return "unknown"
    
    def _determine_available(self, status: str, indicators: List[str]) -> bool:
        """Determine available boolean from status and indicators.
        
        Returns False if status is "sold_out", "unavailable", or "not_found".
        Returns True if status is "available" or "unknown" (default to available if uncertain).
        
        Args:
            status: Status string ("available", "sold_out", "unavailable", "not_found", "unknown").
            indicators: List of found indicators (strings) - not used but kept for consistency.
        
        Returns:
            Boolean (True if available, False if sold out/unavailable/not_found).
        
        Example:
            >>> verifier = HTMLVerifier()
            >>> available = verifier._determine_available("sold_out", ["Sold Out"])
            >>> print(available)  # False
        """
        if status in ("sold_out", "unavailable", "not_found"):
            return False
        return True

