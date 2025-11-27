"""Unit tests for price history storage (Epic 4 Story 4.4).

Tests for store_price_history() method in src/orchestrator/run_manager.py.
"""

from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from src.orchestrator.run_manager import store_price_history
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_variant_id():
    """Sample variant ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_price():
    """Sample price for testing."""
    return 450.00


@pytest.fixture
def sample_currency():
    """Sample currency for testing."""
    return "INR"


@pytest.fixture
def sample_compare_at_price():
    """Sample compare-at price for testing."""
    return 500.00


@pytest.fixture
def sample_price_id():
    """Sample price ID for testing."""
    return str(uuid4())


class TestStorePriceHistoryMethodStructure:
    """Tests for method structure (AC: #1)."""

    @pytest.mark.asyncio
    async def test_method_signature(self, sample_variant_id, sample_price, sample_currency):
        """Test that method signature matches specification."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = str(uuid4())
            result = await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            assert isinstance(result, str)
            assert len(result) > 0

    @pytest.mark.asyncio
    async def test_prepares_price_data_with_required_fields(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that price data dictionary includes required fields."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            mock_insert.assert_called_once()
            call_args = mock_insert.call_args[0][0]
            assert "p_variant_id" in call_args
            assert "p_price" in call_args
            assert "p_currency" in call_args
            assert call_args["p_variant_id"] == sample_variant_id
            assert call_args["p_price"] == sample_price
            assert call_args["p_currency"] == sample_currency

    @pytest.mark.asyncio
    async def test_prepares_price_data_with_optional_fields(
        self, sample_variant_id, sample_price, sample_currency, sample_compare_at_price, sample_price_id
    ):
        """Test that price data dictionary includes optional fields."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency,
                compare_at_price=sample_compare_at_price
            )
            mock_insert.assert_called_once()
            call_args = mock_insert.call_args[0][0]
            assert "p_compare_at_price" in call_args
            assert call_args["p_compare_at_price"] == sample_compare_at_price

    @pytest.mark.asyncio
    async def test_calls_insert_price_from_rpc_calls(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that method calls insert_price from rpc_calls module."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            mock_insert.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_price_id(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that method returns price_id from RPC response."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            result = await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            assert result == sample_price_id

    @pytest.mark.asyncio
    async def test_validates_price_id_not_empty(
        self, sample_variant_id, sample_price, sample_currency
    ):
        """Test that method validates price_id is not None or empty."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = ""
            with pytest.raises(ValueError, match="empty or invalid price_id"):
                await store_price_history(
                    variant_id=sample_variant_id,
                    price=sample_price,
                    currency=sample_currency
                )


class TestStorePriceHistoryRPCCall:
    """Tests for RPC call (AC: #2)."""

    @pytest.mark.asyncio
    async def test_calls_insert_price_with_correct_parameters(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that insert_price is called with correct parameters."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            mock_insert.assert_called_once()
            call_args = mock_insert.call_args[0][0]
            assert call_args["p_variant_id"] == sample_variant_id
            assert call_args["p_price"] == sample_price
            assert call_args["p_currency"] == sample_currency

    @pytest.mark.asyncio
    async def test_passes_optional_parameters(
        self, sample_variant_id, sample_price, sample_currency, sample_compare_at_price, sample_price_id
    ):
        """Test that optional parameters are passed correctly."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency,
                compare_at_price=sample_compare_at_price
            )
            call_args = mock_insert.call_args[0][0]
            assert call_args["p_compare_at_price"] == sample_compare_at_price

    @pytest.mark.asyncio
    async def test_handles_rpc_failure(
        self, sample_variant_id, sample_price, sample_currency
    ):
        """Test that RPC call failure is handled with error logging."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.side_effect = DatabaseError("RPC call failed")
            with pytest.raises(DatabaseError):
                await store_price_history(
                    variant_id=sample_variant_id,
                    price=sample_price,
                    currency=sample_currency
                )


class TestStorePriceHistoryInputValidation:
    """Tests for input validation (AC: #3)."""

    @pytest.mark.asyncio
    async def test_validates_variant_id_not_none(self, sample_price, sample_currency):
        """Test that ValueError is raised if variant_id is None."""
        with pytest.raises(ValueError, match="variant_id must be a non-empty string"):
            await store_price_history(
                variant_id=None,
                price=sample_price,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_validates_variant_id_not_empty(self, sample_price, sample_currency):
        """Test that ValueError is raised if variant_id is empty."""
        with pytest.raises(ValueError, match="variant_id must be a non-empty string"):
            await store_price_history(
                variant_id="",
                price=sample_price,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_validates_price_not_none(self, sample_variant_id, sample_currency):
        """Test that ValueError is raised if price is None."""
        with pytest.raises(ValueError, match="price is required"):
            await store_price_history(
                variant_id=sample_variant_id,
                price=None,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_validates_price_is_numeric_and_positive(
        self, sample_variant_id, sample_currency
    ):
        """Test that ValueError is raised if price is not numeric or <= 0."""
        with pytest.raises(ValueError, match="price must be numeric and > 0"):
            await store_price_history(
                variant_id=sample_variant_id,
                price=-10.0,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_validates_price_is_not_zero(
        self, sample_variant_id, sample_currency
    ):
        """Test that ValueError is raised if price is zero."""
        with pytest.raises(ValueError, match="price must be numeric and > 0"):
            await store_price_history(
                variant_id=sample_variant_id,
                price=0.0,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_defaults_currency_to_inr_if_missing(
        self, sample_variant_id, sample_price, sample_price_id
    ):
        """Test that currency defaults to INR if not provided."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=""
            )
            call_args = mock_insert.call_args[0][0]
            assert call_args["p_currency"] == "INR"

    @pytest.mark.asyncio
    async def test_validates_compare_at_price_if_provided(
        self, sample_variant_id, sample_price, sample_currency
    ):
        """Test that compare_at_price is validated if provided."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = str(uuid4())
            # Negative compare_at_price should be set to None
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency,
                compare_at_price=-10.0
            )
            call_args = mock_insert.call_args[0][0]
            assert "p_compare_at_price" not in call_args or call_args.get("p_compare_at_price") is None


class TestStorePriceHistoryPriceCurrentUpdate:
    """Tests for automatic price_current update verification (AC: #4)."""

    @pytest.mark.asyncio
    async def test_verifies_price_current_update(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that price_current update is verified (optional validation)."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert, \
             patch("src.orchestrator.run_manager.get_client") as mock_client:
            mock_insert.return_value = sample_price_id
            mock_table = MagicMock()
            mock_table.select.return_value.eq.return_value.execute.return_value.data = [
                {"price_current": sample_price}
            ]
            mock_client.return_value.table.return_value = mock_table
            
            result = await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            assert result == sample_price_id
            # Verify that price_current check was attempted
            mock_client.return_value.table.assert_called_with("variants")


class TestStorePriceHistoryEdgeCases:
    """Tests for edge case handling (AC: #5)."""

    @pytest.mark.asyncio
    async def test_handles_missing_variant_id(self, sample_price, sample_currency):
        """Test that missing variant_id is handled."""
        with pytest.raises(ValueError, match="variant_id must be a non-empty string"):
            await store_price_history(
                variant_id=None,
                price=sample_price,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_handles_missing_price(self, sample_variant_id, sample_currency):
        """Test that missing price is handled."""
        with pytest.raises(ValueError, match="price is required"):
            await store_price_history(
                variant_id=sample_variant_id,
                price=None,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_handles_invalid_price_negative(
        self, sample_variant_id, sample_currency
    ):
        """Test that invalid price (negative) is handled."""
        with pytest.raises(ValueError, match="price must be numeric and > 0"):
            await store_price_history(
                variant_id=sample_variant_id,
                price=-10.0,
                currency=sample_currency
            )

    @pytest.mark.asyncio
    async def test_handles_missing_currency_defaults_to_inr(
        self, sample_variant_id, sample_price, sample_price_id
    ):
        """Test that missing currency defaults to INR."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=""
            )
            call_args = mock_insert.call_args[0][0]
            assert call_args["p_currency"] == "INR"

    @pytest.mark.asyncio
    async def test_handles_invalid_compare_at_price_sets_to_none(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that invalid compare_at_price is set to None."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency,
                compare_at_price=-10.0
            )
            call_args = mock_insert.call_args[0][0]
            assert "p_compare_at_price" not in call_args or call_args.get("p_compare_at_price") is None

    @pytest.mark.asyncio
    async def test_handles_rpc_call_failure_raises_exception(
        self, sample_variant_id, sample_price, sample_currency
    ):
        """Test that RPC call failure raises exception."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.side_effect = DatabaseError("RPC call failed")
            with pytest.raises(DatabaseError):
                await store_price_history(
                    variant_id=sample_variant_id,
                    price=sample_price,
                    currency=sample_currency
                )


class TestStorePriceHistoryBatchProcessing:
    """Tests for batch price processing (AC: #6)."""

    @pytest.mark.asyncio
    async def test_can_be_called_multiple_times(
        self, sample_price, sample_currency, sample_price_id
    ):
        """Test that method can be called multiple times for different variants."""
        variant_id_1 = str(uuid4())
        variant_id_2 = str(uuid4())
        
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            result1 = await store_price_history(
                variant_id=variant_id_1,
                price=sample_price,
                currency=sample_currency
            )
            result2 = await store_price_history(
                variant_id=variant_id_2,
                price=sample_price + 10.0,
                currency=sample_currency
            )
            assert result1 == sample_price_id
            assert result2 == sample_price_id
            assert mock_insert.call_count == 2


class TestStorePriceHistoryLogging:
    """Tests for logging and observability (AC: #7)."""

    @pytest.mark.asyncio
    async def test_logs_price_storage(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that price storage is logged with structured context."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            # Verify that info log was called
            mock_logger.info.assert_called()
            # Check that log includes required fields
            call_args = mock_logger.info.call_args
            assert "Price history stored" in call_args[0][0] or "price history" in call_args[0][0].lower()
            extra = call_args[1]["extra"]
            assert "variant_id" in extra
            assert "price" in extra
            assert "currency" in extra
            assert "price_id" in extra

    @pytest.mark.asyncio
    async def test_logs_with_compare_at_price(
        self, sample_variant_id, sample_price, sample_currency, sample_compare_at_price, sample_price_id
    ):
        """Test that logging includes compare_at_price when provided."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            mock_insert.return_value = sample_price_id
            await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency,
                compare_at_price=sample_compare_at_price
            )
            call_args = mock_logger.info.call_args
            extra = call_args[1]["extra"]
            assert "compare_at_price" in extra

    @pytest.mark.asyncio
    async def test_logs_errors_for_rpc_failures(
        self, sample_variant_id, sample_price, sample_currency
    ):
        """Test that errors are logged for RPC failures."""
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            mock_insert.side_effect = DatabaseError("RPC call failed")
            with pytest.raises(DatabaseError):
                await store_price_history(
                    variant_id=sample_variant_id,
                    price=sample_price,
                    currency=sample_currency
                )
            # Verify that error log was called
            mock_logger.error.assert_called()


class TestStorePriceHistoryIntegration:
    """Tests for integration with variant creation workflow (AC: #8)."""

    @pytest.mark.asyncio
    async def test_integration_with_create_variant_records(
        self, sample_variant_id, sample_price, sample_currency, sample_price_id
    ):
        """Test that store_price_history can be called after create_variant_records."""
        # This test verifies that the method can be integrated
        # The actual integration is tested in create_variant_records_with_prices
        with patch("src.orchestrator.run_manager.insert_price") as mock_insert:
            mock_insert.return_value = sample_price_id
            result = await store_price_history(
                variant_id=sample_variant_id,
                price=sample_price,
                currency=sample_currency
            )
            assert result == sample_price_id
            mock_insert.assert_called_once()

