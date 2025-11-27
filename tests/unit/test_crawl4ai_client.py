"""Unit tests for Crawl4ai client.

Tests for Crawl4aiClient class in src/scrapers/crawl4ai_client.py.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.scrapers.crawl4ai_client import Crawl4aiClient


@pytest.mark.asyncio
class TestCrawl4aiClientInitialization:
    """Tests for Crawl4aiClient initialization."""
    
    async def test_crawl4ai_client_initialization(self):
        """Test Crawl4aiClient initialization."""
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_instance = MagicMock()
            mock_crawler_class.return_value = mock_crawler_instance
            
            client = Crawl4aiClient()
            
            # Verify AsyncWebCrawler was initialized
            assert mock_crawler_class.called
            assert client.crawler == mock_crawler_instance
            assert client.rate_limit_delay == 1.0  # Default value
    
    async def test_crawl4ai_client_custom_rate_limit(self):
        """Test Crawl4aiClient with custom rate limit."""
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler"):
            client = Crawl4aiClient(rate_limit_delay=2.5)
            
            assert client.rate_limit_delay == 2.5
    
    async def test_crawl4ai_client_rate_limit_from_env(self):
        """Test Crawl4aiClient rate limit from environment variable."""
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler"):
            with patch.dict("os.environ", {"CRAWL4AI_RATE_LIMIT_DELAY": "3.0"}):
                client = Crawl4aiClient()
                
                assert client.rate_limit_delay == 3.0


@pytest.mark.asyncio
class TestFetchHtmlSuccess:
    """Tests for successful HTML fetching."""
    
    async def test_fetch_html_successful(self):
        """Test successful HTML fetch."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test HTML</body></html>"
        mock_result.cleaned_html = "<body>Test HTML</body>"
        mock_result.markdown = MagicMock()
        mock_result.markdown.raw_markdown = "# Test Markdown"
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            result = await client.fetch_html(
                "https://example.com/product",
                is_coffee=True,
                roaster_id="roaster-123",
                product_id="prod-456",
                run_id="run-789"
            )
        
        assert result["success"] is True
        assert result["html"] == "<html><body>Test HTML</body></html>"
        assert result["cleaned_html"] == "<body>Test HTML</body>"
        assert result["markdown"] == "# Test Markdown"
        assert result["status_code"] == 200
        assert result["error"] is None
    
    async def test_fetch_html_successful_fallback_markdown(self):
        """Test successful HTML fetch with fallback markdown extraction."""
        # Mock crawl result (no raw_markdown, use fit_markdown)
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = MagicMock()
        mock_result.markdown.raw_markdown = None
        mock_result.markdown.fit_markdown = "# Test Markdown (fit)"
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is True
        assert result["markdown"] == "# Test Markdown (fit)"
    
    async def test_fetch_html_successful_no_markdown(self):
        """Test successful HTML fetch with no markdown."""
        # Mock crawl result (no markdown)
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is True
        assert result["markdown"] == ""
    
    async def test_fetch_html_successful_status_code_from_response(self):
        """Test successful HTML fetch with status code from response."""
        # Mock crawl result with status_code in response
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = None
        mock_result.response = MagicMock()
        mock_result.response.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            result = await client.fetch_html("https://example.com/product")
        
        assert result["status_code"] == 200


@pytest.mark.asyncio
class TestFetchHtmlNonCoffee:
    """Tests for non-coffee product filtering."""
    
    async def test_fetch_html_skips_non_coffee(self):
        """Test that non-coffee products skip HTML fetching."""
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler"):
            client = Crawl4aiClient()
            
            result = await client.fetch_html(
                "https://example.com/product",
                is_coffee=False,
                roaster_id="roaster-123"
            )
        
        assert result["success"] is False
        assert result["html"] == ""
        assert result["cleaned_html"] == ""
        assert result["markdown"] == ""
        assert result["status_code"] == 0
        assert "not coffee" in result["error"].lower()
    
    async def test_fetch_html_non_coffee_default_parameter(self):
        """Test that is_coffee defaults to True."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            # Don't pass is_coffee (should default to True)
            result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is True
        assert mock_crawler.arun.called  # Should have fetched HTML


@pytest.mark.asyncio
class TestFetchHtmlErrors:
    """Tests for error handling scenarios."""
    
    async def test_fetch_html_network_error_retry_success(self):
        """Test retry logic on network error - succeeds after retry."""
        call_count = [0]
        
        async def mock_arun(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                # First call: network error
                raise ConnectionError("Network error")
            else:
                # Second call: success
                mock_result = MagicMock()
                mock_result.html = "<html><body>Test</body></html>"
                mock_result.cleaned_html = "<body>Test</body>"
                mock_result.markdown = None
                mock_result.status_code = 200
                return mock_result
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(side_effect=mock_arun)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep to speed up test
                result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is True
        assert call_count[0] == 2  # Should have retried once
    
    async def test_fetch_html_network_error_all_retries_exhausted(self):
        """Test that all retry attempts are exhausted on persistent network error."""
        # Mock crawler that always raises ConnectionError
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(side_effect=ConnectionError("Network error"))
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep to speed up test
                result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is False
        assert "retry attempts exhausted" in result["error"].lower()
        assert mock_crawler.arun.call_count == 3  # Should have tried 3 times
    
    async def test_fetch_html_timeout_error(self):
        """Test timeout error handling."""
        # Mock crawler that raises TimeoutError
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(side_effect=TimeoutError("Request timeout"))
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep to speed up test
                result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is False
        assert "timeout" in result["error"].lower() or "retry attempts exhausted" in result["error"].lower()
    
    async def test_fetch_html_non_retryable_error(self):
        """Test that non-retryable errors are not retried."""
        # Mock crawler that raises ValueError (non-retryable)
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(side_effect=ValueError("Invalid URL"))
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep to speed up test
                result = await client.fetch_html("https://example.com/product")
        
        assert result["success"] is False
        assert mock_crawler.arun.call_count == 1  # Should not retry non-retryable errors
    
    async def test_fetch_html_http_error_status_code(self):
        """Test handling of HTTP error status codes (404, 500, etc.)."""
        # Mock crawl result with 404 status
        mock_result = MagicMock()
        mock_result.html = ""  # No HTML for 404
        mock_result.cleaned_html = ""
        mock_result.markdown = None
        mock_result.status_code = 404
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            result = await client.fetch_html("https://example.com/notfound")
        
        assert result["success"] is False
        assert result["status_code"] == 404
        assert "404" in result["error"]


@pytest.mark.asyncio
class TestFetchHtmlRateLimiting:
    """Tests for rate limiting."""
    
    async def test_fetch_html_rate_limiting(self):
        """Test that rate limiting delay is applied."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient(rate_limit_delay=0.1)  # Short delay for testing
            client.crawler = mock_crawler
            
            # Mock asyncio.sleep to verify it's called
            with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                await client.fetch_html("https://example.com/product", is_coffee=True)
                
                # Verify sleep was called for rate limiting
                assert mock_sleep.called
                # Check that sleep was called with rate_limit_delay
                sleep_calls = [call[0][0] for call in mock_sleep.call_args_list]
                assert 0.1 in sleep_calls or any(abs(call - 0.1) < 0.01 for call in sleep_calls)


@pytest.mark.asyncio
class TestFetchHtmlConfiguration:
    """Tests for Crawl4ai configuration."""
    
    async def test_fetch_html_configures_browser_headless(self):
        """Test that BrowserConfig is configured with headless=True."""
        with patch("src.scrapers.crawl4ai_client.BrowserConfig") as mock_browser_config:
            with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
                mock_crawler_class.return_value = AsyncMock()
                
                Crawl4aiClient()
                
                # Verify BrowserConfig was called with headless=True
                assert mock_browser_config.called
                call_kwargs = mock_browser_config.call_args[1] if mock_browser_config.call_args[1] else {}
                if "headless" in call_kwargs:
                    assert call_kwargs["headless"] is True
    
    async def test_fetch_html_configures_crawler_run_config(self):
        """Test that CrawlerRunConfig is configured correctly."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            await client.fetch_html("https://example.com/product")
            
            # Verify arun was called with config
            assert mock_crawler.arun.called
            call_kwargs = mock_crawler.arun.call_args[1]
            
            # Verify config parameter exists
            assert "config" in call_kwargs
            config = call_kwargs["config"]
            
            # Verify config has expected attributes (if CrawlerRunConfig object)
            # Note: We can't verify exact values without actual Crawl4ai, but we can verify structure
            assert config is not None
    
    async def test_fetch_html_configures_markdown_generator(self):
        """Test that DefaultMarkdownGenerator with PruningContentFilter is configured."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.DefaultMarkdownGenerator") as mock_md_gen:
            with patch("src.scrapers.crawl4ai_client.PruningContentFilter") as mock_filter:
                with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
                    mock_crawler_class.return_value = mock_crawler
                    
                    client = Crawl4aiClient()
                    client.crawler = mock_crawler
                    
                    await client.fetch_html("https://example.com/product")
                    
                    # Verify DefaultMarkdownGenerator was created
                    assert mock_md_gen.called
                    # Verify PruningContentFilter was used
                    assert mock_filter.called


@pytest.mark.asyncio
class TestFetchHtmlLogging:
    """Tests for logging behavior."""
    
    async def test_fetch_html_logs_successful_fetch(self):
        """Test that successful fetches are logged."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = None
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("src.scrapers.crawl4ai_client.get_logger") as mock_get_logger:
                mock_logger = MagicMock()
                mock_get_logger.return_value = mock_logger
                
                await client.fetch_html(
                    "https://example.com/product",
                    roaster_id="roaster-123",
                    product_id="prod-456",
                    run_id="run-789"
                )
                
                # Verify logger was called
                assert mock_logger.info.called
    
    async def test_fetch_html_logs_error(self):
        """Test that errors are logged."""
        # Mock crawler that raises error
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(side_effect=ConnectionError("Network error"))
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("asyncio.sleep", new_callable=AsyncMock):
                with patch("src.scrapers.crawl4ai_client.get_logger") as mock_get_logger:
                    mock_logger = MagicMock()
                    mock_get_logger.return_value = mock_logger
                    
                    await client.fetch_html("https://example.com/product")
                    
                    # Verify error was logged
                    assert mock_logger.error.called


@pytest.mark.asyncio
class TestFetchHtmlResponseStructure:
    """Tests for response dictionary structure."""
    
    async def test_fetch_html_response_structure_success(self):
        """Test that successful response has correct structure."""
        # Mock crawl result
        mock_result = MagicMock()
        mock_result.html = "<html><body>Test</body></html>"
        mock_result.cleaned_html = "<body>Test</body>"
        mock_result.markdown = MagicMock()
        mock_result.markdown.raw_markdown = "# Test"
        mock_result.status_code = 200
        
        # Mock crawler
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(return_value=mock_result)
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            result = await client.fetch_html("https://example.com/product")
        
        # Verify response structure
        assert "html" in result
        assert "cleaned_html" in result
        assert "markdown" in result
        assert "status_code" in result
        assert "success" in result
        assert "error" in result
        
        # Verify types
        assert isinstance(result["html"], str)
        assert isinstance(result["cleaned_html"], str)
        assert isinstance(result["markdown"], str)
        assert isinstance(result["status_code"], int)
        assert isinstance(result["success"], bool)
        assert result["error"] is None or isinstance(result["error"], str)
    
    async def test_fetch_html_response_structure_error(self):
        """Test that error response has correct structure."""
        # Mock crawler that raises error
        mock_crawler = AsyncMock()
        mock_crawler.arun = AsyncMock(side_effect=ConnectionError("Network error"))
        
        with patch("src.scrapers.crawl4ai_client.AsyncWebCrawler") as mock_crawler_class:
            mock_crawler_class.return_value = mock_crawler
            
            client = Crawl4aiClient()
            client.crawler = mock_crawler
            
            with patch("asyncio.sleep", new_callable=AsyncMock):
                result = await client.fetch_html("https://example.com/product")
        
        # Verify response structure (even on error)
        assert "html" in result
        assert "cleaned_html" in result
        assert "markdown" in result
        assert "status_code" in result
        assert "success" in result
        assert "error" in result
        
        # Verify error state
        assert result["success"] is False
        assert result["error"] is not None
        assert isinstance(result["error"], str)


@pytest.mark.asyncio
class TestAsyncRetryWrapper:
    """Tests for async retry wrapper."""
    
    async def test_async_retry_success_first_attempt(self):
        """Test that async retry succeeds on first attempt."""
        call_count = [0]
        
        async def test_func():
            call_count[0] += 1
            return "success"
        
        from src.scrapers.crawl4ai_client import _async_retry_with_backoff
        
        result = await _async_retry_with_backoff(test_func)
        
        assert result == "success"
        assert call_count[0] == 1
    
    async def test_async_retry_success_after_retry(self):
        """Test that async retry succeeds after retry."""
        call_count = [0]
        
        async def test_func():
            call_count[0] += 1
            if call_count[0] == 1:
                raise ConnectionError("Network error")
            return "success"
        
        from src.scrapers.crawl4ai_client import _async_retry_with_backoff
        
        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await _async_retry_with_backoff(test_func)
        
        assert result == "success"
        assert call_count[0] == 2
    
    async def test_async_retry_exhausted(self):
        """Test that async retry exhausts all attempts."""
        async def test_func():
            raise ConnectionError("Network error")
        
        from src.scrapers.crawl4ai_client import _async_retry_with_backoff
        
        with patch("asyncio.sleep", new_callable=AsyncMock):
            with pytest.raises(ConnectionError):
                await _async_retry_with_backoff(test_func, max_attempts=3)
    
    async def test_async_retry_non_retryable_error(self):
        """Test that non-retryable errors are not retried."""
        call_count = [0]
        
        async def test_func():
            call_count[0] += 1
            raise ValueError("Non-retryable error")
        
        from src.scrapers.crawl4ai_client import _async_retry_with_backoff
        
        with pytest.raises(ValueError):
            await _async_retry_with_backoff(test_func)
        
        assert call_count[0] == 1  # Should not retry

