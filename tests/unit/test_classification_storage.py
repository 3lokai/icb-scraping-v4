"""Unit tests for classification storage module.

Tests for store_classification_result() and update_classification_statistics()
functions in src/extractors/classification_storage.py.
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.extractors.classification_storage import (
    store_classification_result,
    update_classification_statistics,
)


@pytest.mark.asyncio
class TestStoreClassificationResult:
    """Tests for store_classification_result() function."""
    
    async def test_store_classification_in_context_new_product(self):
        """Test storing classification in product context (new product)."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": True,
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        
        # Mock database lookup (no existing coffee record)
        with patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check:
            mock_check.return_value = None  # No existing record
            
            # Call function
            result = await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
            )
        
        # Verify classification stored in product context
        assert "classification" in product_context
        assert product_context["classification"]["is_coffee"] is True
        assert product_context["classification"]["classification_confidence"] == 0.95
        assert product_context["classification"]["reason"] == "High confidence coffee product"
        assert "classified_at" in product_context["classification"]
        
        # Verify return value
        assert result["success"] is True
        assert result["error"] is None
        assert result["stored_in_context"] is True
        assert result["updated_in_db"] is False
    
    async def test_store_classification_non_coffee_product(self):
        """Test storing non-coffee product classification."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": False,
            "confidence": 0.90,
            "reason": "Non-coffee product (merchandise)",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        
        # Mock database lookup (no existing coffee record)
        with patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check:
            mock_check.return_value = None  # No existing record
            
            # Call function
            result = await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
            )
        
        # Verify classification stored in product context
        assert product_context["classification"]["is_coffee"] is False
        assert result["success"] is True
        assert result["stored_in_context"] is True
    
    async def test_update_existing_coffee_record(self):
        """Test updating existing coffee record with p_is_coffee parameter."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": True,
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        platform_product_id = "prod-789"
        coffee_id = "coffee-abc"
        
        # Mock database lookup (existing coffee record)
        with patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check, patch(
            "src.extractors.classification_storage._verify_migration_002",
            new_callable=AsyncMock,
        ) as mock_verify, patch(
            "src.extractors.classification_storage._update_coffee_record_direct",
            new_callable=AsyncMock,
        ) as mock_update:
            mock_check.return_value = coffee_id
            mock_verify.return_value = True  # Migration applied
            mock_update.return_value = True  # Update succeeded
            
            # Call function
            result = await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
                platform_product_id=platform_product_id,
            )
        
        # Verify classification stored in product context
        assert product_context["classification"]["is_coffee"] is True
        
        # Verify database update was called
        mock_check.assert_called_once_with(platform_product_id, roaster_id)
        mock_update.assert_called_once_with(coffee_id, True, roaster_id)
        
        # Verify return value
        assert result["success"] is True
        assert result["stored_in_context"] is True
        assert result["updated_in_db"] is True
    
    async def test_migration_002_fallback_direct_update(self):
        """Test migration 002 fallback (migration not applied, use direct update)."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": True,
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        platform_product_id = "prod-789"
        coffee_id = "coffee-abc"
        
        # Mock database lookup (existing coffee record)
        with patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check, patch(
            "src.extractors.classification_storage._verify_migration_002",
            new_callable=AsyncMock,
        ) as mock_verify, patch(
            "src.extractors.classification_storage._update_coffee_record_direct",
            new_callable=AsyncMock,
        ) as mock_update:
            mock_check.return_value = coffee_id
            mock_verify.return_value = False  # Migration not applied
            mock_update.return_value = True  # Direct update succeeded
            
            # Call function
            result = await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
                platform_product_id=platform_product_id,
            )
        
        # Verify direct update was called (fallback)
        mock_verify.assert_called_once()
        mock_update.assert_called_once_with(coffee_id, True, roaster_id)
        
        # Verify return value
        assert result["success"] is True
        assert result["updated_in_db"] is True
    
    async def test_coffee_record_update_fails_gracefully(self):
        """Test error handling when coffee record update fails."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": True,
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        platform_product_id = "prod-789"
        coffee_id = "coffee-abc"
        
        # Mock database lookup (existing coffee record)
        with patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check, patch(
            "src.extractors.classification_storage._verify_migration_002",
            new_callable=AsyncMock,
        ) as mock_verify, patch(
            "src.extractors.classification_storage._update_coffee_record_direct",
            new_callable=AsyncMock,
        ) as mock_update:
            mock_check.return_value = coffee_id
            mock_verify.return_value = True
            mock_update.return_value = False  # Update failed
            
            # Call function
            result = await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
                platform_product_id=platform_product_id,
            )
        
        # Verify classification still stored in context (error doesn't block)
        assert product_context["classification"]["is_coffee"] is True
        assert result["success"] is True  # Storage succeeded (in context)
        assert result["stored_in_context"] is True
        assert result["updated_in_db"] is False  # DB update failed
    
    async def test_classification_failure_skips_storage(self):
        """Test that classification failure skips storage."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": None,
            "confidence": 0.0,
            "reason": "",
            "success": False,
            "error": "Classification API error",
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        
        # Call function
        result = await store_classification_result(
            product_context,
            classification_result,
            roaster_id,
            run_id,
        )
        
        # Verify classification NOT stored in context
        assert "classification" not in product_context
        
        # Verify return value indicates failure
        assert result["success"] is False
        assert result["error"] == "Classification API error"
        assert result["stored_in_context"] is False
        assert result["updated_in_db"] is False
    
    async def test_missing_is_coffee_value_skips_storage(self):
        """Test that missing is_coffee value skips storage."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": None,  # Missing value
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,  # But is_coffee is None
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        
        # Call function
        result = await store_classification_result(
            product_context,
            classification_result,
            roaster_id,
            run_id,
        )
        
        # Verify classification NOT stored in context
        assert "classification" not in product_context
        
        # Verify return value indicates failure
        assert result["success"] is False
        assert "is_coffee" in result["error"].lower()
        assert result["stored_in_context"] is False
    
    async def test_database_lookup_error_handled_gracefully(self):
        """Test that database lookup errors don't block storage."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": True,
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        platform_product_id = "prod-789"
        
        # Mock database lookup error
        with patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check:
            mock_check.side_effect = Exception("Database connection error")
            
            # Call function
            result = await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
                platform_product_id=platform_product_id,
            )
        
        # Verify classification still stored in context (error doesn't block)
        assert product_context["classification"]["is_coffee"] is True
        assert result["success"] is True  # Storage succeeded (in context)
        assert result["stored_in_context"] is True
        assert result["updated_in_db"] is False  # DB lookup failed
    
    async def test_logging_includes_context_fields(self):
        """Test that logging includes all context fields."""
        # Setup
        product_context = {}
        classification_result = {
            "is_coffee": True,
            "confidence": 0.95,
            "reason": "High confidence coffee product",
            "success": True,
            "error": None,
        }
        roaster_id = "roaster-123"
        run_id = "run-456"
        product_id = "prod-789"
        platform_product_id = "prod-abc"
        
        # Mock logger
        with patch(
            "src.extractors.classification_storage._logger"
        ) as mock_logger, patch(
            "src.extractors.classification_storage._check_coffee_record_exists",
            new_callable=AsyncMock,
        ) as mock_check:
            mock_check.return_value = None
            
            # Call function
            await store_classification_result(
                product_context,
                classification_result,
                roaster_id,
                run_id,
                platform_product_id=platform_product_id,
                product_id=product_id,
            )
        
        # Verify logging was called with context fields
        assert mock_logger.info.called
        call_args = mock_logger.info.call_args
        extra = call_args[1]["extra"]
        assert extra["roaster_id"] == roaster_id
        assert extra["run_id"] == run_id
        assert extra["product_id"] == product_id
        assert extra["platform_product_id"] == platform_product_id
        assert extra["is_coffee"] is True
        assert extra["confidence"] == 0.95


class TestUpdateClassificationStatistics:
    """Tests for update_classification_statistics() function."""
    
    def test_increment_coffee_products(self):
        """Test that coffee_products counter increments when is_coffee = true."""
        # Setup
        stats = {
            "coffee_products": 0,
            "non_coffee_products": 0,
            "classification_accuracy": 0.0,
        }
        
        # Call function
        result = update_classification_statistics(stats, is_coffee=True, confidence=0.95)
        
        # Verify coffee_products incremented
        assert result["coffee_products"] == 1
        assert result["non_coffee_products"] == 0
        assert result is stats  # Same reference (modified in-place)
    
    def test_increment_non_coffee_products(self):
        """Test that non_coffee_products counter increments when is_coffee = false."""
        # Setup
        stats = {
            "coffee_products": 0,
            "non_coffee_products": 0,
            "classification_accuracy": 0.0,
        }
        
        # Call function
        result = update_classification_statistics(stats, is_coffee=False, confidence=0.90)
        
        # Verify non_coffee_products incremented
        assert result["coffee_products"] == 0
        assert result["non_coffee_products"] == 1
        assert result is stats  # Same reference (modified in-place)
    
    def test_statistics_aggregation_multiple_products(self):
        """Test statistics aggregation across multiple products."""
        # Setup
        stats = {
            "coffee_products": 0,
            "non_coffee_products": 0,
            "classification_accuracy": 0.0,
        }
        
        # Update with multiple products
        update_classification_statistics(stats, is_coffee=True, confidence=0.95)
        update_classification_statistics(stats, is_coffee=True, confidence=0.90)
        update_classification_statistics(stats, is_coffee=False, confidence=0.85)
        update_classification_statistics(stats, is_coffee=True, confidence=0.92)
        
        # Verify aggregated statistics
        assert stats["coffee_products"] == 3
        assert stats["non_coffee_products"] == 1
        assert stats["classification_accuracy"] == 0.0  # Not calculated yet
    
    def test_initialize_missing_statistics_fields(self):
        """Test that missing statistics fields are initialized."""
        # Setup (empty stats dict)
        stats = {}
        
        # Call function
        result = update_classification_statistics(stats, is_coffee=True, confidence=0.95)
        
        # Verify fields initialized
        assert "coffee_products" in result
        assert "non_coffee_products" in result
        assert "classification_accuracy" in result
        assert result["coffee_products"] == 1
        assert result["non_coffee_products"] == 0
        assert result["classification_accuracy"] == 0.0
    
    def test_statistics_dict_structure(self):
        """Test that statistics dict has correct structure."""
        # Setup
        stats = {}
        
        # Call function
        result = update_classification_statistics(stats, is_coffee=True, confidence=0.95)
        
        # Verify structure
        assert isinstance(result, dict)
        assert "coffee_products" in result
        assert "non_coffee_products" in result
        assert "classification_accuracy" in result
        assert isinstance(result["coffee_products"], int)
        assert isinstance(result["non_coffee_products"], int)
        assert isinstance(result["classification_accuracy"], float)

