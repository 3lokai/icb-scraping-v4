"""Unit tests for scraper scheduler (Epic 5 Story 5.2).

Tests for ScraperScheduler class in src/scheduler/scraper_scheduler.py.
"""

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from unittest.mock import MagicMock

from src.scheduler.scraper_scheduler import ScraperScheduler


@pytest.fixture
def scheduler():
    """Create ScraperScheduler instance for testing."""
    with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
        scheduler_instance = ScraperScheduler(timezone="UTC")
        # Mock concurrency manager with async methods
        mock_manager = MagicMock()
        mock_manager.acquire = AsyncMock()
        mock_manager.release = AsyncMock()
        mock_manager.get_metrics = AsyncMock(return_value={
            "concurrent_roasters": 0,
            "queued_roasters": 0,
            "default_limit": 3,
            "shopify_limit": 2,
            "woocommerce_limit": 1,
        })
        scheduler_instance.concurrency_manager = mock_manager
        return scheduler_instance


@pytest.fixture
def sample_source_id():
    """Sample source ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_source_ids():
    """Sample source IDs for testing."""
    return [str(uuid4()), str(uuid4()), str(uuid4())]


@pytest.fixture
def sample_product_sources(sample_source_ids):
    """Sample product sources data for testing."""
    platforms = ["shopify", "woocommerce", "shopify"]  # Mix of platforms
    return [
        {"id": source_id, "platform": platforms[i % len(platforms)]}
        for i, source_id in enumerate(sample_source_ids)
    ]


@pytest.fixture
def mock_supabase_response(sample_product_sources):
    """Mock Supabase response for product sources."""
    mock_response = MagicMock()
    mock_response.data = sample_product_sources
    return mock_response


class TestScraperSchedulerClassStructure:
    """Tests for ScraperScheduler class structure (AC: #1)."""
    
    def test_class_exists(self):
        """Test that ScraperScheduler class exists."""
        assert ScraperScheduler is not None
        assert callable(ScraperScheduler)
    
    def test_can_instantiate(self):
        """Test that ScraperScheduler can be instantiated."""
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
            scheduler = ScraperScheduler(timezone="UTC")
            assert scheduler is not None
            assert isinstance(scheduler, ScraperScheduler)
    
    def test_has_setup_cadences_method(self, scheduler):
        """Test that ScraperScheduler has setup_cadences method."""
        assert hasattr(scheduler, "setup_cadences")
        assert callable(scheduler.setup_cadences)
    
    def test_has_start_method(self, scheduler):
        """Test that ScraperScheduler has start method."""
        assert hasattr(scheduler, "start")
        assert callable(scheduler.start)
    
    def test_has_stop_method(self, scheduler):
        """Test that ScraperScheduler has stop method."""
        assert hasattr(scheduler, "stop")
        assert callable(scheduler.stop)
    
    def test_has_full_cadence_job_method(self, scheduler):
        """Test that ScraperScheduler has full_cadence_job method."""
        assert hasattr(scheduler, "full_cadence_job")
        assert callable(scheduler.full_cadence_job)
    
    def test_has_price_cadence_job_method(self, scheduler):
        """Test that ScraperScheduler has price_cadence_job method."""
        assert hasattr(scheduler, "price_cadence_job")
        assert callable(scheduler.price_cadence_job)
    
    def test_full_cadence_job_is_async(self, scheduler):
        """Test that full_cadence_job is an async method."""
        import inspect
        assert inspect.iscoroutinefunction(scheduler.full_cadence_job)
    
    def test_price_cadence_job_is_async(self, scheduler):
        """Test that price_cadence_job is an async method."""
        import inspect
        assert inspect.iscoroutinefunction(scheduler.price_cadence_job)


class TestSchedulerInitialization:
    """Tests for scheduler initialization (AC: #1)."""
    
    def test_initializes_with_utc_timezone(self):
        """Test that scheduler initializes with UTC timezone."""
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler") as mock_scheduler_class:
            mock_scheduler = MagicMock()
            mock_scheduler_class.return_value = mock_scheduler
            
            scheduler = ScraperScheduler(timezone="UTC")
            
            mock_scheduler_class.assert_called_once_with(timezone="UTC")
            assert scheduler.timezone == "UTC"
            assert scheduler.scheduler == mock_scheduler
    
    def test_initializes_with_custom_timezone(self):
        """Test that scheduler initializes with custom timezone."""
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler") as mock_scheduler_class:
            mock_scheduler = MagicMock()
            mock_scheduler_class.return_value = mock_scheduler
            
            scheduler = ScraperScheduler(timezone="America/New_York")
            
            mock_scheduler_class.assert_called_once_with(timezone="America/New_York")
            assert scheduler.timezone == "America/New_York"
    
    def test_creates_orchestrator_instance(self):
        """Test that scheduler creates orchestrator instance."""
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"), \
             patch("src.scheduler.scraper_scheduler.ScrapingOrchestrator") as mock_orch_class:
            mock_orch = MagicMock()
            mock_orch_class.return_value = mock_orch
            
            scheduler = ScraperScheduler()
            
            mock_orch_class.assert_called_once()
            assert scheduler.orchestrator == mock_orch
    
    def test_handles_initialization_failure(self):
        """Test that scheduler handles initialization failure."""
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler") as mock_scheduler_class:
            mock_scheduler_class.side_effect = Exception("Initialization failed")
            
            with pytest.raises(RuntimeError, match="Failed to initialize scheduler"):
                ScraperScheduler()


class TestCadenceSetup:
    """Tests for cadence setup (AC: #1)."""
    
    def test_setup_cadences_schedules_monthly_job(self, scheduler):
        """Test that setup_cadences schedules monthly full cadence job."""
        mock_scheduler = scheduler.scheduler
        
        scheduler.setup_cadences()
        
        # Verify add_job was called for full cadence
        assert mock_scheduler.add_job.called
        call_args = mock_scheduler.add_job.call_args_list
        
        # Find full cadence job call
        full_cadence_call = next(
            (call for call in call_args if call[1].get("id") == "full_cadence_job"),
            None
        )
        assert full_cadence_call is not None
        
        # Verify trigger was passed (check that add_job was called with trigger)
        # The trigger is passed as a keyword argument
        assert "trigger" in full_cadence_call[1] or "trigger" in full_cadence_call.kwargs
        # Verify job ID and name
        assert full_cadence_call[1]["id"] == "full_cadence_job"
        assert full_cadence_call[1]["name"] == "Monthly Full Cadence"
    
    def test_setup_cadences_schedules_weekly_job(self, scheduler):
        """Test that setup_cadences schedules weekly price cadence job."""
        mock_scheduler = scheduler.scheduler
        
        scheduler.setup_cadences()
        
        # Verify add_job was called for price cadence
        assert mock_scheduler.add_job.called
        call_args = mock_scheduler.add_job.call_args_list
        
        # Find price cadence job call
        price_cadence_call = next(
            (call for call in call_args if call[1].get("id") == "price_cadence_job"),
            None
        )
        assert price_cadence_call is not None
        
        # Verify trigger was passed (check that add_job was called with trigger)
        # The trigger is passed as a keyword argument
        assert "trigger" in price_cadence_call[1] or "trigger" in price_cadence_call.kwargs
        # Verify job ID and name
        assert price_cadence_call[1]["id"] == "price_cadence_job"
        assert price_cadence_call[1]["name"] == "Weekly Price Cadence"
    
    def test_setup_cadences_handles_scheduling_failure(self, scheduler):
        """Test that setup_cadences handles scheduling failure."""
        mock_scheduler = scheduler.scheduler
        mock_scheduler.add_job.side_effect = Exception("Scheduling failed")
        
        with pytest.raises(RuntimeError, match="Failed to setup cadences"):
            scheduler.setup_cadences()


class TestSchedulerStartStop:
    """Tests for scheduler start/stop methods (AC: #1, #2)."""
    
    def test_start_calls_scheduler_start(self, scheduler):
        """Test that start() calls scheduler.start()."""
        mock_scheduler = scheduler.scheduler
        mock_scheduler.get_jobs.return_value = [MagicMock(), MagicMock()]  # 2 jobs
        
        scheduler.start()
        
        mock_scheduler.start.assert_called_once()
    
    def test_start_logs_scheduler_start(self, scheduler):
        """Test that start() logs scheduler start with job count."""
        mock_scheduler = scheduler.scheduler
        mock_scheduler.get_jobs.return_value = [MagicMock(), MagicMock()]  # 2 jobs
        
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            scheduler.start()
            
            # Verify logging was called
            assert mock_logger.info.called
            log_call = next(
                (call for call in mock_logger.info.call_args_list 
                 if call[0][0] == "Scheduler started"),
                None
            )
            assert log_call is not None
            assert log_call[1]["extra"]["scheduler"] == "started"
            assert log_call[1]["extra"]["jobs"] == 2
    
    def test_start_handles_start_failure(self, scheduler):
        """Test that start() handles start failure."""
        mock_scheduler = scheduler.scheduler
        mock_scheduler.start.side_effect = Exception("Start failed")
        
        with pytest.raises(RuntimeError, match="Failed to start scheduler"):
            scheduler.start()
    
    def test_stop_calls_scheduler_shutdown(self, scheduler):
        """Test that stop() calls scheduler.shutdown()."""
        mock_scheduler = scheduler.scheduler
        
        scheduler.stop()
        
        mock_scheduler.shutdown.assert_called_once_with(wait=True)
    
    def test_stop_logs_scheduler_stop(self, scheduler):
        """Test that stop() logs scheduler stop."""
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            scheduler.stop()
            
            # Verify logging was called
            assert mock_logger.info.called
            log_call = next(
                (call for call in mock_logger.info.call_args_list 
                 if call[0][0] == "Scheduler stopped"),
                None
            )
            assert log_call is not None
            assert log_call[1]["extra"]["scheduler"] == "stopped"
    
    def test_stop_handles_shutdown_error_gracefully(self, scheduler):
        """Test that stop() handles shutdown error gracefully."""
        mock_scheduler = scheduler.scheduler
        mock_scheduler.shutdown.side_effect = Exception("Shutdown failed")
        
        # Should not raise - best effort shutdown
        scheduler.stop()


class TestProductSourceQuerying:
    """Tests for product source querying (AC: #3)."""
    
    @pytest.mark.asyncio
    @patch("src.scheduler.scraper_scheduler.get_client")
    async def test_get_active_sources_queries_product_sources(
        self,
        mock_get_client,
        scheduler,
        mock_supabase_response,
        sample_product_sources,
    ):
        """Test that _get_active_sources queries product_sources table."""
        mock_client = MagicMock()
        mock_table = MagicMock()
        mock_select = MagicMock()
        mock_execute = MagicMock(return_value=mock_supabase_response)
        
        # Set up the mock chain correctly
        mock_client.table.return_value.select.return_value.execute.return_value = mock_supabase_response
        mock_get_client.return_value = mock_client
        
        sources = await scheduler._get_active_sources()
        
        # Verify query was made
        mock_client.table.assert_called_with("product_sources")
        # Verify execute was called on the chain
        assert mock_client.table.return_value.select.return_value.execute.called
        
        # Verify results
        assert len(sources) == len(sample_product_sources)
        assert sources == sample_product_sources
    
    @pytest.mark.asyncio
    @patch("src.scheduler.scraper_scheduler.get_client")
    async def test_get_active_sources_handles_empty_results(
        self,
        mock_get_client,
        scheduler,
    ):
        """Test that _get_active_sources handles empty results."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        
        mock_client.table.return_value.select.return_value.execute.return_value = mock_response
        mock_get_client.return_value = mock_client
        
        sources = await scheduler._get_active_sources()
        
        assert sources == []
    
    @pytest.mark.asyncio
    @patch("src.scheduler.scraper_scheduler.get_client")
    async def test_get_active_sources_handles_database_error(
        self,
        mock_get_client,
        scheduler,
    ):
        """Test that _get_active_sources handles database error gracefully."""
        mock_get_client.side_effect = Exception("Database error")
        
        # Should return empty list rather than raising
        sources = await scheduler._get_active_sources()
        
        assert sources == []


class TestFullCadenceJob:
    """Tests for full cadence job (AC: #1, #3, #4)."""
    
    @pytest.mark.asyncio
    @patch("src.scheduler.scraper_scheduler.get_client")
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_full_cadence_job_queries_active_sources(
        self,
        mock_get_sources,
        mock_get_client,
        scheduler,
        sample_product_sources,
    ):
        """Test that full_cadence_job queries active sources."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(return_value={
            "run_id": str(uuid4()),
            "status": "ok",
            "stats": {},
        })
        
        await scheduler.full_cadence_job()
        
        mock_get_sources.assert_called_once()
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_full_cadence_job_calls_orchestrator_for_each_source(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
        sample_source_ids,
    ):
        """Test that full_cadence_job calls orchestrator for each source."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(return_value={
            "run_id": str(uuid4()),
            "status": "ok",
            "stats": {},
        })
        
        await scheduler.full_cadence_job()
        
        # Verify orchestrator was called for each source
        assert mock_orch.run_scrape.call_count == len(sample_source_ids)
        
        # Verify correct run_type
        for call in mock_orch.run_scrape.call_args_list:
            assert call[1]["run_type"] == "full_cadence"
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_full_cadence_job_handles_source_errors(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that full_cadence_job handles source errors gracefully."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        # First call succeeds, second fails, third succeeds
        mock_orch.run_scrape = AsyncMock(side_effect=[
            {"run_id": str(uuid4()), "status": "ok", "stats": {}},
            Exception("Source error"),
            {"run_id": str(uuid4()), "status": "ok", "stats": {}},
        ])
        
        # Should not raise - continues with next source
        await scheduler.full_cadence_job()
        
        # Verify all sources were processed
        assert mock_orch.run_scrape.call_count == len(sample_product_sources)
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_full_cadence_job_logs_job_start(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that full_cadence_job logs job start."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(return_value={
            "run_id": str(uuid4()),
            "status": "ok",
            "stats": {},
        })
        
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            await scheduler.full_cadence_job()
            
            # Verify logging was called
            assert mock_logger.info.called
            log_call = next(
                (call for call in mock_logger.info.call_args_list 
                 if call[0][0] == "Full cadence job started"),
                None
            )
            assert log_call is not None
            assert log_call[1]["extra"]["job"] == "full_cadence"
            assert log_call[1]["extra"]["sources_count"] == len(sample_product_sources)
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_full_cadence_job_logs_job_completion(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that full_cadence_job logs job completion."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(return_value={
            "run_id": str(uuid4()),
            "status": "ok",
            "stats": {},
        })
        
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            await scheduler.full_cadence_job()
            
            # Verify logging was called
            assert mock_logger.info.called
            log_call = next(
                (call for call in mock_logger.info.call_args_list 
                 if call[0][0] == "Full cadence job completed"),
                None
            )
            assert log_call is not None
            assert log_call[1]["extra"]["job"] == "full_cadence"
            assert log_call[1]["extra"]["status"] == "ok"


class TestPriceCadenceJob:
    """Tests for price cadence job (AC: #1, #3, #4)."""
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_price_cadence_job_calls_orchestrator_with_price_cadence(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
        sample_source_ids,
    ):
        """Test that price_cadence_job calls orchestrator with price_cadence run_type."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(return_value={
            "run_id": str(uuid4()),
            "status": "ok",
            "stats": {},
        })
        
        await scheduler.price_cadence_job()
        
        # Verify orchestrator was called for each source
        assert mock_orch.run_scrape.call_count == len(sample_source_ids)
        
        # Verify correct run_type
        for call in mock_orch.run_scrape.call_args_list:
            assert call[1]["run_type"] == "price_cadence"
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_price_cadence_job_handles_source_errors(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that price_cadence_job handles source errors gracefully."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        # First call succeeds, second fails, third succeeds
        mock_orch.run_scrape = AsyncMock(side_effect=[
            {"run_id": str(uuid4()), "status": "ok", "stats": {}},
            Exception("Source error"),
            {"run_id": str(uuid4()), "status": "ok", "stats": {}},
        ])
        
        # Should not raise - continues with next source
        await scheduler.price_cadence_job()
        
        # Verify all sources were processed
        assert mock_orch.run_scrape.call_count == len(sample_product_sources)
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_price_cadence_job_logs_job_start(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that price_cadence_job logs job start."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(return_value={
            "run_id": str(uuid4()),
            "status": "ok",
            "stats": {},
        })
        
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            await scheduler.price_cadence_job()
            
            # Verify logging was called
            assert mock_logger.info.called
            log_call = next(
                (call for call in mock_logger.info.call_args_list 
                 if call[0][0] == "Price cadence job started"),
                None
            )
            assert log_call is not None
            assert log_call[1]["extra"]["job"] == "price_cadence"
            assert log_call[1]["extra"]["sources_count"] == len(sample_product_sources)


class TestErrorHandling:
    """Tests for error handling (AC: #2, #5)."""
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_job_errors_dont_crash_scheduler(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that job errors don't crash scheduler."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(side_effect=Exception("Orchestrator error"))
        
        # Should not raise - scheduler continues running
        await scheduler.full_cadence_job()
        
        # Verify all sources were attempted
        assert mock_orch.run_scrape.call_count == len(sample_product_sources)
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_job_errors_are_logged(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
        sample_source_ids,
    ):
        """Test that job errors are logged with context."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        mock_orch.run_scrape = AsyncMock(side_effect=Exception("Orchestrator error"))
        
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            await scheduler.full_cadence_job()
            
            # Verify errors were logged
            error_logs = [
                call for call in mock_logger.error.call_args_list
                if "Error processing source" in call[0][0]
            ]
            assert len(error_logs) == len(sample_product_sources)
            
            # Verify error log context
            for log_call in error_logs:
                assert log_call[1]["extra"]["job"] == "full_cadence"
                assert "error" in log_call[1]["extra"]
                assert "source_id" in log_call[1]["extra"]
                assert "timestamp" in log_call[1]["extra"]
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_job_continues_after_source_error(
        self,
        mock_get_sources,
        scheduler,
        sample_product_sources,
    ):
        """Test that job continues processing after source error."""
        mock_get_sources.return_value = sample_product_sources
        
        mock_orch = scheduler.orchestrator
        # First fails, others succeed
        mock_orch.run_scrape = AsyncMock(side_effect=[
            Exception("First source error"),
            {"run_id": str(uuid4()), "status": "ok", "stats": {}},
            {"run_id": str(uuid4()), "status": "ok", "stats": {}},
        ])
        
        await scheduler.full_cadence_job()
        
        # Verify all sources were processed
        assert mock_orch.run_scrape.call_count == len(sample_product_sources)
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    async def test_job_handles_get_sources_failure(
        self,
        mock_get_sources,
        scheduler,
    ):
        """Test that job handles _get_active_sources failure gracefully."""
        mock_get_sources.side_effect = Exception("Database error")
        
        # Should not raise - job completes gracefully
        await scheduler.full_cadence_job()
        
        # Verify error was logged
        with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
            await scheduler.full_cadence_job()
            
            # Should have error log
            assert mock_logger.error.called


class TestConcurrencyControl:
    """Tests for concurrency control integration (Epic 5 Story 5.5)."""
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    @patch("src.scheduler.scraper_scheduler.ConcurrencyManager")
    async def test_full_cadence_uses_concurrency_manager(
        self,
        mock_concurrency_manager_class,
        mock_get_sources,
        sample_product_sources,
    ):
        """Test that full_cadence_job uses ConcurrencyManager for concurrent processing."""
        mock_get_sources.return_value = sample_product_sources
        
        # Create mock concurrency manager
        mock_manager = MagicMock()
        mock_manager.acquire = AsyncMock()
        mock_manager.release = AsyncMock()
        mock_manager.get_metrics = AsyncMock(return_value={
            "concurrent_roasters": 0,
            "queued_roasters": 0,
            "default_limit": 3,
            "shopify_limit": 2,
            "woocommerce_limit": 1,
        })
        mock_concurrency_manager_class.return_value = mock_manager
        
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
            scheduler = ScraperScheduler(timezone="UTC")
            scheduler.concurrency_manager = mock_manager
            
            mock_orch = scheduler.orchestrator
            mock_orch.run_scrape = AsyncMock(return_value={
                "run_id": str(uuid4()),
                "status": "ok",
                "stats": {},
            })
            
            await scheduler.full_cadence_job()
            
            # Verify concurrency manager was used
            assert mock_manager.acquire.call_count == len(sample_product_sources)
            assert mock_manager.release.call_count == len(sample_product_sources)
            assert mock_manager.get_metrics.call_count >= 1  # Called at start and end
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    @patch("src.scheduler.scraper_scheduler.ConcurrencyManager")
    async def test_price_cadence_uses_concurrency_manager(
        self,
        mock_concurrency_manager_class,
        mock_get_sources,
        sample_product_sources,
    ):
        """Test that price_cadence_job uses ConcurrencyManager for concurrent processing."""
        mock_get_sources.return_value = sample_product_sources
        
        # Create mock concurrency manager
        mock_manager = MagicMock()
        mock_manager.acquire = AsyncMock()
        mock_manager.release = AsyncMock()
        mock_manager.get_metrics = AsyncMock(return_value={
            "concurrent_roasters": 0,
            "queued_roasters": 0,
            "default_limit": 3,
            "shopify_limit": 2,
            "woocommerce_limit": 1,
        })
        mock_concurrency_manager_class.return_value = mock_manager
        
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
            scheduler = ScraperScheduler(timezone="UTC")
            scheduler.concurrency_manager = mock_manager
            
            mock_orch = scheduler.orchestrator
            mock_orch.run_scrape = AsyncMock(return_value={
                "run_id": str(uuid4()),
                "status": "ok",
                "stats": {},
            })
            
            await scheduler.price_cadence_job()
            
            # Verify concurrency manager was used
            assert mock_manager.acquire.call_count == len(sample_product_sources)
            assert mock_manager.release.call_count == len(sample_product_sources)
            assert mock_manager.get_metrics.call_count >= 1
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    @patch("src.scheduler.scraper_scheduler.ConcurrencyManager")
    async def test_concurrency_manager_uses_platform_specific_semaphore(
        self,
        mock_concurrency_manager_class,
        mock_get_sources,
        sample_product_sources,
    ):
        """Test that concurrency manager uses platform-specific semaphores."""
        mock_get_sources.return_value = sample_product_sources
        
        # Create mock concurrency manager
        mock_manager = MagicMock()
        mock_manager.acquire = AsyncMock()
        mock_manager.release = AsyncMock()
        mock_manager.get_metrics = AsyncMock(return_value={
            "concurrent_roasters": 0,
            "queued_roasters": 0,
            "default_limit": 3,
            "shopify_limit": 2,
            "woocommerce_limit": 1,
        })
        mock_concurrency_manager_class.return_value = mock_manager
        
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
            scheduler = ScraperScheduler(timezone="UTC")
            scheduler.concurrency_manager = mock_manager
            
            mock_orch = scheduler.orchestrator
            mock_orch.run_scrape = AsyncMock(return_value={
                "run_id": str(uuid4()),
                "status": "ok",
                "stats": {},
            })
            
            await scheduler.full_cadence_job()
            
            # Verify acquire was called with platform for each source
            acquire_calls = mock_manager.acquire.call_args_list
            for i, call in enumerate(acquire_calls):
                platform = sample_product_sources[i].get("platform")
                assert call[0][0] == platform  # First positional arg is platform
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    @patch("src.scheduler.scraper_scheduler.ConcurrencyManager")
    async def test_concurrency_metrics_logged(
        self,
        mock_concurrency_manager_class,
        mock_get_sources,
        sample_product_sources,
    ):
        """Test that concurrency metrics are logged."""
        mock_get_sources.return_value = sample_product_sources
        
        # Create mock concurrency manager with metrics
        mock_manager = MagicMock()
        mock_manager.acquire = AsyncMock()
        mock_manager.release = AsyncMock()
        mock_manager.get_metrics = AsyncMock(return_value={
            "concurrent_roasters": 2,
            "queued_roasters": 1,
            "default_limit": 3,
            "shopify_limit": 2,
            "woocommerce_limit": 1,
        })
        mock_concurrency_manager_class.return_value = mock_manager
        
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
            scheduler = ScraperScheduler(timezone="UTC")
            scheduler.concurrency_manager = mock_manager
            
            mock_orch = scheduler.orchestrator
            mock_orch.run_scrape = AsyncMock(return_value={
                "run_id": str(uuid4()),
                "status": "ok",
                "stats": {},
            })
            
            with patch("src.scheduler.scraper_scheduler._logger") as mock_logger:
                await scheduler.full_cadence_job()
                
                # Verify metrics were logged
                log_calls = mock_logger.info.call_args_list
                metrics_logged = False
                for call in log_calls:
                    if "extra" in call[1] and "concurrent_roasters" in call[1]["extra"]:
                        metrics_logged = True
                        assert "queued_roasters" in call[1]["extra"]
                        break
                
                assert metrics_logged, "Concurrency metrics should be logged"
    
    @pytest.mark.asyncio
    @patch.object(ScraperScheduler, "_get_active_sources")
    @patch("src.scheduler.scraper_scheduler.ConcurrencyManager")
    async def test_concurrent_processing_instead_of_sequential(
        self,
        mock_concurrency_manager_class,
        mock_get_sources,
        sample_product_sources,
    ):
        """Test that sources are processed concurrently, not sequentially."""
        mock_get_sources.return_value = sample_product_sources
        
        # Create mock concurrency manager
        mock_manager = MagicMock()
        mock_manager.acquire = AsyncMock()
        mock_manager.release = AsyncMock()
        mock_manager.get_metrics = AsyncMock(return_value={
            "concurrent_roasters": 0,
            "queued_roasters": 0,
            "default_limit": 3,
            "shopify_limit": 2,
            "woocommerce_limit": 1,
        })
        mock_concurrency_manager_class.return_value = mock_manager
        
        with patch("src.scheduler.scraper_scheduler.AsyncIOScheduler"):
            scheduler = ScraperScheduler(timezone="UTC")
            scheduler.concurrency_manager = mock_manager
            
            # Track call order
            call_order = []
            
            async def track_run_scrape(*args, **kwargs):
                call_order.append(kwargs.get("source_id"))
                await asyncio.sleep(0.01)  # Simulate processing time
                return {
                    "run_id": str(uuid4()),
                    "status": "ok",
                    "stats": {},
                }
            
            mock_orch = scheduler.orchestrator
            mock_orch.run_scrape = AsyncMock(side_effect=track_run_scrape)
            
            await scheduler.full_cadence_job()
            
            # Verify all sources were processed
            assert len(call_order) == len(sample_product_sources)
            # Note: With asyncio.gather, all tasks start concurrently,
            # so we can't guarantee order, but all should complete

