"""Unit tests for ImageKit client (Epic 7 Story 7.1).

Tests for ImageKitClient class in src/imagekit/imagekit_client.py.
"""

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import uuid4

import pytest

from src.imagekit.imagekit_client import ImageKitClient
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_coffee_id():
    """Sample coffee ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_image_urls():
    """Sample image URLs for testing."""
    return [
        "https://roaster.com/images/coffee1.jpg",
        "https://roaster.com/images/coffee2.jpg",
        "https://roaster.com/images/coffee3.jpg"
    ]


@pytest.fixture
def imagekit_env_vars():
    """ImageKit environment variables for testing."""
    return {
        "IMAGEKIT_PUBLIC_KEY": "test_public_key",
        "IMAGEKIT_PRIVATE_KEY": "test_private_key",
        "IMAGEKIT_URL_ENDPOINT": "https://ik.imagekit.io/test"
    }


@pytest.fixture
def mock_supabase_client():
    """Mock Supabase client for testing."""
    mock_client = MagicMock()
    mock_table = MagicMock()
    mock_select = MagicMock()
    mock_eq = MagicMock()
    mock_limit = MagicMock()
    mock_execute = MagicMock()
    
    mock_client.table.return_value = mock_table
    mock_table.select.return_value = mock_select
    mock_select.eq.return_value = mock_eq
    mock_eq.eq.return_value = mock_eq
    mock_eq.limit.return_value = mock_limit
    mock_limit.execute.return_value = mock_execute
    
    return mock_client, mock_execute


class TestImageKitClientInitialization:
    """Tests for ImageKitClient initialization (AC: #1)."""
    
    def test_imports_successfully(self):
        """Test that ImageKitClient can be imported."""
        from src.imagekit.imagekit_client import ImageKitClient
        assert ImageKitClient is not None
    
    @patch.dict(os.environ, {
        "IMAGEKIT_PUBLIC_KEY": "test_public_key",
        "IMAGEKIT_PRIVATE_KEY": "test_private_key",
        "IMAGEKIT_URL_ENDPOINT": "https://ik.imagekit.io/test"
    })
    @patch("src.imagekit.imagekit_client.ImageKit")
    @patch("src.imagekit.imagekit_client._logger")
    def test_initializes_successfully_with_all_env_vars(
        self, mock_logger, mock_imagekit_class
    ):
        """Test ImageKitClient initialization with all environment variables present."""
        mock_imagekit_instance = MagicMock()
        mock_imagekit_class.return_value = mock_imagekit_instance
        
        client = ImageKitClient()
        
        # Verify ImageKit client was initialized with correct parameters
        mock_imagekit_class.assert_called_once_with(
            private_key="test_private_key",
            public_key="test_public_key",
            url_endpoint="https://ik.imagekit.io/test"
        )
        
        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "ImageKit client initialized"
        assert call_args[1]["extra"]["action"] == "imagekit_client_initialized"
        assert call_args[1]["extra"]["url_endpoint"] == "https://ik.imagekit.io/test"
    
    @patch.dict(os.environ, {}, clear=True)
    @patch("src.imagekit.imagekit_client._logger")
    def test_raises_value_error_missing_public_key(self, mock_logger):
        """Test ImageKitClient initialization raises ValueError when IMAGEKIT_PUBLIC_KEY is missing."""
        with pytest.raises(ValueError) as exc_info:
            ImageKitClient()
        
        assert "IMAGEKIT_PUBLIC_KEY" in str(exc_info.value)
        mock_logger.error.assert_called_once()
    
    @patch.dict(os.environ, {
        "IMAGEKIT_PUBLIC_KEY": "test_public_key"
    }, clear=True)
    @patch("src.imagekit.imagekit_client.get_logger")
    def test_raises_value_error_missing_private_key(self, mock_get_logger):
        """Test ImageKitClient initialization raises ValueError when IMAGEKIT_PRIVATE_KEY is missing."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        with pytest.raises(ValueError) as exc_info:
            ImageKitClient()
        
        assert "IMAGEKIT_PRIVATE_KEY" in str(exc_info.value)
    
    @patch.dict(os.environ, {
        "IMAGEKIT_PUBLIC_KEY": "test_public_key",
        "IMAGEKIT_PRIVATE_KEY": "test_private_key"
    }, clear=True)
    @patch("src.imagekit.imagekit_client.get_logger")
    def test_raises_value_error_missing_url_endpoint(self, mock_get_logger):
        """Test ImageKitClient initialization raises ValueError when IMAGEKIT_URL_ENDPOINT is missing."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        with pytest.raises(ValueError) as exc_info:
            ImageKitClient()
        
        assert "IMAGEKIT_URL_ENDPOINT" in str(exc_info.value)


class TestUploadImageFromUrl:
    """Tests for upload_image_from_url() method (AC: #2, #7)."""
    
    @pytest.fixture
    def client(self, imagekit_env_vars):
        """Create ImageKitClient instance for testing."""
        with patch.dict(os.environ, imagekit_env_vars):
            with patch("src.imagekit.imagekit_client.ImageKit"):
                with patch("src.imagekit.imagekit_client.get_logger"):
                    return ImageKitClient()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client._logger")
    async def test_returns_none_for_invalid_url(self, mock_logger, client):
        """Test upload_image_from_url() returns None for invalid URL."""
        result = await client.upload_image_from_url("")
        
        assert result is None
        mock_logger.warning.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client._logger")
    async def test_returns_none_for_none_url(self, mock_logger, client):
        """Test upload_image_from_url() returns None for None URL."""
        result = await client.upload_image_from_url(None)
        
        assert result is None
        mock_logger.warning.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.asyncio.to_thread")
    @patch("src.imagekit.imagekit_client._logger")
    async def test_returns_imagekit_url_on_success(
        self, mock_logger, mock_to_thread, client
    ):
        """Test upload_image_from_url() returns ImageKit CDN URL on success."""
        mock_imagekit_url = "https://ik.imagekit.io/test/image.jpg"
        mock_response = {"url": mock_imagekit_url, "fileId": "test_file_id"}
        mock_to_thread.return_value = mock_response
        
        result = await client.upload_image_from_url("https://example.com/image.jpg")
        
        assert result == mock_imagekit_url
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[1]["extra"]["success"] is True
        assert call_args[1]["extra"]["imagekit_url"] == mock_imagekit_url
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.asyncio.to_thread")
    @patch("src.imagekit.imagekit_client.asyncio.sleep")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_retries_on_failure_with_exponential_backoff(
        self, mock_get_logger, mock_sleep, mock_to_thread, client
    ):
        """Test upload_image_from_url() retries up to 3 times with exponential backoff."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        # First two attempts fail, third succeeds
        mock_to_thread.side_effect = [
            Exception("Network error"),
            Exception("Network error"),
            {"url": "https://ik.imagekit.io/test/image.jpg", "fileId": "test_file_id"}
        ]
        
        result = await client.upload_image_from_url("https://example.com/image.jpg")
        
        # Should succeed on third attempt
        assert result == "https://ik.imagekit.io/test/image.jpg"
        assert mock_to_thread.call_count == 3
        # Verify exponential backoff delays (1s, 2s)
        assert mock_sleep.call_count == 2
        mock_sleep.assert_any_call(1)
        mock_sleep.assert_any_call(2)
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.asyncio.to_thread")
    @patch("src.imagekit.imagekit_client.asyncio.sleep")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_returns_none_after_all_retries_fail(
        self, mock_get_logger, mock_sleep, mock_to_thread, client
    ):
        """Test upload_image_from_url() returns None after all retries fail."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        # All attempts fail
        mock_to_thread.side_effect = Exception("Network error")
        
        result = await client.upload_image_from_url("https://example.com/image.jpg")
        
        assert result is None
        assert mock_to_thread.call_count == 3
        assert mock_sleep.call_count == 2
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.asyncio.to_thread")
    @patch("src.imagekit.imagekit_client.asyncio.sleep")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_handles_rate_limit_with_retry(
        self, mock_get_logger, mock_sleep, mock_to_thread, client
    ):
        """Test upload_image_from_url() handles rate limits by waiting and retrying."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        # First attempt rate limited, second succeeds
        mock_to_thread.side_effect = [
            Exception("rate limit exceeded"),
            {"url": "https://ik.imagekit.io/test/image.jpg", "fileId": "test_file_id"}
        ]
        
        result = await client.upload_image_from_url("https://example.com/image.jpg")
        
        assert result == "https://ik.imagekit.io/test/image.jpg"
        assert mock_to_thread.call_count == 2
        mock_sleep.assert_called_once_with(1)  # First delay
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.asyncio.to_thread")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_does_not_retry_on_invalid_url(
        self, mock_get_logger, mock_to_thread, client
    ):
        """Test upload_image_from_url() does not retry on invalid URL errors."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        mock_to_thread.side_effect = Exception("404 not found")
        
        result = await client.upload_image_from_url("https://example.com/invalid.jpg")
        
        assert result is None
        # Should not retry on invalid URL
        assert mock_to_thread.call_count == 1


class TestProcessImagesForCoffee:
    """Tests for process_images_for_coffee() method (AC: #3, #4, #5, #6, #8)."""
    
    @pytest.fixture
    def client(self, imagekit_env_vars):
        """Create ImageKitClient instance for testing."""
        with patch.dict(os.environ, imagekit_env_vars):
            with patch("src.imagekit.imagekit_client.ImageKit"):
                with patch("src.imagekit.imagekit_client.get_logger"):
                    return ImageKitClient()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client._logger")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    async def test_returns_empty_list_for_price_cadence_run(
        self, mock_upload, mock_get_client, mock_logger, client
    ):
        """Test process_images_for_coffee() returns empty list for price_cadence run (AC: #3)."""
        coffee_id = str(uuid4())
        result = await client.process_images_for_coffee(
            coffee_id=coffee_id,
            image_urls=["https://example.com/image.jpg"],
            run_type="price_cadence"
        )
        
        assert result == []
        # Verify no ImageKit upload calls were made
        mock_upload.assert_not_called()
        # Verify no database queries were made
        mock_get_client.assert_not_called()
        
        # Verify skip message was logged
        call_args_list = mock_logger.info.call_args_list
        skip_call = next(
            (call for call in call_args_list if call[1]["extra"].get("action") == "skipped"),
            None
        )
        assert skip_call is not None
        assert skip_call[1]["extra"]["coffee_id"] == coffee_id
        assert skip_call[1]["extra"]["run_type"] == "price_cadence"
        assert skip_call[1]["extra"]["action"] == "skipped"
    
    @pytest.mark.asyncio
    async def test_returns_empty_list_for_empty_image_list(self, client):
        """Test process_images_for_coffee() returns empty list for empty image list."""
        with patch("src.imagekit.imagekit_client.get_logger") as mock_get_logger:
            mock_logger = MagicMock()
            mock_get_logger.return_value = mock_logger
            
            result = await client.process_images_for_coffee(
                coffee_id=str(uuid4()),
                image_urls=[],
                run_type="full_cadence"
            )
            
            assert result == []
    
    @pytest.mark.asyncio
    async def test_raises_value_error_for_invalid_coffee_id(self, client):
        """Test process_images_for_coffee() raises ValueError for invalid coffee_id."""
        with pytest.raises(ValueError) as exc_info:
            await client.process_images_for_coffee(
                coffee_id="",
                image_urls=["https://example.com/image.jpg"],
                run_type="full_cadence"
            )
        
        assert "coffee_id" in str(exc_info.value).lower()
    
    @pytest.mark.asyncio
    async def test_raises_value_error_for_none_image_urls(self, client):
        """Test process_images_for_coffee() raises ValueError for None image_urls."""
        with pytest.raises(ValueError) as exc_info:
            await client.process_images_for_coffee(
                coffee_id=str(uuid4()),
                image_urls=None,
                run_type="full_cadence"
            )
        
        assert "image_urls" in str(exc_info.value).lower()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.upsert_coffee_image")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_processes_images_for_full_cadence_run(
        self, mock_get_logger, mock_upload, mock_get_client, mock_upsert,
        client, sample_coffee_id, sample_image_urls, mock_supabase_client
    ):
        """Test process_images_for_coffee() processes images for full cadence run."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        mock_client, mock_execute = mock_supabase_client
        mock_get_client.return_value = mock_client
        mock_execute.data = []  # No existing ImageKit URL
        
        mock_imagekit_url = "https://ik.imagekit.io/test/image.jpg"
        mock_upload.return_value = mock_imagekit_url
        
        mock_image_id = str(uuid4())
        mock_upsert.return_value = mock_image_id
        
        result = await client.process_images_for_coffee(
            coffee_id=sample_coffee_id,
            image_urls=sample_image_urls[:1],  # One image for simplicity
            run_type="full_cadence"
        )
        
        assert len(result) == 1
        assert result[0] == mock_image_id  # Should return image_id, not URL
        mock_upload.assert_called_once()
        mock_upsert.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.upsert_coffee_image")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_reuses_existing_imagekit_url(
        self, mock_get_logger, mock_upload, mock_get_client, mock_upsert,
        client, sample_coffee_id, sample_image_urls, mock_supabase_client
    ):
        """Test process_images_for_coffee() reuses existing ImageKit URL (deduplication)."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        mock_client, mock_execute = mock_supabase_client
        mock_get_client.return_value = mock_client
        
        # Existing ImageKit URL found
        existing_imagekit_url = "https://ik.imagekit.io/test/existing.jpg"
        mock_execute.data = [{"imagekit_url": existing_imagekit_url}]
        
        mock_image_id = str(uuid4())
        mock_upsert.return_value = mock_image_id
        
        result = await client.process_images_for_coffee(
            coffee_id=sample_coffee_id,
            image_urls=sample_image_urls[:1],
            run_type="full_cadence"
        )
        
        # Should reuse existing URL, not upload, and return image_id
        assert len(result) == 1
        assert result[0] == mock_image_id  # Should return image_id, not URL
        mock_upload.assert_not_called()  # Should not upload if URL exists
        mock_upsert.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.upsert_coffee_image")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_uses_original_url_on_upload_failure(
        self, mock_get_logger, mock_upload, mock_get_client, mock_upsert,
        client, sample_coffee_id, sample_image_urls, mock_supabase_client
    ):
        """Test process_images_for_coffee() uses original URL on upload failure."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        mock_client, mock_execute = mock_supabase_client
        mock_get_client.return_value = mock_client
        mock_execute.data = []  # No existing ImageKit URL
        
        # Upload fails
        mock_upload.return_value = None
        
        mock_image_id = str(uuid4())
        mock_upsert.return_value = mock_image_id
        
        result = await client.process_images_for_coffee(
            coffee_id=sample_coffee_id,
            image_urls=sample_image_urls[:1],
            run_type="full_cadence"
        )
        
        # Should return image_id even when upload fails (fallback to original URL)
        assert len(result) == 1
        assert result[0] == mock_image_id  # Should return image_id, not URL
        mock_upsert.assert_called_once()
        # Verify RPC was called with None for imagekit_url
        call_args = mock_upsert.call_args[0][0]
        assert call_args["p_imagekit_url"] is None
        assert call_args["p_url"] == sample_image_urls[0]
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.upsert_coffee_image")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_handles_database_query_error_gracefully(
        self, mock_get_logger, mock_upload, mock_get_client, mock_upsert,
        client, sample_coffee_id, sample_image_urls, mock_supabase_client
    ):
        """Test process_images_for_coffee() handles database query errors gracefully."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        mock_client, mock_execute = mock_supabase_client
        mock_get_client.return_value = mock_client
        
        # Database query raises error
        mock_client.table.side_effect = DatabaseError("Database connection failed")
        
        mock_imagekit_url = "https://ik.imagekit.io/test/image.jpg"
        mock_upload.return_value = mock_imagekit_url
        
        mock_image_id = str(uuid4())
        mock_upsert.return_value = mock_image_id
        
        result = await client.process_images_for_coffee(
            coffee_id=sample_coffee_id,
            image_urls=sample_image_urls[:1],
            run_type="full_cadence"
        )
        
        # Should proceed with upload despite database error and return image_id
        assert len(result) == 1
        assert result[0] == mock_image_id  # Should return image_id
        mock_upload.assert_called_once()
        mock_upsert.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.upsert_coffee_image")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    @patch("src.imagekit.imagekit_client.get_logger")
    async def test_handles_rpc_call_failure_gracefully(
        self, mock_get_logger, mock_upload, mock_get_client, mock_upsert,
        client, sample_coffee_id, sample_image_urls, mock_supabase_client
    ):
        """Test process_images_for_coffee() handles RPC call failures gracefully."""
        mock_logger = MagicMock()
        mock_get_logger.return_value = mock_logger
        
        mock_client, mock_execute = mock_supabase_client
        mock_get_client.return_value = mock_client
        mock_execute.data = []
        
        mock_imagekit_url = "https://ik.imagekit.io/test/image.jpg"
        mock_upload.return_value = mock_imagekit_url
        
        # RPC call fails
        mock_upsert.side_effect = DatabaseError("RPC call failed")
        
        result = await client.process_images_for_coffee(
            coffee_id=sample_coffee_id,
            image_urls=sample_image_urls[:1],
            run_type="full_cadence"
        )
        
        # Should continue processing (empty result for failed RPC)
        assert len(result) == 0
        mock_upload.assert_called_once()
        mock_upsert.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.imagekit.imagekit_client.upsert_coffee_image")
    @patch("src.imagekit.imagekit_client.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient.upload_image_from_url")
    @patch("src.imagekit.imagekit_client._logger")
    async def test_logs_summary_with_counts(
        self, mock_logger, mock_upload, mock_get_client, mock_upsert,
        client, sample_coffee_id, sample_image_urls, mock_supabase_client
    ):
        """Test process_images_for_coffee() logs summary with processing counts."""
        mock_client, mock_execute = mock_supabase_client
        mock_get_client.return_value = mock_client
        mock_execute.data = []
        
        mock_imagekit_url = "https://ik.imagekit.io/test/image.jpg"
        mock_upload.return_value = mock_imagekit_url
        
        mock_image_id = str(uuid4())
        mock_upsert.return_value = mock_image_id
        
        await client.process_images_for_coffee(
            coffee_id=sample_coffee_id,
            image_urls=sample_image_urls[:1],
            run_type="full_cadence"
        )
        
        # Verify summary log was called
        call_args_list = mock_logger.info.call_args_list
        summary_call = next(
            (call for call in call_args_list if "images_processed" in call[1]["extra"]),
            None
        )
        assert summary_call is not None
        assert summary_call[1]["extra"]["images_processed"] == 1
        assert summary_call[1]["extra"]["images_uploaded"] == 1

