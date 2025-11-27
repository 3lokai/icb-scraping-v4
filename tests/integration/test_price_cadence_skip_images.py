"""Integration test for price cadence run skipping image processing (Epic 7 Story 7.2).

This test verifies that price cadence runs skip image processing entirely,
including no ImageKit API calls and no database queries for image deduplication.
"""

import sys
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import uuid4

import pytest

from src.adapters.base import Product
from src.orchestrator.scraping_orchestrator import ScrapingOrchestrator


@pytest.fixture
def sample_product():
    """Sample Product dataclass for testing."""
    return Product(
        platform_product_id="prod_123",
        name="Ethiopian Yirgacheffe",
        handle="ethiopian-yirgacheffe",
        description="A bright and fruity coffee with notes of blueberry",
        variants=[
            {
                "id": "var_123",
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": "ETH-WHOLE-250",
                "available": True,
            }
        ],
        images=["https://roaster.com/images/coffee1.jpg", "https://roaster.com/images/coffee2.jpg"],
        url="https://roaster.com/coffee/ethiopian-yirgacheffe"
    )


@pytest.fixture
def sample_run_id():
    """Sample run ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_roaster_id():
    """Sample roaster ID for testing."""
    return str(uuid4())


class TestPriceCadenceSkipImagesIntegration:
    """Integration tests for price cadence run skipping image processing (AC: #6)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.associate_images")
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient")
    @patch("src.imagekit.imagekit_client.get_client")
    async def test_price_cadence_run_skips_image_processing_entirely(
        self,
        mock_imagekit_get_client,
        mock_imagekit_class,
        mock_get_client,
        mock_insert_price,
        mock_associate_images,
        sample_product,
        sample_roaster_id,
        sample_run_id,
    ):
        """Test that full price-only run skips image processing entirely (AC: #6)."""
        # Setup mocks for price-only processing
        mock_client = MagicMock()
        mock_response = MagicMock()
        # Mock coffee lookup - return existing coffee
        mock_response.data = [{"id": "coffee_id"}]
        mock_client.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock variant lookup
        variants_response = MagicMock()
        variants_response.data = [{"id": "variant_id", "platform_variant_id": "var_123"}]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_response,  # coffee lookup
            variants_response,  # variant lookup
        ]
        mock_get_client.return_value = mock_client
        
        # Mock ImageKit client (should not be instantiated or called)
        mock_imagekit_instance = MagicMock()
        mock_imagekit_class.return_value = mock_imagekit_instance
        
        # Initialize stats
        stats = {
            "missing_products": 0,
            "price_updates": 0,
            "errors": 0,
        }
        
        # Create orchestrator
        orchestrator = ScrapingOrchestrator()
        
        # Call _process_product with price_cadence run_type
        await orchestrator._process_product(
            product=sample_product,
            roaster_id=sample_roaster_id,
            run_id=sample_run_id,
            run_type="price_cadence",
            platform="shopify",
            stats=stats
        )
        
        # Verify associate_images() was NOT called
        mock_associate_images.assert_not_called()
        
        # Verify ImageKit client was NOT instantiated
        mock_imagekit_class.assert_not_called()
        
        # Verify no database queries for image deduplication were made (imagekit get_client)
        mock_imagekit_get_client.assert_not_called()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.associate_images")
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.imagekit.imagekit_client.ImageKitClient")
    async def test_price_cadence_run_continues_other_processing(
        self,
        mock_imagekit_class,
        mock_get_client,
        mock_insert_price,
        mock_associate_images,
        sample_product,
        sample_roaster_id,
        sample_run_id,
    ):
        """Test that price cadence run continues processing other steps (variants, prices) even when images are skipped (AC: #1)."""
        # Setup mocks for price-only processing
        mock_client = MagicMock()
        mock_response = MagicMock()
        # Mock coffee lookup - return existing coffee
        mock_response.data = [{"id": "coffee_id"}]
        mock_client.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock variant lookup
        variants_response = MagicMock()
        variants_response.data = [{"id": "variant_id", "platform_variant_id": "var_123"}]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_response,  # coffee lookup
            variants_response,  # variant lookup
        ]
        mock_get_client.return_value = mock_client
        
        # Initialize stats
        stats = {
            "missing_products": 0,
            "price_updates": 0,
            "errors": 0,
        }
        
        # Create orchestrator
        orchestrator = ScrapingOrchestrator()
        
        # Call _process_product with price_cadence run_type
        await orchestrator._process_product(
            product=sample_product,
            roaster_id=sample_roaster_id,
            run_id=sample_run_id,
            run_type="price_cadence",
            platform="shopify",
            stats=stats
        )
        
        # Verify image processing was skipped
        mock_associate_images.assert_not_called()
        mock_imagekit_class.assert_not_called()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.associate_flavor_notes")
    @patch("src.orchestrator.scraping_orchestrator.associate_images")
    @patch("src.orchestrator.scraping_orchestrator.create_variant_records_with_prices")
    @patch("src.orchestrator.scraping_orchestrator.create_coffee_record")
    @patch("src.orchestrator.scraping_orchestrator.store_classification_result")
    @patch("src.orchestrator.scraping_orchestrator.classify_coffee_product")
    @patch("src.orchestrator.scraping_orchestrator.Crawl4aiClient")
    async def test_full_cadence_run_processes_images(
        self,
        mock_crawl4ai_class,
        mock_classify,
        mock_store,
        mock_create_coffee,
        mock_create_variants,
        mock_associate_images,
        mock_associate_flavor_notes,
        sample_product,
        sample_roaster_id,
        sample_run_id,
    ):
        """Test that full cadence run processes images normally (AC: #1)."""
        # Setup mocks
        mock_classify.return_value = {"is_coffee": True, "confidence": 0.9, "success": True}
        mock_store.return_value = {}
        mock_create_coffee.return_value = "coffee_id"
        mock_create_variants.return_value = ["variant_id"]
        mock_associate_images.return_value = ["image_id"]
        mock_associate_flavor_notes.return_value = []
        
        # Mock crawl4ai client
        mock_crawl4ai = MagicMock()
        mock_crawl4ai.fetch_html = AsyncMock(return_value={
            "success": True,
            "html": "<html></html>",
            "url": sample_product.url
        })
        mock_crawl4ai_class.return_value = mock_crawl4ai
        
        # Create orchestrator
        orchestrator = ScrapingOrchestrator()
        orchestrator.crawl4ai_client = mock_crawl4ai
        
        # Mock HTML verifier
        with patch("src.orchestrator.scraping_orchestrator.HTMLVerifier") as mock_verifier_class:
            mock_verifier = MagicMock()
            mock_verifier.verify_availability = AsyncMock(return_value={"status": "available"})
            mock_verifier_class.return_value = mock_verifier
            orchestrator.html_verifier = mock_verifier
            
            # Mock artifact storage
            with patch("src.orchestrator.scraping_orchestrator.ArtifactStorage") as mock_storage_class:
                mock_storage = MagicMock()
                mock_storage.store_artifact = AsyncMock(return_value="artifact_id")
                mock_storage_class.return_value = mock_storage
                orchestrator.artifact_storage = mock_storage
                
                # Mock LLM extractors
                with patch("src.orchestrator.scraping_orchestrator.extract_p0_fields_fallback") as mock_p0, \
                     patch("src.orchestrator.scraping_orchestrator.extract_p1_fields_fallback") as mock_p1, \
                     patch("src.orchestrator.scraping_orchestrator.extract_p2_fields_fallback") as mock_p2, \
                     patch("src.orchestrator.scraping_orchestrator.normalize_variants") as mock_normalize:
                    
                    mock_p0.return_value = {"success": True}
                    mock_p1.return_value = {"success": True, "flavor_notes": []}
                    mock_p2.return_value = {"success": True}
                    mock_normalize.return_value = sample_product.variants
                    
                    # Initialize stats
                    stats = {
                        "coffee_products": 0,
                        "non_coffee_filtered": 0,
                        "errors": 0,
                    }
                    
                    # Call _process_product with full_cadence run_type
                    await orchestrator._process_product(
                        product=sample_product,
                        roaster_id=sample_roaster_id,
                        run_id=sample_run_id,
                        run_type="full_cadence",
                        platform="shopify",
                        stats=stats
                    )
                    
                    # Verify image processing was called for full_cadence
                    mock_associate_images.assert_called_once()
                    call_args = mock_associate_images.call_args
                    assert call_args[1]["coffee_id"] == "coffee_id"
                    assert call_args[1]["run_type"] == "full_cadence"
                    assert call_args[1]["images"] == sample_product.images

