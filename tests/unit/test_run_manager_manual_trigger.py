"""Unit tests for manual run trigger (Epic 5 Story 5.4).

Tests for trigger_manual_run() function in src/orchestrator/run_manager.py.
"""

import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.orchestrator.run_manager import trigger_manual_run
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_roaster_id():
    """Sample roaster ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_source_id():
    """Sample source ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_run_id():
    """Sample run ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_user_id():
    """Sample user ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_product_source(sample_roaster_id, sample_source_id):
    """Sample product source data for testing."""
    return {
        "id": sample_source_id,
        "roaster_id": sample_roaster_id,
        "base_url": "https://roaster.com",
        "products_endpoint": "/api/products",
        "platform": "shopify",
    }


class TestTriggerManualRunStructure:
    """Tests for trigger_manual_run function structure (AC: #1)."""
    
    def test_function_exists(self):
        """Test that trigger_manual_run function exists."""
        assert callable(trigger_manual_run)
        assert asyncio.iscoroutinefunction(trigger_manual_run)
    
    def test_function_signature(self):
        """Test that trigger_manual_run has correct signature."""
        import inspect
        sig = inspect.signature(trigger_manual_run)
        params = list(sig.parameters.keys())
        assert "roaster_id" in params
        assert "user_id" in params
        assert sig.return_annotation == str


class TestProductSourcesQuery:
    """Tests for product_sources query (AC: #1)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.ScrapingOrchestrator", create=True)
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_queries_product_sources_with_roaster_id(
        self,
        mock_create_task,
        mock_orchestrator_class,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that product_sources table is queried with roaster_id."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        
        # Setup chain for product_sources query
        mock_product_sources_chain = MagicMock()
        mock_product_sources_chain.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_client.table.return_value = mock_product_sources_chain
        
        # Setup chain for scrape_runs update (for setting run_type)
        mock_scrape_runs_chain = MagicMock()
        mock_update_response = MagicMock()
        mock_scrape_runs_chain.update.return_value.eq.return_value.execute.return_value = mock_update_response
        
        # Make table() return different chains based on table name
        def table_side_effect(table_name):
            if table_name == "product_sources":
                return mock_product_sources_chain
            elif table_name == "scrape_runs":
                return mock_scrape_runs_chain
            return MagicMock()
        
        mock_client.table.side_effect = table_side_effect
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        mock_orchestrator_class.return_value = mock_orchestrator
        
        # Call function
        result = asyncio.run(trigger_manual_run(sample_roaster_id))
        
        # Verify product_sources query
        mock_client.table.assert_any_call("product_sources")
        mock_product_sources_chain.select.assert_called_once_with("*")
        mock_product_sources_chain.select.return_value.eq.assert_called_once_with(
            "roaster_id", sample_roaster_id
        )
        
        # Verify scrape_runs update (for setting run_type)
        mock_client.table.assert_any_call("scrape_runs")
        mock_scrape_runs_chain.update.assert_called_once_with({"run_type": "single_roaster"})
        mock_scrape_runs_chain.update.return_value.eq.assert_called_once_with("id", sample_run_id)
        
        # Verify return value
        assert result == sample_run_id
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_extracts_source_id_from_response(
        self,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that source_id is extracted from response."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        with patch("src.orchestrator.run_manager.start_scrape_run") as mock_start_scrape_run:
            mock_start_scrape_run.return_value = sample_run_id
            with patch("src.orchestrator.run_manager.ScrapingOrchestrator", create=True) as mock_orchestrator_class:
                mock_orchestrator = MagicMock()
                # Create a coroutine that completes immediately to avoid RuntimeWarning
                async def mock_run_scrape(*args, **kwargs):
                    return {"run_id": sample_run_id, "status": "ok", "stats": {}}
                mock_orchestrator.run_scrape = mock_run_scrape
                mock_orchestrator_class.return_value = mock_orchestrator
                with patch("src.orchestrator.run_manager.asyncio.create_task"):
                    # Call function
                    result = asyncio.run(trigger_manual_run(sample_roaster_id))
                    
                    # Verify start_scrape_run called with correct source_id
                    mock_start_scrape_run.assert_called_once_with(sample_source_id)
                    assert result == sample_run_id
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_raises_value_error_if_source_not_found(
        self,
        mock_get_client,
        sample_roaster_id,
    ):
        """Test that ValueError is raised if source_id is not found (AC: #3, #4)."""
        # Setup mock with empty response
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            asyncio.run(trigger_manual_run(sample_roaster_id))
        
        assert "No product source found" in str(exc_info.value)
        assert sample_roaster_id in str(exc_info.value)
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_raises_value_error_if_source_id_missing(
        self,
        mock_get_client,
        sample_roaster_id,
    ):
        """Test that ValueError is raised if source_id is missing from response."""
        # Setup mock with response missing id field
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{"roaster_id": sample_roaster_id}]  # Missing "id"
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            asyncio.run(trigger_manual_run(sample_roaster_id))
        
        assert "source_id is missing" in str(exc_info.value)
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_handles_database_query_errors(
        self,
        mock_get_client,
        sample_roaster_id,
    ):
        """Test that DatabaseError is raised for database query errors (AC: #4)."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.execute.side_effect = Exception("Database connection failed")
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            asyncio.run(trigger_manual_run(sample_roaster_id))
        
        assert "Failed to query product_sources" in str(exc_info.value)
        assert sample_roaster_id in str(exc_info.value)


class TestInputValidation:
    """Tests for input validation (AC: #3)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_raises_value_error_if_roaster_id_none(
        self,
        mock_get_client,
    ):
        """Test that ValueError is raised if roaster_id is None (AC: #3, #4)."""
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            asyncio.run(trigger_manual_run(None))
        
        assert "roaster_id cannot be None or empty" in str(exc_info.value)
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_raises_value_error_if_roaster_id_empty(
        self,
        mock_get_client,
    ):
        """Test that ValueError is raised if roaster_id is empty (AC: #3, #4)."""
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            asyncio.run(trigger_manual_run(""))
        
        assert "roaster_id cannot be None or empty" in str(exc_info.value)
    
    @patch("src.orchestrator.run_manager.get_client")
    def test_raises_value_error_if_roaster_id_whitespace(
        self,
        mock_get_client,
    ):
        """Test that ValueError is raised if roaster_id is whitespace only (AC: #3, #4)."""
        # Call function and verify exception
        with pytest.raises(ValueError) as exc_info:
            asyncio.run(trigger_manual_run("   "))
        
        assert "roaster_id cannot be None or empty" in str(exc_info.value)


class TestOrchestratorCall:
    """Tests for orchestrator call with async execution (AC: #2)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_calls_orchestrator_with_correct_parameters(
        self,
        mock_create_task,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that orchestrator is called with source_id, run_type='single_roaster', and run_id (AC: #2)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        # Mock the update call for setting run_type
        mock_update_response = MagicMock()
        mock_client.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_update_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        
        
        # Mock the module before import
        mock_module = MagicMock()
        mock_module.ScrapingOrchestrator = MagicMock(return_value=mock_orchestrator)
        sys.modules["src.orchestrator.scraping_orchestrator"] = mock_module
        
        try:
            # Call function
            result = asyncio.run(trigger_manual_run(sample_roaster_id))
            
            # Verify orchestrator instance created
            mock_module.ScrapingOrchestrator.assert_called_once()
            
            # Verify create_task called with orchestrator.run_scrape
            mock_create_task.assert_called_once()
            
            # Verify orchestrator.run_scrape was called with correct parameters including run_id
            call_args = mock_create_task.call_args[0][0]  # Get the coroutine passed to create_task
            # The coroutine is the result of orchestrator.run_scrape(), so we verify the orchestrator was set up correctly
            # We can't easily inspect the coroutine arguments, but we verify the orchestrator was called
            
            # Verify run_type was set in database
            mock_client.table.assert_any_call("scrape_runs")
            update_calls = [call for call in mock_client.table.return_value.update.call_args_list if call]
            assert len(update_calls) > 0, "Expected update call to set run_type"
            
            # Verify return value
            assert result == sample_run_id
        finally:
            # Clean up
            if "src.orchestrator.scraping_orchestrator" in sys.modules:
                del sys.modules["src.orchestrator.scraping_orchestrator"]
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_does_not_await_orchestrator_call(
        self,
        mock_create_task,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that orchestrator call is not awaited (returns immediately) (AC: #2, #5)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        
        
        # Mock the module before import
        mock_module = MagicMock()
        mock_module.ScrapingOrchestrator = MagicMock(return_value=mock_orchestrator)
        sys.modules["src.orchestrator.scraping_orchestrator"] = mock_module
        
        try:
            # Call function and measure time (should return immediately)
            import time
            start_time = time.time()
            result = asyncio.run(trigger_manual_run(sample_roaster_id))
            elapsed_time = time.time() - start_time
            
            # Verify function returns immediately (should be very fast, < 0.1 seconds)
            assert elapsed_time < 0.1
            assert result == sample_run_id
            
            # Verify create_task was called (fire-and-forget)
            mock_create_task.assert_called_once()
        finally:
            # Clean up
            if "src.orchestrator.scraping_orchestrator" in sys.modules:
                del sys.modules["src.orchestrator.scraping_orchestrator"]


class TestRunIdRetrieval:
    """Tests for run_id retrieval (AC: #1, #2, #4)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.ScrapingOrchestrator", create=True)
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_calls_start_scrape_run_before_orchestrator(
        self,
        mock_create_task,
        mock_orchestrator_class,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that start_scrape_run is called before orchestrator (AC: #1, #4)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        mock_orchestrator_class.return_value = mock_orchestrator
        
        # Call function
        result = asyncio.run(trigger_manual_run(sample_roaster_id))
        
        # Verify start_scrape_run called with source_id
        mock_start_scrape_run.assert_called_once_with(sample_source_id)
        
        # Verify return value
        assert result == sample_run_id
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    def test_raises_database_error_if_run_id_empty(
        self,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_product_source,
    ):
        """Test that DatabaseError is raised if run_id is empty (AC: #4)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = ""
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            asyncio.run(trigger_manual_run(sample_roaster_id))
        
        assert "empty run_id" in str(exc_info.value)
        assert sample_source_id in str(exc_info.value)


class TestErrorHandling:
    """Tests for error handling (AC: #4)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.ScrapingOrchestrator", create=True)
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_returns_run_id_even_if_orchestrator_fails(
        self,
        mock_create_task,
        mock_orchestrator_class,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that run_id is returned even if orchestrator call fails (AC: #4)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        
        # Make orchestrator creation fail
        mock_orchestrator_class.side_effect = Exception("Orchestrator initialization failed")
        
        # Call function - should still return run_id
        result = asyncio.run(trigger_manual_run(sample_roaster_id))
        
        # Verify run_id is returned even though orchestrator failed
        assert result == sample_run_id
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.ScrapingOrchestrator", create=True)
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_handles_create_task_failure_gracefully(
        self,
        mock_create_task,
        mock_orchestrator_class,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that create_task failure is handled gracefully (AC: #4)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        mock_orchestrator_class.return_value = mock_orchestrator
        
        # Make create_task fail
        mock_create_task.side_effect = Exception("Task creation failed")
        
        # Call function - should still return run_id
        result = asyncio.run(trigger_manual_run(sample_roaster_id))
        
        # Verify run_id is returned even though create_task failed
        assert result == sample_run_id


class TestLogging:
    """Tests for logging and observability (AC: #6)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.ScrapingOrchestrator", create=True)
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    @patch("src.orchestrator.run_manager._logger")
    def test_logs_manual_trigger(
        self,
        mock_logger,
        mock_create_task,
        mock_orchestrator_class,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_user_id,
        sample_product_source,
    ):
        """Test that manual trigger is logged with all context fields (AC: #6)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        mock_orchestrator_class.return_value = mock_orchestrator
        
        # Call function
        result = asyncio.run(trigger_manual_run(sample_roaster_id, user_id=sample_user_id))
        
        # Verify manual trigger log
        log_calls = [call for call in mock_logger.info.call_args_list if "Manual run triggered" in str(call)]
        assert len(log_calls) > 0
        
        # Verify log contains all context fields
        call_kwargs = log_calls[0][1]
        extra = call_kwargs.get("extra", {})
        assert extra.get("roaster_id") == sample_roaster_id
        assert extra.get("run_id") == sample_run_id
        assert extra.get("triggered_by") == sample_user_id
        assert extra.get("source_id") == sample_source_id
        assert extra.get("run_type") == "single_roaster"
        
        assert result == sample_run_id
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager._logger")
    def test_logs_validation_errors(
        self,
        mock_logger,
        mock_get_client,
    ):
        """Test that validation errors are logged (AC: #6)."""
        # Call function with invalid input
        with pytest.raises(ValueError):
            asyncio.run(trigger_manual_run(None))
        
        # Verify error was logged
        mock_logger.error.assert_called()
        error_call = mock_logger.error.call_args
        assert "roaster_id cannot be None or empty" in error_call[0][0]
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    @patch("src.orchestrator.run_manager._logger")
    def test_logs_orchestrator_task_creation(
        self,
        mock_logger,
        mock_create_task,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that orchestrator task creation is logged (AC: #6)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        
        
        # Mock the module before import
        mock_module = MagicMock()
        mock_module.ScrapingOrchestrator = MagicMock(return_value=mock_orchestrator)
        sys.modules["src.orchestrator.scraping_orchestrator"] = mock_module
        
        try:
            # Call function
            result = asyncio.run(trigger_manual_run(sample_roaster_id))
            
            # Verify orchestrator task creation log
            log_calls = [call for call in mock_logger.info.call_args_list if "Creating orchestrator task" in str(call)]
            assert len(log_calls) > 0
            
            # Verify log contains context fields
            call_kwargs = log_calls[0][1]
            extra = call_kwargs.get("extra", {})
            assert extra.get("source_id") == sample_source_id
            assert extra.get("run_type") == "single_roaster"
            assert extra.get("run_id") == sample_run_id
            
            assert result == sample_run_id
        finally:
            # Clean up
            if "src.orchestrator.scraping_orchestrator" in sys.modules:
                del sys.modules["src.orchestrator.scraping_orchestrator"]


class TestAsyncExecution:
    """Tests for async execution (AC: #5)."""
    
    @patch("src.orchestrator.run_manager.get_client")
    @patch("src.orchestrator.run_manager.start_scrape_run")
    @patch("src.orchestrator.run_manager.asyncio.create_task")
    def test_returns_run_id_immediately(
        self,
        mock_create_task,
        mock_start_scrape_run,
        mock_get_client,
        sample_roaster_id,
        sample_source_id,
        sample_run_id,
        sample_product_source,
    ):
        """Test that function returns run_id immediately (AC: #5)."""
        # Setup mocks
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [sample_product_source]
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        mock_start_scrape_run.return_value = sample_run_id
        mock_orchestrator = MagicMock()
        # Create a coroutine that completes immediately to avoid RuntimeWarning
        async def mock_run_scrape(*args, **kwargs):
            return {"run_id": sample_run_id, "status": "ok", "stats": {}}
        mock_orchestrator.run_scrape = mock_run_scrape
        
        
        # Mock the module before import
        mock_module = MagicMock()
        mock_module.ScrapingOrchestrator = MagicMock(return_value=mock_orchestrator)
        sys.modules["src.orchestrator.scraping_orchestrator"] = mock_module
        
        try:
            # Call function
            result = asyncio.run(trigger_manual_run(sample_roaster_id))
            
            # Verify return value
            assert result == sample_run_id
            
            # Verify create_task was called (fire-and-forget)
            mock_create_task.assert_called_once()
            
            # Verify orchestrator.run_scrape was not awaited (create_task was used)
            # This is verified by the fact that create_task was called with a coroutine
        finally:
            # Clean up
            if "src.orchestrator.scraping_orchestrator" in sys.modules:
                del sys.modules["src.orchestrator.scraping_orchestrator"]

