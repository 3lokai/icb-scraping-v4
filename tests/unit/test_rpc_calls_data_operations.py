"""Unit tests for RPC function wrappers - Data Operations.

Tests for upsert_coffee(), upsert_variant(), upsert_coffee_image(), and insert_price()
functions in src/database/rpc_calls.py.
"""

import pytest
from unittest.mock import MagicMock, patch

from src.database.rpc_calls import (
    insert_price,
    upsert_coffee,
    upsert_coffee_image,
    upsert_variant,
)
from src.utils.errors import DatabaseError


class TestUpsertCoffee:
    """Tests for upsert_coffee() function."""

    def test_imports_successfully(self):
        """Test that function can be imported."""
        from src.database.rpc_calls import upsert_coffee
        assert callable(upsert_coffee)

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_and_returns_coffee_id(
        self, mock_logger, mock_get_client
    ):
        """Test upsert_coffee() successfully calls RPC and returns coffee_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare coffee data with all required parameters
        coffee_data = {
            "p_roaster_id": "roaster-123",
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
        }

        # Call function
        coffee_id = upsert_coffee(coffee_data)

        # Verify RPC was called correctly
        mock_client.rpc.assert_called_once_with("rpc_upsert_coffee", coffee_data)
        mock_client.rpc.return_value.execute.assert_called_once()

        # Verify return value
        assert coffee_id == "550e8400-e29b-41d4-a716-446655440000"

        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Coffee upserted"
        assert call_args[1]["extra"]["roaster_id"] == "roaster-123"
        assert call_args[1]["extra"]["platform_product_id"] == "prod-456"
        assert call_args[1]["extra"]["coffee_id"] == coffee_id

    @patch("src.database.rpc_calls.get_client")
    def test_successfully_calls_rpc_with_optional_parameters(self, mock_get_client):
        """Test upsert_coffee() with optional parameters including p_is_coffee."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare coffee data with required and optional parameters
        coffee_data = {
            "p_roaster_id": "roaster-123",
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
            "p_tags": ["fruity", "bright"],
            "p_is_coffee": True,
            "p_decaf": False,
        }

        # Call function
        coffee_id = upsert_coffee(coffee_data)

        # Verify RPC was called with all parameters
        mock_client.rpc.assert_called_once_with("rpc_upsert_coffee", coffee_data)
        assert coffee_id == "550e8400-e29b-41d4-a716-446655440000"

    def test_missing_required_parameters_raises_value_error(self):
        """Test upsert_coffee() raises ValueError when required parameters are missing."""
        # Missing p_roaster_id
        coffee_data = {
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
        }

        with pytest.raises(ValueError) as exc_info:
            upsert_coffee(coffee_data)

        assert "Missing required parameters" in str(exc_info.value)
        assert "p_roaster_id" in str(exc_info.value)

    @patch("src.database.rpc_calls.get_client")
    def test_handles_string_response(self, mock_get_client):
        """Test upsert_coffee() handles string response (not array)."""
        # Setup mock with string response
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = "550e8400-e29b-41d4-a716-446655440000"
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        coffee_data = {
            "p_roaster_id": "roaster-123",
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
        }

        # Call function
        coffee_id = upsert_coffee(coffee_data)

        # Verify return value
        assert coffee_id == "550e8400-e29b-41d4-a716-446655440000"

    @patch("src.database.rpc_calls.get_client")
    def test_handles_empty_response_raises_database_error(self, mock_get_client):
        """Test upsert_coffee() handles empty response (raises DatabaseError)."""
        # Setup mock with empty response
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = None
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        coffee_data = {
            "p_roaster_id": "roaster-123",
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
        }

        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            upsert_coffee(coffee_data)

        assert "empty response" in str(exc_info.value).lower()
        assert "roaster-123" in str(exc_info.value)
        assert "prod-456" in str(exc_info.value)

    @patch("src.database.rpc_calls.get_client")
    def test_handles_empty_array_raises_database_error(self, mock_get_client):
        """Test upsert_coffee() handles empty array response."""
        # Setup mock with empty array
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        coffee_data = {
            "p_roaster_id": "roaster-123",
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
        }

        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            upsert_coffee(coffee_data)

        assert "empty array" in str(exc_info.value).lower()

    @patch("src.database.rpc_calls.get_client")
    def test_rpc_error_raises_database_error_with_context(self, mock_get_client):
        """Test upsert_coffee() wraps RPC errors in DatabaseError with context."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("RPC error")
        mock_get_client.return_value = mock_client

        coffee_data = {
            "p_roaster_id": "roaster-123",
            "p_platform_product_id": "prod-456",
            "p_name": "Ethiopian Yirgacheffe",
            "p_slug": "ethiopian-yirgacheffe",
            "p_description_md": "A bright and fruity coffee",
            "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
            "p_bean_species": "arabica",
            "p_process": "washed",
            "p_roast_level": "light",
            "p_process_raw": "Washed Process",
            "p_roast_level_raw": "Light Roast",
            "p_roast_style_raw": "City Roast",
        }

        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            upsert_coffee(coffee_data)

        assert "Failed to upsert coffee" in str(exc_info.value)
        assert "roaster-123" in str(exc_info.value)
        assert "prod-456" in str(exc_info.value)


class TestUpsertVariant:
    """Tests for upsert_variant() function."""

    def test_imports_successfully(self):
        """Test that function can be imported."""
        from src.database.rpc_calls import upsert_variant
        assert callable(upsert_variant)

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_and_returns_variant_id(
        self, mock_logger, mock_get_client
    ):
        """Test upsert_variant() successfully calls RPC and returns variant_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare variant data with required parameters
        variant_data = {
            "p_coffee_id": "coffee-123",
            "p_sku": "ETH-WHOLE-250",
            "p_weight_g": 250,
        }

        # Call function
        variant_id = upsert_variant(variant_data)

        # Verify RPC was called correctly
        mock_client.rpc.assert_called_once_with("rpc_upsert_variant", variant_data)
        mock_client.rpc.return_value.execute.assert_called_once()

        # Verify return value
        assert variant_id == "550e8400-e29b-41d4-a716-446655440000"

        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Variant upserted"
        assert call_args[1]["extra"]["coffee_id"] == "coffee-123"
        assert call_args[1]["extra"]["variant_id"] == variant_id
        assert call_args[1]["extra"]["sku"] == "ETH-WHOLE-250"

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_with_null_platform_variant_id(
        self, mock_logger, mock_get_client
    ):
        """Test upsert_variant() with NULL platform_variant_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare variant data without platform_variant_id
        variant_data = {
            "p_coffee_id": "coffee-123",
            "p_sku": "ETH-WHOLE-250",
            "p_weight_g": 250,
            "p_grind": "whole",
        }

        # Call function
        variant_id = upsert_variant(variant_data)

        # Verify RPC was called (platform_variant_id not in dict)
        mock_client.rpc.assert_called_once_with("rpc_upsert_variant", variant_data)
        assert variant_id == "550e8400-e29b-41d4-a716-446655440000"

    @patch("src.database.rpc_calls.get_client")
    def test_successfully_calls_rpc_with_platform_variant_id(self, mock_get_client):
        """Test upsert_variant() with platform_variant_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare variant data with platform_variant_id
        variant_data = {
            "p_coffee_id": "coffee-123",
            "p_sku": "ETH-WHOLE-250",
            "p_weight_g": 250,
            "p_platform_variant_id": "var-456",
        }

        # Call function
        variant_id = upsert_variant(variant_data)

        # Verify RPC was called with platform_variant_id
        mock_client.rpc.assert_called_once_with("rpc_upsert_variant", variant_data)
        assert variant_id == "550e8400-e29b-41d4-a716-446655440000"

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_empty_string_sku_logs_warning(self, mock_logger, mock_get_client):
        """Test upsert_variant() logs warning when SKU is empty string."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare variant data with empty SKU
        variant_data = {
            "p_coffee_id": "coffee-123",
            "p_sku": "",  # Empty string
            "p_weight_g": 250,
        }

        # Call function
        variant_id = upsert_variant(variant_data)

        # Verify warning was logged
        mock_logger.warning.assert_called_once()
        call_args = mock_logger.warning.call_args
        assert "SKU is empty string" in call_args[0][0]
        assert call_args[1]["extra"]["coffee_id"] == "coffee-123"
        assert call_args[1]["extra"]["weight_g"] == 250

        assert variant_id == "550e8400-e29b-41d4-a716-446655440000"

    def test_missing_required_parameters_raises_value_error(self):
        """Test upsert_variant() raises ValueError when required parameters are missing."""
        # Missing p_coffee_id
        variant_data = {
            "p_sku": "ETH-WHOLE-250",
            "p_weight_g": 250,
        }

        with pytest.raises(ValueError) as exc_info:
            upsert_variant(variant_data)

        assert "Missing required parameters" in str(exc_info.value)
        assert "p_coffee_id" in str(exc_info.value)

    def test_missing_sku_raises_value_error(self):
        """Test upsert_variant() raises ValueError when p_sku is missing."""
        variant_data = {
            "p_coffee_id": "coffee-123",
            "p_weight_g": 250,
        }

        with pytest.raises(ValueError) as exc_info:
            upsert_variant(variant_data)

        assert "Missing required parameter" in str(exc_info.value)
        assert "p_sku" in str(exc_info.value)

    @patch("src.database.rpc_calls.get_client")
    def test_rpc_error_raises_database_error_with_context(self, mock_get_client):
        """Test upsert_variant() wraps RPC errors in DatabaseError with context."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("RPC error")
        mock_get_client.return_value = mock_client

        variant_data = {
            "p_coffee_id": "coffee-123",
            "p_sku": "ETH-WHOLE-250",
            "p_weight_g": 250,
        }

        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            upsert_variant(variant_data)

        assert "Failed to upsert variant" in str(exc_info.value)
        assert "coffee-123" in str(exc_info.value)
        assert "ETH-WHOLE-250" in str(exc_info.value)


class TestUpsertCoffeeImage:
    """Tests for upsert_coffee_image() function."""

    def test_imports_successfully(self):
        """Test that function can be imported."""
        from src.database.rpc_calls import upsert_coffee_image
        assert callable(upsert_coffee_image)

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_and_returns_image_id(
        self, mock_logger, mock_get_client
    ):
        """Test upsert_coffee_image() successfully calls RPC and returns image_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare image data with required parameters
        image_data = {
            "p_coffee_id": "coffee-123",
            "p_url": "https://roaster.com/images/coffee.jpg",
        }

        # Call function
        image_id = upsert_coffee_image(image_data)

        # Verify RPC was called correctly (note: uses p_url, not p_image_url)
        mock_client.rpc.assert_called_once_with("rpc_upsert_coffee_image", image_data)
        mock_client.rpc.return_value.execute.assert_called_once()

        # Verify return value
        assert image_id == "550e8400-e29b-41d4-a716-446655440000"

        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Coffee image upserted"
        assert call_args[1]["extra"]["coffee_id"] == "coffee-123"
        assert call_args[1]["extra"]["image_id"] == image_id
        assert call_args[1]["extra"]["url"] == "https://roaster.com/images/coffee.jpg"

    @patch("src.database.rpc_calls.get_client")
    def test_successfully_calls_rpc_with_optional_parameters(self, mock_get_client):
        """Test upsert_coffee_image() with optional parameters (p_alt, p_sort_order)."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare image data with optional parameters
        # Note: RPC uses p_url and p_alt (not p_image_url and p_alt_text)
        image_data = {
            "p_coffee_id": "coffee-123",
            "p_url": "https://roaster.com/images/coffee.jpg",
            "p_alt": "Ethiopian Yirgacheffe coffee bag",
            "p_sort_order": 1,
        }

        # Call function
        image_id = upsert_coffee_image(image_data)

        # Verify RPC was called with all parameters
        mock_client.rpc.assert_called_once_with("rpc_upsert_coffee_image", image_data)
        assert image_id == "550e8400-e29b-41d4-a716-446655440000"

    def test_missing_required_parameters_raises_value_error(self):
        """Test upsert_coffee_image() raises ValueError when required parameters are missing."""
        # Missing p_url
        image_data = {
            "p_coffee_id": "coffee-123",
        }

        with pytest.raises(ValueError) as exc_info:
            upsert_coffee_image(image_data)

        assert "Missing required parameters" in str(exc_info.value)
        assert "p_url" in str(exc_info.value)

    @patch("src.database.rpc_calls.get_client")
    def test_rpc_error_raises_database_error_with_context(self, mock_get_client):
        """Test upsert_coffee_image() wraps RPC errors in DatabaseError with context."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("RPC error")
        mock_get_client.return_value = mock_client

        image_data = {
            "p_coffee_id": "coffee-123",
            "p_url": "https://roaster.com/images/coffee.jpg",
        }

        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            upsert_coffee_image(image_data)

        assert "Failed to upsert coffee image" in str(exc_info.value)
        assert "coffee-123" in str(exc_info.value)
        assert "https://roaster.com/images/coffee.jpg" in str(exc_info.value)


class TestInsertPrice:
    """Tests for insert_price() function."""

    def test_imports_successfully(self):
        """Test that function can be imported."""
        from src.database.rpc_calls import insert_price
        assert callable(insert_price)

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_and_returns_price_id(
        self, mock_logger, mock_get_client
    ):
        """Test insert_price() successfully calls RPC and returns price_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare price data with required parameters
        price_data = {
            "p_variant_id": "variant-123",
            "p_price": 450.00,
            "p_currency": "INR",
        }

        # Call function
        price_id = insert_price(price_data)

        # Verify RPC was called correctly
        mock_client.rpc.assert_called_once_with("rpc_insert_price", price_data)
        mock_client.rpc.return_value.execute.assert_called_once()

        # Verify return value
        assert price_id == "550e8400-e29b-41d4-a716-446655440000"

        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Price inserted"
        assert call_args[1]["extra"]["variant_id"] == "variant-123"
        assert call_args[1]["extra"]["price_id"] == price_id
        assert call_args[1]["extra"]["price"] == 450.00
        assert call_args[1]["extra"]["currency"] == "INR"

    @patch("src.database.rpc_calls.get_client")
    def test_successfully_calls_rpc_with_optional_parameters(self, mock_get_client):
        """Test insert_price() with optional parameters."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare price data with optional parameters
        price_data = {
            "p_variant_id": "variant-123",
            "p_price": 450.00,
            "p_currency": "INR",
            "p_is_sale": False,
            "p_scraped_at": "2024-01-01T00:00:00Z",
        }

        # Call function
        price_id = insert_price(price_data)

        # Verify RPC was called with all parameters
        mock_client.rpc.assert_called_once_with("rpc_insert_price", price_data)
        assert price_id == "550e8400-e29b-41d4-a716-446655440000"

    def test_missing_required_parameters_raises_value_error(self):
        """Test insert_price() raises ValueError when required parameters are missing."""
        # Missing p_price
        price_data = {
            "p_variant_id": "variant-123",
            "p_currency": "INR",
        }

        with pytest.raises(ValueError) as exc_info:
            insert_price(price_data)

        assert "Missing required parameters" in str(exc_info.value)
        assert "p_price" in str(exc_info.value)

    @patch("src.database.rpc_calls.get_client")
    def test_rpc_error_raises_database_error_with_context(self, mock_get_client):
        """Test insert_price() wraps RPC errors in DatabaseError with context."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("RPC error")
        mock_get_client.return_value = mock_client

        price_data = {
            "p_variant_id": "variant-123",
            "p_price": 450.00,
            "p_currency": "INR",
        }

        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            insert_price(price_data)

        assert "Failed to insert price" in str(exc_info.value)
        assert "variant-123" in str(exc_info.value)
        assert "450.0" in str(exc_info.value) or "450" in str(exc_info.value)


class TestFunctionImports:
    """Tests for function imports."""

    def test_all_functions_can_be_imported(self):
        """Test that all functions can be imported from rpc_calls module."""
        from src.database.rpc_calls import (
            insert_price,
            upsert_coffee,
            upsert_coffee_image,
            upsert_variant,
        )

        assert callable(upsert_coffee)
        assert callable(upsert_variant)
        assert callable(upsert_coffee_image)
        assert callable(insert_price)

    def test_all_functions_can_be_imported_from_database_package(self):
        """Test that all functions can be imported from database package."""
        from src.database import (
            insert_price,
            upsert_coffee,
            upsert_coffee_image,
            upsert_variant,
        )

        assert callable(upsert_coffee)
        assert callable(upsert_variant)
        assert callable(upsert_coffee_image)
        assert callable(insert_price)

