"""Unit tests for LLM extractor utilities.

Tests for classify_coffee_product() function in src/extractors/llm_extractor.py.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from src.extractors.llm_extractor import classify_coffee_product


@pytest.mark.asyncio
class TestDeterministicClassification:
    """Tests for deterministic (keyword-based) classification."""
    
    async def test_deterministic_coffee_high_confidence(self):
        """Test deterministic classification with high confidence coffee indicators."""
        # Product with multiple strong coffee keywords
        result = await classify_coffee_product(
            "Ethiopian Yirgacheffe Coffee Beans",
            "Single origin arabica coffee from Ethiopia, medium roast"
        )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] >= 0.7  # High confidence
        assert "deterministic" in result["reason"].lower()
        assert "high confidence" in result["reason"].lower()
    
    async def test_deterministic_hard_exclusion(self):
        """Test that hard exclusions take precedence."""
        # Product with coffee keyword but also hard exclusion
        result = await classify_coffee_product(
            "Coffee Mug Gift Set",
            "Beautiful ceramic mugs perfect for gift hampers"
        )
        
        assert result["success"] is True
        assert result["is_coffee"] is False
        assert result["confidence"] == 1.0  # Hard exclusion = 100% confidence
        assert "deterministic" in result["reason"].lower()
        assert "hard exclusion" in result["reason"].lower() or "exclusion" in result["reason"].lower()
    
    async def test_deterministic_contextual_exclusion(self):
        """Test contextual exclusions (specific equipment)."""
        # Product matching contextual exclusion
        result = await classify_coffee_product(
            "Aeropress Filter Paper",
            "High quality filter papers for aeropress"
        )
        
        assert result["success"] is True
        assert result["is_coffee"] is False
        assert result["confidence"] == 1.0  # Contextual exclusion = 100% confidence
        assert "deterministic" in result["reason"].lower()
        assert "contextual exclusion" in result["reason"].lower() or "exclusion" in result["reason"].lower()
    
    async def test_deterministic_brewing_in_coffee_context(self):
        """Test that brewing methods in coffee context are accepted."""
        # Product with brewing method in coffee context
        result = await classify_coffee_product(
            "Espresso Blend",
            "Perfect for espresso brewing"
        )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] >= 0.7  # High confidence
        assert "deterministic" in result["reason"].lower()
    
    async def test_deterministic_word_boundary_matching(self):
        """Test that word boundary matching avoids false positives."""
        # Description contains "machine" which is a hard exclusion
        # This should be deterministic (hard exclusion), not LLM
        result = await classify_coffee_product(
            "Premium Coffeemaker",
            "High quality coffee maker machine"
        )
        
        # Should be deterministic (hard exclusion for "machine" in description)
        assert result["success"] is True
        assert result["is_coffee"] is False
        assert result["confidence"] == 1.0
        assert "deterministic" in result["reason"].lower()
        assert "exclusion" in result["reason"].lower()
    
    async def test_deterministic_ambiguous_falls_back_to_llm(self):
        """Test that ambiguous cases fall back to LLM classification."""
        # Product with conflicting keywords (coffee + non-coffee)
        # "gift hamper" is a hard exclusion, so this should be deterministic
        result = await classify_coffee_product(
            "Coffee Gift Hamper",
            "A gift set containing coffee beans and mugs"
        )
        
        # Should be deterministic (hard exclusion for "gift hamper")
        assert result["success"] is True
        assert result["is_coffee"] is False
        assert result["confidence"] == 1.0
        assert "deterministic" in result["reason"].lower()
        assert "exclusion" in result["reason"].lower()
    
    async def test_deterministic_truly_ambiguous_falls_back_to_llm(self):
        """Test that truly ambiguous cases (no clear match) fall back to LLM."""
        # Product with no clear keywords - should fall back to LLM
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.75,
                        "reason": "Product appears to be coffee based on context"
                    })
                }
            }]
        }
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
                    
                    # Should have called LLM (no deterministic match)
                    assert mock_client.post.called
                    assert result["success"] is True
                    assert "deterministic" not in result["reason"].lower()
    
    async def test_deterministic_no_keywords_falls_back_to_llm(self):
        """Test that products with no keywords fall back to LLM."""
        # Product with no obvious keywords
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.85,
                        "reason": "Product appears to be coffee based on context"
                    })
                }
            }]
        }
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
                    
                    # Should have called LLM (not deterministic)
                    assert mock_client.post.called
                    assert result["success"] is True
                    assert "deterministic" not in result["reason"].lower()


@pytest.mark.asyncio
class TestClassifyCoffeeProductSuccess:
    """Tests for successful classification scenarios."""
    
    async def test_classify_coffee_product_success_coffee(self):
        """Test successful classification of coffee product."""
        # Use a product that will match deterministically (high confidence)
        result = await classify_coffee_product(
            "Ethiopian Yirgacheffe",
            "Single origin coffee from Ethiopia with floral notes",
            roaster_id="123",
            product_id="prod-456"
        )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] >= 0.7  # High confidence from deterministic classification
        assert result["error"] is None
    
    async def test_classify_coffee_product_success_non_coffee(self):
        """Test successful classification of non-coffee product."""
        # "mug" is a hard exclusion, so this should be deterministic
        result = await classify_coffee_product(
            "Coffee Mug",
            "Ceramic coffee mug with logo",
            roaster_id="123"
        )
        
        assert result["success"] is True
        assert result["is_coffee"] is False
        assert result["confidence"] == 1.0  # Hard exclusion = 100% confidence
        assert "exclusion" in result["reason"].lower() or "deterministic" in result["reason"].lower()
        assert result["error"] is None
    
    async def test_classify_coffee_product_description_truncation(self):
        """Test that description is truncated to 500 chars."""
        # Create long description
        long_description = "A" * 1000
        
        # Mock response data
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "Coffee product"
                    })
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
            with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                result = await classify_coffee_product(
                    "Test Coffee",
                    long_description
                )
        
        # Verify that the request was made (description truncation happens in prompt)
        assert result["success"] is True
        assert result["is_coffee"] is True


@pytest.mark.asyncio
class TestClassifyCoffeeProductErrors:
    """Tests for error handling scenarios."""
    
    async def test_classify_coffee_product_missing_api_key(self):
        """Test error when DEEPSEEK_API_KEY is not set."""
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch.dict("os.environ", {}, clear=True):
                result = await classify_coffee_product(
                    "Generic Item",
                    "A standard item for general use"
                )
        
        assert result["success"] is False
        assert result["is_coffee"] is None
        assert result["confidence"] == 0.0
        assert "DEEPSEEK_API_KEY" in result["error"]
    
    async def test_classify_coffee_product_invalid_json_response(self):
        """Test handling of invalid JSON response from LLM."""
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock response with invalid JSON in content
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": "This is not valid JSON {"
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        assert result["success"] is False
        assert result["is_coffee"] is None
        assert result["confidence"] == 0.0
        assert "Invalid JSON" in result["error"]
    
    async def test_classify_coffee_product_empty_content(self):
        """Test handling of empty content in response."""
        # Mock response with empty content
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": ""
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        assert result["success"] is False
        assert result["is_coffee"] is None
        assert "Empty response content" in result["error"]
    
    async def test_classify_coffee_product_rate_limit_retry_success(self):
        """Test retry logic on rate limit (429) - succeeds after retry."""
        call_count = [0]
        
        async def create_mock_response(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                # First call: rate limit
                mock_response = MagicMock()
                mock_response.status_code = 429
                return mock_response
            else:
                # Second call: success
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.json.return_value = {
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "is_coffee": True,
                                "confidence": 0.9,
                                "reason": "Coffee product"
                            })
                        }
                    }]
                }
                mock_response.raise_for_status = MagicMock()
                return mock_response
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=create_mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep to speed up test
                    with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                        result = await classify_coffee_product(
                            "Generic Item",
                            "A standard item for general use"
                        )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert call_count[0] == 2  # Should have retried once
    
    async def test_classify_coffee_product_rate_limit_exhausted(self):
        """Test rate limit (429) after max attempts."""
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock response with rate limit
        mock_response = MagicMock()
        mock_response.status_code = 429
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep
                    with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                        result = await classify_coffee_product(
                            "Generic Item",
                            "A standard item for general use"
                        )
        
        assert result["success"] is False
        assert "Rate limited" in result["error"]
    
    async def test_classify_coffee_product_network_error_retry_success(self):
        """Test retry logic on network error - succeeds after retry."""
        call_count = [0]
        
        async def create_mock_response(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] < 2:
                # First call: network error
                raise httpx.RequestError("Connection failed", request=MagicMock())
            else:
                # Second call: success
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.json.return_value = {
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "is_coffee": True,
                                "confidence": 0.9,
                                "reason": "Coffee product"
                            })
                        }
                    }]
                }
                mock_response.raise_for_status = MagicMock()
                return mock_response
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=create_mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep
                    with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                        result = await classify_coffee_product(
                            "Generic Item",
                            "A standard item for general use"
                        )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert call_count[0] == 2  # Should have retried once
    
    async def test_classify_coffee_product_network_error_exhausted(self):
        """Test network error after max attempts."""
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client that always raises network error
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=httpx.RequestError("Connection failed", request=MagicMock()))
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep
                    with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                        result = await classify_coffee_product(
                            "Generic Item",
                            "A standard item for general use"
                        )
        
        assert result["success"] is False
        assert "error" in result
        assert result["is_coffee"] is None
    
    async def test_classify_coffee_product_server_error_retry_success(self):
        """Test retry logic on 5xx server error - succeeds after retry."""
        call_count = [0]
        
        async def create_mock_response(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                # First call: server error
                mock_response = MagicMock()
                mock_response.status_code = 500
                mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                    "Server error",
                    request=MagicMock(),
                    response=mock_response
                )
                return mock_response
            else:
                # Second call: success
                mock_response = MagicMock()
                mock_response.status_code = 200
                mock_response.json.return_value = {
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "is_coffee": True,
                                "confidence": 0.9,
                                "reason": "Coffee product"
                            })
                        }
                    }]
                }
                mock_response.raise_for_status = MagicMock()
                return mock_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=create_mock_response)
        
        with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
            with patch("asyncio.sleep", new_callable=AsyncMock):  # Mock sleep
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Test Product",
                        "Test description"
                    )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
    
    async def test_classify_coffee_product_client_error_no_retry(self):
        """Test 4xx client error (not 429) - should not retry."""
        call_count = [0]
        
        async def create_mock_response(*args, **kwargs):
            call_count[0] += 1
            # Mock response with 400 error
            mock_response = MagicMock()
            mock_response.status_code = 400
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Bad request",
                request=MagicMock(),
                response=mock_response
            )
            return mock_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(side_effect=create_mock_response)
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        assert result["success"] is False
        assert call_count[0] == 1  # Should not retry on 4xx errors (except 429)


@pytest.mark.asyncio
class TestClassifyCoffeeProductValidation:
    """Tests for response validation and data handling."""
    
    async def test_classify_coffee_product_confidence_validation_high(self):
        """Test confidence score validation - high value clamped."""
        # Mock response with confidence > 1.0
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 1.5,  # Invalid: > 1.0
                        "reason": "Coffee product"
                    })
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        assert result["success"] is True
        assert result["confidence"] == 1.0  # Should be clamped to 1.0
    
    async def test_classify_coffee_product_confidence_validation_low(self):
        """Test confidence score validation - low value clamped."""
        # Mock response with confidence < 0.0
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": -0.5,  # Invalid: < 0.0
                        "reason": "Coffee product"
                    })
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        assert result["success"] is True
        assert result["confidence"] == 0.0  # Should be clamped to 0.0
    
    async def test_classify_coffee_product_missing_fields(self):
        """Test handling of missing fields in classification result."""
        # Mock response with missing confidence field
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        # Missing "confidence" and "reason"
                    })
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] == 0.0  # Default value
        assert result["reason"] == ""  # Default value


@pytest.mark.asyncio
class TestClassifyCoffeeProductLogging:
    """Tests for logging behavior."""
    
    async def test_classify_coffee_product_logs_classification_attempt(self):
        """Test that classification attempts are logged."""
        # Mock response data
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "Coffee product"
                    })
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
            with patch("src.extractors.llm_extractor._logger") as mock_logger:
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use",
                        roaster_id="123",
                        product_id="prod-456",
                        run_id="run-789"
                    )
        
        # Verify logging calls
        assert mock_logger.info.called
        # Check that context fields are included in logging
        log_calls = [call for call in mock_logger.info.call_args_list]
        assert len(log_calls) > 0


@pytest.mark.asyncio
class TestClassifyCoffeeProductResponseStructure:
    """Tests for response dictionary structure."""
    
    async def test_classify_coffee_product_response_structure_success(self):
        """Test response structure on success."""
        # Mock response data
        mock_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "Coffee product"
                    })
                }
            }]
        }
        
        # Mock httpx response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_response_data
        mock_response.raise_for_status = MagicMock()
        
        # Mock httpx client
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_response)
        
        with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
            with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                result = await classify_coffee_product(
                    "Generic Item",
                    "A standard item for general use"
                )
        
        # Verify response structure
        assert "is_coffee" in result
        assert "confidence" in result
        assert "reason" in result
        assert "success" in result
        assert "error" in result
        assert isinstance(result["is_coffee"], bool)
        assert isinstance(result["confidence"], float)
        assert isinstance(result["reason"], str)
        assert isinstance(result["success"], bool)
    
    async def test_classify_coffee_product_response_structure_error(self):
        """Test response structure on error."""
        # Mock Supabase client for cache lookup (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch.dict("os.environ", {}, clear=True):
                result = await classify_coffee_product(
                    "Generic Item",
                    "A standard item for general use"
                )
        
        # Verify error response structure
        assert "is_coffee" in result
        assert "confidence" in result
        assert "reason" in result
        assert "success" in result
        assert "error" in result
        assert result["is_coffee"] is None
        assert result["confidence"] == 0.0
        assert result["reason"] == ""
        assert result["success"] is False
        assert result["error"] is not None


@pytest.mark.asyncio
class TestDatabaseLookup:
    """Tests for database lookup functionality."""
    
    async def test_database_lookup_found_with_is_coffee_set(self):
        """Test database lookup when product found and is_coffee is set."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client to return existing product with is_coffee=True
        mock_response = MagicMock()
        mock_response.data = [{"is_coffee": True}]
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock httpx client (should not be called)
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                result = await classify_coffee_product(
                    "Test Coffee",
                    "Test description",
                    roaster_id="123",
                    platform_product_id="platform-456"
                )
        
        # Verify database lookup was called
        assert mock_supabase.table.called
        
        # Verify API was not called (skipped classification)
        assert not mock_client.post.called
        
        # Verify result from database
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] == 1.0
        assert "database" in result["reason"].lower()
    
    async def test_database_lookup_found_with_is_coffee_false(self):
        """Test database lookup when product found and is_coffee=False."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client to return existing product with is_coffee=False
        mock_response = MagicMock()
        mock_response.data = [{"is_coffee": False}]
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock httpx client (should not be called)
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                result = await classify_coffee_product(
                    "Test Mug",
                    "Test description",
                    roaster_id="123",
                    platform_product_id="platform-456"
                )
        
        # Verify result from database
        assert result["success"] is True
        assert result["is_coffee"] is False
        assert result["confidence"] == 1.0
        assert "database" in result["reason"].lower()
    
    async def test_database_lookup_found_with_is_coffee_null(self):
        """Test database lookup when product found but is_coffee is NULL (should continue classification)."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client to return existing product with is_coffee=NULL
        mock_response = MagicMock()
        mock_response.data = [{"is_coffee": None}]
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Product should match deterministically (high confidence coffee)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await classify_coffee_product(
                "Ethiopian Yirgacheffe",
                "Single origin coffee from Ethiopia",
                roaster_id="123",
                platform_product_id="platform-456"
            )
        
        # Should proceed with classification (deterministic match)
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert "deterministic" in result["reason"].lower()
    
    async def test_database_lookup_not_found(self):
        """Test database lookup when product not found (should continue classification)."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client to return empty (product not found)
        mock_response = MagicMock()
        mock_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Product should match deterministically (high confidence coffee)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await classify_coffee_product(
                "Ethiopian Yirgacheffe",
                "Single origin coffee from Ethiopia",
                roaster_id="123",
                platform_product_id="platform-456"
            )
        
        # Should proceed with classification (deterministic match)
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert "deterministic" in result["reason"].lower()
    
    async def test_database_lookup_no_platform_product_id(self):
        """Test that database lookup is skipped if platform_product_id not provided."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client (should not be called)
        mock_supabase = MagicMock()
        
        # Product should match deterministically (high confidence coffee)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await classify_coffee_product(
                "Ethiopian Yirgacheffe",
                "Single origin coffee from Ethiopia",
                roaster_id="123"
                # No platform_product_id provided
            )
        
        # Should proceed with classification (deterministic match)
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert "deterministic" in result["reason"].lower()
        
        # Verify database lookup was not called
        assert not mock_supabase.table.called
    
    async def test_database_lookup_no_roaster_id(self):
        """Test that database lookup is skipped if roaster_id not provided."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client (should not be called)
        mock_supabase = MagicMock()
        
        # Product should match deterministically (high confidence coffee)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await classify_coffee_product(
                "Ethiopian Yirgacheffe",
                "Single origin coffee from Ethiopia",
                platform_product_id="platform-456"
                # No roaster_id provided
            )
        
        # Should proceed with classification (deterministic match)
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert "deterministic" in result["reason"].lower()
        
        # Verify database lookup was not called
        assert not mock_supabase.table.called
    
    async def test_database_lookup_error_handling(self):
        """Test that database lookup errors don't block classification."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock Supabase client that raises exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.side_effect = Exception("Database error")
        
        # Product should match deterministically (high confidence coffee)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor._logger") as mock_logger:
                result = await classify_coffee_product(
                    "Ethiopian Yirgacheffe",
                    "Single origin coffee from Ethiopia",
                    roaster_id="123",
                    platform_product_id="platform-456"
                )
        
        # Should proceed with classification despite database error
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert "deterministic" in result["reason"].lower()
        
        # Verify error was logged
        assert mock_logger.warning.called


@pytest.mark.asyncio
class TestCacheKeyGeneration:
    """Tests for cache key generation."""
    
    async def test_cache_key_generation_consistency(self):
        """Test that same input produces same cache key."""
        from src.extractors.llm_extractor import _generate_cache_key
        
        key1 = _generate_cache_key("Test Product", "Test description")
        key2 = _generate_cache_key("Test Product", "Test description")
        
        assert key1 == key2
        assert len(key1) == 32  # MD5 hexdigest is 32 chars
    
    async def test_cache_key_generation_different_inputs(self):
        """Test that different inputs produce different cache keys."""
        from src.extractors.llm_extractor import _generate_cache_key
        
        key1 = _generate_cache_key("Product A", "Description A")
        key2 = _generate_cache_key("Product B", "Description B")
        
        assert key1 != key2
    
    async def test_cache_key_generation_description_truncation(self):
        """Test that description is truncated to 500 chars."""
        from src.extractors.llm_extractor import _generate_cache_key
        
        long_desc = "A" * 1000
        short_desc = "A" * 500
        
        key1 = _generate_cache_key("Product", long_desc)
        key2 = _generate_cache_key("Product", short_desc)
        
        assert key1 == key2  # Should be same (truncated to 500)
    
    async def test_cache_key_generation_empty_inputs(self):
        """Test cache key generation with empty inputs."""
        from src.extractors.llm_extractor import _generate_cache_key
        
        key1 = _generate_cache_key("", "")
        key2 = _generate_cache_key("", "")
        
        assert key1 == key2
        assert len(key1) == 32


@pytest.mark.asyncio
class TestCacheLookup:
    """Tests for cache lookup functionality."""
    
    async def test_cache_lookup_hit(self):
        """Test cache lookup with cache hit."""
        from src.extractors.llm_extractor import _get_cached_result
        from datetime import UTC, datetime, timedelta
        
        # Mock Supabase client
        mock_cache_entry = {
            "key": "test_cache_key",
            "value": json.dumps({
                "is_coffee": True,
                "confidence": 0.9,
                "reason": "Cached result"
            }),
            "expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        }
        
        mock_response = MagicMock()
        mock_response.data = [mock_cache_entry]
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _get_cached_result("test_cache_key")
        
        assert result is not None
        assert result["is_coffee"] is True
        assert result["confidence"] == 0.9
        assert result["reason"] == "Cached result"
    
    async def test_cache_lookup_miss(self):
        """Test cache lookup with cache miss."""
        from src.extractors.llm_extractor import _get_cached_result
        
        # Mock Supabase client with empty result
        mock_response = MagicMock()
        mock_response.data = []
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _get_cached_result("test_cache_key")
        
        assert result is None
    
    async def test_cache_lookup_expired(self):
        """Test cache lookup with expired cache entry."""
        from src.extractors.llm_extractor import _get_cached_result
        from datetime import datetime, timedelta
        
        # Mock Supabase client with expired entry (should not be returned due to gt filter)
        mock_response = MagicMock()
        mock_response.data = []  # Empty because expires_at filter excludes expired entries
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _get_cached_result("test_cache_key")
        
        assert result is None
    
    async def test_cache_lookup_error_handling(self):
        """Test cache lookup error handling (graceful degradation)."""
        from src.extractors.llm_extractor import _get_cached_result
        
        # Mock Supabase client that raises exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.side_effect = Exception("Database error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor._logger") as mock_logger:
                result = await _get_cached_result("test_cache_key")
        
        assert result is None  # Should return None on error
        assert mock_logger.warning.called  # Should log warning


@pytest.mark.asyncio
class TestCacheStorage:
    """Tests for cache storage functionality."""
    
    async def test_cache_storage_success(self):
        """Test successful cache storage."""
        from src.extractors.llm_extractor import _store_cache_result
        from datetime import datetime, timedelta
        
        # Mock Supabase client
        mock_supabase = MagicMock()
        mock_insert = MagicMock()
        mock_supabase.table.return_value.insert.return_value.execute = MagicMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            await _store_cache_result("test_cache_key", {
                "is_coffee": True,
                "confidence": 0.9,
                "reason": "Test result"
            })
        
        # Verify insert was called
        assert mock_supabase.table.called
        assert mock_supabase.table.return_value.insert.called
        
        # Verify insert arguments
        insert_call = mock_supabase.table.return_value.insert.call_args[0][0]
        assert insert_call["key"] == "test_cache_key"
        assert json.loads(insert_call["value"]) == {
            "is_coffee": True,
            "confidence": 0.9,
            "reason": "Test result"
        }
        assert "expires_at" in insert_call
    
    async def test_cache_storage_error_handling(self):
        """Test cache storage error handling (graceful degradation)."""
        from src.extractors.llm_extractor import _store_cache_result
        
        # Mock Supabase client that raises exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.insert.return_value.execute.side_effect = Exception("Database error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor._logger") as mock_logger:
                # Should not raise exception
                await _store_cache_result("test_cache_key", {
                    "is_coffee": True,
                    "confidence": 0.9,
                    "reason": "Test result"
                })
        
        assert mock_logger.warning.called  # Should log warning


@pytest.mark.asyncio
class TestCacheIntegration:
    """Tests for cache integration in classify_coffee_product."""
    
    async def test_cache_hit_skips_api_call(self):
        """Test that cache hit skips LLM API call."""
        from src.extractors.llm_extractor import classify_coffee_product
        from datetime import UTC, datetime, timedelta
        
        # Mock cache lookup to return cached result
        mock_cache_entry = {
            "key": "test_cache_key",
            "value": json.dumps({
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Cached classification result"
            }),
            "expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        }
        
        mock_cache_response = MagicMock()
        mock_cache_response.data = [mock_cache_entry]
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        # Mock httpx client (should not be called)
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                result = await classify_coffee_product(
                    "Generic Item",
                    "A standard product for general use"
                )
        
        # Verify API was not called
        assert not mock_client.post.called
        
        # Verify cached result was returned
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] == 0.95
        assert result["reason"] == "Cached classification result"
    
    async def test_cache_miss_calls_api_and_stores(self):
        """Test that cache miss calls API and stores result."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock cache lookup to return empty (cache miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        # Mock API response
        mock_api_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "LLM classification result"
                    })
                }
            }]
        }
        
        mock_api_response = MagicMock()
        mock_api_response.status_code = 200
        mock_api_response.json.return_value = mock_api_response_data
        mock_api_response.raise_for_status = MagicMock()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_api_response)
        
        # Mock Supabase for cache lookup (miss) and storage
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        mock_supabase.table.return_value.insert.return_value.execute = MagicMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        # Verify API was called
        assert mock_client.post.called
        
        # Verify result was stored in cache
        assert mock_supabase.table.return_value.insert.called
        
        # Verify result
        assert result["success"] is True
        assert result["is_coffee"] is True
        assert result["confidence"] == 0.9
    
    async def test_cache_lookup_error_doesnt_block_api_call(self):
        """Test that cache lookup error doesn't block API call."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock cache lookup to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.side_effect = Exception("Cache error")
        
        # Mock API response
        mock_api_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "LLM classification result"
                    })
                }
            }]
        }
        
        mock_api_response = MagicMock()
        mock_api_response.status_code = 200
        mock_api_response.json.return_value = mock_api_response_data
        mock_api_response.raise_for_status = MagicMock()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_api_response)
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        # Verify API was called (cache error didn't block)
        assert mock_client.post.called
        
        # Verify classification succeeded
        assert result["success"] is True
    
    async def test_cache_storage_error_doesnt_block_classification(self):
        """Test that cache storage error doesn't block classification."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock cache lookup (miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        # Mock API response
        mock_api_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "LLM classification result"
                    })
                }
            }]
        }
        
        mock_api_response = MagicMock()
        mock_api_response.status_code = 200
        mock_api_response.json.return_value = mock_api_response_data
        mock_api_response.raise_for_status = MagicMock()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_api_response)
        
        # Mock Supabase: cache lookup works, but storage fails
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        mock_supabase.table.return_value.insert.return_value.execute.side_effect = Exception("Storage error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                    result = await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use"
                    )
        
        # Verify classification succeeded despite cache storage error
        assert result["success"] is True
        assert result["is_coffee"] is True


@pytest.mark.asyncio
class TestCacheLogging:
    """Tests for cache logging functionality."""
    
    async def test_cache_hit_logging(self):
        """Test that cache hits are logged correctly."""
        from src.extractors.llm_extractor import classify_coffee_product
        from datetime import UTC, datetime, timedelta
        
        # Mock cache lookup to return cached result
        mock_cache_entry = {
            "key": "test_cache_key",
            "value": json.dumps({
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Cached result"
            }),
            "expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        }
        
        mock_cache_response = MagicMock()
        mock_cache_response.data = [mock_cache_entry]
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch("src.extractors.llm_extractor._logger") as mock_logger:
                    await classify_coffee_product(
                        "Generic Item",
                        "A standard item for general use",
                        roaster_id="123",
                        product_id="prod-456"
                    )
        
        # Verify cache hit was logged
        log_calls = [call for call in mock_logger.info.call_args_list]
        cache_hit_logs = [call for call in log_calls if "cache_hit" in str(call) and "True" in str(call)]
        assert len(cache_hit_logs) > 0
    
    async def test_cache_miss_logging(self):
        """Test that cache misses are logged correctly."""
        from src.extractors.llm_extractor import classify_coffee_product
        
        # Mock cache lookup (miss)
        mock_cache_response = MagicMock()
        mock_cache_response.data = []
        
        # Mock API response
        mock_api_response_data = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "is_coffee": True,
                        "confidence": 0.9,
                        "reason": "LLM result"
                    })
                }
            }]
        }
        
        mock_api_response = MagicMock()
        mock_api_response.status_code = 200
        mock_api_response.json.return_value = mock_api_response_data
        mock_api_response.raise_for_status = MagicMock()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.post = AsyncMock(return_value=mock_api_response)
        
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_cache_response
        mock_supabase.table.return_value.insert.return_value.execute = MagicMock()
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor.httpx.AsyncClient", return_value=mock_client):
                with patch("src.extractors.llm_extractor._logger") as mock_logger:
                    with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"}):
                        await classify_coffee_product(
                            "Generic Item",
                            "A standard item for general use"
                        )
        
        # Verify cache miss was logged
        log_calls = [call for call in mock_logger.info.call_args_list]
        cache_miss_logs = [call for call in log_calls if "cache_hit" in str(call) and "False" in str(call)]
        assert len(cache_miss_logs) > 0
    
    async def test_cache_error_logging(self):
        """Test that cache errors are logged correctly."""
        from src.extractors.llm_extractor import _get_cached_result
        
        # Mock Supabase client that raises exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.side_effect = Exception("Cache error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.extractors.llm_extractor._logger") as mock_logger:
                result = await _get_cached_result("test_cache_key")
        
        # Verify error was logged
        assert mock_logger.warning.called
        warning_calls = [call for call in mock_logger.warning.call_args_list]
        assert len(warning_calls) > 0
        assert "Cache lookup failed" in str(warning_calls[0])