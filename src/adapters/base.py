"""Base adapter interface for platform adapters.

This module defines the abstract base class that all platform adapters
(Shopify, WooCommerce, etc.) must implement, ensuring a consistent
interface for product discovery and data normalization.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List


@dataclass
class Product:
    """Product dataclass representing a product discovered from platform API.
    
    Attributes:
        platform_product_id: Platform-specific product ID as string.
        name: Product name.
        handle: URL slug/handle for the product.
        description: Product description (HTML preserved).
        variants: Raw variant data from platform (list of dictionaries).
        images: Image URLs (list of strings).
        url: Product page URL.
    """
    platform_product_id: str
    name: str
    handle: str
    description: str
    variants: List[Dict]
    images: List[str]
    url: str


class BaseAdapter(ABC):
    """Abstract base class defining the interface contract for all platform adapters.
    
    All platform adapters (Shopify, WooCommerce, future platforms) must inherit
    from this class and implement all abstract methods to ensure consistent
    behavior across different platforms.
    """
    
    @abstractmethod
    def discover_products(self, base_url: str, products_endpoint: str) -> List[Product]:
        """Discover all products from platform API.
        
        This method should fetch all products from the platform's API endpoint,
        handling pagination as needed, and return a list of Product dataclass
        instances.
        
        Args:
            base_url: Base URL of the platform (e.g., "https://example.com").
            products_endpoint: API endpoint path for products (e.g., "/api/products").
            
        Returns:
            List of Product dataclass instances representing discovered products.
            
        Raises:
            Platform-specific exceptions for API errors, network issues, etc.
        """
        pass
    
    @abstractmethod
    def get_product_html_url(self, product: Product, base_url: str) -> str:
        """Construct the product page URL from Product dataclass and base URL.
        
        This method builds the full URL to the product's HTML page based on
        the product's handle or other URL components.
        
        Args:
            product: Product dataclass instance containing product information.
            base_url: Base URL of the platform (e.g., "https://example.com").
            
        Returns:
            Full URL string to the product's HTML page.
        """
        pass
    
    @abstractmethod
    def normalize_variant(self, variant_data: Dict) -> Dict:
        """Normalize platform-specific variant data to common format.
        
        This method converts platform-specific variant dictionary structure
        to a normalized format that can be used consistently across all
        platforms.
        
        Args:
            variant_data: Platform-specific variant dictionary.
            
        Returns:
            Normalized variant dictionary with standardized field names and types.
        """
        pass

