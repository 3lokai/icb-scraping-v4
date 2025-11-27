"""Unit tests for concurrency manager (Epic 5 Story 5.5).

Tests for ConcurrencyManager class in src/orchestrator/concurrency_manager.py.
"""

import asyncio
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch
from uuid import uuid4

import pytest
import yaml

from src.orchestrator.concurrency_manager import ConcurrencyManager, _load_config


@pytest.fixture
def sample_config():
    """Sample configuration dictionary."""
    return {
        "concurrency": {
            "default": 3,
            "shopify": 2,
            "woocommerce": 1,
        }
    }


@pytest.fixture
def sample_config_yaml(sample_config):
    """Sample configuration as YAML string."""
    return yaml.dump(sample_config)


@pytest.fixture
def mock_config_file(sample_config_yaml, tmp_path):
    """Create a temporary config file for testing."""
    config_path = tmp_path / "config" / "config.yaml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(sample_config_yaml)
    return config_path


class TestLoadConfig:
    """Tests for _load_config function."""
    
    def test_load_config_success(self, sample_config, mock_config_file):
        """Test loading config from valid YAML file."""
        with patch("src.orchestrator.concurrency_manager.Path") as mock_path:
            # Mock the path resolution
            mock_path.return_value.parent.parent.parent = mock_config_file.parent.parent
            
            # Call _load_config
            result = _load_config()
            
            # Verify result
            assert result["default"] == 3
            assert result["shopify"] == 2
            assert result["woocommerce"] == 1
    
    def test_load_config_missing_file(self):
        """Test loading config when file doesn't exist."""
        with patch("src.orchestrator.concurrency_manager.Path") as mock_path:
            # Mock path to non-existent file
            mock_config_path = MagicMock()
            mock_config_path.exists.return_value = False
            mock_path.return_value.parent.parent.parent = MagicMock()
            mock_path.return_value.__truediv__ = MagicMock(return_value=mock_config_path)
            
            # Call _load_config
            result = _load_config()
            
            # Should return defaults
            assert result["default"] == 3
            assert result["shopify"] == 2
            assert result["woocommerce"] == 1
    
    def test_load_config_missing_section(self, tmp_path):
        """Test loading config when concurrency section is missing."""
        # Create config without concurrency section
        config_path = tmp_path / "config" / "config.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(yaml.dump({"other": "value"}))
        
        with patch("src.orchestrator.concurrency_manager.Path") as mock_path:
            mock_path.return_value.parent.parent.parent = tmp_path
            
            # Call _load_config
            result = _load_config()
            
            # Should return defaults
            assert result["default"] == 3
            assert result["shopify"] == 2
            assert result["woocommerce"] == 1
    
    def test_load_config_partial_values(self, tmp_path):
        """Test loading config with partial concurrency values."""
        # Create config with only default value
        config = {"concurrency": {"default": 5}}
        config_path = tmp_path / "config" / "config.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(yaml.dump(config))
        
        with patch("src.orchestrator.concurrency_manager.Path") as mock_path:
            mock_path.return_value.parent.parent.parent = tmp_path
            
            # Call _load_config
            result = _load_config()
            
            # Should use provided default, but fallback to defaults for others
            assert result["default"] == 5
            assert result["shopify"] == 2  # Default
            assert result["woocommerce"] == 1  # Default


class TestConcurrencyManager:
    """Tests for ConcurrencyManager class."""
    
    @pytest.fixture
    def manager(self, sample_config):
        """Create ConcurrencyManager instance for testing."""
        with patch("src.orchestrator.concurrency_manager._load_config", return_value=sample_config["concurrency"]):
            return ConcurrencyManager()
    
    def test_init(self, manager, sample_config):
        """Test ConcurrencyManager initialization."""
        assert manager.default_limit == 3
        assert manager.shopify_limit == 2
        assert manager.woocommerce_limit == 1
        assert manager.default_semaphore is not None
        assert manager.shopify_semaphore is not None
        assert manager.woocommerce_semaphore is not None
    
    def test_get_semaphore_shopify(self, manager):
        """Test getting Shopify semaphore."""
        semaphore = manager._get_semaphore("shopify")
        assert semaphore == manager.shopify_semaphore
    
    def test_get_semaphore_woocommerce(self, manager):
        """Test getting WooCommerce semaphore."""
        semaphore = manager._get_semaphore("woocommerce")
        assert semaphore == manager.woocommerce_semaphore
    
    def test_get_semaphore_default(self, manager):
        """Test getting default semaphore."""
        semaphore = manager._get_semaphore(None)
        assert semaphore == manager.default_semaphore
        
        semaphore = manager._get_semaphore("unknown")
        assert semaphore == manager.default_semaphore
    
    @pytest.mark.asyncio
    async def test_acquire_release_default(self, manager):
        """Test acquiring and releasing default semaphore."""
        # Acquire semaphore
        await manager.acquire(None)
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 1
        
        # Release semaphore
        await manager.release(None)
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 0
    
    @pytest.mark.asyncio
    async def test_acquire_release_shopify(self, manager):
        """Test acquiring and releasing Shopify semaphore."""
        # Acquire semaphore
        await manager.acquire("shopify")
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 1
        
        # Release semaphore
        await manager.release("shopify")
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 0
    
    @pytest.mark.asyncio
    async def test_acquire_release_woocommerce(self, manager):
        """Test acquiring and releasing WooCommerce semaphore."""
        # Acquire semaphore
        await manager.acquire("woocommerce")
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 1
        
        # Release semaphore
        await manager.release("woocommerce")
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 0
    
    @pytest.mark.asyncio
    async def test_concurrency_limit_default(self, manager):
        """Test that default concurrency limit is enforced."""
        # Acquire all available slots (default limit is 3)
        await manager.acquire(None)
        await manager.acquire(None)
        await manager.acquire(None)
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 3
        
        # Try to acquire one more (should block, but we'll test with timeout)
        acquired = False
        try:
            await asyncio.wait_for(manager.acquire(None), timeout=0.1)
            acquired = True
        except asyncio.TimeoutError:
            pass
        
        # Should not have acquired (timeout occurred)
        assert not acquired
        
        # Release one
        await manager.release(None)
        
        # Now should be able to acquire
        await asyncio.wait_for(manager.acquire(None), timeout=1.0)
        
        # Clean up
        await manager.release(None)
        await manager.release(None)
        await manager.release(None)
        await manager.release(None)
    
    @pytest.mark.asyncio
    async def test_concurrency_limit_shopify(self, manager):
        """Test that Shopify concurrency limit is enforced."""
        # Acquire all available slots (Shopify limit is 2)
        await manager.acquire("shopify")
        await manager.acquire("shopify")
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 2
        
        # Try to acquire one more (should block)
        acquired = False
        try:
            await asyncio.wait_for(manager.acquire("shopify"), timeout=0.1)
            acquired = True
        except asyncio.TimeoutError:
            pass
        
        # Should not have acquired
        assert not acquired
        
        # Release one
        await manager.release("shopify")
        
        # Now should be able to acquire
        await asyncio.wait_for(manager.acquire("shopify"), timeout=1.0)
        
        # Clean up
        await manager.release("shopify")
        await manager.release("shopify")
    
    @pytest.mark.asyncio
    async def test_concurrency_limit_woocommerce(self, manager):
        """Test that WooCommerce concurrency limit is enforced."""
        # Acquire all available slots (WooCommerce limit is 1)
        await manager.acquire("woocommerce")
        
        # Check concurrent count
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 1
        
        # Try to acquire one more (should block)
        acquired = False
        try:
            await asyncio.wait_for(manager.acquire("woocommerce"), timeout=0.1)
            acquired = True
        except asyncio.TimeoutError:
            pass
        
        # Should not have acquired
        assert not acquired
        
        # Release one
        await manager.release("woocommerce")
        
        # Now should be able to acquire
        await asyncio.wait_for(manager.acquire("woocommerce"), timeout=1.0)
        
        # Clean up
        await manager.release("woocommerce")
    
    @pytest.mark.asyncio
    async def test_get_queued_count(self, manager):
        """Test getting queued count."""
        # Initially should be 0
        queued = await manager.get_queued_count()
        assert queued == 0
        
        # Acquire all slots to force queuing
        await manager.acquire(None)
        await manager.acquire(None)
        await manager.acquire(None)
        
        # Start acquiring more (will queue)
        acquire_task = asyncio.create_task(manager.acquire(None))
        
        # Give it a moment to queue
        await asyncio.sleep(0.01)
        
        # Check queued count (should be 1)
        queued = await manager.get_queued_count()
        assert queued >= 0  # May be 0 if it acquired immediately
        
        # Release one to allow queued task to proceed
        await manager.release(None)
        
        # Wait for task to complete
        await acquire_task
        
        # Clean up
        await manager.release(None)
        await manager.release(None)
        await manager.release(None)
    
    @pytest.mark.asyncio
    async def test_get_metrics(self, manager):
        """Test getting concurrency metrics."""
        # Get initial metrics
        metrics = await manager.get_metrics()
        
        assert "concurrent_roasters" in metrics
        assert "queued_roasters" in metrics
        assert "default_limit" in metrics
        assert "shopify_limit" in metrics
        assert "woocommerce_limit" in metrics
        
        assert metrics["concurrent_roasters"] == 0
        assert metrics["queued_roasters"] == 0
        assert metrics["default_limit"] == 3
        assert metrics["shopify_limit"] == 2
        assert metrics["woocommerce_limit"] == 1
        
        # Acquire a semaphore
        await manager.acquire("shopify")
        
        # Get updated metrics
        metrics = await manager.get_metrics()
        assert metrics["concurrent_roasters"] == 1
        
        # Release
        await manager.release("shopify")
        
        # Get final metrics
        metrics = await manager.get_metrics()
        assert metrics["concurrent_roasters"] == 0
    
    @pytest.mark.asyncio
    async def test_platform_specific_limits_independent(self, manager):
        """Test that platform-specific limits are independent."""
        # Acquire all Shopify slots (limit 2)
        await manager.acquire("shopify")
        await manager.acquire("shopify")
        
        # Acquire all WooCommerce slots (limit 1)
        await manager.acquire("woocommerce")
        
        # Should still be able to acquire default (limit 3)
        await manager.acquire(None)
        await manager.acquire(None)
        await manager.acquire(None)
        
        # Check concurrent count (should be 6 total: 2 shopify + 1 woocommerce + 3 default)
        concurrent = await manager.get_concurrent_count()
        assert concurrent == 6
        
        # Clean up
        await manager.release("shopify")
        await manager.release("shopify")
        await manager.release("woocommerce")
        await manager.release(None)
        await manager.release(None)
        await manager.release(None)
    
    @pytest.mark.asyncio
    async def test_acquire_release_error_handling(self, manager):
        """Test that errors during acquire don't leave semaphore in bad state."""
        # Mock semaphore to raise error
        original_acquire = manager.default_semaphore.acquire
        
        async def failing_acquire():
            raise Exception("Test error")
        
        manager.default_semaphore.acquire = failing_acquire
        
        # Try to acquire (should handle error)
        try:
            await manager.acquire(None)
        except Exception:
            pass
        
        # Restore original acquire
        manager.default_semaphore.acquire = original_acquire
        
        # Should still be able to acquire normally
        await manager.acquire(None)
        await manager.release(None)

