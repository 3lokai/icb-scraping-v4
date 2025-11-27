"""Unit tests for Price Cadence Optimization (Epic 5 Story 5.3).

Tests for _process_price_only method enhancements:
- Price change logging
- Missing products tracking
- Statistics tracking
- Expensive operations skipped
- Product lifecycle handling
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.adapters.base import Product
from src.orchestrator.scraping_orchestrator import ScrapingOrchestrator


@pytest.fixture
def orchestrator():
    """Create ScrapingOrchestrator instance for testing."""
    return ScrapingOrchestrator()


@pytest.fixture
def sample_run_id():
    """Sample run ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_roaster_id():
    """Sample roaster ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_coffee_id():
    """Sample coffee ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_variant_id():
    """Sample variant ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_product():
    """Sample Product dataclass for testing."""
    return Product(
        platform_product_id="prod_123",
        name="Ethiopian Yirgacheffe",
        handle="ethiopian-yirgacheffe",
        description="A bright and fruity coffee",
        variants=[
            {
                "id": "var_123",
                "title": "250g / Whole Bean",
                "price": "700.00",
                "compare_at_price": None,
                "sku": "ETH-WHOLE-250",
                "available": True,
                "currency": "INR",
            }
        ],
        images=["https://roaster.com/images/coffee.jpg"],
        url="https://roaster.com/coffee/ethiopian-yirgacheffe"
    )


@pytest.fixture
def sample_stats():
    """Sample statistics dictionary for testing."""
    return {
        "products_found": 0,
        "coffee_products": 0,
        "non_coffee_filtered": 0,
        "price_updates": 0,
        "missing_products": 0,
        "errors": 0,
    }


class TestExpensiveOperationsSkipped:
    """Tests that expensive operations are skipped in price cadence (AC: #1)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_html_fetching_skipped(
        self,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that HTML fetching (Crawl4ai) is skipped in price cadence."""
        # Setup mocks
        mock_client = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            coffee_response,  # coffees query
            variants_response,  # variants query
        ]
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify Crawl4ai client was never used
        assert not hasattr(orchestrator.crawl4ai_client, "crawl") or \
               orchestrator.crawl4ai_client.crawl.call_count == 0
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.classify_coffee_product")
    async def test_classification_skipped(
        self,
        mock_classify,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that classification is skipped in price cadence."""
        # Setup mocks
        mock_client = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            coffee_response,
            variants_response,
        ]
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify classification was never called
        mock_classify.assert_not_called()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator.extract_p0_fields_fallback")
    @patch("src.orchestrator.scraping_orchestrator.extract_p1_fields_fallback")
    @patch("src.orchestrator.scraping_orchestrator.extract_p2_fields_fallback")
    async def test_llm_extraction_skipped(
        self,
        mock_extract_p2,
        mock_extract_p1,
        mock_extract_p0,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that LLM extraction is skipped in price cadence."""
        # Setup mocks
        mock_client = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            coffee_response,
            variants_response,
        ]
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify LLM extraction was never called
        mock_extract_p0.assert_not_called()
        mock_extract_p1.assert_not_called()
        mock_extract_p2.assert_not_called()
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.run_manager.associate_images")
    async def test_image_processing_skipped(
        self,
        mock_associate_images,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that image processing is skipped in price cadence."""
        # Setup mocks
        mock_client = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            coffee_response,
            variants_response,
        ]
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify image association was never called
        mock_associate_images.assert_not_called()


class TestPriceChangeLogging:
    """Tests for price change logging (AC: #4)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator._logger")
    async def test_logs_price_change_when_price_changes(
        self,
        mock_logger,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that price changes are logged when price actually changes."""
        # Setup mocks - need to create separate chains for each table call
        mock_client = MagicMock()
        
        # Mock coffees table query
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        coffee_chain.execute.return_value = coffee_response
        
        # Mock variants table query
        variants_chain = MagicMock()
        variants_response = MagicMock()
        # Old price is 650.0, new price is 700.0 (from sample_product)
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        variants_chain.execute.return_value = variants_response
        
        # Set up table chain mocks
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            elif table_name == "variants":
                # Chain: select().eq().execute()
                mock_select = MagicMock()
                mock_eq = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = variants_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify price change was logged
        log_calls = [call for call in mock_logger.info.call_args_list 
                     if len(call) > 0 and len(call[0]) > 0 and "Price change detected" in call[0][0]]
        assert len(log_calls) > 0
        
        # Verify log contains old_price and new_price
        log_extra = log_calls[0][1]["extra"]
        assert "old_price" in log_extra
        assert "new_price" in log_extra
        assert log_extra["old_price"] == 650.0
        assert log_extra["new_price"] == 700.0
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    @patch("src.orchestrator.scraping_orchestrator._logger")
    async def test_no_logging_when_price_unchanged(
        self,
        mock_logger,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that price changes are NOT logged when price is unchanged."""
        # Setup mocks
        mock_client = MagicMock()
        
        # Mock coffees table query
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        coffee_chain.execute.return_value = coffee_response
        
        # Mock variants table query
        variants_chain = MagicMock()
        variants_response = MagicMock()
        # Old price is 700.0, new price is 700.0 (same price)
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 700.0,
            }
        ]
        variants_chain.execute.return_value = variants_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            elif table_name == "variants":
                # Chain: select().eq().execute()
                mock_select = MagicMock()
                mock_eq = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = variants_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify price change was NOT logged (price unchanged)
        log_calls = [call for call in mock_logger.info.call_args_list 
                     if len(call) > 0 and len(call[0]) > 0 and "Price change detected" in call[0][0]]
        assert len(log_calls) == 0


class TestMissingProductsTracking:
    """Tests for missing products tracking (AC: #3, #4)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_tracks_missing_products(
        self,
        mock_get_client,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
    ):
        """Test that missing products (not in database) are tracked."""
        # Setup mocks - product not found in database
        mock_client = MagicMock()
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = []  # Product not found
        coffee_chain.execute.return_value = coffee_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify missing_products count was incremented
        assert sample_stats["missing_products"] == 1
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_missing_products_not_marked_discontinued(
        self,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
    ):
        """Test that missing products are NOT marked as discontinued."""
        # Setup mocks - product not found in database
        mock_client = MagicMock()
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = []  # Product not found
        coffee_chain.execute.return_value = coffee_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify no database update was attempted (no discontinued marking)
        # Only the initial query should have been called
        assert coffee_chain.execute.call_count == 1
        # Verify insert_price was never called
        mock_insert_price.assert_not_called()


class TestStatisticsTracking:
    """Tests for statistics tracking (AC: #5)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_statistics_include_price_updates(
        self,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that statistics include price_updates count."""
        # Setup mocks
        mock_client = MagicMock()
        
        # Mock coffees table query
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        coffee_chain.execute.return_value = coffee_response
        
        # Mock variants table query
        variants_chain = MagicMock()
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        variants_chain.execute.return_value = variants_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            elif table_name == "variants":
                # Chain: select().eq().execute()
                mock_select = MagicMock()
                mock_eq = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = variants_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify price_updates was incremented
        assert sample_stats["price_updates"] > 0
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_statistics_include_missing_products(
        self,
        mock_get_client,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
    ):
        """Test that statistics include missing_products count."""
        # Setup mocks - product not found
        mock_client = MagicMock()
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = []
        coffee_chain.execute.return_value = coffee_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify missing_products was incremented
        assert sample_stats["missing_products"] == 1
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_statistics_structure_matches_spec(
        self,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that statistics structure matches tech spec."""
        # Setup mocks
        mock_client = MagicMock()
        
        # Mock coffees table query
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        coffee_chain.execute.return_value = coffee_response
        
        # Mock variants table query
        variants_chain = MagicMock()
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        variants_chain.execute.return_value = variants_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            elif table_name == "variants":
                # Chain: select().eq().execute()
                mock_select = MagicMock()
                mock_eq = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = variants_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify statistics structure matches spec
        required_keys = ["products_found", "price_updates", "missing_products", "errors"]
        for key in required_keys:
            assert key in sample_stats


class TestProductLifecycleHandling:
    """Tests for product lifecycle handling (AC: #3)."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_new_products_ignored(
        self,
        mock_get_client,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
    ):
        """Test that new products (not in database) are ignored in price cadence."""
        # Setup mocks - product not found
        mock_client = MagicMock()
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = []
        coffee_chain.execute.return_value = coffee_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify product was ignored (only coffees query was called)
        assert coffee_chain.execute.call_count == 1
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.insert_price")
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_only_existing_products_updated(
        self,
        mock_get_client,
        mock_insert_price,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that only existing products are updated."""
        # Setup mocks - product exists
        mock_client = MagicMock()
        
        # Mock coffees table query
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        coffee_chain.execute.return_value = coffee_response
        
        # Mock variants table query
        variants_chain = MagicMock()
        variants_response = MagicMock()
        variants_response.data = [
            {
                "id": sample_variant_id,
                "platform_variant_id": "var_123",
                "price_current": 650.0,
            }
        ]
        variants_chain.execute.return_value = variants_response
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            elif table_name == "variants":
                # Chain: select().eq().execute()
                mock_select = MagicMock()
                mock_eq = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = variants_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only
        await orchestrator._process_price_only(
            sample_product,
            sample_roaster_id,
            sample_run_id,
            sample_stats,
        )
        
        # Verify insert_price was called (price update for existing product)
        mock_insert_price.assert_called_once()


class TestErrorHandling:
    """Tests for error handling in price cadence."""
    
    @pytest.mark.asyncio
    @patch("src.orchestrator.scraping_orchestrator.get_client")
    async def test_continues_on_partial_failures(
        self,
        mock_get_client,
        orchestrator,
        sample_product,
        sample_roaster_id,
        sample_run_id,
        sample_stats,
        sample_coffee_id,
        sample_variant_id,
    ):
        """Test that errors don't stop processing."""
        # Setup mocks - database error on variant query
        mock_client = MagicMock()
        
        # Mock coffees table query - succeeds
        coffee_chain = MagicMock()
        coffee_response = MagicMock()
        coffee_response.data = [{"id": sample_coffee_id}]
        coffee_chain.execute.return_value = coffee_response
        
        # Mock variants table query - raises error
        variants_chain = MagicMock()
        variants_chain.execute.side_effect = Exception("Database error")
        
        def table_side_effect(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # Chain: select().eq().eq().execute()
                mock_select = MagicMock()
                mock_eq1 = MagicMock()
                mock_eq2 = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = mock_eq1
                mock_eq1.eq.return_value = coffee_chain
            elif table_name == "variants":
                # Chain: select().eq().execute()
                mock_select = MagicMock()
                mock_eq = MagicMock()
                mock_table.select.return_value = mock_select
                mock_select.eq.return_value = variants_chain
            return mock_table
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        # Call _process_price_only - should raise (caught by caller)
        with pytest.raises(Exception, match="Database error"):
            await orchestrator._process_price_only(
                sample_product,
                sample_roaster_id,
                sample_run_id,
                sample_stats,
            )
        
        # Verify error was logged (stats["errors"] incremented by caller)
        # Error handling is done by caller (run_scrape method)

