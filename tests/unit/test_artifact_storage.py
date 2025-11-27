"""Unit tests for Artifact Storage.

Tests for ArtifactStorage class in src/storage/artifact_storage.py.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.storage.artifact_storage import ArtifactStorage
from src.utils.errors import DatabaseError


class TestArtifactStorageInitialization:
    """Tests for ArtifactStorage initialization."""
    
    @patch("src.storage.artifact_storage.get_client")
    def test_artifact_storage_initialization_default_bucket(self, mock_get_client):
        """Test ArtifactStorage initialization with default bucket."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        with patch.dict("os.environ", {}, clear=True):
            storage = ArtifactStorage()
        
        assert storage.client == mock_client
        assert storage.bucket_name == "scrape-artifacts"  # Default
        mock_get_client.assert_called_once()
    
    @patch("src.storage.artifact_storage.get_client")
    def test_artifact_storage_initialization_custom_bucket(self, mock_get_client):
        """Test ArtifactStorage initialization with custom bucket from env."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        with patch.dict("os.environ", {"SUPABASE_STORAGE_BUCKET": "custom-bucket"}):
            storage = ArtifactStorage()
        
        assert storage.client == mock_client
        assert storage.bucket_name == "custom-bucket"
        mock_get_client.assert_called_once()


@pytest.mark.asyncio
class TestStoreArtifactSuccess:
    """Tests for successful artifact storage."""
    
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("src.storage.artifact_storage._logger")
    @patch("asyncio.to_thread")
    async def test_store_artifact_successful_upload_and_record(
        self, mock_to_thread, mock_logger, mock_get_client, mock_record_artifact
    ):
        """Test store_artifact() with successful Storage upload and database record."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API
        mock_storage_api = MagicMock()
        # Create a mock response without error attribute
        mock_upload_response = MagicMock()
        del mock_upload_response.error  # Remove error attribute so hasattr check fails
        mock_storage_api.upload.return_value = mock_upload_response
        mock_storage_api.get_public_url.return_value = (
            "https://test.supabase.co/storage/v1/object/public/scrape-artifacts/"
            "artifacts/run-123/roaster-456/product-789.html"
        )
        mock_client.storage.from_.return_value = mock_storage_api
        
        # Mock asyncio.to_thread to execute function synchronously
        async def mock_to_thread_func(func):
            return func()
        mock_to_thread.side_effect = mock_to_thread_func
        
        # Mock record_artifact
        mock_record_artifact.return_value = "artifact-id-123"
        
        # Create storage instance
        storage = ArtifactStorage()
        storage.client = mock_client
        
        # Call store_artifact
        artifact_id = await storage.store_artifact(
            html_content="<html><body>Test</body></html>",
            url="https://example.com/product",
            run_id="run-123",
            roaster_id="roaster-456",
            product_id="product-789",
            http_status=200,
        )
        
        # Verify Storage upload was called
        mock_client.storage.from_.assert_called_once_with("scrape-artifacts")
        mock_storage_api.upload.assert_called_once()
        upload_call = mock_storage_api.upload.call_args
        assert upload_call[0][0] == "artifacts/run-123/roaster-456/product-789.html"
        assert upload_call[0][1] == b"<html><body>Test</body></html>"
        assert upload_call[1]["file_options"]["content-type"] == "text/html"
        
        # Verify get_public_url was called
        mock_storage_api.get_public_url.assert_called_once_with(
            "artifacts/run-123/roaster-456/product-789.html"
        )
        
        # Verify record_artifact was called with correct parameters
        mock_record_artifact.assert_called_once()
        call_args = mock_record_artifact.call_args[0][0]
        assert call_args["p_body_len"] == 30  # len("<html><body>Test</body></html>")
        assert call_args["p_http_status"] == 200
        assert call_args["p_run_id"] == "run-123"
        assert call_args["p_url"] == "https://example.com/product"
        assert call_args["p_saved_html_path"] is None
        assert call_args["p_saved_json"]["storage_url"] == (
            "https://test.supabase.co/storage/v1/object/public/scrape-artifacts/"
            "artifacts/run-123/roaster-456/product-789.html"
        )
        assert call_args["p_saved_json"]["bucket"] == "scrape-artifacts"
        assert call_args["p_saved_json"]["path"] == "artifacts/run-123/roaster-456/product-789.html"
        
        # Verify return value
        assert artifact_id == "artifact-id-123"
        
        # Verify logging
        assert mock_logger.info.call_count >= 2  # Upload success + storage success
    
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.to_thread")
    async def test_store_artifact_path_format(
        self, mock_to_thread, mock_get_client, mock_record_artifact
    ):
        """Test store_artifact() uses correct path format."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        mock_storage_api = MagicMock()
        # Create a mock response without error attribute
        mock_upload_response = MagicMock()
        del mock_upload_response.error  # Remove error attribute so hasattr check fails
        mock_storage_api.upload.return_value = mock_upload_response
        mock_storage_api.get_public_url.return_value = "https://test.supabase.co/storage/v1/object/public/bucket/path.html"
        mock_client.storage.from_.return_value = mock_storage_api
        
        # Mock asyncio.to_thread to execute function synchronously
        async def mock_to_thread_func(func):
            return func()
        mock_to_thread.side_effect = mock_to_thread_func
        
        mock_record_artifact.return_value = "artifact-id"
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        await storage.store_artifact(
            html_content="<html></html>",
            url="https://example.com",
            run_id="run-abc",
            roaster_id="roaster-xyz",
            product_id="product-123",
            http_status=200,
        )
        
        # Verify path format
        upload_call = mock_storage_api.upload.call_args
        assert upload_call[0][0] == "artifacts/run-abc/roaster-xyz/product-123.html"


@pytest.mark.asyncio
class TestStoreArtifactStorageFailure:
    """Tests for Storage upload failures with graceful fallback."""
    
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("src.storage.artifact_storage._logger")
    @patch("asyncio.to_thread")
    async def test_store_artifact_storage_failure_graceful_fallback(
        self, mock_to_thread, mock_logger, mock_get_client, mock_record_artifact
    ):
        """Test store_artifact() with Storage upload failure (graceful fallback)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API to raise exception
        mock_storage_api = MagicMock()
        mock_storage_api.upload.side_effect = ConnectionError("Storage connection failed")
        mock_client.storage.from_.return_value = mock_storage_api
        
        # Mock asyncio.to_thread to propagate exception
        async def mock_to_thread_func(func):
            return func()  # Will raise exception if func raises
        mock_to_thread.side_effect = mock_to_thread_func
        
        # Mock record_artifact
        mock_record_artifact.return_value = "artifact-id-123"
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        # Call store_artifact (should not raise, should fallback gracefully)
        artifact_id = await storage.store_artifact(
            html_content="<html></html>",
            url="https://example.com/product",
            run_id="run-123",
            roaster_id="roaster-456",
            product_id="product-789",
            http_status=200,
        )
        
        # Verify Storage upload was attempted (with retries)
        assert mock_storage_api.upload.call_count >= 1
        
        # Verify record_artifact was called WITHOUT p_saved_json (graceful fallback)
        mock_record_artifact.assert_called_once()
        call_args = mock_record_artifact.call_args[0][0]
        assert "p_saved_json" not in call_args  # Should be omitted when None
        
        # Verify return value (should still return artifact_id)
        assert artifact_id == "artifact-id-123"
        
        # Verify warning was logged
        mock_logger.warning.assert_called()
        warning_call = mock_logger.warning.call_args
        assert "Storage upload failed" in warning_call[0][0] or "continuing with database record" in warning_call[0][0]
    
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.to_thread")
    @patch("asyncio.sleep")
    async def test_store_artifact_retry_logic(
        self, mock_sleep, mock_to_thread, mock_get_client, mock_record_artifact
    ):
        """Test store_artifact() retry logic for Storage upload failures."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API to fail twice, then succeed
        mock_storage_api = MagicMock()
        mock_storage_api.upload.side_effect = [
            ConnectionError("First failure"),
            ConnectionError("Second failure"),
            MagicMock(),  # Success on third attempt
        ]
        mock_storage_api.get_public_url.return_value = "https://test.supabase.co/storage/v1/object/public/bucket/path.html"
        mock_client.storage.from_.return_value = mock_storage_api
        
        # Mock asyncio.to_thread to simulate retries
        call_count = 0
        async def mock_to_thread_func(func):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                # Simulate failure by calling func which will raise
                try:
                    return func()
                except ConnectionError:
                    raise
            return func()
        mock_to_thread.side_effect = mock_to_thread_func
        
        mock_record_artifact.return_value = "artifact-id"
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        await storage.store_artifact(
            html_content="<html></html>",
            url="https://example.com",
            run_id="run-123",
            roaster_id="roaster-456",
            product_id="product-789",
            http_status=200,
        )
        
        # Verify retries occurred (should have called sleep for backoff)
        assert mock_sleep.call_count >= 2  # At least 2 retries with delays


@pytest.mark.asyncio
class TestStoreArtifactDatabaseFailure:
    """Tests for database RPC failures."""
    
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.to_thread")
    async def test_store_artifact_database_failure_raises_error(
        self, mock_to_thread, mock_get_client, mock_record_artifact
    ):
        """Test store_artifact() raises DatabaseError when RPC call fails."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API (successful upload)
        mock_storage_api = MagicMock()
        # Create a mock response without error attribute
        mock_upload_response = MagicMock()
        del mock_upload_response.error  # Remove error attribute so hasattr check fails
        mock_storage_api.upload.return_value = mock_upload_response
        mock_storage_api.get_public_url.return_value = "https://test.supabase.co/storage/v1/object/public/bucket/path.html"
        mock_client.storage.from_.return_value = mock_storage_api
        
        # Mock asyncio.to_thread to execute function synchronously
        async def mock_to_thread_func(func):
            return func()
        mock_to_thread.side_effect = mock_to_thread_func
        
        # Mock record_artifact to raise DatabaseError
        mock_record_artifact.side_effect = DatabaseError("RPC call failed")
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        # Call store_artifact (should raise DatabaseError)
        with pytest.raises(DatabaseError, match="RPC call failed"):
            await storage.store_artifact(
                html_content="<html></html>",
                url="https://example.com/product",
                run_id="run-123",
                roaster_id="roaster-456",
                product_id="product-789",
                http_status=200,
            )
        
        # Verify record_artifact was called
        mock_record_artifact.assert_called_once()


@pytest.mark.asyncio
class TestUploadToStorageRetryLogic:
    """Tests for _upload_to_storage retry logic."""
    
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.sleep")
    async def test_upload_to_storage_retry_with_exponential_backoff(
        self, mock_sleep, mock_get_client
    ):
        """Test _upload_to_storage retry logic with exponential backoff."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API to fail twice, then succeed
        mock_storage_api = MagicMock()
        call_count = 0
        def upload_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise ConnectionError(f"Attempt {call_count} failed")
            # Create a mock response without error attribute for success case
            mock_response = MagicMock()
            del mock_response.error  # Remove error attribute so hasattr check fails
            return mock_response
        mock_storage_api.upload.side_effect = upload_side_effect
        mock_storage_api.get_public_url.return_value = "https://test.supabase.co/storage/v1/object/public/bucket/path.html"
        mock_client.storage.from_.return_value = mock_storage_api
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        # Call _upload_to_storage
        storage_url = await storage._upload_to_storage(
            html_content="<html></html>",
            path="artifacts/test.html",
        )
        
        # Verify retries occurred
        assert mock_storage_api.upload.call_count == 3  # 2 failures + 1 success
        
        # Verify exponential backoff delays (1s, 2s)
        assert mock_sleep.call_count == 2
        assert mock_sleep.call_args_list[0][0][0] == 1.0  # First delay: 1s
        assert mock_sleep.call_args_list[1][0][0] == 2.0  # Second delay: 2s
        
        # Verify return value
        assert storage_url == "https://test.supabase.co/storage/v1/object/public/bucket/path.html"
    
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.sleep")
    async def test_upload_to_storage_raises_after_max_attempts(
        self, mock_sleep, mock_get_client
    ):
        """Test _upload_to_storage raises exception after max retry attempts."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API to always fail
        mock_storage_api = MagicMock()
        mock_storage_api.upload.side_effect = ConnectionError("Storage connection failed")
        mock_client.storage.from_.return_value = mock_storage_api
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        # Call _upload_to_storage (should raise after 3 attempts)
        with pytest.raises(ConnectionError, match="Storage connection failed"):
            await storage._upload_to_storage(
                html_content="<html></html>",
                path="artifacts/test.html",
            )
        
        # Verify 3 attempts were made
        assert mock_storage_api.upload.call_count == 3
        
        # Verify exponential backoff delays (1s, 2s, 4s - but only 2 sleeps before final failure)
        assert mock_sleep.call_count == 2  # 2 delays before final attempt
    
    @patch("src.storage.artifact_storage.get_client")
    async def test_upload_to_storage_non_retryable_error_raises_immediately(
        self, mock_get_client
    ):
        """Test _upload_to_storage raises immediately for non-retryable errors."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Mock Storage API to raise non-retryable error
        mock_storage_api = MagicMock()
        mock_storage_api.upload.side_effect = ValueError("Invalid file format")
        mock_client.storage.from_.return_value = mock_storage_api
        
        storage = ArtifactStorage()
        storage.client = mock_client
        
        # Call _upload_to_storage (should raise immediately, no retries)
        with pytest.raises(ValueError, match="Invalid file format"):
            await storage._upload_to_storage(
                html_content="<html></html>",
                path="artifacts/test.html",
            )
        
        # Verify only 1 attempt was made (no retries for non-retryable errors)
        assert mock_storage_api.upload.call_count == 1


class TestArtifactStorageImports:
    """Tests for module imports and exports."""
    
    def test_imports_successfully(self):
        """Test that ArtifactStorage can be imported."""
        from src.storage.artifact_storage import ArtifactStorage
        assert ArtifactStorage is not None
    
    def test_imports_from_package(self):
        """Test that ArtifactStorage can be imported from src.storage package."""
        from src.storage import ArtifactStorage
        assert ArtifactStorage is not None
    
    def test_can_instantiate(self):
        """Test that ArtifactStorage can be instantiated."""
        with patch("src.storage.artifact_storage.get_client"):
            storage = ArtifactStorage()
            assert storage is not None
            assert hasattr(storage, "store_artifact")
            assert hasattr(storage, "_upload_to_storage")

