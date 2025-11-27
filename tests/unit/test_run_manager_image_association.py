"""Unit tests for image association (Epic 4 Story 4.5).

Tests for associate_images() method in src/orchestrator/run_manager.py.
"""

import sys
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import uuid4

import pytest

from src.orchestrator.run_manager import associate_images
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_coffee_id():
    """Sample coffee ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_images():
    """Sample image URLs for testing."""
    return [
        "https://roaster.com/images/coffee1.jpg",
        "https://roaster.com/images/coffee2.jpg",
        "https://roaster.com/images/coffee3.jpg"
    ]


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


class TestAssociateImagesInputValidation:
    """Tests for input validation (AC: #2, #3)."""

    @pytest.mark.asyncio
    async def test_raises_error_if_coffee_id_is_none(self):
        """Test that ValueError is raised if coffee_id is None."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await associate_images(
                coffee_id=None,
                images=[],
                run_type="full_cadence"
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_coffee_id_is_empty(self):
        """Test that ValueError is raised if coffee_id is empty."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await associate_images(
                coffee_id="",
                images=[],
                run_type="full_cadence"
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_images_is_none(self, sample_coffee_id):
        """Test that ValueError is raised if images is None."""
        with pytest.raises(ValueError, match="images parameter cannot be None"):
            await associate_images(
                coffee_id=sample_coffee_id,
                images=None,
                run_type="full_cadence"
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_images_is_not_list(self, sample_coffee_id):
        """Test that ValueError is raised if images is not a list."""
        with pytest.raises(ValueError, match="images must be a list"):
            await associate_images(
                coffee_id=sample_coffee_id,
                images="not-a-list",
                run_type="full_cadence"
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_run_type_is_none(self, sample_coffee_id):
        """Test that ValueError is raised if run_type is None."""
        with pytest.raises(ValueError, match="run_type parameter cannot be None"):
            await associate_images(
                coffee_id=sample_coffee_id,
                images=[],
                run_type=None
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_run_type_is_empty(self, sample_coffee_id):
        """Test that ValueError is raised if run_type is empty."""
        with pytest.raises(ValueError, match="run_type must be a non-empty string"):
            await associate_images(
                coffee_id=sample_coffee_id,
                images=[],
                run_type=""
            )


class TestAssociateImagesRunTypeCheck:
    """Tests for run_type check and skip logic (AC: #2)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager._logger")
    async def test_skips_processing_for_price_cadence(self, mock_logger, sample_coffee_id, sample_images):
        """Test that processing is skipped for price_cadence runs (AC: #2)."""
        # Patch ImageKitClient import inside the function
        with patch("src.imagekit.imagekit_client.ImageKitClient") as mock_imagekit_class:
            result = await associate_images(
                coffee_id=sample_coffee_id,
                images=sample_images,
                run_type="price_cadence"
            )
            
            assert result == []
            # Verify ImageKit client was not instantiated or called
            mock_imagekit_class.assert_not_called()
            
            # Verify skip logging was called
            skip_calls = [
                call for call in mock_logger.info.call_args_list
                if call[1]["extra"].get("action") == "skipped"
            ]
            assert len(skip_calls) > 0
            skip_call = skip_calls[0]
            assert skip_call[1]["extra"]["coffee_id"] == sample_coffee_id
            assert skip_call[1]["extra"]["run_type"] == "price_cadence"
            assert skip_call[1]["extra"]["action"] == "skipped"
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.get_client")
    async def test_no_database_queries_for_price_cadence(
        self, mock_get_client, sample_coffee_id, sample_images
    ):
        """Test that no database queries are made for price_cadence runs (AC: #2)."""
        result = await associate_images(
            coffee_id=sample_coffee_id,
            images=sample_images,
            run_type="price_cadence"
        )
        
        assert result == []
        # Verify no database client calls were made
        mock_get_client.assert_not_called()

    @pytest.mark.asyncio
    async def test_continues_processing_for_full_cadence(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that processing continues for full_cadence runs."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []  # No existing ImageKit URLs
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=sample_images,
                    run_type="full_cadence"
                )
                
                # Should process images (not skip)
                assert len(result) == len(sample_images)


class TestAssociateImagesEmptyList:
    """Tests for empty image list handling (AC: #3)."""

    @pytest.mark.asyncio
    async def test_returns_empty_list_for_empty_images(self, sample_coffee_id):
        """Test that empty list is returned for empty images."""
        result = await associate_images(
            coffee_id=sample_coffee_id,
            images=[],
            run_type="full_cadence"
        )
        
        assert result == []

    @pytest.mark.asyncio
    async def test_skips_invalid_image_urls(
        self, sample_coffee_id, mock_supabase_client
    ):
        """Test that invalid image URLs are skipped."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        invalid_images = [None, "", 123, "   "]
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            result = await associate_images(
                coffee_id=sample_coffee_id,
                images=invalid_images,
                run_type="full_cadence"
            )
            
            # All invalid URLs should be skipped
            assert result == []


class TestAssociateImagesDeduplication:
    """Tests for ImageKit URL deduplication check (AC: #4)."""

    @pytest.mark.asyncio
    async def test_reuses_existing_imagekit_url(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that existing ImageKit URL is reused."""
        mock_client, mock_execute = mock_supabase_client
        
        # Mock existing ImageKit URL
        existing_imagekit_url = "https://ik.imagekit.io/coffee/image1.jpg"
        mock_execute.data = [{"imagekit_url": existing_imagekit_url}]
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],  # Single image for simplicity
                    run_type="full_cadence"
                )
                
                # Verify deduplication query was made
                mock_client.table.assert_called_with("coffee_images")
                
                # Verify RPC was called with existing ImageKit URL
                assert mock_upsert.called
                call_args = mock_upsert.call_args[0][0]
                assert call_args["p_imagekit_url"] == existing_imagekit_url

    @pytest.mark.asyncio
    async def test_proceeds_with_upload_if_no_existing_url(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that upload proceeds if no existing ImageKit URL found."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []  # No existing ImageKit URL
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                # Mock ImageKit client not available (Epic 7 not implemented)
                # The import will naturally fail since the module doesn't exist
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Should still create image record with original URL
                assert len(result) == 1
                assert mock_upsert.called


class TestAssociateImagesImageKitUpload:
    """Tests for ImageKit CDN upload integration (AC: #5)."""

    @pytest.mark.asyncio
    async def test_uploads_to_imagekit_when_client_available(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that ImageKit processing is attempted when client is available."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []  # No existing ImageKit URL
        
        mock_image_id = str(uuid4())
        mock_imagekit_client = AsyncMock()
        # Mock process_images_for_coffee() which is now called by associate_images()
        mock_imagekit_client.process_images_for_coffee = AsyncMock(return_value=[mock_image_id])
        
        # Mock the module in sys.modules so the import succeeds
        mock_imagekit_module = Mock()
        mock_imagekit_module.ImageKitClient = Mock(return_value=mock_imagekit_client)
        sys.modules["src.imagekit.imagekit_client"] = mock_imagekit_module
        
        try:
            with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Verify process_images_for_coffee was called with correct parameters
                mock_imagekit_client.process_images_for_coffee.assert_called_once_with(
                    coffee_id=sample_coffee_id,
                    image_urls=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Verify result contains image_id
                assert len(result) == 1
                assert result[0] == mock_image_id
        finally:
            # Clean up
            if "src.imagekit.imagekit_client" in sys.modules:
                del sys.modules["src.imagekit.imagekit_client"]

    @pytest.mark.asyncio
    async def test_handles_imagekit_client_not_available(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that processing continues when ImageKit client is not available."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                # ImageKit module doesn't exist, so import will naturally fail
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Should still create image record with original URL only
                assert len(result) == 1
                assert mock_upsert.called
                call_args = mock_upsert.call_args[0][0]
                assert "p_imagekit_url" not in call_args or call_args.get("p_imagekit_url") is None

    @pytest.mark.asyncio
    async def test_handles_imagekit_upload_failure(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that processing continues when ImageKit processing fails (returns empty list)."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        mock_imagekit_client = AsyncMock()
        # Mock process_images_for_coffee() to return empty list (simulating failure)
        mock_imagekit_client.process_images_for_coffee = AsyncMock(return_value=[])
        
        # Mock the module in sys.modules so the import succeeds
        mock_imagekit_module = Mock()
        mock_imagekit_module.ImageKitClient = Mock(return_value=mock_imagekit_client)
        sys.modules["src.imagekit.imagekit_client"] = mock_imagekit_module
        
        try:
            with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
                with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                    mock_upsert.return_value = str(uuid4())
                    
                    result = await associate_images(
                        coffee_id=sample_coffee_id,
                        images=[sample_images[0]],
                        run_type="full_cadence"
                    )
                    
                    # When process_images_for_coffee returns empty, associate_images should return empty
                    # (fallback logic would only run if process_images_for_coffee raises exception)
                    assert len(result) == 0
                    # process_images_for_coffee should have been called
                    mock_imagekit_client.process_images_for_coffee.assert_called_once()
        finally:
            # Clean up
            if "src.imagekit.imagekit_client" in sys.modules:
                del sys.modules["src.imagekit.imagekit_client"]

    @pytest.mark.asyncio
    async def test_handles_imagekit_upload_exception(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that processing falls back to manual processing when ImageKit raises exception."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        mock_imagekit_client = AsyncMock()
        # Mock process_images_for_coffee() to raise exception (triggers fallback)
        mock_imagekit_client.process_images_for_coffee = AsyncMock(side_effect=Exception("Processing failed"))
        
        # Mock the module in sys.modules so the import succeeds
        mock_imagekit_module = Mock()
        mock_imagekit_module.ImageKitClient = Mock(return_value=mock_imagekit_client)
        sys.modules["src.imagekit.imagekit_client"] = mock_imagekit_module
        
        try:
            with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
                with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                    mock_upsert.return_value = str(uuid4())
                    
                    result = await associate_images(
                        coffee_id=sample_coffee_id,
                        images=[sample_images[0]],
                        run_type="full_cadence"
                    )
                    
                    # Should fall back to manual processing and create image record
                    assert len(result) == 1
                    assert mock_upsert.called
                    # Verify process_images_for_coffee was called (and failed)
                    mock_imagekit_client.process_images_for_coffee.assert_called_once()
        finally:
            # Clean up
            if "src.imagekit.imagekit_client" in sys.modules:
                del sys.modules["src.imagekit.imagekit_client"]


class TestAssociateImagesDataPreparation:
    """Tests for image data dictionary preparation (AC: #6, #7)."""

    @pytest.mark.asyncio
    async def test_prepares_required_fields(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that required fields are prepared correctly."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Verify required fields
                call_args = mock_upsert.call_args[0][0]
                assert call_args["p_coffee_id"] == sample_coffee_id
                assert call_args["p_url"] == sample_images[0]

    @pytest.mark.asyncio
    async def test_prepares_optional_fields(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that optional fields are prepared correctly."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Verify optional fields
                call_args = mock_upsert.call_args[0][0]
                assert call_args["p_alt"] == ""  # RPC uses p_alt, not p_alt_text
                assert call_args["p_sort_order"] == 0  # First image

    @pytest.mark.asyncio
    async def test_marks_first_image_as_primary(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that first image is marked as primary (for logging)."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                await associate_images(
                    coffee_id=sample_coffee_id,
                    images=sample_images,
                    run_type="full_cadence"
                )
                
                # Verify sort orders
                assert mock_upsert.call_count == len(sample_images)
                call_args_list = [call[0][0] for call in mock_upsert.call_args_list]
                assert call_args_list[0]["p_sort_order"] == 0
                assert call_args_list[1]["p_sort_order"] == 1
                assert call_args_list[2]["p_sort_order"] == 2

    @pytest.mark.asyncio
    async def test_maps_alt_text_to_alt(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that p_alt is used (not p_alt_text) for RPC call."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Verify p_alt is used (not p_alt_text)
                call_args = mock_upsert.call_args[0][0]
                assert "p_alt" in call_args
                assert "p_alt_text" not in call_args


class TestAssociateImagesRPCCall:
    """Tests for RPC call (AC: #6)."""

    @pytest.mark.asyncio
    async def test_calls_rpc_function(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that RPC function is called correctly."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        expected_image_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = expected_image_id
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Verify RPC was called
                assert mock_upsert.called
                assert result == [expected_image_id]

    @pytest.mark.asyncio
    async def test_validates_image_id_response(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that invalid image_id response raises error."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = None  # Invalid response
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Should handle error gracefully and continue
                # (Error is logged, but processing continues)
                assert len(result) == 0  # No valid image_id returned

    @pytest.mark.asyncio
    async def test_handles_rpc_call_failure(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that RPC call failure is handled gracefully."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.side_effect = DatabaseError("RPC call failed")
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=sample_images,
                    run_type="full_cadence"
                )
                
                # Should continue processing other images
                # All images should fail in this case, but processing doesn't stop
                assert len(result) == 0


class TestAssociateImagesEdgeCases:
    """Tests for edge case handling (AC: #8)."""

    @pytest.mark.asyncio
    async def test_handles_mixed_valid_invalid_urls(
        self, sample_coffee_id, mock_supabase_client
    ):
        """Test that mixed valid and invalid URLs are handled correctly."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        mixed_images = [
            "https://roaster.com/images/valid1.jpg",
            None,  # Invalid
            "",  # Invalid
            "https://roaster.com/images/valid2.jpg",
            "   ",  # Invalid (whitespace only)
        ]
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=mixed_images,
                    run_type="full_cadence"
                )
                
                # Should process only valid URLs
                assert len(result) == 2  # Two valid URLs
                assert mock_upsert.call_count == 2

    @pytest.mark.asyncio
    async def test_handles_deduplication_query_failure(
        self, sample_coffee_id, sample_images
    ):
        """Test that deduplication query failure is handled gracefully."""
        mock_client = MagicMock()
        mock_client.table.side_effect = Exception("Database error")
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=[sample_images[0]],
                    run_type="full_cadence"
                )
                
                # Should continue processing despite query failure
                assert len(result) == 1

    @pytest.mark.asyncio
    async def test_handles_all_images_failing(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that processing continues when all images fail."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.side_effect = DatabaseError("All RPC calls failed")
                
                result = await associate_images(
                    coffee_id=sample_coffee_id,
                    images=sample_images,
                    run_type="full_cadence"
                )
                
                # Should return empty list but not raise exception
                assert result == []
                assert mock_upsert.call_count == len(sample_images)


class TestAssociateImagesLogging:
    """Tests for structured logging (AC: #9)."""

    @pytest.mark.asyncio
    async def test_logs_image_association_summary(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that image association summary is logged."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                with patch("src.orchestrator.run_manager._logger") as mock_logger:
                    await associate_images(
                        coffee_id=sample_coffee_id,
                        images=sample_images,
                        run_type="full_cadence"
                    )
                    
                    # Verify summary log was called
                    summary_calls = [
                        call for call in mock_logger.info.call_args_list
                        if "Image association completed" in str(call)
                    ]
                    assert len(summary_calls) > 0
                    
                    # Verify summary includes required fields
                    call_kwargs = summary_calls[0][1]["extra"]
                    assert "coffee_id" in call_kwargs
                    assert "images_associated" in call_kwargs
                    assert "total_images" in call_kwargs

    @pytest.mark.asyncio
    async def test_logs_run_type_check(
        self, sample_coffee_id, sample_images
    ):
        """Test that run type check is logged."""
        with patch("src.orchestrator.run_manager._logger") as mock_logger:
            await associate_images(
                coffee_id=sample_coffee_id,
                images=sample_images,
                run_type="price_cadence"
            )
            
            # Verify skip message was logged
            skip_calls = [
                call for call in mock_logger.info.call_args_list
                if "Skipping image processing" in str(call)
            ]
            assert len(skip_calls) > 0

    @pytest.mark.asyncio
    async def test_logs_primary_image_marking(
        self, sample_coffee_id, sample_images, mock_supabase_client
    ):
        """Test that primary image marking is logged."""
        mock_client, mock_execute = mock_supabase_client
        mock_execute.data = []
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_coffee_image") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                
                with patch("src.orchestrator.run_manager._logger") as mock_logger:
                    await associate_images(
                        coffee_id=sample_coffee_id,
                        images=sample_images,
                        run_type="full_cadence"
                    )
                    
                    # Verify primary image log was called
                    primary_calls = [
                        call for call in mock_logger.info.call_args_list
                        if "Marking first image as primary" in str(call)
                    ]
                    assert len(primary_calls) > 0

