"""Integration test for ArtifactStorage.

This test verifies that ArtifactStorage can be imported, instantiated,
and its methods can be called (with mocked dependencies).
"""

import asyncio
from unittest.mock import MagicMock, patch

import pytest

from src.storage.artifact_storage import ArtifactStorage


class TestArtifactStorageIntegration:
    """Integration tests for ArtifactStorage."""

    @pytest.mark.asyncio
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.to_thread")
    async def test_full_workflow_success(
        self, mock_to_thread, mock_get_client, mock_record_artifact
    ):
        """Test the full workflow: upload to storage and record in database."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        # Mock Storage API
        mock_storage_api = MagicMock()
        mock_upload_response = MagicMock()
        # Remove error attribute to simulate success
        if hasattr(mock_upload_response, "error"):
            del mock_upload_response.error
        mock_storage_api.upload.return_value = mock_upload_response
        mock_storage_api.get_public_url.return_value = (
            "https://test.supabase.co/storage/v1/object/public/scrape-artifacts/"
            "artifacts/run-123/roaster-456/product-789.html"
        )
        mock_client.storage.from_.return_value = mock_storage_api

        # Mock asyncio.to_thread to execute synchronously
        async def mock_to_thread_func(func):
            return func()
        mock_to_thread.side_effect = mock_to_thread_func

        # Mock record_artifact
        mock_record_artifact.return_value = "artifact-uuid-12345"

        # Create storage instance
        storage = ArtifactStorage()
        storage.client = mock_client

        # Test data
        html_content = "<html><body><h1>Test Product</h1></body></html>"
        url = "https://example.com/products/test-product"
        run_id = "run-123"
        roaster_id = "roaster-456"
        product_id = "product-789"
        http_status = 200

        # Execute
        artifact_id = await storage.store_artifact(
            html_content=html_content,
            url=url,
            run_id=run_id,
            roaster_id=roaster_id,
            product_id=product_id,
            http_status=http_status,
        )

        # Verify results
        assert artifact_id == "artifact-uuid-12345"
        
        # Verify Storage upload was called
        mock_storage_api.upload.assert_called_once()
        upload_call = mock_storage_api.upload.call_args
        assert upload_call[0][0] == "artifacts/run-123/roaster-456/product-789.html"
        assert upload_call[0][1] == html_content.encode("utf-8")
        assert upload_call[1]["file_options"]["content-type"] == "text/html"

        # Verify database record was created
        mock_record_artifact.assert_called_once()
        call_args = mock_record_artifact.call_args[0][0]
        assert call_args["p_body_len"] == len(html_content)
        assert call_args["p_http_status"] == http_status
        assert call_args["p_run_id"] == run_id
        assert call_args["p_url"] == url
        assert call_args["p_saved_json"]["storage_url"].startswith("https://test.supabase.co")
        assert call_args["p_saved_json"]["bucket"] == "scrape-artifacts"
        assert call_args["p_saved_json"]["path"] == "artifacts/run-123/roaster-456/product-789.html"

    @pytest.mark.asyncio
    @patch("src.storage.artifact_storage.record_artifact")
    @patch("src.storage.artifact_storage.get_client")
    @patch("asyncio.to_thread")
    async def test_graceful_fallback_on_storage_failure(
        self, mock_to_thread, mock_get_client, mock_record_artifact
    ):
        """Test that database record is still created even if Storage upload fails."""
        # Setup mocks
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        # Mock Storage API to fail
        mock_storage_api = MagicMock()
        mock_storage_api.upload.side_effect = ConnectionError("Storage unavailable")
        mock_client.storage.from_.return_value = mock_storage_api

        # Mock asyncio.to_thread to propagate exception
        async def mock_to_thread_func(func):
            return func()  # Will raise ConnectionError
        mock_to_thread.side_effect = mock_to_thread_func

        # Mock record_artifact
        mock_record_artifact.return_value = "artifact-uuid-99999"

        # Create storage instance
        storage = ArtifactStorage()
        storage.client = mock_client

        # Execute (should not raise, should fallback gracefully)
        artifact_id = await storage.store_artifact(
            html_content="<html></html>",
            url="https://example.com/product",
            run_id="run-123",
            roaster_id="roaster-456",
            product_id="product-789",
            http_status=200,
        )

        # Verify artifact was still recorded (graceful fallback)
        assert artifact_id == "artifact-uuid-99999"
        mock_record_artifact.assert_called_once()
        
        # Verify p_saved_json was NOT included (Storage failed)
        call_args = mock_record_artifact.call_args[0][0]
        assert "p_saved_json" not in call_args

    @patch("src.storage.artifact_storage.get_client")
    def test_import_and_instantiation(self, mock_get_client):
        """Test that the module can be imported and instantiated."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Test direct import
        from src.storage.artifact_storage import ArtifactStorage
        
        # Test package import
        from src.storage import ArtifactStorage as StorageClass
        
        # Test instantiation (with mocked client)
        storage = ArtifactStorage()
        assert storage is not None
        assert hasattr(storage, "store_artifact")
        assert hasattr(storage, "_upload_to_storage")
        assert storage.bucket_name == "scrape-artifacts"  # Default

    @patch("src.storage.artifact_storage.get_client")
    def test_custom_bucket_from_env(self, mock_get_client):
        """Test that custom bucket name is read from environment."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        with patch.dict("os.environ", {"SUPABASE_STORAGE_BUCKET": "my-custom-bucket"}):
            storage = ArtifactStorage()
            assert storage.bucket_name == "my-custom-bucket"

