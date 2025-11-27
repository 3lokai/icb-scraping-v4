"""Shopify platform adapter implementation.

This module provides the ShopifyAdapter class that implements the BaseAdapter
interface for discovering products from Shopify stores via the `/products.json` API endpoint.

The adapter handles:
- Pagination (250 products per page)
- Rate limiting (2 requests/second)
- Retry logic with exponential backoff
- Error handling and structured logging
"""

import time
from typing import Dict, List

import requests

from src.adapters.base import BaseAdapter, Product
from src.utils.errors import AdapterError
from src.utils.logging import get_logger

# Rate limit: 2 requests/second = 0.5 seconds between requests
RATE_LIMIT_DELAY = 0.5

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAYS = [1, 2, 4]  # Exponential backoff delays in seconds

# Request timeout configuration
REQUEST_TIMEOUT = 5  # seconds

# Shopify pagination limit
PRODUCTS_PER_PAGE = 250


class ShopifyAdapter(BaseAdapter):
    """Adapter for discovering products from Shopify stores.
    
    This adapter implements the BaseAdapter interface to discover products
    from Shopify stores via the `/products.json` API endpoint. It handles
    pagination, rate limiting, retry logic, and error handling.
    """
    
    def __init__(self):
        """Initialize ShopifyAdapter."""
        self.logger = get_logger(name="shopify_adapter")
    
    def discover_products(self, base_url: str, products_endpoint: str) -> List[Product]:
        """Discover all products from Shopify store.
        
        Fetches all products from the Shopify `/products.json` endpoint,
        handling pagination automatically. Respects rate limits (2 req/sec)
        and implements retry logic with exponential backoff for transient errors.
        
        Args:
            base_url: Base URL of the Shopify store (e.g., "https://example.com").
            products_endpoint: API endpoint path (typically "/products.json").
            
        Returns:
            List of Product dataclass instances representing discovered products.
            
        Raises:
            AdapterError: If API request fails after retries or invalid JSON received.
        """
        all_products: List[Product] = []
        page = 1
        
        # Construct base URL (remove trailing slash if present)
        base_url = base_url.rstrip("/")
        
        # Construct full endpoint URL
        if not products_endpoint.startswith("/"):
            products_endpoint = "/" + products_endpoint
        
        while True:
            # Construct paginated URL
            url = f"{base_url}{products_endpoint}?page={page}"
            
            self.logger.debug(
                "Fetching page",
                extra={"page": page, "base_url": base_url, "url": url}
            )
            
            # Fetch page with retry logic
            page_products = self._fetch_page_with_retry(url, page, base_url)
            
            # If empty page, we've reached the end
            if not page_products:
                break
            
            all_products.extend(page_products)
            
            self.logger.info(
                "Products discovered on page",
                extra={
                    "page": page,
                    "products_on_page": len(page_products),
                    "total_products": len(all_products),
                    "base_url": base_url,
                }
            )
            
            # If we got fewer than 250 products, this is the last page
            if len(page_products) < PRODUCTS_PER_PAGE:
                break
            
            # Rate limiting: wait before next request
            time.sleep(RATE_LIMIT_DELAY)
            page += 1
        
        self.logger.info(
            "Product discovery complete",
            extra={
                "total_products": len(all_products),
                "total_pages": page,
                "base_url": base_url,
            }
        )
        
        return all_products
    
    def _fetch_page_with_retry(self, url: str, page: int, base_url: str) -> List[Product]:
        """Fetch a single page of products with retry logic.
        
        Implements exponential backoff retry for HTTP errors and network timeouts.
        Raises AdapterError for invalid JSON responses (no retry).
        
        Args:
            url: Full URL to fetch (including page parameter).
            page: Page number for logging.
            
        Returns:
            List of Product instances from this page.
            
        Raises:
            AdapterError: If request fails after all retries or invalid JSON received.
        """
        last_exception = None
        
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = requests.get(url, timeout=REQUEST_TIMEOUT)
                
                # Check for HTTP errors (4xx, 5xx)
                response.raise_for_status()
                
                # Parse JSON response
                try:
                    response_data = response.json()
                except requests.exceptions.JSONDecodeError as e:
                    # Invalid JSON - don't retry, raise immediately
                    self.logger.error(
                        "Invalid JSON response",
                        extra={
                            "url": url,
                            "page": page,
                            "status_code": response.status_code,
                            "response_preview": response.text[:200],
                        }
                    )
                    raise AdapterError(
                        f"Invalid JSON response from Shopify API: {str(e)}",
                        platform="shopify"
                    ) from e
                
                # Extract products array from Shopify response structure: {"products": [...]}
                if isinstance(response_data, dict):
                    products_data = response_data.get("products", [])
                elif isinstance(response_data, list):
                    # Handle case where response is already a list (shouldn't happen with Shopify, but be defensive)
                    products_data = response_data
                else:
                    self.logger.error(
                        "Unexpected response structure",
                        extra={
                            "url": url,
                            "page": page,
                            "response_type": type(response_data).__name__,
                        }
                    )
                    raise AdapterError(
                        f"Unexpected response structure: expected dict or list, got {type(response_data).__name__}",
                        platform="shopify"
                    )
                
                # Handle empty product list (not an error)
                if not products_data or len(products_data) == 0:
                    return []
                
                # Convert Shopify product data to Product instances
                products = self._parse_products(products_data, base_url=base_url)
                
                return products
                
            except requests.exceptions.HTTPError as e:
                last_exception = e
                status_code = e.response.status_code if e.response else None
                
                self.logger.warning(
                    "HTTP error during product fetch",
                    extra={
                        "url": url,
                        "page": page,
                        "attempt": attempt,
                        "max_retries": MAX_RETRIES,
                        "status_code": status_code,
                    }
                )
                
                # Don't retry on client errors (4xx) except for rate limiting
                if status_code and 400 <= status_code < 500 and status_code != 429:
                    raise AdapterError(
                        f"HTTP {status_code} error: {str(e)}",
                        platform="shopify"
                    ) from e
                
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                last_exception = e
                
                self.logger.warning(
                    "Network error during product fetch",
                    extra={
                        "url": url,
                        "page": page,
                        "attempt": attempt,
                        "max_retries": MAX_RETRIES,
                        "error_type": type(e).__name__,
                    }
                )
            
            # If not last attempt, wait before retry
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt - 1]
                self.logger.debug(
                    "Retrying after delay",
                    extra={"delay_seconds": delay, "attempt": attempt + 1}
                )
                time.sleep(delay)
        
        # All retries exhausted
        error_msg = f"Failed to fetch products after {MAX_RETRIES} attempts"
        if last_exception:
            error_msg += f": {str(last_exception)}"
        
        self.logger.error(
            "Product fetch failed after retries",
            extra={
                "url": url,
                "page": page,
                "max_retries": MAX_RETRIES,
            }
        )
        
        raise AdapterError(error_msg, platform="shopify") from last_exception
    
    def _parse_products(self, products_data: List[Dict], base_url: str) -> List[Product]:
        """Parse Shopify product data into Product dataclass instances.
        
        Maps Shopify product fields to Product dataclass fields:
        - Shopify `id` → `platform_product_id` (as string)
        - Shopify `title` → `name`
        - Shopify `handle` → `handle`
        - Shopify `body_html` → `description` (preserve HTML)
        - Shopify `variants` → `variants` (preserve raw data)
        - Shopify `images` → `images` (extract `src` URLs)
        
        Args:
            products_data: List of Shopify product dictionaries.
            base_url: Base URL for constructing product URLs.
            
        Returns:
            List of Product dataclass instances.
        """
        products = []
        
        for product_data in products_data:
            # Skip non-dict items (defensive check)
            if not isinstance(product_data, dict):
                self.logger.warning(
                    "Skipping non-dict product data",
                    extra={
                        "product_data_type": type(product_data).__name__,
                        "product_data_preview": str(product_data)[:100],
                    }
                )
                continue
            
            # Extract image URLs (Shopify images array contains objects with `src` field)
            image_urls = []
            if "images" in product_data and isinstance(product_data["images"], list):
                for image_obj in product_data["images"]:
                    if isinstance(image_obj, dict) and "src" in image_obj:
                        image_urls.append(image_obj["src"])
            
            # Create Product instance
            product = Product(
                platform_product_id=str(product_data.get("id", "")),
                name=product_data.get("title", ""),
                handle=product_data.get("handle", ""),
                description=product_data.get("body_html", ""),
                variants=product_data.get("variants", []),
                images=image_urls,
                url="",  # Will be set via get_product_html_url
            )
            
            # Set product URL
            product.url = self.get_product_html_url(product, base_url)
            
            products.append(product)
        
        return products
    
    def get_product_html_url(self, product: Product, base_url: str) -> str:
        """Construct the product page URL from Product and base URL.
        
        Shopify product URLs follow the format: {base_url}/products/{handle}
        
        Args:
            product: Product dataclass instance containing product information.
            base_url: Base URL of the Shopify store (e.g., "https://example.com").
            
        Returns:
            Full URL string to the product's HTML page.
        """
        # Remove trailing slash from base_url if present
        base_url = base_url.rstrip("/")
        
        return f"{base_url}/products/{product.handle}"
    
    def normalize_variant(self, variant_data: Dict) -> Dict:
        """Normalize Shopify variant data to common format.
        
        In this story, variant normalization preserves the raw Shopify variant
        data structure without transformation. Future stories will add
        normalization logic for weight conversion, grind mapping, and price conversion.
        
        Args:
            variant_data: Shopify variant dictionary (raw data from API).
            
        Returns:
            Variant dictionary (preserved as-is in this story).
        """
        # For this story, preserve raw variant data
        return variant_data

