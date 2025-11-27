"""Unit tests for coffee record creation (Epic 4 Story 4.2).

Tests for create_coffee_record() method in src/orchestrator/run_manager.py.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.adapters.base import Product
from src.orchestrator.run_manager import create_coffee_record
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_product():
    """Sample Product dataclass for testing."""
    return Product(
        platform_product_id="prod_123",
        name="Ethiopian Yirgacheffe",
        handle="ethiopian-yirgacheffe",
        description="A bright and fruity coffee with notes of blueberry",
        variants=[],
        images=["https://roaster.com/images/coffee.jpg"],
        url="https://roaster.com/coffee/ethiopian-yirgacheffe"
    )


@pytest.fixture
def sample_roaster_id():
    """Sample roaster ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_classification():
    """Sample classification result for testing."""
    return {
        "is_coffee": True,
        "confidence": 0.95,
        "reason": "Product name and description indicate coffee"
    }


@pytest.fixture
def sample_availability():
    """Sample availability verification result for testing."""
    return {
        "available": True,
        "status": "available",
        "confidence": 0.90,
        "indicators": ["in_stock", "purchasable"]
    }


@pytest.fixture
def sample_enrichments():
    """Sample enrichment data for testing."""
    return {
        "bean_species": "arabica",
        "process": "washed",
        "roast_level": "light",
        "process_raw": "Washed Process",
        "roast_level_raw": "Light Roast",
        "roast_style_raw": "City Roast",
        "tags": ["fruity", "bright", "blueberry"],
        "region": "Yirgacheffe",
        "country": "Ethiopia",
        "altitude": 1700,
        "sensory_params": {
            "acidity": 0.8,
            "body": 0.6,
            "sweetness": 0.7,
            "bitterness": 0.3,
            "aftertaste": 0.9,
            "clarity": 0.85
        },
        "crop_year": 2023
    }


class TestCreateCoffeeRecordInputValidation:
    """Tests for input validation (AC: #9)."""

    @pytest.mark.asyncio
    async def test_raises_error_if_product_is_none(self, sample_roaster_id, sample_classification):
        """Test that ValueError is raised if product is None."""
        with pytest.raises(ValueError, match="product parameter cannot be None"):
            await create_coffee_record(
                product=None,
                roaster_id=sample_roaster_id,
                classification=sample_classification,
                enrichments={}
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_roaster_id_is_empty(self, sample_product, sample_classification):
        """Test that ValueError is raised if roaster_id is empty."""
        with pytest.raises(ValueError, match="roaster_id must be a non-empty string"):
            await create_coffee_record(
                product=sample_product,
                roaster_id="",
                classification=sample_classification,
                enrichments={}
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_classification_is_none(self, sample_product, sample_roaster_id):
        """Test that ValueError is raised if classification is None."""
        with pytest.raises(ValueError, match="classification parameter cannot be None"):
            await create_coffee_record(
                product=sample_product,
                roaster_id=sample_roaster_id,
                classification=None,
                enrichments={}
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_classification_missing_is_coffee(self, sample_product, sample_roaster_id):
        """Test that ValueError is raised if classification missing is_coffee."""
        with pytest.raises(ValueError, match="classification must contain 'is_coffee' field"):
            await create_coffee_record(
                product=sample_product,
                roaster_id=sample_roaster_id,
                classification={},
                enrichments={}
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_is_coffee_not_boolean(self, sample_product, sample_roaster_id):
        """Test that ValueError is raised if is_coffee is not boolean."""
        with pytest.raises(ValueError, match=r"classification\['is_coffee'\] must be a boolean"):
            await create_coffee_record(
                product=sample_product,
                roaster_id=sample_roaster_id,
                classification={"is_coffee": "true"},
                enrichments={}
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_enrichments_is_none(self, sample_product, sample_roaster_id, sample_classification):
        """Test that ValueError is raised if enrichments is None."""
        with pytest.raises(ValueError, match="enrichments parameter cannot be None"):
            await create_coffee_record(
                product=sample_product,
                roaster_id=sample_roaster_id,
                classification=sample_classification,
                enrichments=None
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_product_id_missing(self, sample_roaster_id, sample_classification):
        """Test that ValueError is raised if product.platform_product_id is missing."""
        product = Product(
            platform_product_id="",
            name="Test Coffee",
            handle="test-coffee",
            description="Test",
            variants=[],
            images=[],
            url="https://example.com"
        )
        with pytest.raises(ValueError, match="product.platform_product_id is required"):
            await create_coffee_record(
                product=product,
                roaster_id=sample_roaster_id,
                classification=sample_classification,
                enrichments={}
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_product_name_missing(self, sample_roaster_id, sample_classification):
        """Test that ValueError is raised if product.name is missing."""
        product = Product(
            platform_product_id="prod_123",
            name="",
            handle="test-coffee",
            description="Test",
            variants=[],
            images=[],
            url="https://example.com"
        )
        with pytest.raises(ValueError, match="product.name is required"):
            await create_coffee_record(
                product=product,
                roaster_id=sample_roaster_id,
                classification=sample_classification,
                enrichments={}
            )


class TestCreateCoffeeRecordClassificationIntegration:
    """Tests for classification integration (AC: #2, #10)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_returns_none_if_is_coffee_false(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_enrichments
    ):
        """Test that None is returned if is_coffee is False (AC: #10)."""
        classification = {"is_coffee": False, "confidence": 0.95}
        
        result = await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=classification,
            enrichments=sample_enrichments
        )
        
        assert result is None
        mock_upsert_coffee.assert_not_called()
        mock_apply_enrichments.assert_not_called()

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_proceeds_if_is_coffee_true(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that coffee record is created if is_coffee is True."""
        mock_upsert_coffee.return_value = str(uuid4())
        mock_apply_enrichments.return_value = {"enrichments_applied": 1}
        
        result = await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        assert result is not None
        mock_upsert_coffee.assert_called_once()

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager._logger")
    async def test_logs_classification_integration(
        self, mock_logger, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that classification integration is logged (AC: #2)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        # Check that classification integration was logged
        log_calls = [call[0][0] for call in mock_logger.info.call_args_list]
        assert "Classification integration" in log_calls


class TestCreateCoffeeRecordAvailabilityMapping:
    """Tests for availability mapping (AC: #3)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_maps_not_found_to_discontinued(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that 'not_found' maps to 'discontinued' (AC: #3)."""
        availability = {"status": "not_found", "available": False}
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            availability=availability,
            enrichments=sample_enrichments
        )
        
        # Check that p_status was set to "discontinued"
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_status"] == "discontinued"

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_maps_sold_out_to_active(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that 'sold_out' maps to 'active' (AC: #3)."""
        availability = {"status": "sold_out", "available": False}
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            availability=availability,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_status"] == "active"

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_maps_available_to_active(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that 'available' maps to 'active' (AC: #3)."""
        availability = {"status": "available", "available": True}
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            availability=availability,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_status"] == "active"

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_defaults_to_active_if_availability_none(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that p_status defaults to 'active' if availability is None (AC: #3)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            availability=None,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_status"] == "active"


class TestCreateCoffeeRecordEnrichmentExtraction:
    """Tests for enrichment extraction (AC: #4)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_extracts_p0_fields(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that P0 fields are extracted from enrichments (AC: #4)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_bean_species"] == "arabica"
        assert call_args["p_process"] == "washed"
        assert call_args["p_roast_level"] == "light"
        assert call_args["p_process_raw"] == "Washed Process"
        assert call_args["p_roast_level_raw"] == "Light Roast"
        assert call_args["p_roast_style_raw"] == "City Roast"

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_extracts_p1_fields(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that P1 fields are extracted from enrichments (AC: #4)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_tags"] == ["fruity", "bright", "blueberry"]
        assert call_args["p_region"] == "Yirgacheffe"
        assert call_args["p_country"] == "Ethiopia"

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_extracts_p2_fields(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that P2 fields are extracted from enrichments (AC: #4)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_altitude"] == 1700
        assert call_args["p_acidity"] == 8.0  # 0.8 * 10
        assert call_args["p_body"] == 6.0  # 0.6 * 10
        assert call_args["p_sweetness"] == 7.0  # 0.7 * 10
        assert call_args["p_bitterness"] == 3.0  # 0.3 * 10
        assert call_args["p_aftertaste"] == 9.0  # 0.9 * 10
        assert call_args["p_clarity"] == 8.5  # 0.85 * 10
        assert call_args["p_crop_year"] == 2023

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_handles_missing_enrichments_gracefully(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification
    ):
        """Test that missing enrichments are handled gracefully (AC: #4, #7)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments={}  # Empty enrichments
        )
        
        # Should not raise exception
        mock_upsert_coffee.assert_called_once()


class TestCreateCoffeeRecordRPCCall:
    """Tests for RPC call (AC: #5)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_calls_upsert_coffee_with_all_parameters(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that upsert_coffee is called with all required and optional parameters (AC: #5)."""
        coffee_id = str(uuid4())
        mock_upsert_coffee.return_value = coffee_id
        
        result = await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        assert result == coffee_id
        mock_upsert_coffee.assert_called_once()
        
        # Verify required parameters are present
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_roaster_id"] == sample_roaster_id
        assert call_args["p_platform_product_id"] == sample_product.platform_product_id
        assert call_args["p_name"] == sample_product.name
        assert call_args["p_slug"] == sample_product.handle
        assert call_args["p_description_md"] == sample_product.description
        assert call_args["p_direct_buy_url"] == sample_product.url

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_raises_error_if_coffee_id_is_empty(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that ValueError is raised if coffee_id is empty (AC: #5)."""
        mock_upsert_coffee.return_value = ""
        
        with pytest.raises(ValueError, match="RPC call returned empty coffee_id"):
            await create_coffee_record(
                product=sample_product,
                roaster_id=sample_roaster_id,
                classification=sample_classification,
                enrichments=sample_enrichments
            )

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_logs_rpc_call(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that RPC call is logged (AC: #5)."""
        coffee_id = str(uuid4())
        mock_upsert_coffee.return_value = coffee_id
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        # Check that RPC call was logged
        log_calls = [call[0][0] for call in mock_logger.info.call_args_list]
        assert "Coffee record created" in log_calls

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_logs_error_on_rpc_failure(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that RPC failure is logged (AC: #7)."""
        mock_upsert_coffee.side_effect = DatabaseError("RPC call failed")
        
        with pytest.raises(DatabaseError):
            await create_coffee_record(
                product=sample_product,
                roaster_id=sample_roaster_id,
                classification=sample_classification,
                enrichments=sample_enrichments
            )
        
        # Check that error was logged
        mock_logger.error.assert_called()


class TestCreateCoffeeRecordEnrichmentApplication:
    """Tests for enrichment application (AC: #6)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    async def test_applies_enrichments_with_artifact_id(
        self, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that enrichments are applied with artifact_id (AC: #6)."""
        coffee_id = str(uuid4())
        artifact_id = str(uuid4())
        mock_upsert_coffee.return_value = coffee_id
        mock_apply_enrichments.return_value = {"enrichments_applied": 1}
        
        # Set artifact_id in enrichments
        sample_enrichments["artifact_id"] = artifact_id
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        mock_apply_enrichments.assert_called_once_with(coffee_id, artifact_id)

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_skips_enrichment_if_artifact_id_missing(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that enrichment application is skipped if artifact_id is missing (AC: #6, #7)."""
        coffee_id = str(uuid4())
        mock_upsert_coffee.return_value = coffee_id
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        mock_apply_enrichments.assert_not_called()
        # Check that warning was logged
        log_calls = [call[0][0] for call in mock_logger.warning.call_args_list]
        assert any("Missing artifact_id" in call for call in log_calls)

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_continues_on_enrichment_application_failure(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that processing continues if enrichment application fails (AC: #7)."""
        coffee_id = str(uuid4())
        artifact_id = str(uuid4())
        mock_upsert_coffee.return_value = coffee_id
        mock_apply_enrichments.side_effect = Exception("Enrichment application failed")
        # Set artifact_id in enrichments (Product dataclass doesn't have artifact_id attribute)
        sample_enrichments["artifact_id"] = artifact_id
        
        # Should not raise exception
        result = await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        assert result == coffee_id
        # Check that warning was logged
        mock_logger.warning.assert_called()


class TestCreateCoffeeRecordEdgeCases:
    """Tests for edge case handling (AC: #7)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_generates_slug_if_handle_missing(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that slug is generated if handle is missing (AC: #7)."""
        product = Product(
            platform_product_id="prod_123",
            name="Ethiopian Yirgacheffe",
            handle="",  # Missing handle
            description="Test",
            variants=[],
            images=[],
            url="https://example.com"
        )
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_slug"] == "ethiopian-yirgacheffe"  # Generated from name

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_handles_invalid_enum_values(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification
    ):
        """Test that invalid enum values are handled gracefully (AC: #7)."""
        enrichments = {
            "bean_species": "invalid_species",
            "process": "invalid_process",
            "roast_level": "invalid_roast"
        }
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        # Invalid enum values should be None
        assert call_args["p_bean_species"] is None
        assert call_args["p_process"] is None
        assert call_args["p_roast_level"] is None

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_stores_source_raw_as_json(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_enrichments
    ):
        """Test that source_raw is stored as JSON (AC: #1)."""
        mock_upsert_coffee.return_value = str(uuid4())
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            enrichments=sample_enrichments
        )
        
        call_args = mock_upsert_coffee.call_args[0][0]
        assert call_args["p_source_raw"] is not None
        # Verify it's valid JSON
        source_data = json.loads(call_args["p_source_raw"])
        assert source_data["platform_product_id"] == sample_product.platform_product_id
        assert source_data["name"] == sample_product.name


class TestCreateCoffeeRecordLogging:
    """Tests for structured logging (AC: #8)."""

    @pytest.mark.asyncio
    @patch("src.orchestrator.run_manager.upsert_coffee")
    @patch("src.orchestrator.run_manager.apply_enrichments")
    @patch("src.orchestrator.run_manager._logger")
    async def test_logs_coffee_creation_results(
        self, mock_logger, mock_apply_enrichments, mock_upsert_coffee,
        sample_product, sample_roaster_id, sample_classification, sample_availability, sample_enrichments
    ):
        """Test that coffee creation results are logged (AC: #8)."""
        coffee_id = str(uuid4())
        mock_upsert_coffee.return_value = coffee_id
        
        await create_coffee_record(
            product=sample_product,
            roaster_id=sample_roaster_id,
            classification=sample_classification,
            availability=sample_availability,
            enrichments=sample_enrichments
        )
        
        # Check that final log includes all context fields
        log_calls = mock_logger.info.call_args_list
        final_log = None
        for call in log_calls:
            if call[0][0] == "Coffee record creation completed":
                final_log = call
                break
        
        assert final_log is not None
        extra = final_log[1]["extra"]
        assert extra["coffee_id"] == coffee_id
        assert extra["product_name"] == sample_product.name
        assert extra["is_coffee"] == sample_classification["is_coffee"]
        assert extra["status"] == "active"
        assert extra["availability_status"] == sample_availability["status"]
        assert extra["roaster_id"] == sample_roaster_id
        assert extra["platform_product_id"] == sample_product.platform_product_id

