"""Concurrency control manager for ICB Scraping System v4.

This module provides the ConcurrencyManager class that manages concurrent
roaster processing with platform-specific limits and queue management.

The manager uses asyncio.Semaphore to limit concurrent roasters. The semaphore
provides natural FIFO ordering for roasters waiting when the concurrency limit
is reached, satisfying the queue processing requirement.
"""

import asyncio
from pathlib import Path
from typing import Dict, Optional
import yaml

from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


def _load_config() -> Dict:
    """Load concurrency configuration from config.yaml.
    
    Returns:
        Dictionary with concurrency settings:
        {
            "default": int,
            "shopify": int,
            "woocommerce": int
        }
        
    Raises:
        FileNotFoundError: If config.yaml doesn't exist.
        ValueError: If config structure is invalid.
    """
    # Get project root (assuming this file is in src/orchestrator/)
    project_root = Path(__file__).parent.parent.parent
    config_path = project_root / "config" / "config.yaml"
    
    if not config_path.exists():
        _logger.warning(
            "Config file not found, using defaults",
            extra={"config_path": str(config_path)}
        )
        return {
            "default": 3,
            "shopify": 2,
            "woocommerce": 1,
        }
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        
        # Extract concurrency settings
        concurrency_config = config.get("concurrency", {})
        
        # Use defaults if missing
        default_limit = concurrency_config.get("default", 3)
        shopify_limit = concurrency_config.get("shopify", 2)
        woocommerce_limit = concurrency_config.get("woocommerce", 1)
        
        return {
            "default": default_limit,
            "shopify": shopify_limit,
            "woocommerce": woocommerce_limit,
        }
    except Exception as e:
        _logger.warning(
            "Failed to load config, using defaults",
            extra={"error": str(e), "config_path": str(config_path)}
        )
        return {
            "default": 3,
            "shopify": 2,
            "woocommerce": 1,
        }


class ConcurrencyManager:
    """Manages concurrency control for roaster processing.
    
    Provides semaphores for default and platform-specific concurrency limits.
    The semaphore's internal blocking mechanism provides FIFO queue ordering
    for roasters waiting when the concurrency limit is reached.
    
    Example:
        >>> manager = ConcurrencyManager()
        >>> await manager.acquire("shopify")
        >>> try:
        ...     # Process Shopify roaster
        ...     pass
        ... finally:
        ...     await manager.release("shopify")
    """
    
    def __init__(self):
        """Initialize the concurrency manager.
        
        Loads concurrency settings from config.yaml and creates semaphores
        for default and platform-specific limits.
        """
        config = _load_config()
        
        # Create semaphores for each limit
        self.default_semaphore = asyncio.Semaphore(config["default"])
        self.shopify_semaphore = asyncio.Semaphore(config["shopify"])
        self.woocommerce_semaphore = asyncio.Semaphore(config["woocommerce"])
        
        # Store limits for metrics
        self.default_limit = config["default"]
        self.shopify_limit = config["shopify"]
        self.woocommerce_limit = config["woocommerce"]
        
        # Track concurrent roasters (aggregate across all platforms)
        self._concurrent_count = 0
        # Track queued roasters (count of acquire attempts that are waiting)
        # Note: This represents roasters attempting to acquire, not necessarily
        # all currently waiting (semaphore handles actual queue internally)
        self._queued_count = 0
        self._lock = asyncio.Lock()
        
        _logger.info(
            "ConcurrencyManager initialized",
            extra={
                "default_limit": self.default_limit,
                "shopify_limit": self.shopify_limit,
                "woocommerce_limit": self.woocommerce_limit,
            }
        )
    
    def _get_semaphore(self, platform: Optional[str]) -> asyncio.Semaphore:
        """Get the appropriate semaphore for a platform.
        
        Args:
            platform: Platform type ("shopify", "woocommerce", or None).
            
        Returns:
            Semaphore instance for the platform, or default semaphore if
            platform is not recognized.
        """
        if platform == "shopify":
            return self.shopify_semaphore
        elif platform == "woocommerce":
            return self.woocommerce_semaphore
        else:
            return self.default_semaphore
    
    async def acquire(self, platform: Optional[str] = None) -> None:
        """Acquire a semaphore for concurrent processing.
        
        Blocks until a semaphore slot is available. The semaphore provides
        FIFO ordering for multiple concurrent acquire attempts. Updates
        concurrent count and logs metrics.
        
        Args:
            platform: Platform type ("shopify", "woocommerce", or None).
                If None, uses default semaphore.
        """
        semaphore = self._get_semaphore(platform)
        
        # Track acquire attempt (incremented before blocking)
        # Note: This count represents acquire attempts, not necessarily
        # all currently waiting (semaphore may be immediately available)
        async with self._lock:
            self._queued_count += 1
        
        try:
            # Acquire semaphore (blocks until available, FIFO ordering)
            await semaphore.acquire()
            
            # Update counts after successful acquisition
            async with self._lock:
                self._queued_count -= 1
                self._concurrent_count += 1
                
                _logger.debug(
                    "Semaphore acquired",
                    extra={
                        "platform": platform or "default",
                        "concurrent_roasters": self._concurrent_count,
                        "queued_roasters": self._queued_count,
                    }
                )
        except Exception as e:
            # Release queued count on error
            async with self._lock:
                self._queued_count -= 1
            raise
    
    async def release(self, platform: Optional[str] = None) -> None:
        """Release a semaphore after processing completes.
        
        Updates concurrent count and logs metrics.
        
        Args:
            platform: Platform type ("shopify", "woocommerce", or None).
                If None, uses default semaphore.
                
        Raises:
            ValueError: If semaphore is released more times than acquired
                (programming error, should not occur in normal operation).
        """
        semaphore = self._get_semaphore(platform)
        
        # Update counts before releasing
        async with self._lock:
            self._concurrent_count -= 1
        
        # Release semaphore with error handling
        try:
            semaphore.release()
        except ValueError as e:
            # Handle over-release (programming error)
            _logger.error(
                "Semaphore release error (possible over-release)",
                extra={
                    "platform": platform or "default",
                    "error": str(e),
                    "concurrent_roasters": self._concurrent_count,
                }
            )
            # Restore count since release failed
            async with self._lock:
                self._concurrent_count += 1
            raise
        
        _logger.debug(
            "Semaphore released",
            extra={
                "platform": platform or "default",
                "concurrent_roasters": self._concurrent_count,
                "queued_roasters": self._queued_count,
            }
        )
    
    async def get_concurrent_count(self) -> int:
        """Get the current number of concurrent roasters.
        
        Returns:
            Number of roasters currently processing.
        """
        async with self._lock:
            return self._concurrent_count
    
    async def get_queued_count(self) -> int:
        """Get the current number of queued roasters.
        
        Note: This represents acquire attempts that are currently waiting
        for a semaphore slot. The actual queue is managed internally by
        the semaphore, which provides FIFO ordering.
        
        Returns:
            Number of roasters waiting for semaphore (approximate).
        """
        async with self._lock:
            return self._queued_count
    
    async def get_metrics(self) -> Dict:
        """Get concurrency metrics.
        
        Returns:
            Dictionary with metrics:
            {
                "concurrent_roasters": int,  # Aggregate across all platforms
                "queued_roasters": int,      # Approximate count of waiting roasters
                "default_limit": int,
                "shopify_limit": int,
                "woocommerce_limit": int,
            }
            
        Note:
            - `concurrent_roasters` is an aggregate count across all platforms
            - `queued_roasters` represents acquire attempts waiting for semaphore
        """
        async with self._lock:
            return {
                "concurrent_roasters": self._concurrent_count,
                "queued_roasters": self._queued_count,
                "default_limit": self.default_limit,
                "shopify_limit": self.shopify_limit,
                "woocommerce_limit": self.woocommerce_limit,
            }

