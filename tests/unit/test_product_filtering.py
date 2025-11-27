"""Unit tests for product filtering utilities.

Tests for filter_coffee_products() function in src/utils/product_filter.py.
"""

from unittest.mock import patch

import pytest

from src.utils.product_filter import filter_coffee_products


@pytest.mark.asyncio
class TestFilterCoffeeProducts:
    """Tests for filter_coffee_products() function."""
    
    async def test_filter_coffee_products_basic(self):
        """Test basic filtering with coffee and non-coffee products."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
            {"id": "prod-2", "name": "Coffee Mug"},
            {"id": "prod-3", "name": "Colombian Blend"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
            "prod-2": {
                "is_coffee": False,
                "confidence": 1.0,
                "reason": "Non-coffee product",
                "success": True,
            },
            "prod-3": {
                "is_coffee": True,
                "confidence": 0.90,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(
            products,
            classification_results,
            roaster_id="roaster-123",
            run_id="run-456"
        )
        
        assert result["success"] is True
        assert result["error"] is None
        assert len(result["filtered_products"]) == 2
        assert result["filtered_products"][0]["id"] == "prod-1"
        assert result["filtered_products"][1]["id"] == "prod-3"
        assert result["statistics"]["products_discovered"] == 3
        assert result["statistics"]["coffee_products"] == 2
        assert result["statistics"]["non_coffee_filtered"] == 1
    
    async def test_filter_all_coffee_products(self):
        """Test filtering when all products are coffee."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
            {"id": "prod-2", "name": "Colombian Blend"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
            "prod-2": {
                "is_coffee": True,
                "confidence": 0.90,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 2
        assert result["statistics"]["products_discovered"] == 2
        assert result["statistics"]["coffee_products"] == 2
        assert result["statistics"]["non_coffee_filtered"] == 0
    
    async def test_filter_all_non_coffee_products(self):
        """Test filtering when all products are non-coffee."""
        products = [
            {"id": "prod-1", "name": "Coffee Mug"},
            {"id": "prod-2", "name": "Gift Hamper"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": False,
                "confidence": 1.0,
                "reason": "Non-coffee product",
                "success": True,
            },
            "prod-2": {
                "is_coffee": False,
                "confidence": 1.0,
                "reason": "Non-coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 2
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 2
    
    async def test_filter_empty_products_list(self):
        """Test filtering with empty products list."""
        products = []
        classification_results = {}
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 0
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 0
    
    async def test_filter_missing_classification_result(self):
        """Test filtering with missing classification result (should treat as non-coffee)."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
            {"id": "prod-2", "name": "Unknown Product"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
            # prod-2 missing from classification_results
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 1
        assert result["filtered_products"][0]["id"] == "prod-1"
        assert result["statistics"]["products_discovered"] == 2
        assert result["statistics"]["coffee_products"] == 1
        assert result["statistics"]["non_coffee_filtered"] == 1
    
    async def test_filter_invalid_is_coffee_none(self):
        """Test filtering with invalid is_coffee value (None)."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": None,  # Invalid value
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False  # Has errors
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 1
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 1
        assert "error" in result and result["error"] is not None
    
    async def test_filter_invalid_is_coffee_type(self):
        """Test filtering with invalid is_coffee type (not bool)."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": "true",  # Invalid type (string instead of bool)
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False  # Has errors
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 1
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 1
        assert "error" in result and result["error"] is not None
    
    async def test_filter_classification_failed(self):
        """Test filtering with classification failure (should treat as non-coffee)."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": None,
                "confidence": 0.0,
                "reason": "",
                "success": False,  # Classification failed
                "error": "API error",
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True  # Filtering succeeded, classification failed
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 1
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 1
    
    async def test_filter_product_missing_id(self):
        """Test filtering with product missing ID (should skip)."""
        products = [
            {"name": "Ethiopian Coffee"},  # Missing id
            {"id": "prod-2", "name": "Colombian Blend"},
        ]
        classification_results = {
            "prod-2": {
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False  # Has errors (missing ID)
        assert len(result["filtered_products"]) == 1
        assert result["filtered_products"][0]["id"] == "prod-2"
        assert result["statistics"]["products_discovered"] == 2
        assert result["statistics"]["coffee_products"] == 1
        assert result["statistics"]["non_coffee_filtered"] == 0
    
    async def test_filter_product_id_variations(self):
        """Test filtering with different product ID field names."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
            {"product_id": "prod-2", "name": "Colombian Blend"},
            {"platform_product_id": "prod-3", "name": "Kenyan Coffee"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
            "prod-2": {
                "is_coffee": True,
                "confidence": 0.90,
                "reason": "Coffee product",
                "success": True,
            },
            "prod-3": {
                "is_coffee": True,
                "confidence": 0.85,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 3
        assert result["statistics"]["products_discovered"] == 3
        assert result["statistics"]["coffee_products"] == 3
        assert result["statistics"]["non_coffee_filtered"] == 0
    
    async def test_filter_manual_override(self):
        """Test filtering with manual override (Epic 6 capability)."""
        products = [
            {
                "id": "prod-1",
                "name": "Coffee Mug",
                "manual_override_is_coffee": True,  # Manual override
            },
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": False,  # Classification says non-coffee
                "confidence": 1.0,
                "reason": "Non-coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 1  # Override makes it coffee
        assert result["filtered_products"][0]["id"] == "prod-1"
        assert result["statistics"]["products_discovered"] == 1
        assert result["statistics"]["coffee_products"] == 1
        assert result["statistics"]["non_coffee_filtered"] == 0
    
    async def test_filter_manual_override_false(self):
        """Test filtering with manual override set to False."""
        products = [
            {
                "id": "prod-1",
                "name": "Ethiopian Coffee",
                "manual_override_is_coffee": False,  # Manual override
            },
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": True,  # Classification says coffee
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 0  # Override makes it non-coffee
        assert result["statistics"]["products_discovered"] == 1
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 1
    
    async def test_filter_invalid_products_input(self):
        """Test filtering with invalid products input (not a list)."""
        products = "not a list"  # Invalid input
        classification_results = {}
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False
        assert result["error"] is not None
        assert "must be a list" in result["error"]
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 0
    
    async def test_filter_invalid_classification_results_input(self):
        """Test filtering with invalid classification_results input (not a dict)."""
        products = [{"id": "prod-1", "name": "Ethiopian Coffee"}]
        classification_results = "not a dict"  # Invalid input
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False
        assert result["error"] is not None
        assert "must be a dict" in result["error"]
        assert result["statistics"]["products_discovered"] == 1
    
    async def test_filter_invalid_classification_result_type(self):
        """Test filtering with invalid classification result type (not a dict)."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
        ]
        classification_results = {
            "prod-1": "not a dict",  # Invalid type
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False  # Has errors
        assert len(result["filtered_products"]) == 0
        assert result["statistics"]["products_discovered"] == 1
        assert result["statistics"]["coffee_products"] == 0
        assert result["statistics"]["non_coffee_filtered"] == 1
    
    async def test_filter_statistics_tracking(self):
        """Test that statistics are tracked accurately."""
        products = [
            {"id": "prod-1", "name": "Coffee 1"},
            {"id": "prod-2", "name": "Coffee 2"},
            {"id": "prod-3", "name": "Non-Coffee 1"},
            {"id": "prod-4", "name": "Non-Coffee 2"},
            {"id": "prod-5", "name": "Coffee 3"},
        ]
        classification_results = {
            "prod-1": {"is_coffee": True, "confidence": 0.95, "reason": "...", "success": True},
            "prod-2": {"is_coffee": True, "confidence": 0.90, "reason": "...", "success": True},
            "prod-3": {"is_coffee": False, "confidence": 1.0, "reason": "...", "success": True},
            "prod-4": {"is_coffee": False, "confidence": 1.0, "reason": "...", "success": True},
            "prod-5": {"is_coffee": True, "confidence": 0.85, "reason": "...", "success": True},
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert result["statistics"]["products_discovered"] == 5
        assert result["statistics"]["coffee_products"] == 3
        assert result["statistics"]["non_coffee_filtered"] == 2
        assert len(result["filtered_products"]) == 3
    
    async def test_filter_with_logging_context(self):
        """Test filtering with logging context (roaster_id, run_id)."""
        products = [
            {"id": "prod-1", "name": "Ethiopian Coffee"},
        ]
        classification_results = {
            "prod-1": {
                "is_coffee": True,
                "confidence": 0.95,
                "reason": "Coffee product",
                "success": True,
            },
        }
        
        # Test with logging context
        result = await filter_coffee_products(
            products,
            classification_results,
            roaster_id="roaster-123",
            run_id="run-456"
        )
        
        assert result["success"] is True
        assert len(result["filtered_products"]) == 1
    
    async def test_filter_mixed_scenarios(self):
        """Test filtering with mixed scenarios (coffee, non-coffee, missing, invalid)."""
        products = [
            {"id": "prod-1", "name": "Coffee 1"},  # Coffee
            {"id": "prod-2", "name": "Non-Coffee 1"},  # Non-coffee
            {"id": "prod-3", "name": "Coffee 2"},  # Coffee
            {"id": "prod-4", "name": "Missing Classification"},  # Missing classification
            {"id": "prod-5", "name": "Invalid Classification"},  # Invalid is_coffee
            {"name": "No ID"},  # Missing ID
        ]
        classification_results = {
            "prod-1": {"is_coffee": True, "confidence": 0.95, "reason": "...", "success": True},
            "prod-2": {"is_coffee": False, "confidence": 1.0, "reason": "...", "success": True},
            "prod-3": {"is_coffee": True, "confidence": 0.90, "reason": "...", "success": True},
            "prod-5": {"is_coffee": "invalid", "confidence": 0.95, "reason": "...", "success": True},  # Invalid type
        }
        
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is False  # Has errors (missing ID, invalid is_coffee)
        assert len(result["filtered_products"]) == 2  # prod-1 and prod-3
        assert result["statistics"]["products_discovered"] == 6
        assert result["statistics"]["coffee_products"] == 2
        assert result["statistics"]["non_coffee_filtered"] == 3  # prod-2, prod-4, prod-5 (missing ID is skipped, not counted)
    
    async def test_filter_async_await_pattern(self):
        """Test that filtering function properly uses async/await pattern."""
        products = [{"id": "prod-1", "name": "Coffee"}]
        classification_results = {
            "prod-1": {"is_coffee": True, "confidence": 0.95, "reason": "...", "success": True},
        }
        
        # Function should be awaitable
        result = await filter_coffee_products(products, classification_results)
        
        assert result["success"] is True
        assert isinstance(result, dict)
        assert "filtered_products" in result
        assert "statistics" in result
        assert "success" in result

