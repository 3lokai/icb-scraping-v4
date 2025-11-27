"""Crawl4ai client for async HTML fetching.

This module provides async HTML scraping capabilities using Crawl4ai's
AsyncWebCrawler. It supports JavaScript rendering, markdown generation,
and comprehensive error handling with retry logic.

The client returns both raw HTML (for BeautifulSoup verification) and
cleaned markdown (for LLM extraction), optimizing for both use cases.

Critical: Only processes products where is_coffee = true. Non-coffee
products should be filtered before calling this client (see Story 2.3
and 2.7).
"""

import asyncio
import os
from typing import Any, Awaitable, Callable, Dict, Optional

from crawl4ai import AsyncWebCrawler
from crawl4ai import BrowserConfig, CrawlerRunConfig
from crawl4ai import DefaultMarkdownGenerator
from crawl4ai.content_filter_strategy import PruningContentFilter

from src.utils.error_handler import handle_network_error
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


async def _async_retry_with_backoff(
    coro_func: Callable[[], Awaitable[Any]],
    max_attempts: int = 3,
    initial_delay: float = 1.0,
) -> Any:
    """Async retry wrapper with exponential backoff.
    
    This function implements retry logic with exponential backoff delays
    for async operations. It retries on transient errors (ConnectionError,
    TimeoutError) and raises immediately on permanent errors.
    
    Backoff delays:
        - Attempt 1: initial_delay seconds (default: 1.0s)
        - Attempt 2: initial_delay * 2 seconds (default: 2.0s)
        - Attempt 3: initial_delay * 4 seconds (default: 4.0s)
    
    Args:
        coro_func: Coroutine function to retry. Must be awaitable.
        max_attempts: Maximum number of retry attempts (default: 3).
        initial_delay: Initial delay in seconds before first retry (default: 1.0).
    
    Returns:
        Result of the coroutine on success.
    
    Raises:
        Exception: The last exception raised by the coroutine if all retries
            are exhausted, or if a non-retryable error occurs.
    """
    last_exception = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            result = await coro_func()
            return result
        except Exception as e:
            last_exception = e
            
            # Determine if error is retryable (network errors, timeouts)
            # crawl4ai raises RuntimeError with timeout messages
            is_retryable = isinstance(
                e,
                (
                    ConnectionError,
                    TimeoutError,
                    OSError,  # Network-related OS errors
                    RuntimeError,  # crawl4ai timeout errors
                )
            ) or (
                hasattr(e, "__class__") and
                (
                    "timeout" in str(e).lower() or
                    "exceeded" in str(e).lower() or
                    "failed on navigating" in str(e).lower()
                )
            )
            
            # If not retryable, raise immediately
            if not is_retryable:
                _logger.warning(
                    "Non-retryable error encountered, raising immediately",
                    extra={
                        "attempt": attempt,
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                    }
                )
                raise
            
            # If last attempt, raise the exception
            if attempt >= max_attempts:
                _logger.error(
                    "All retry attempts exhausted",
                    extra={
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                    }
                )
                raise
            
            # Calculate exponential backoff delay
            delay = initial_delay * (2 ** (attempt - 1))
            
            # Log retry attempt
            _logger.warning(
                "Retrying after error",
                extra={
                    "attempt": attempt,
                    "delay": delay,
                    "error": str(e),
                    "error_type": type(e).__name__,
                }
            )
            
            # Wait before retry (async sleep)
            await asyncio.sleep(delay)
    
    # This should never be reached, but included for type safety
    if last_exception:
        raise last_exception


class Crawl4aiClient:
    """Async client for fetching HTML content using Crawl4ai.
    
    This client provides async HTML scraping with JavaScript rendering
    support, markdown generation, and comprehensive error handling.
    
    The client returns both raw HTML (for BeautifulSoup verification)
    and cleaned markdown (for LLM extraction), optimizing for both use cases.
    
    Critical: Only processes products where is_coffee = true. Non-coffee
    products should be filtered before calling fetch_html().
    
    Attributes:
        crawler: AsyncWebCrawler instance for HTML fetching.
        rate_limit_delay: Delay between requests in seconds (default: 1.0).
    
    Example:
        >>> client = Crawl4aiClient()
        >>> result = await client.fetch_html(
        ...     "https://example.com/product",
        ...     is_coffee=True,
        ...     roaster_id="roaster-123",
        ...     product_id="prod-456",
        ...     run_id="run-789"
        ... )
        >>> if result["success"]:
        ...     html = result["html"]  # Raw HTML for verification
        ...     markdown = result["markdown"]  # Cleaned markdown for LLM
    """
    
    def __init__(self, rate_limit_delay: float = None, page_timeout: int = None):
        """Initialize Crawl4ai client.
        
        Args:
            rate_limit_delay: Delay between requests in seconds.
                Defaults to 1.0 or CRAWL4AI_RATE_LIMIT_DELAY env var.
            page_timeout: Page timeout in milliseconds.
                Defaults to 60000 (60s) or CRAWL4AI_PAGE_TIMEOUT env var.
        """
        # Configure browser for headless mode (server environments)
        browser_config = BrowserConfig(headless=True)
        
        # Initialize AsyncWebCrawler
        self.crawler = AsyncWebCrawler(config=browser_config)
        
        # Configure rate limiting (1 request per second, configurable)
        self.rate_limit_delay = rate_limit_delay or float(
            os.getenv("CRAWL4AI_RATE_LIMIT_DELAY", "1.0")
        )
        
        # Configure page timeout (60 seconds default, configurable)
        self.page_timeout = page_timeout or int(
            os.getenv("CRAWL4AI_PAGE_TIMEOUT", "60000")
        )
        
        _logger.info(
            "Crawl4aiClient initialized",
            extra={
                "rate_limit_delay": self.rate_limit_delay,
                "page_timeout_ms": self.page_timeout,
                "headless": True,
            }
        )
    
    async def fetch_html(
        self,
        url: str,
        is_coffee: bool = True,
        roaster_id: Optional[str] = None,
        product_id: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> Dict:
        """Fetch HTML content from a URL using Crawl4ai.
        
        This method fetches HTML content with JavaScript rendering support,
        generates cleaned markdown for LLM extraction, and handles errors
        gracefully by returning error dictionaries instead of raising exceptions.
        
        Critical: Only processes products where is_coffee = true. Non-coffee
        products skip HTML fetching entirely.
        
        Args:
            url: URL to fetch HTML from.
            is_coffee: Whether the product is coffee (default: True).
                If False, skips HTML fetching and returns early.
            roaster_id: Optional roaster ID for logging context.
            product_id: Optional product ID for logging context.
            run_id: Optional run ID for logging context.
        
        Returns:
            Dictionary with the following structure:
            {
                "html": str,  # Raw HTML for BeautifulSoup verification
                "cleaned_html": str,  # Cleaned HTML without scripts/styles
                "markdown": str,  # Cleaned markdown for LLM extraction
                "status_code": int,  # HTTP status code (200, 404, 500, etc.)
                "success": bool,  # Whether fetch was successful
                "error": Optional[str],  # Error message if success=False
            }
        
        Example:
            >>> result = await client.fetch_html(
            ...     "https://example.com/product",
            ...     is_coffee=True,
            ...     roaster_id="roaster-123"
            ... )
            >>> if result["success"]:
            ...     html = result["html"]
            ...     markdown = result["markdown"]
        """
        # Create logger with context fields
        logger = get_logger(
            __name__,
            roaster_id=roaster_id,
            product_id=product_id,
            run_id=run_id,
        )
        
        # Critical: Skip non-coffee products
        if not is_coffee:
            logger.info(
                "Skipping HTML fetch for non-coffee product",
                extra={
                    "url": url,
                    "is_coffee": False,
                }
            )
            return {
                "html": "",
                "cleaned_html": "",
                "markdown": "",
                "status_code": 0,
                "success": False,
                "error": "Product is not coffee, skipping HTML fetch",
            }
        
        # Apply rate limiting
        await asyncio.sleep(self.rate_limit_delay)
        
        # Helper function to create run config with specific wait strategy
        def _create_run_config(wait_until_strategy: str) -> CrawlerRunConfig:
            """Create a CrawlerRunConfig with specified wait strategy."""
            markdown_generator = DefaultMarkdownGenerator(
                content_filter=PruningContentFilter()
            )
            return CrawlerRunConfig(
                page_timeout=self.page_timeout,
                wait_until=wait_until_strategy,
                delay_before_return_html=0.5,
                excluded_tags=['script', 'style', 'nav', 'footer', 'header'],
                markdown_generator=markdown_generator,
            )
        
        # Helper function to extract result data
        def _extract_result_data(result) -> Dict:
            """Extract and normalize data from crawl4ai result.
            
            According to crawl4ai docs, result object has:
            - result.success: bool indicating if crawl succeeded
            - result.error_message: str with error details if failed
            - result.status_code: HTTP status code
            - result.html: raw HTML string
            - result.cleaned_html: cleaned HTML string
            - result.markdown: markdown object with raw_markdown and fit_markdown
            """
            # Check success first (crawl4ai best practice)
            success = getattr(result, "success", None)
            if success is None:
                # Fallback: determine from status code and content
                html = getattr(result, "html", "") or ""
                status_code = getattr(result, "status_code", None) or 0
                success = status_code == 200 and bool(html)
            else:
                # Use the success value from result
                success = bool(success)
            
            # Extract HTML content
            html = getattr(result, "html", "") or ""
            cleaned_html = getattr(result, "cleaned_html", "") or ""
            
            # Extract markdown (crawl4ai returns markdown object with raw_markdown/fit_markdown)
            markdown = ""
            markdown_obj = getattr(result, "markdown", None)
            if markdown_obj:
                # Prefer raw_markdown, fallback to fit_markdown, then string conversion
                if hasattr(markdown_obj, "raw_markdown") and markdown_obj.raw_markdown:
                    markdown = markdown_obj.raw_markdown
                elif hasattr(markdown_obj, "fit_markdown") and markdown_obj.fit_markdown:
                    markdown = markdown_obj.fit_markdown
                else:
                    markdown = str(markdown_obj) if markdown_obj else ""
            
            # Extract status code
            status_code = getattr(result, "status_code", None)
            if status_code is None:
                # Fallback: check response object if it exists
                response = getattr(result, "response", None)
                if response and hasattr(response, "status_code"):
                    status_code = response.status_code
                else:
                    # Default to 200 if we got content, 0 otherwise
                    status_code = 200 if html else 0
            else:
                status_code = int(status_code)
            
            # Extract error message (crawl4ai sets this when success=False)
            error_message = None
            if not success:
                error_message = getattr(result, "error_message", None)
                if not error_message:
                    if status_code != 200:
                        error_message = f"HTTP {status_code}"
                    elif not html:
                        error_message = "No content retrieved"
                    else:
                        error_message = "Crawl failed (unknown reason)"
            
            return {
                "html": html,
                "cleaned_html": cleaned_html,
                "markdown": markdown,
                "status_code": status_code,
                "success": success,
                "error": error_message if not success else None,
            }
        
        # Wrap fetch operation with retry logic and fallback strategy
        async def _fetch_with_retry():
            # Strategy 1: Try with networkidle (best for JS-heavy sites)
            # This waits for network activity to settle, ensuring all dynamic content is loaded
            # According to crawl4ai docs: wait_until can be "domcontentloaded", "load", or "networkidle"
            try:
                run_config = _create_run_config("networkidle")
                result = await self.crawler.arun(url=url, config=run_config)
                
                # Check result.success first (crawl4ai best practice)
                # crawl4ai may return success=False with error_message instead of raising
                data = _extract_result_data(result)
                
                if data["success"]:
                    logger.info(
                        "HTML fetch completed with networkidle strategy",
                        extra={
                            "url": url,
                            "status_code": data["status_code"],
                            "html_length": len(data["html"]),
                            "markdown_length": len(data["markdown"]),
                        }
                    )
                    return data
                
                # Check if it's a timeout error (from error_message)
                error_msg = data.get("error", "") or ""
                is_timeout_error = (
                    "timeout" in error_msg.lower() or
                    "exceeded" in error_msg.lower() or
                    "failed on navigating" in error_msg.lower()
                )
                
                if is_timeout_error:
                    logger.warning(
                        "networkidle strategy timed out (from result.error_message), trying fallback",
                        extra={
                            "url": url,
                            "error": error_msg,
                            "timeout_ms": self.page_timeout,
                        }
                    )
                else:
                    # Non-timeout failure, try fallback anyway
                    logger.warning(
                        "networkidle strategy failed, trying fallback",
                        extra={"url": url, "error": error_msg, "status_code": data["status_code"]}
                    )
                
            except Exception as e:
                # crawl4ai may raise RuntimeError for timeouts (wraps Playwright timeout)
                # Check if it's a timeout error
                is_timeout = (
                    isinstance(e, (TimeoutError, RuntimeError)) or
                    "timeout" in str(e).lower() or
                    "exceeded" in str(e).lower() or
                    "failed on navigating" in str(e).lower()
                )
                
                if is_timeout:
                    logger.warning(
                        "networkidle strategy timed out (exception), trying fallback with 'load' strategy",
                        extra={
                            "url": url,
                            "error": str(e),
                            "timeout_ms": self.page_timeout,
                        }
                    )
                else:
                    # Non-timeout error, re-raise for retry logic
                    raise
            
            # Strategy 2: Fallback to 'load' (faster, still allows JS execution)
            # This waits for the load event, which is faster than networkidle
            # but still ensures JavaScript has executed
            try:
                run_config = _create_run_config("load")
                result = await self.crawler.arun(url=url, config=run_config)
                data = _extract_result_data(result)
                
                if data["success"]:
                    logger.info(
                        "HTML fetch completed with load strategy (fallback)",
                        extra={
                            "url": url,
                            "status_code": data["status_code"],
                            "html_length": len(data["html"]),
                            "markdown_length": len(data["markdown"]),
                        }
                    )
                    return data
                else:
                    # Fallback also failed, raise for retry logic
                    error_msg = data.get("error", "Unknown error")
                    logger.warning(
                        "Fallback load strategy also failed",
                        extra={"url": url, "error": error_msg, "status_code": data["status_code"]}
                    )
                    raise Exception(f"Fallback load strategy failed: {error_msg}")
                
            except Exception as e:
                # If fallback also fails, raise for retry logic
                logger.warning(
                    "Fallback load strategy also failed (exception)",
                    extra={"url": url, "error": str(e)}
                )
                raise
        
        # Execute with retry logic
        try:
            result = await _async_retry_with_backoff(
                _fetch_with_retry,
                max_attempts=3,
                initial_delay=1.0,
            )
            return result
        except Exception as e:
            # Final error handling (if all retries exhausted or non-retryable error)
            error_dict = handle_network_error(
                e,
                {
                    "url": url,
                    "roaster_id": roaster_id,
                    "product_id": product_id,
                    "run_id": run_id,
                }
            )
            
            logger.error(
                "HTML fetch failed after all retries",
                extra={
                    "url": url,
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                    "retryable": error_dict.get("retryable", False),
                }
            )
            
            # Determine error message
            error_message = error_dict.get("message", str(e))
            if "retry attempts exhausted" not in error_message.lower():
                error_message = f"All retry attempts exhausted: {error_message}"
            
            return {
                "html": "",
                "cleaned_html": "",
                "markdown": "",
                "status_code": 0,
                "success": False,
                "error": error_message,
            }

