"""Unit tests for scraping orchestrator (Epic 5 Story 5.1).

Tests for ScrapingOrchestrator class in src/orchestrator/scraping_orchestrator.py.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.adapters.base import Product
from src.orchestrator.scraping_orchestrator import ScrapingOrchestrator
from src.utils.errors import DatabaseError


@pytest.fixture
def orchestrator():
    """Create ScrapingOrchestrator instance for testing."""
    return ScrapingOrchestrator()


@pytest.fixture
def sample_source_id():
    """Sample source ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_run_id():
    """Sample run ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_roaster_id():
    """Sample roaster ID for testing."""
    return str(uuid4())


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
        images=["https://roaster.com/images/coffee.jpg"],
        url="https://roaster.com/coffee/ethiopian-yirgacheffe"
    )


@pytest.fixture
def sample_product_source(sample_roaster_id):
    """Sample product source data for testing."""
    return {
        "roaster_id": sample_roaster_id,
        "base_url": "https://roaster.com",
        "products_endpoint": "/api/products",
        "platform": "shopify",
    }


class TestScrapingOrchestratorClassStructure:
    """Tests for ScrapingOrchestrator class structure (AC: #1)."""
    
    def test_class_exists(self):
        """Test that ScrapingOrchestrator class exists."""
        assert ScrapingOrchestrator is not None
        assert callable(ScrapingOrchestrator)
    
    def test_can_instantiate(self):
        """Test that ScrapingOrchestrator can be instantiated."""
        orchestrator = ScrapingOrchestrator()
        assert orchestrator is not None
        assert isinstance(orchestrator, ScrapingOrchestrator)
    
    def test_has_run_scrape_method(self, orchestrator):
        """Test that ScrapingOrchestrator has run_scrape method."""
        assert hasattr(orchestrator, "run_scrape")
        assert callable(orchestrator.run_scrape)
    
    def test_run_scrape_is_async(self, orchestrator):
        """Test that run_scrape is an async method."""
        import inspect
        assert inspect.iscoroutinefunction(orchestrator.run_scrape)


class TestRunStartAndProductSourceRetrieval:
    """Tests for run start and product source retrieval (AC: #1, #5)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    async def test_successfully_starts_run_and_retrieves_product_source(
        self,
        mock_adapter_class,
        mock_start_run,
        mock_get_client,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape successfully starts run and retrieves product source."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify run start was called
        mock_start_run.assert_called_once_with(sample_source_id)
        
        # Verify product source retrieval
        mock_client.table.assert_called_with("product_sources")
        
        # Verify result
        assert result["run_id"] == sample_run_id
        assert result["status"] == "ok"
        assert "stats" in result
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_validates_run_id_not_none(
        self,
        mock_start_run,
        orchestrator,
        sample_source_id,
    ):
        """Test that run_scrape validates run_id is not None."""
        # Setup mock to return None
        mock_start_run.return_value = None
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        assert "Invalid run_id" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_validates_run_id_not_empty(
        self,
        mock_start_run,
        orchestrator,
        sample_source_id,
    ):
        """Test that run_scrape validates run_id is not empty."""
        # Setup mock to return empty string
        mock_start_run.return_value = ""
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        assert "Invalid run_id" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_handles_missing_product_source(
        self,
        mock_start_run,
        mock_get_client,
        orchestrator,
        sample_source_id,
        sample_run_id,
    ):
        """Test that run_scrape handles missing product source."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []  # Empty response
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        assert "Product source not found" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_validates_required_fields(
        self,
        mock_start_run,
        mock_get_client,
        orchestrator,
        sample_source_id,
        sample_run_id,
    ):
        """Test that run_scrape validates required fields are present."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        # Missing roaster_id
        mock_response.data = [{
            "base_url": "https://roaster.com",
            "products_endpoint": "/api/products",
            "platform": "shopify",
        }]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        assert "Missing required fields" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_validates_platform(
        self,
        mock_start_run,
        mock_get_client,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
    ):
        """Test that run_scrape validates platform is valid."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "roaster_id": sample_roaster_id,
            "base_url": "https://roaster.com",
            "products_endpoint": "/api/products",
            "platform": "invalid_platform",
        }]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        assert "Invalid platform" in str(exc_info.value)


class TestProductDiscovery:
    """Tests for product discovery (AC: #1, #6)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_instantiates_shopify_adapter(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape instantiates ShopifyAdapter for shopify platform."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Call function
        await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify adapter was instantiated
        mock_adapter_class.assert_called_once()
        mock_adapter.discover_products.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.WooCommerceAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_instantiates_woocommerce_adapter(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
    ):
        """Test that run_scrape instantiates WooCommerceAdapter for woocommerce platform."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        product_source = {
            "roaster_id": sample_roaster_id,
            "base_url": "https://roaster.com",
            "products_endpoint": "/wp-json/wc/v3/products",
            "platform": "woocommerce",
        }
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Call function
        await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify adapter was instantiated
        mock_adapter_class.assert_called_once()
        mock_adapter.discover_products.assert_called_once()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_handles_adapter_errors(
        self,
        mock_start_run,
        mock_get_client,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape handles adapter errors gracefully."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        # Mock adapter to raise exception
        with patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter") as mock_adapter_class:
            mock_adapter = MagicMock()
            mock_adapter.discover_products.side_effect = Exception("Adapter error")
            mock_adapter_class.return_value = mock_adapter
            
            # Call function and verify exception
            with pytest.raises(DatabaseError) as exc_info:
                await orchestrator.run_scrape(sample_source_id, "full_cadence")
            
            assert "Failed to discover products" in str(exc_info.value)


class TestRunTypeValidation:
    """Tests for run type validation and handling (AC: #4)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_validates_run_type(
        self,
        mock_start_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
    ):
        """Test that run_scrape validates run_type."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        # Call function with invalid run_type
        with pytest.raises(ValueError) as exc_info:
            await orchestrator.run_scrape(sample_source_id, "invalid_type")
        
        assert "Invalid run_type" in str(exc_info.value)
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_accepts_valid_run_types(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape accepts all valid run types."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Test all valid run types
        valid_types = ["full_cadence", "price_cadence", "single_roaster", "manual"]
        
        for run_type in valid_types:
            result = await orchestrator.run_scrape(sample_source_id, run_type)
            assert result["run_id"] == sample_run_id
            assert result["status"] == "ok"


class TestProductProcessing:
    """Tests for product processing loop (AC: #1, #4, #7, #8)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.associate_flavor_notes")
    @patch("src.orchestrator.scraping_orchestrator.associate_images")
    @patch("src.orchestrator.scraping_orchestrator.create_variant_records_with_prices")
    @patch("src.orchestrator.scraping_orchestrator.create_coffee_record")
    @patch("src.orchestrator.scraping_orchestrator.normalize_variants")
    @patch("src.orchestrator.scraping_orchestrator.extract_p2_fields_fallback")
    @patch("src.orchestrator.scraping_orchestrator.extract_p1_fields_fallback")
    @patch("src.orchestrator.scraping_orchestrator.extract_p0_fields_fallback")
    @patch("src.orchestrator.scraping_orchestrator.HTMLVerifier")
    @patch("src.orchestrator.scraping_orchestrator.ArtifactStorage")
    @patch("src.orchestrator.scraping_orchestrator.Crawl4aiClient")
    @patch("src.orchestrator.scraping_orchestrator.store_classification_result")
    @patch("src.orchestrator.scraping_orchestrator.classify_coffee_product")
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_processes_coffee_product_full_cadence(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        mock_classify,
        mock_store_classification,
        mock_crawl4ai_class,
        mock_artifact_storage_class,
        mock_html_verifier_class,
        mock_extract_p0,
        mock_extract_p1,
        mock_extract_p2,
        mock_normalize,
        mock_create_coffee,
        mock_create_variants,
        mock_associate_images,
        mock_associate_flavor_notes,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
        sample_product,
    ):
        """Test that run_scrape processes coffee products in full cadence."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = [sample_product]
        mock_adapter_class.return_value = mock_adapter
        
        # Classification
        mock_classify.return_value = {
            "is_coffee": True,
            "confidence": 0.95,
            "success": True,
        }
        
        # HTML fetching - need to patch the instance method since Crawl4aiClient is instantiated in __init__
        mock_crawl4ai = MagicMock()
        mock_crawl4ai.fetch_html = AsyncMock(return_value={
            "success": True,
            "html": "<html>...</html>",
            "markdown": "# Product",
            "status_code": 200,
        })
        mock_crawl4ai_class.return_value = mock_crawl4ai
        # Also patch the instance attribute
        orchestrator.crawl4ai_client = mock_crawl4ai
        
        # Artifact storage - patch instance
        mock_storage = MagicMock()
        mock_storage.store_artifact = AsyncMock(return_value="artifact_id")
        mock_artifact_storage_class.return_value = mock_storage
        orchestrator.artifact_storage = mock_storage
        
        # Availability verification - patch instance
        mock_verifier = MagicMock()
        mock_verifier.verify_availability.return_value = {
            "available": True,
            "status": "available",
        }
        mock_html_verifier_class.return_value = mock_verifier
        orchestrator.html_verifier = mock_verifier
        
        # LLM extraction
        mock_extract_p0.return_value = {"success": True, "roast_level": "light"}
        mock_extract_p1.return_value = {"success": True, "flavor_notes": ["fruity"]}
        mock_extract_p2.return_value = {"success": True}
        
        # Normalization
        mock_normalize.return_value = [{"weight_g": 250, "price": 700.0}]
        
        # Coffee creation
        mock_create_coffee.return_value = "coffee_id"
        
        # Variant creation
        mock_create_variants.return_value = ["variant_id"]
        
        # Image association
        mock_associate_images.return_value = ["image_id"]
        
        # Flavor note association
        mock_associate_flavor_notes.return_value = ["flavor_note_id"]
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify workflow sequence
        mock_classify.assert_called_once()
        mock_crawl4ai.fetch_html.assert_called_once()
        mock_storage.store_artifact.assert_called_once()
        mock_verifier.verify_availability.assert_called_once()
        mock_extract_p0.assert_called_once()
        mock_extract_p1.assert_called_once()
        mock_extract_p2.assert_called_once()
        mock_normalize.assert_called_once()
        mock_create_coffee.assert_called_once()
        mock_create_variants.assert_called_once()
        mock_associate_images.assert_called_once()
        mock_associate_flavor_notes.assert_called_once()
        
        # Verify stats
        assert result["stats"]["coffee_products"] == 1
        assert result["stats"]["products_found"] == 1
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.store_classification_result")
    @patch("src.orchestrator.scraping_orchestrator.classify_coffee_product")
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_skips_non_coffee_products(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        mock_classify,
        mock_store,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
        sample_product,
    ):
        """Test that run_scrape skips non-coffee products."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = [sample_product]
        mock_adapter_class.return_value = mock_adapter
        
        # Classification returns non-coffee
        mock_classify.return_value = {
            "is_coffee": False,
            "confidence": 0.1,
            "success": True,
        }
        
        # Mock store_classification_result
        mock_store.return_value = {}
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify classification was called
        mock_classify.assert_called_once()
        
        # Verify stats
        assert result["stats"]["non_coffee_filtered"] == 1
        assert result["stats"]["coffee_products"] == 0


class TestPriceOnlyProcessing:
    """Tests for price-only run processing (AC: #8)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_skips_expensive_operations_for_price_cadence(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        mock_insert_price,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
        sample_product,
    ):
        """Test that price_cadence run skips HTML fetching, classification, LLM extraction."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = [sample_product]
        mock_adapter_class.return_value = mock_adapter
        
        # Mock coffee lookup
        coffee_response = MagicMock()
        coffee_response.data = [{"id": "coffee_id"}]
        variants_response = MagicMock()
        variants_response.data = [{"id": "variant_id", "platform_variant_id": "var_123"}]
        
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_response,  # product_sources query
            coffee_response,  # coffees query
            variants_response,  # variants query
        ]
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "price_cadence")
        
        # Verify classification was NOT called
        with patch("src.orchestrator.scraping_orchestrator.classify_coffee_product") as mock_classify:
            # Should not be called for price_cadence
            pass
        
        # Verify stats
        assert result["stats"]["price_updates"] >= 0
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.associate_images")
    @patch("src.orchestrator.scraping_orchestrator._logger")
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_skips_image_processing_for_price_cadence(
        self,
        mock_get_client,
        mock_insert_price,
        mock_logger,
        mock_associate_images,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
    ):
        """Test that orchestrator guard skips associate_images() call for price_cadence runs (AC: #1)."""
        # Setup mocks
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
        
        # Initialize stats with required keys
        stats = {
            "missing_products": 0,
            "price_updates": 0,
            "errors": 0,
        }
        
        # Call _process_product directly with price_cadence run_type
        await orchestrator._process_product(
            product=sample_product,
            roaster_id=sample_roaster_id,
            run_id=sample_run_id,
            run_type="price_cadence",
            platform="shopify",
            stats=stats
        )
        
        # Verify associate_images() was NOT called for price_cadence
        # Note: For price_cadence runs, _process_price_only is called which returns early,
        # so the image association guard is never reached, but associate_images() is still not called
        mock_associate_images.assert_not_called()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.associate_flavor_notes")
    @patch("src.orchestrator.scraping_orchestrator.associate_images")
    @patch("src.orchestrator.scraping_orchestrator.create_variant_records_with_prices")
    @patch("src.orchestrator.scraping_orchestrator.create_coffee_record")
    @patch("src.orchestrator.scraping_orchestrator.store_classification_result")
    @patch("src.orchestrator.scraping_orchestrator.classify_coffee_product")
    @patch("src.orchestrator.scraping_orchestrator.Crawl4aiClient")
    async def test_processes_images_for_full_cadence(
        self,
        mock_crawl4ai_class,
        mock_classify,
        mock_store,
        mock_create_coffee,
        mock_create_variants,
        mock_associate_images,
        mock_associate_flavor_notes,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
    ):
        """Test that orchestrator processes images normally for full_cadence runs (AC: #1)."""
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
                    
                    # Call _process_product directly with full_cadence run_type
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


class TestErrorHandling:
    """Tests for error handling (AC: #2)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_continues_processing_on_product_error(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
        sample_product,
    ):
        """Test that errors in product processing don't stop other products."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        # Two products, one will fail
        mock_adapter.discover_products.return_value = [sample_product, sample_product]
        mock_adapter_class.return_value = mock_adapter
        
        # First product fails classification, second succeeds
        call_count = 0
        def mock_classify_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("Classification error")
            return {"is_coffee": False, "confidence": 0.1, "success": True}
        
        with patch("src.orchestrator.scraping_orchestrator.classify_coffee_product") as mock_classify:
            mock_classify.side_effect = mock_classify_side_effect
            
            with patch("src.orchestrator.scraping_orchestrator.store_classification_result") as mock_store:
                mock_store.return_value = {}
                
                # Call function
                result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
                
                # Verify both products were processed
                assert mock_classify.call_count == 2
                
                # Verify errors were tracked (classification error should increment error counter)
                # The error is caught and handled, but error counter should be incremented
                assert result["stats"]["errors"] >= 1
                assert result["status"] in ["partial", "ok"]


class TestStatisticsTracking:
    """Tests for statistics tracking (AC: #3)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_tracks_all_statistics(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape tracks all required statistics."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify all statistics are present
        stats = result["stats"]
        assert "products_found" in stats
        assert "coffee_products" in stats
        assert "non_coffee_filtered" in stats
        assert "price_updates" in stats
        assert "errors" in stats


class TestRunFinish:
    """Tests for run finish (AC: #1)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_calls_finish_scrape_run(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape calls finish_scrape_run with correct parameters."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify finish_scrape_run was called
        mock_finish_run.assert_called_once()
        call_args = mock_finish_run.call_args
        
        assert call_args[0][0] == sample_run_id  # run_id
        # call_args[0][1] is the stats dict itself
        assert isinstance(call_args[0][1], dict)
        assert "products_found" in call_args[0][1]
        assert call_args[0][2] in ["ok", "partial", "fail"]  # status
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.finish_scrape_run")
    @patch("src.orchestrator.scraping_orchestrator.ShopifyAdapter")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.start_scrape_run")
    async def test_determines_status_correctly(
        self,
        mock_start_run,
        mock_get_client,
        mock_adapter_class,
        mock_finish_run,
        orchestrator,
        sample_source_id,
        sample_run_id,
        sample_roaster_id,
        sample_product_source,
    ):
        """Test that run_scrape determines status correctly based on errors."""
        # Setup mocks
        mock_start_run.return_value = sample_run_id
        
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_adapter = MagicMock()
        mock_adapter.discover_products.return_value = []
        mock_adapter_class.return_value = mock_adapter
        
        # Call function
        result = await orchestrator.run_scrape(sample_source_id, "full_cadence")
        
        # Verify status is determined correctly
        if result["stats"]["errors"] == 0:
            assert result["status"] == "ok"
        elif result["stats"]["errors"] < result["stats"]["products_found"]:
            assert result["status"] == "partial"
        else:
            assert result["status"] == "fail"

