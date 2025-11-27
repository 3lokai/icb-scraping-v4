"""APScheduler integration for ICB Scraping System v4.

This module provides the ScraperScheduler class that schedules and executes
scraping cadences automatically using APScheduler. It supports:
- Monthly full cadence runs (1st of month at 2 AM)
- Weekly price cadence runs (Monday at 3 AM)

The scheduler queries active product sources and triggers orchestrator runs
for each source with the appropriate run_type.
"""

import asyncio
from datetime import UTC, datetime
from typing import Dict, List, Optional, Tuple

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.database.supabase_client import get_client
from src.orchestrator.concurrency_manager import ConcurrencyManager
from src.orchestrator.scraping_orchestrator import ScrapingOrchestrator
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


class ScraperScheduler:
    """Scheduler for automatic scraping cadences.
    
    Uses APScheduler to schedule and execute scraping jobs on a regular cadence.
    Supports monthly full cadence runs and weekly price cadence runs.
    
    Example:
        >>> scheduler = ScraperScheduler()
        >>> scheduler.setup_cadences()
        >>> scheduler.start()
        >>> # Scheduler runs in background
        >>> # ... later ...
        >>> scheduler.stop()
    """
    
    def __init__(self, timezone: str = "UTC"):
        """Initialize the scheduler.
        
        Args:
            timezone: Timezone for scheduler (default: UTC). Use UTC for
                consistency across deployments.
                
        Raises:
            RuntimeError: If scheduler initialization fails.
        """
        try:
            # Initialize AsyncIOScheduler with timezone
            self.scheduler = AsyncIOScheduler(timezone=timezone)
            self.timezone = timezone
            self.orchestrator = ScrapingOrchestrator()
            self.concurrency_manager = ConcurrencyManager()
            
            # Log scheduler initialization
            _logger.info(
                "Scheduler initialized",
                extra={
                    "scheduler": "initialized",
                    "timezone": timezone,
                }
            )
        except Exception as e:
            error_msg = f"Failed to initialize scheduler: {str(e)}"
            _logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def setup_cadences(self) -> None:
        """Set up cadence jobs with cron triggers.
        
        Schedules:
        - Monthly Full Cadence: 1st of month at 2 AM
        - Weekly Price Cadence: Monday at 3 AM
        
        Raises:
            RuntimeError: If job scheduling fails.
        """
        try:
            # Monthly Full Cadence: 1st of month at 2 AM
            monthly_trigger = CronTrigger(day=1, hour=2, minute=0)
            self.scheduler.add_job(
                self.full_cadence_job,
                trigger=monthly_trigger,
                id="full_cadence_job",
                name="Monthly Full Cadence",
                replace_existing=True,
            )
            
            _logger.info(
                "Monthly full cadence job scheduled",
                extra={
                    "job": "full_cadence_job",
                    "trigger": "CronTrigger(day=1, hour=2, minute=0)",
                    "scheduled": True,
                }
            )
            
            # Weekly Price Cadence: Monday at 3 AM
            weekly_trigger = CronTrigger(day_of_week="mon", hour=3, minute=0)
            self.scheduler.add_job(
                self.price_cadence_job,
                trigger=weekly_trigger,
                id="price_cadence_job",
                name="Weekly Price Cadence",
                replace_existing=True,
            )
            
            _logger.info(
                "Weekly price cadence job scheduled",
                extra={
                    "job": "price_cadence_job",
                    "trigger": "CronTrigger(day_of_week='mon', hour=3, minute=0)",
                    "scheduled": True,
                }
            )
        except Exception as e:
            error_msg = f"Failed to setup cadences: {str(e)}"
            _logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def start(self) -> None:
        """Start the scheduler.
        
        Starts the scheduler and begins executing scheduled jobs.
        Scheduler runs continuously (daemon process).
        
        Raises:
            RuntimeError: If scheduler start fails.
        """
        try:
            job_count = len(self.scheduler.get_jobs())
            self.scheduler.start()
            
            _logger.info(
                "Scheduler started",
                extra={
                    "scheduler": "started",
                    "jobs": job_count,
                }
            )
        except Exception as e:
            error_msg = f"Failed to start scheduler: {str(e)}"
            _logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def stop(self) -> None:
        """Stop the scheduler gracefully.
        
        Shuts down the scheduler and stops all scheduled jobs.
        Waits for running jobs to complete before shutting down.
        """
        try:
            self.scheduler.shutdown(wait=True)
            
            _logger.info(
                "Scheduler stopped",
                extra={
                    "scheduler": "stopped",
                }
            )
        except Exception as e:
            error_msg = f"Error stopping scheduler: {str(e)}"
            _logger.error(error_msg, exc_info=True)
            # Don't raise - scheduler stop should be best-effort
    
    async def full_cadence_job(self) -> None:
        """Execute monthly full cadence job.
        
        Queries all active product sources and triggers full cadence runs
        for each source. Handles errors gracefully - continues with next
        source if one fails.
        """
        job_name = "full_cadence"
        started_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        
        try:
            # Query active product sources
            active_sources = await self._get_active_sources()
            sources_count = len(active_sources)
            
            # Log initial concurrency metrics
            initial_metrics = await self.concurrency_manager.get_metrics()
            _logger.info(
                "Full cadence job started",
                extra={
                    "job": job_name,
                    "started_at": started_at,
                    "sources_count": sources_count,
                    **initial_metrics,
                }
            )
            
            # Process sources concurrently with concurrency control
            async def process_source(source: Dict) -> Tuple[bool, Optional[str]]:
                """Process a single source with concurrency control.
                
                Returns:
                    Tuple of (success: bool, source_id: Optional[str])
                """
                source_id = source.get("id")
                platform = source.get("platform")
                
                if not source_id:
                    _logger.warning(
                        "Source missing id, skipping",
                        extra={
                            "job": job_name,
                            "source": source,
                        }
                    )
                    return (False, None)
                
                try:
                    # Acquire semaphore for this platform
                    await self.concurrency_manager.acquire(platform)
                    
                    try:
                        # Log concurrency metrics periodically
                        metrics = await self.concurrency_manager.get_metrics()
                        _logger.debug(
                            "Processing source with concurrency control",
                            extra={
                                "source_id": source_id,
                                "platform": platform,
                                "job": job_name,
                                **metrics,
                            }
                        )
                        
                        # Call orchestrator for full cadence
                        _logger.info(
                            "Triggering full cadence for source",
                            extra={
                                "source_id": source_id,
                                "platform": platform,
                                "run_type": "full_cadence",
                                "job": job_name,
                            }
                        )
                        
                        result = await self.orchestrator.run_scrape(
                            source_id=source_id,
                            run_type="full_cadence"
                        )
                        
                        # Log result
                        _logger.info(
                            "Full cadence completed for source",
                            extra={
                                "source_id": source_id,
                                "platform": platform,
                                "run_id": result.get("run_id"),
                                "status": result.get("status"),
                                "job": job_name,
                            }
                        )
                        
                        return (True, source_id)
                        
                    finally:
                        # Always release semaphore
                        await self.concurrency_manager.release(platform)
                        
                except Exception as e:
                    _logger.error(
                        "Error processing source in full cadence job",
                        extra={
                            "job": job_name,
                            "error": str(e),
                            "source_id": source_id,
                            "platform": platform,
                            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                        },
                        exc_info=True,
                    )
                    return (False, source_id)
            
            # Process all sources concurrently
            results = await asyncio.gather(*[process_source(source) for source in active_sources], return_exceptions=True)
            
            # Count successes and errors
            success_count = 0
            error_count = 0
            for result in results:
                if isinstance(result, Exception):
                    error_count += 1
                elif isinstance(result, tuple):
                    success, _ = result
                    if success:
                        success_count += 1
                    else:
                        error_count += 1
                else:
                    error_count += 1
            
            # Log final concurrency metrics
            final_metrics = await self.concurrency_manager.get_metrics()
            _logger.info(
                "Full cadence job processing completed",
                extra={
                    "job": job_name,
                    "sources_count": sources_count,
                    "success_count": success_count,
                    "error_count": error_count,
                    **final_metrics,
                }
            )
            
            completed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            status = "ok" if error_count == 0 else "partial" if success_count > 0 else "fail"
            
            _logger.info(
                "Full cadence job completed",
                extra={
                    "job": job_name,
                    "completed_at": completed_at,
                    "status": status,
                    "sources_count": sources_count,
                    "success_count": success_count,
                    "error_count": error_count,
                }
            )
            
        except Exception as e:
            completed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            _logger.error(
                "Full cadence job failed",
                extra={
                    "job": job_name,
                    "completed_at": completed_at,
                    "status": "fail",
                    "error": str(e),
                    "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                },
                exc_info=True,
            )
            # Don't raise - scheduler should continue running
    
    async def price_cadence_job(self) -> None:
        """Execute weekly price cadence job.
        
        Queries all active product sources and triggers price cadence runs
        for each source. Handles errors gracefully - continues with next
        source if one fails.
        """
        job_name = "price_cadence"
        started_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        
        try:
            # Query active product sources
            active_sources = await self._get_active_sources()
            sources_count = len(active_sources)
            
            # Log initial concurrency metrics
            initial_metrics = await self.concurrency_manager.get_metrics()
            _logger.info(
                "Price cadence job started",
                extra={
                    "job": job_name,
                    "started_at": started_at,
                    "sources_count": sources_count,
                    **initial_metrics,
                }
            )
            
            # Process sources concurrently with concurrency control
            async def process_source(source: Dict) -> Tuple[bool, Optional[str]]:
                """Process a single source with concurrency control.
                
                Returns:
                    Tuple of (success: bool, source_id: Optional[str])
                """
                source_id = source.get("id")
                platform = source.get("platform")
                
                if not source_id:
                    _logger.warning(
                        "Source missing id, skipping",
                        extra={
                            "job": job_name,
                            "source": source,
                        }
                    )
                    return (False, None)
                
                try:
                    # Acquire semaphore for this platform
                    await self.concurrency_manager.acquire(platform)
                    
                    try:
                        # Log concurrency metrics periodically
                        metrics = await self.concurrency_manager.get_metrics()
                        _logger.debug(
                            "Processing source with concurrency control",
                            extra={
                                "source_id": source_id,
                                "platform": platform,
                                "job": job_name,
                                **metrics,
                            }
                        )
                        
                        # Call orchestrator for price cadence
                        _logger.info(
                            "Triggering price cadence for source",
                            extra={
                                "source_id": source_id,
                                "platform": platform,
                                "run_type": "price_cadence",
                                "job": job_name,
                            }
                        )
                        
                        result = await self.orchestrator.run_scrape(
                            source_id=source_id,
                            run_type="price_cadence"
                        )
                        
                        # Log result
                        _logger.info(
                            "Price cadence completed for source",
                            extra={
                                "source_id": source_id,
                                "platform": platform,
                                "run_id": result.get("run_id"),
                                "status": result.get("status"),
                                "job": job_name,
                            }
                        )
                        
                        return (True, source_id)
                        
                    finally:
                        # Always release semaphore
                        await self.concurrency_manager.release(platform)
                        
                except Exception as e:
                    _logger.error(
                        "Error processing source in price cadence job",
                        extra={
                            "job": job_name,
                            "error": str(e),
                            "source_id": source_id,
                            "platform": platform,
                            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                        },
                        exc_info=True,
                    )
                    return (False, source_id)
            
            # Process all sources concurrently
            results = await asyncio.gather(*[process_source(source) for source in active_sources], return_exceptions=True)
            
            # Count successes and errors
            success_count = 0
            error_count = 0
            for result in results:
                if isinstance(result, Exception):
                    error_count += 1
                elif isinstance(result, tuple):
                    success, _ = result
                    if success:
                        success_count += 1
                    else:
                        error_count += 1
                else:
                    error_count += 1
            
            # Log final concurrency metrics
            final_metrics = await self.concurrency_manager.get_metrics()
            _logger.info(
                "Price cadence job processing completed",
                extra={
                    "job": job_name,
                    "sources_count": sources_count,
                    "success_count": success_count,
                    "error_count": error_count,
                    **final_metrics,
                }
            )
            
            completed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            status = "ok" if error_count == 0 else "partial" if success_count > 0 else "fail"
            
            _logger.info(
                "Price cadence job completed",
                extra={
                    "job": job_name,
                    "completed_at": completed_at,
                    "status": status,
                    "sources_count": sources_count,
                    "success_count": success_count,
                    "error_count": error_count,
                }
            )
            
        except Exception as e:
            completed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            _logger.error(
                "Price cadence job failed",
                extra={
                    "job": job_name,
                    "completed_at": completed_at,
                    "status": "fail",
                    "error": str(e),
                    "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                },
                exc_info=True,
            )
            # Don't raise - scheduler should continue running
    
    async def _get_active_sources(self) -> List[Dict]:
        """Get active product sources from database.
        
        Queries product_sources table for active sources. Currently queries
        all sources since is_active field doesn't exist on product_sources table.
        In the future, this should filter by is_active = true or join with
        roasters table to check roaster.is_active.
        
        Returns:
            List of active product source dictionaries with at least 'id' field.
            
        Raises:
            DatabaseError: If database query fails.
        """
        try:
            supabase = get_client()
            
            # Query all product sources with platform information
            # Note: Story mentions is_active field, but schema doesn't have it.
            # For now, query all sources. In future, add filter:
            # .eq("is_active", True) or join with roasters to check roaster.is_active
            response = (
                supabase.table("product_sources")
                .select("id, platform")
                .execute()
            )
            
            sources = response.data if response.data else []
            
            _logger.info(
                "Active sources retrieved",
                extra={
                    "active_sources": len(sources),
                }
            )
            
            return sources
            
        except Exception as e:
            error_msg = f"Failed to get active sources: {str(e)}"
            _logger.error(error_msg, exc_info=True)
            # Return empty list rather than raising - allows job to complete gracefully
            return []

