"""WooCommerce platform adapter implementation.

This module provides the WooCommerceAdapter class that implements the BaseAdapter
interface for discovering products from WooCommerce stores via the WooCommerce Store API
endpoint (typically `/wp-json/wc/store/products` - public, no authentication required).

The adapter handles:
- Pagination (100 products per page)
- Variable products (fetches individual product to get complete variation details)
- Price conversion from paise to INR
- Rate limiting (1 request/second)
- Retry logic with exponential backoff
- Error handling and structured logging
"""

import time
from typing import Dict, List, Tuple

import requests

from src.adapters.base import BaseAdapter, Product
from src.utils.errors import AdapterError
from src.utils.logging import get_logger

# Rate limit: 1 request/second = 1.0 seconds between requests
RATE_LIMIT_DELAY = 1.0

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAYS = [1, 2, 4]  # Exponential backoff delays in seconds

# Request timeout configuration
REQUEST_TIMEOUT = 5  # seconds

# WooCommerce pagination limit
PRODUCTS_PER_PAGE = 100


class WooCommerceAdapter(BaseAdapter):
    """Adapter for discovering products from WooCommerce stores.
    
    This adapter implements the BaseAdapter interface to discover products
    from WooCommerce stores via the WooCommerce Store API endpoint
    (typically `/wp-json/wc/store/products` - public, no authentication required).
    It handles pagination, variable products, price conversion, rate limiting,
    retry logic, and error handling.
    """
    
    def __init__(self):
        """Initialize WooCommerceAdapter."""
        self.logger = get_logger(name="woocommerce_adapter")
    
    def discover_products(self, base_url: str, products_endpoint: str) -> List[Product]:
        """Discover all products from WooCommerce store.
        
        Fetches all products from the WooCommerce Store API endpoint
        (typically `/wp-json/wc/store/products` - public, no authentication required),
        handling pagination automatically. Respects rate limits (1 req/sec),
        handles variable products by fetching individual product endpoint to get complete
        variation details with prices, converts prices from paise to INR, and implements
        retry logic with exponential backoff for transient errors.
        
        Args:
            base_url: Base URL of the WooCommerce store (e.g., "https://example.com").
            products_endpoint: API endpoint path (typically "/wp-json/wc/store/products").
            
        Returns:
            List of Product dataclass instances representing discovered products.
            
        Raises:
            AdapterError: If API request fails after retries or invalid JSON received.
        """
        all_products: List[Product] = []
        page = 1
        variable_products_count = 0
        
        # Construct base URL (remove trailing slash if present)
        base_url = base_url.rstrip("/")
        
        # Construct full endpoint URL
        if not products_endpoint.startswith("/"):
            products_endpoint = "/" + products_endpoint
        
        while True:
            # Construct paginated URL
            url = f"{base_url}{products_endpoint}?page={page}&per_page={PRODUCTS_PER_PAGE}"
            
            self.logger.debug(
                "Fetching page",
                extra={"page": page, "base_url": base_url, "url": url}
            )
            
            # Fetch page with retry logic
            # Returns list of Product instances
            page_products_data = self._fetch_page_with_retry(url, page, base_url)
            
            # If empty page, we've reached the end
            if not page_products_data:
                break
            
            # Process variable products (fetch variations if needed)
            # _parse_products returns (products, variable_product_ids)
            page_products, variable_product_ids = self._parse_products(page_products_data, base_url=base_url)
            
            processed_products = []
            for product in page_products:
                # Check if product is variable and fetch variations
                if product.platform_product_id in variable_product_ids:
                    variable_products_count += 1
                    product_id = product.platform_product_id
                    
                    self.logger.debug(
                        "Variable product found",
                        extra={"product_id": product_id, "base_url": base_url}
                    )
                    
                    # Fetch variations for variable product
                    variations = self._fetch_variations(base_url, product_id, page)
                    
                    # Merge variations into product variants
                    if variations:
                        product.variants = variations
                        self.logger.debug(
                            "Variations fetched",
                            extra={
                                "product_id": product_id,
                                "variation_count": len(variations),
                            }
                        )
                    
                    # Rate limiting after variations endpoint call
                    time.sleep(RATE_LIMIT_DELAY)
                
                processed_products.append(product)
            
            all_products.extend(processed_products)
            
            self.logger.info(
                "Products discovered on page",
                extra={
                    "page": page,
                    "products_on_page": len(processed_products),
                    "total_products": len(all_products),
                    "variable_products": variable_products_count,
                    "base_url": base_url,
                }
            )
            
            # If we got fewer than 100 products, this is the last page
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
                "variable_products": variable_products_count,
                "base_url": base_url,
            }
        )
        
        return all_products
    
    
    def _fetch_variations(self, base_url: str, product_id: str, page: int) -> List[Dict]:
        """Fetch variations for a variable product.
        
        Makes a request to `/wp-json/wc/store/products/{id}` endpoint to get the full
        product JSON which includes complete variation details with prices.
        The variations endpoint doesn't exist - we need to fetch the individual product.
        
        Args:
            base_url: Base URL of the WooCommerce store.
            product_id: Product ID to fetch variations for.
            page: Page number for logging context.
            
        Returns:
            List of variation dictionaries with complete details including prices.
            Returns empty list if product is not available via public API (401/403) 
            or endpoint doesn't exist (404).
            
        Raises:
            AdapterError: If request fails after retries (5xx errors) or invalid JSON received.
        """
        # Fetch individual product to get complete variation details
        # WooCommerce doesn't have a /variations endpoint - variations are included in the product JSON
        product_url = f"{base_url}/wp-json/wc/store/products/{product_id}"
        
        self.logger.debug(
            "Fetching product for variations",
            extra={"product_id": product_id, "url": product_url}
        )
        
        last_exception = None
        
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = requests.get(product_url, timeout=REQUEST_TIMEOUT)
                
                # Check for HTTP errors (4xx, 5xx)
                response.raise_for_status()
                
                # Parse JSON response
                try:
                    product_data = response.json()
                except requests.exceptions.JSONDecodeError as e:
                    # Invalid JSON - don't retry, raise immediately
                    self.logger.error(
                        "Invalid JSON response for product",
                        extra={
                            "url": product_url,
                            "product_id": product_id,
                            "status_code": response.status_code,
                            "response_preview": response.text[:200],
                        }
                    )
                    raise AdapterError(
                        f"Invalid JSON response from WooCommerce product API: {str(e)}",
                        platform="woocommerce"
                    ) from e
                
                # Extract variations from product data
                if not isinstance(product_data, dict):
                    self.logger.warning(
                        "Product response is not a dictionary",
                        extra={
                            "url": product_url,
                            "product_id": product_id,
                            "response_type": type(product_data).__name__,
                        }
                    )
                    return []
                
                # Get variations array from product
                variations_data = product_data.get("variations", [])
                
                # Handle empty variations list (not an error)
                if not variations_data or len(variations_data) == 0:
                    return []
                
                # Convert prices from paise to INR for each variation
                # Store API format uses prices.price
                for variation in variations_data:
                    price_paise = None
                    # Try Store API format (prices.price)
                    if "prices" in variation and isinstance(variation["prices"], dict):
                        price_paise = variation["prices"].get("price")
                    # Fallback to direct price field (shouldn't happen with Store API, but defensive)
                    elif "price" in variation:
                        price_paise = variation["price"]
                    
                    if price_paise:
                        try:
                            price_paise = float(price_paise)
                            price_inr = price_paise / 100.0
                            # Update price in the appropriate location
                            if "prices" in variation and isinstance(variation["prices"], dict):
                                variation["prices"]["price"] = price_inr
                            else:
                                variation["price"] = price_inr
                            
                            self.logger.debug(
                                "Price converted for variation",
                                extra={
                                    "product_id": product_id,
                                    "variation_id": variation.get("id"),
                                    "paise": price_paise,
                                    "inr": price_inr,
                                }
                            )
                        except (ValueError, TypeError):
                            # If price conversion fails, log warning but continue
                            self.logger.warning(
                                "Failed to convert variation price",
                                extra={
                                    "product_id": product_id,
                                    "variation_id": variation.get("id"),
                                    "price": price_paise,
                                }
                            )
                
                return variations_data
                
            except requests.exceptions.HTTPError as e:
                last_exception = e
                status_code = e.response.status_code if e.response else None
                
                # Handle client errors (4xx) - product not available via public API
                if status_code and 400 <= status_code < 500:
                    if status_code in (401, 403):
                        # Authentication/authorization required - product not available via public API
                        self.logger.warning(
                            "Product not available via public API (authentication required)",
                            extra={
                                "url": product_url,
                                "product_id": product_id,
                                "status_code": status_code,
                            }
                        )
                        return []  # Return empty list, don't retry
                    elif status_code == 404:
                        # Product doesn't exist
                        self.logger.warning(
                            "Product not found (404)",
                            extra={
                                "url": product_url,
                                "product_id": product_id,
                            }
                        )
                        return []  # Return empty list, don't retry
                    elif status_code == 429:
                        # Rate limiting - retry with backoff
                        self.logger.warning(
                            "Rate limited during product fetch",
                            extra={
                                "url": product_url,
                                "product_id": product_id,
                                "attempt": attempt,
                                "max_retries": MAX_RETRIES,
                            }
                        )
                        # Continue to retry logic below
                    else:
                        # Other 4xx errors - don't retry, return empty list
                        self.logger.warning(
                            "Client error during product fetch, skipping variations",
                            extra={
                                "url": product_url,
                                "product_id": product_id,
                                "status_code": status_code,
                            }
                        )
                        return []  # Return empty list, don't retry
                
                # For 5xx errors, log and retry
                if status_code and 500 <= status_code < 600:
                    self.logger.warning(
                        "Server error during product fetch",
                        extra={
                            "url": product_url,
                            "product_id": product_id,
                            "attempt": attempt,
                            "max_retries": MAX_RETRIES,
                            "status_code": status_code,
                        }
                    )
                    # Continue to retry logic below
                    
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                last_exception = e
                
                self.logger.warning(
                    "Network error during product fetch",
                    extra={
                        "url": product_url,
                        "product_id": product_id,
                        "attempt": attempt,
                        "max_retries": MAX_RETRIES,
                        "error_type": type(e).__name__,
                    }
                )
                # Continue to retry logic below
            
            # If not last attempt, wait before retry (only for 5xx, network errors, or rate limiting)
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt - 1]
                self.logger.debug(
                    "Retrying product fetch after delay",
                    extra={"delay_seconds": delay, "attempt": attempt + 1}
                )
                time.sleep(delay)
        
        # All retries exhausted (only for 5xx or network errors)
        error_msg = f"Failed to fetch product for variations after {MAX_RETRIES} attempts"
        if last_exception:
            error_msg += f": {str(last_exception)}"
        
        self.logger.error(
            "Product fetch failed after all retries",
            extra={
                "product_id": product_id,
                "max_retries": MAX_RETRIES,
            }
        )
        
        # For 5xx or network errors after retries, return empty list instead of raising
        # This allows the scrape to continue even if variations can't be fetched
        self.logger.warning(
            "Returning empty variations list after retry exhaustion",
            extra={"product_id": product_id}
        )
        return []
    
    def _fetch_page_with_retry(self, url: str, page: int, base_url: str) -> List[Dict]:
        """Fetch a single page of products with retry logic.
        
        Implements exponential backoff retry for HTTP errors and network timeouts.
        Raises AdapterError for invalid JSON responses (no retry).
        
        Args:
            url: Full URL to fetch (including page and per_page parameters).
            page: Page number for logging.
            base_url: Base URL for constructing product URLs.
            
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
                        f"Invalid JSON response from WooCommerce API: {str(e)}",
                        platform="woocommerce"
                    ) from e
                
                # WooCommerce Store API returns array directly: [{...}, {...}]
                # Ensure we have a list (defensive check)
                if isinstance(response_data, list):
                    products_data = response_data
                elif isinstance(response_data, dict):
                    # Handle case where response might be wrapped (shouldn't happen with Store API, but be defensive)
                    # Check for common wrapper keys
                    if "products" in response_data:
                        products_data = response_data["products"]
                    elif "data" in response_data:
                        products_data = response_data["data"]
                    else:
                        self.logger.error(
                            "Unexpected response structure (dict without 'products' or 'data' key)",
                            extra={
                                "url": url,
                                "page": page,
                                "response_keys": list(response_data.keys()) if isinstance(response_data, dict) else None,
                            }
                        )
                        raise AdapterError(
                            f"Unexpected response structure: expected list or dict with 'products'/'data' key",
                            platform="woocommerce"
                        )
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
                        f"Unexpected response structure: expected list or dict, got {type(response_data).__name__}",
                        platform="woocommerce"
                    )
                
                # Handle empty product list (not an error)
                if not products_data or len(products_data) == 0:
                    return []
                
                # Return raw product data (parsing happens in discover_products)
                return products_data
                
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
                        platform="woocommerce"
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
        
        raise AdapterError(error_msg, platform="woocommerce") from last_exception
    
    def _parse_products(self, products_data: List[Dict], base_url: str) -> Tuple[List[Product], List[str]]:
        """Parse WooCommerce product data into Product dataclass instances.
        
        Maps WooCommerce product fields to Product dataclass fields:
        - WooCommerce `id` → `platform_product_id` (as string)
        - WooCommerce `name` → `name`
        - WooCommerce `slug` → `handle`
        - WooCommerce `description` → `description` (preserve HTML)
        - WooCommerce `variations` → `variants` (preserve raw data, but variable products need separate fetch)
        - WooCommerce `images` → `images` (extract `src` URLs)
        
        Also converts prices from paise to INR (divide by 100).
        
        Args:
            products_data: List of WooCommerce product dictionaries.
            base_url: Base URL for constructing product URLs.
            
        Returns:
            List of Product dataclass instances.
        """
        products = []
        variable_product_ids = []
        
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
            
            # Extract image URLs (WooCommerce images array contains objects with `src` field)
            image_urls = []
            if "images" in product_data and isinstance(product_data["images"], list):
                for image_obj in product_data["images"]:
                    if isinstance(image_obj, dict) and "src" in image_obj:
                        image_urls.append(image_obj["src"])
            
            # Get product type to determine if it's variable
            product_type = product_data.get("type", "")
            is_variable = product_type == "variable"
            
            # For variable products, variants will be fetched separately
            # For non-variable products, use existing variations if available
            variants = []
            if not is_variable and "variations" in product_data:
                variants = product_data.get("variations", [])
                # Convert prices from paise to INR for variants
                # Handle both Store API format (prices.price) and REST API format (direct price)
                for variant in variants:
                    price_paise = None
                    # Try Store API format first (prices.price)
                    if "prices" in variant and isinstance(variant["prices"], dict):
                        price_paise = variant["prices"].get("price")
                    # Fallback to REST API format (direct price field)
                    elif "price" in variant:
                        price_paise = variant["price"]
                    
                    if price_paise:
                        try:
                            price_paise = float(price_paise)
                            price_inr = price_paise / 100.0
                            # Update price in the appropriate location
                            if "prices" in variant and isinstance(variant["prices"], dict):
                                variant["prices"]["price"] = price_inr
                            else:
                                variant["price"] = price_inr
                            
                            self.logger.debug(
                                "Price converted for variant",
                                extra={
                                    "product_id": product_data.get("id"),
                                    "paise": price_paise,
                                    "inr": price_inr,
                                }
                            )
                        except (ValueError, TypeError):
                            # If price conversion fails, log warning but continue
                            self.logger.warning(
                                "Failed to convert variant price",
                                extra={
                                    "product_id": product_data.get("id"),
                                    "price": price_paise,
                                }
                            )
            
            # Extract slug/handle (Store API may not have slug, extract from permalink)
            handle = product_data.get("slug", "")
            if not handle:
                # Extract slug from permalink if available
                permalink = product_data.get("permalink", "")
                if permalink:
                    # Extract slug from permalink: https://example.com/product/slug/
                    handle = permalink.rstrip("/").split("/")[-1]
            
            # Create Product instance
            product = Product(
                platform_product_id=str(product_data.get("id", "")),
                name=product_data.get("name", ""),
                handle=handle,
                description=product_data.get("description", ""),
                variants=variants,
                images=image_urls,
                url="",  # Will be set via get_product_html_url
            )
            
            # Set product URL (use permalink if available, otherwise construct)
            permalink = product_data.get("permalink")
            if permalink:
                product.url = permalink
            else:
                # Construct URL from slug
                base_url_clean = base_url.rstrip("/")
                product.url = f"{base_url_clean}/product/{product.handle}"
            
            products.append(product)
            
            # Track variable products for variations fetching
            if is_variable:
                variable_product_ids.append(product.platform_product_id)
        
        return products, variable_product_ids
    
    def get_product_html_url(self, product: Product, base_url: str) -> str:
        """Construct the product page URL from Product and base URL.
        
        WooCommerce product URLs use the `permalink` field if available (set during parsing),
        otherwise construct using format: {base_url}/product/{slug}
        
        Args:
            product: Product dataclass instance containing product information.
            base_url: Base URL of the WooCommerce store (e.g., "https://example.com").
            
        Returns:
            Full URL string to the product's HTML page.
        """
        # If product.url is already set (from permalink during parsing), return it
        if product.url:
            return product.url
        
        # Otherwise construct from slug
        base_url = base_url.rstrip("/")
        return f"{base_url}/product/{product.handle}"
    
    def normalize_variant(self, variant_data: Dict) -> Dict:
        """Normalize WooCommerce variant data to common format.
        
        In this story, variant normalization preserves the raw WooCommerce variant
        data structure without transformation. Price conversion happens during
        discovery (before creating Product dataclass). Future stories will add
        normalization logic for weight conversion, grind mapping, and other transformations.
        
        Args:
            variant_data: WooCommerce variant dictionary (raw data from API).
            
        Returns:
            Variant dictionary (preserved as-is in this story).
        """
        # For this story, preserve raw variant data
        return variant_data

