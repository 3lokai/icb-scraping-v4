"""Unit tests for variant record creation (Epic 4 Story 4.3).

Tests for create_variant_records() method in src/orchestrator/run_manager.py.
"""

import json
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from src.orchestrator.run_manager import create_variant_records
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_coffee_id():
    """Sample coffee ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_variants():
    """Sample normalized variant data for testing."""
    return [
        {
            "weight_g": 250,
            "sku": "ETH-WHOLE-250",
            "platform_variant_id": "41710635548727",
            "grind": "whole_bean",
            "pack_count": 1,
            "compare_at_price": 700.0,
            "currency": "INR",
            "in_stock": True,
            "stock_qty": 10,
            "subscription_available": False,
            "source_raw": {
                "id": 41710635548727,
                "title": "250g / Whole Bean",
                "price": "700.00"
            }
        },
        {
            "weight_g": 500,
            "sku": "ETH-WHOLE-500",
            "platform_variant_id": "41710635548728",
            "grind": "whole_bean",
            "pack_count": 1,
            "compare_at_price": 1300.0,
            "currency": "INR",
            "in_stock": True,
            "source_raw": {
                "id": 41710635548728,
                "title": "500g / Whole Bean",
                "price": "1300.00"
            }
        }
    ]


@pytest.fixture
def sample_availability():
    """Sample availability verification result for testing."""
    return {
        "available": True,
        "status": "available",
        "confidence": 0.90,
        "indicators": ["in_stock", "purchasable"]
    }


class TestCreateVariantRecordsInputValidation:
    """Tests for input validation (AC: #2)."""

    @pytest.mark.asyncio
    async def test_raises_error_if_coffee_id_is_none(self):
        """Test that ValueError is raised if coffee_id is None."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await create_variant_records(
                coffee_id=None,
                variants=[]
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_coffee_id_is_empty(self):
        """Test that ValueError is raised if coffee_id is empty."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await create_variant_records(
                coffee_id="",
                variants=[]
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_variants_is_none(self, sample_coffee_id):
        """Test that ValueError is raised if variants is None."""
        with pytest.raises(ValueError, match="variants parameter cannot be None"):
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=None
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_variants_is_not_list(self, sample_coffee_id):
        """Test that ValueError is raised if variants is not a list."""
        with pytest.raises(ValueError, match="variants must be a list"):
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants={}
            )

    @pytest.mark.asyncio
    async def test_handles_empty_variant_list(self, sample_coffee_id):
        """Test that empty variant list returns empty list (AC: #8)."""
        result = await create_variant_records(
            coffee_id=sample_coffee_id,
            variants=[]
        )
        assert result == []

    @pytest.mark.asyncio
    async def test_raises_error_if_weight_g_missing(self, sample_coffee_id):
        """Test that variant without weight_g is skipped."""
        variants = [{"sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            assert result == []
            mock_upsert.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_error_if_weight_g_invalid(self, sample_coffee_id):
        """Test that variant with invalid weight_g is skipped."""
        variants = [{"weight_g": 0, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            assert result == []
            mock_upsert.assert_not_called()

    @pytest.mark.asyncio
    async def test_handles_missing_sku(self, sample_coffee_id):
        """Test that missing SKU uses empty string (AC: #6)."""
        variants = [{"weight_g": 250}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            assert len(result) == 1
            # Verify SKU was set to empty string
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_sku"] == ""


class TestCreateVariantRecordsDataPreparation:
    """Tests for variant data dictionary preparation (AC: #1)."""

    @pytest.mark.asyncio
    async def test_prepares_required_fields(self, sample_coffee_id, sample_variants):
        """Test that required fields are prepared correctly."""
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=sample_variants[:1]
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_coffee_id"] == sample_coffee_id
            assert call_args["p_sku"] == "ETH-WHOLE-250"
            assert call_args["p_weight_g"] == 250

    @pytest.mark.asyncio
    async def test_prepares_optional_fields(self, sample_coffee_id, sample_variants):
        """Test that optional fields are prepared correctly."""
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=sample_variants[:1]
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_platform_variant_id"] == "41710635548727"
            assert call_args["p_grind"] == "whole_bean"
            assert call_args["p_pack_count"] == 1
            assert call_args["p_compare_at_price"] == 700.0
            assert call_args["p_currency"] == "INR"
            assert call_args["p_in_stock"] is True
            assert call_args["p_stock_qty"] == 10
            assert call_args["p_subscription_available"] is False

    @pytest.mark.asyncio
    async def test_handles_missing_optional_fields(self, sample_coffee_id):
        """Test that missing optional fields use defaults or None."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            call_args = mock_upsert.call_args[0][0]
            assert "p_platform_variant_id" not in call_args or call_args.get("p_platform_variant_id") is None
            assert "p_grind" not in call_args or call_args.get("p_grind") is None
            assert call_args["p_pack_count"] == 1  # Default
            assert call_args["p_currency"] == "INR"  # Default
            assert "p_compare_at_price" not in call_args or call_args.get("p_compare_at_price") is None

    @pytest.mark.asyncio
    async def test_serializes_source_raw_to_json(self, sample_coffee_id, sample_variants):
        """Test that source_raw is serialized to JSON."""
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=sample_variants[:1]
            )
            call_args = mock_upsert.call_args[0][0]
            assert "p_source_raw" in call_args
            # Verify it's a JSON string
            assert isinstance(call_args["p_source_raw"], str)
            # Verify it can be parsed
            parsed = json.loads(call_args["p_source_raw"])
            assert parsed["id"] == 41710635548727


class TestCreateVariantRecordsAvailabilityMapping:
    """Tests for availability mapping (AC: #3)."""

    @pytest.mark.asyncio
    async def test_maps_availability_true_to_in_stock_true(self, sample_coffee_id, sample_variants, sample_availability):
        """Test that availability['available'] == True maps to p_in_stock = True."""
        sample_availability["available"] = True
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "in_stock": False}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants,
                availability=sample_availability
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_in_stock"] is True  # Availability overrides platform status

    @pytest.mark.asyncio
    async def test_maps_availability_false_to_in_stock_false(self, sample_coffee_id, sample_variants):
        """Test that availability['available'] == False maps to p_in_stock = False."""
        availability = {"available": False, "status": "sold_out", "confidence": 0.90}
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "in_stock": True}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants,
                availability=availability
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_in_stock"] is False  # Availability overrides platform status

    @pytest.mark.asyncio
    async def test_uses_platform_stock_status_when_availability_none(self, sample_coffee_id):
        """Test that platform stock status is used when availability is None."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "in_stock": True}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants,
                availability=None
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_in_stock"] is True  # Uses platform status

    @pytest.mark.asyncio
    async def test_availability_overrides_platform_status(self, sample_coffee_id):
        """Test that availability verification result overrides platform stock status."""
        availability = {"available": False, "status": "sold_out", "confidence": 0.90}
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "in_stock": True}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants,
                availability=availability
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_in_stock"] is False  # Availability overrides


class TestCreateVariantRecordsConflictValidation:
    """Tests for application-level conflict validation (AC: #4)."""

    @pytest.mark.asyncio
    async def test_skips_variant_on_platform_variant_id_conflict(self, sample_coffee_id):
        """Test that variant is skipped if platform_variant_id conflicts with different coffee_id."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "platform_variant_id": "conflict_id"}]
        conflicting_coffee_id = str(uuid4())
        
        # Mock Supabase client to return conflict
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = [{"coffee_id": conflicting_coffee_id}]
        mock_client.table.return_value.select.return_value.eq.return_value.neq.return_value.execute.return_value = mock_result
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
                result = await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants
                )
                assert result == []  # Variant skipped
                mock_upsert.assert_not_called()  # RPC not called

    @pytest.mark.asyncio
    async def test_proceeds_when_no_conflict(self, sample_coffee_id):
        """Test that variant creation proceeds when no conflict exists."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "platform_variant_id": "unique_id"}]
        
        # Mock Supabase client to return no conflict
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []  # No conflicts
        mock_client.table.return_value.select.return_value.eq.return_value.neq.return_value.execute.return_value = mock_result
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                result = await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants
                )
                assert len(result) == 1  # Variant created
                mock_upsert.assert_called_once()  # RPC called

    @pytest.mark.asyncio
    async def test_handles_conflict_validation_error_gracefully(self, sample_coffee_id):
        """Test that conflict validation errors don't stop processing."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "platform_variant_id": "test_id"}]
        
        # Mock Supabase client to raise error
        mock_client = MagicMock()
        mock_client.table.return_value.select.return_value.eq.return_value.neq.return_value.execute.side_effect = Exception("Database error")
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                result = await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants
                )
                # Should continue processing despite validation error
                assert len(result) == 1
                mock_upsert.assert_called_once()

    @pytest.mark.asyncio
    async def test_null_transition_with_conflict_keeps_null(self, sample_coffee_id):
        """Test that NULL transition with conflict logs WARNING and keeps platform_variant_id as NULL."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "platform_variant_id": "conflict_id", "pack_count": 1}]
        conflicting_coffee_id = str(uuid4())
        
        # Mock Supabase client with separate table mocks for each query
        mock_client = MagicMock()
        
        # First table call: Check for existing variant without platform_variant_id
        existing_variant_result = MagicMock()
        existing_variant_result.data = [{"id": str(uuid4()), "platform_variant_id": None}]
        
        existing_variant_table = MagicMock()
        existing_variant_select = MagicMock()
        existing_variant_select.eq.return_value = existing_variant_select
        existing_variant_select.is_.return_value = MagicMock(execute=lambda: existing_variant_result)
        existing_variant_table.select.return_value = existing_variant_select
        
        # Second table call: Check for platform_variant_id conflicts
        conflict_result = MagicMock()
        conflict_result.data = [{"coffee_id": conflicting_coffee_id}]
        
        conflict_table = MagicMock()
        conflict_select = MagicMock()
        conflict_select.eq.return_value = conflict_select
        conflict_select.neq.return_value = MagicMock(execute=lambda: conflict_result)
        conflict_table.select.return_value = conflict_select
        
        # Configure table() to return different mocks for each call
        mock_client.table.side_effect = [existing_variant_table, conflict_table]
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                result = await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants
                )
                # Should proceed with variant creation but without platform_variant_id
                assert len(result) == 1
                mock_upsert.assert_called_once()
                # Verify platform_variant_id was removed from variant_data
                call_args = mock_upsert.call_args[0][0]
                assert "p_platform_variant_id" not in call_args

    @pytest.mark.asyncio
    async def test_null_transition_without_conflict_proceeds(self, sample_coffee_id):
        """Test that NULL transition without conflict proceeds with RPC call."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "platform_variant_id": "new_id", "pack_count": 1}]
        
        # Mock Supabase client with separate table mocks for each query
        mock_client = MagicMock()
        
        # First table call: Check for existing variant without platform_variant_id
        existing_variant_result = MagicMock()
        existing_variant_result.data = [{"id": str(uuid4()), "platform_variant_id": None}]
        
        existing_variant_table = MagicMock()
        existing_variant_select = MagicMock()
        existing_variant_select.eq.return_value = existing_variant_select
        existing_variant_select.is_.return_value = MagicMock(execute=lambda: existing_variant_result)
        existing_variant_table.select.return_value = existing_variant_select
        
        # Second table call: Check for platform_variant_id conflicts (no conflict)
        conflict_result = MagicMock()
        conflict_result.data = []  # No conflicts
        
        conflict_table = MagicMock()
        conflict_select = MagicMock()
        conflict_select.eq.return_value = conflict_select
        conflict_select.neq.return_value = MagicMock(execute=lambda: conflict_result)
        conflict_table.select.return_value = conflict_select
        
        # Configure table() to return different mocks for each call
        mock_client.table.side_effect = [existing_variant_table, conflict_table]
        
        with patch("src.orchestrator.run_manager.get_client", return_value=mock_client):
            with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
                mock_upsert.return_value = str(uuid4())
                result = await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants
                )
                # Should proceed with variant creation with platform_variant_id
                assert len(result) == 1
                mock_upsert.assert_called_once()
                # Verify platform_variant_id was included in variant_data
                call_args = mock_upsert.call_args[0][0]
                assert call_args["p_platform_variant_id"] == "new_id"


class TestCreateVariantRecordsRPCCall:
    """Tests for RPC call (AC: #5)."""

    @pytest.mark.asyncio
    async def test_calls_upsert_variant_with_correct_parameters(self, sample_coffee_id, sample_variants):
        """Test that upsert_variant is called with correct parameters."""
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=sample_variants[:1]
            )
            mock_upsert.assert_called_once()
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_coffee_id"] == sample_coffee_id
            assert call_args["p_sku"] == "ETH-WHOLE-250"
            assert call_args["p_weight_g"] == 250

    @pytest.mark.asyncio
    async def test_returns_list_of_variant_ids(self, sample_coffee_id, sample_variants):
        """Test that function returns list of variant_ids."""
        variant_id_1 = str(uuid4())
        variant_id_2 = str(uuid4())
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.side_effect = [variant_id_1, variant_id_2]
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=sample_variants
            )
            assert len(result) == 2
            assert variant_id_1 in result
            assert variant_id_2 in result

    @pytest.mark.asyncio
    async def test_handles_rpc_failure_gracefully(self, sample_coffee_id):
        """Test that RPC failures don't stop processing (AC: #5, #6)."""
        variants = [
            {"weight_g": 250, "sku": "TEST-SKU-1"},
            {"weight_g": 500, "sku": "TEST-SKU-2"}
        ]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.side_effect = [DatabaseError("RPC failed"), str(uuid4())]
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            # Should continue processing and return successful variant
            assert len(result) == 1
            assert mock_upsert.call_count == 2

    @pytest.mark.asyncio
    async def test_raises_error_if_variant_id_invalid(self, sample_coffee_id):
        """Test that error is raised if variant_id is invalid."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = None
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            # Should handle error gracefully and continue
            assert result == []


class TestCreateVariantRecordsEdgeCases:
    """Tests for edge case handling (AC: #6)."""

    @pytest.mark.asyncio
    async def test_handles_invalid_enum_values(self, sample_coffee_id):
        """Test that invalid enum values are handled gracefully."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "grind": "invalid_grind"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            # Should continue processing
            assert len(result) == 1
            call_args = mock_upsert.call_args[0][0]
            # Invalid grind should not be included
            assert "p_grind" not in call_args or call_args.get("p_grind") is None

    @pytest.mark.asyncio
    async def test_handles_invalid_pack_count(self, sample_coffee_id):
        """Test that invalid pack_count uses default."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "pack_count": "invalid"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            call_args = mock_upsert.call_args[0][0]
            assert call_args["p_pack_count"] == 1  # Default

    @pytest.mark.asyncio
    async def test_handles_invalid_compare_at_price(self, sample_coffee_id):
        """Test that invalid compare_at_price is skipped."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU", "compare_at_price": "invalid"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            call_args = mock_upsert.call_args[0][0]
            # Invalid price should not be included
            assert "p_compare_at_price" not in call_args or call_args.get("p_compare_at_price") is None

    @pytest.mark.asyncio
    async def test_handles_invalid_variant_type(self, sample_coffee_id):
        """Test that invalid variant type is skipped."""
        variants = ["not_a_dict", {"weight_g": 250, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            # Should process valid variant and skip invalid one
            assert len(result) == 1

    @pytest.mark.asyncio
    async def test_handles_missing_optional_fields(self, sample_coffee_id):
        """Test that missing optional fields don't cause errors."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            result = await create_variant_records(
                coffee_id=sample_coffee_id,
                variants=variants
            )
            assert len(result) == 1
            call_args = mock_upsert.call_args[0][0]
            # Required fields should be present
            assert "p_coffee_id" in call_args
            assert "p_sku" in call_args
            assert "p_weight_g" in call_args


class TestCreateVariantRecordsLogging:
    """Tests for structured logging (AC: #7)."""

    @pytest.mark.asyncio
    async def test_logs_variant_creation_summary(self, sample_coffee_id, sample_variants):
        """Test that variant creation summary is logged."""
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            with patch("src.orchestrator.run_manager._logger") as mock_logger:
                await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=sample_variants
                )
                # Check that summary log was called
                summary_calls = [call for call in mock_logger.info.call_args_list 
                                if "Variant record creation completed" in str(call)]
                assert len(summary_calls) > 0

    @pytest.mark.asyncio
    async def test_logs_availability_mapping(self, sample_coffee_id, sample_availability):
        """Test that availability mapping is logged."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            with patch("src.orchestrator.run_manager._logger") as mock_logger:
                await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants,
                    availability=sample_availability
                )
                # Check that availability mapping log was called
                mapping_calls = [call for call in mock_logger.info.call_args_list 
                               if "Availability mapping" in str(call)]
                assert len(mapping_calls) > 0

    @pytest.mark.asyncio
    async def test_logs_rpc_call_success(self, sample_coffee_id, sample_variants):
        """Test that RPC call success is logged."""
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.return_value = str(uuid4())
            with patch("src.orchestrator.run_manager._logger") as mock_logger:
                await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=sample_variants[:1]
                )
                # Check that RPC call log was called
                rpc_calls = [call for call in mock_logger.info.call_args_list 
                           if "Variant record created" in str(call)]
                assert len(rpc_calls) > 0

    @pytest.mark.asyncio
    async def test_logs_errors_for_failures(self, sample_coffee_id):
        """Test that errors are logged for RPC failures."""
        variants = [{"weight_g": 250, "sku": "TEST-SKU"}]
        with patch("src.orchestrator.run_manager.upsert_variant") as mock_upsert:
            mock_upsert.side_effect = DatabaseError("RPC failed")
            with patch("src.orchestrator.run_manager._logger") as mock_logger:
                await create_variant_records(
                    coffee_id=sample_coffee_id,
                    variants=variants
                )
                # Check that error log was called
                error_calls = [call for call in mock_logger.error.call_args_list 
                              if "RPC call failed" in str(call)]
                assert len(error_calls) > 0

