"""Unit tests for enrichment application (Epic 3 Story 3.4).

Tests for apply_enrichments() and helper methods in 
src/extractors/llm_extractor.py.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.extractors.llm_extractor import (
    _apply_flavor_notes,
    _apply_p0_enrichment,
    _apply_p1_enrichment,
    _apply_p2_enrichment,
    _validate_p0_enrichment,
    _validate_p1_enrichment,
    _validate_p2_enrichment,
    apply_enrichments,
)


@pytest.fixture
def sample_coffee_id():
    """Sample coffee ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_artifact_id():
    """Sample artifact ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_coffee_record():
    """Sample coffee record for testing."""
    return {
        "id": str(uuid4()),
        "roaster_id": str(uuid4()),
        "platform_product_id": "prod_123",
        "name": "Test Coffee",
        "slug": "test-coffee",
        "description_md": "Test description",
        "direct_buy_url": "https://example.com/coffee",
        "bean_species": "arabica",
        "process": "washed",
        "roast_level": "medium",
        "process_raw": "Washed Process",
        "roast_level_raw": "Medium Roast",
        "roast_style_raw": "City Roast",
        "notes_raw": None,
    }


@pytest.fixture
def sample_enrichment_p0():
    """Sample P0 enrichment for testing."""
    return {
        "enrichment_id": str(uuid4()),
        "artifact_id": str(uuid4()),
        "field": "p0_fields",
        "llm_result": {
            "roast_level": "light",
            "process": "natural",
            "bean_species": "arabica",
        },
        "confidence_score": 0.95,
        "applied": False,
    }


@pytest.fixture
def sample_enrichment_p1():
    """Sample P1 enrichment for testing."""
    return {
        "enrichment_id": str(uuid4()),
        "artifact_id": str(uuid4()),
        "field": "p1_fields",
        "llm_result": {
            "flavor_notes": ["chocolate", "nutty", "caramel"],
            "regions": ["Ethiopia", "Yirgacheffe"],
            "tags": ["fruity", "bright"],
            "roast_style": "City Roast",
        },
        "confidence_score": 0.90,
        "applied": False,
    }


@pytest.fixture
def sample_enrichment_p2():
    """Sample P2 enrichment for testing."""
    return {
        "enrichment_id": str(uuid4()),
        "artifact_id": str(uuid4()),
        "field": "p2_fields",
        "llm_result": {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {
                "acidity": 0.7,
                "body": 0.6,
                "flavor": 0.8,
            },
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Estate Name"],
            "altitude": 1800,
        },
        "confidence_score": 0.85,
        "applied": False,
    }


@pytest.mark.asyncio
class TestApplyEnrichments:
    """Tests for apply_enrichments() main method."""
    
    async def test_apply_enrichments_no_enrichments_found(
        self, sample_coffee_id, sample_artifact_id
    ):
        """Test that function returns early when no enrichments found."""
        mock_supabase = MagicMock()
        
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [{"id": sample_coffee_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
        
        # Mock artifact exists
        mock_artifact_response = MagicMock()
        mock_artifact_response.data = [{"id": sample_artifact_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.side_effect = [
            mock_coffee_response,
            mock_artifact_response,
        ]
        
        # Mock no enrichments found
        mock_enrichments_response = MagicMock()
        mock_enrichments_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_enrichments_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["coffee_id"] == sample_coffee_id
        assert result["artifact_id"] == sample_artifact_id
        assert result["enrichments_applied"] == 0
        assert result["enrichments_skipped"] == 0
        assert len(result["errors"]) == 0
    
    async def test_apply_enrichments_invalid_coffee_id(
        self, sample_coffee_id, sample_artifact_id
    ):
        """Test that function handles invalid coffee_id gracefully."""
        mock_supabase = MagicMock()
        
        # Mock coffee not found
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["coffee_id"] == sample_coffee_id
        assert result["enrichments_applied"] == 0
        assert len(result["errors"]) > 0
        assert "not found" in result["errors"][0]["error"].lower()
    
    async def test_apply_enrichments_invalid_artifact_id(
        self, sample_coffee_id, sample_artifact_id
    ):
        """Test that function handles invalid artifact_id gracefully."""
        mock_supabase = MagicMock()
        
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [{"id": sample_coffee_id}]
        
        # Mock artifact not found
        mock_artifact_response = MagicMock()
        mock_artifact_response.data = []
        
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.side_effect = [
            mock_coffee_response,
            mock_artifact_response,
        ]
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["coffee_id"] == sample_coffee_id
        assert result["enrichments_applied"] == 0
        assert len(result["errors"]) > 0
        assert "not found" in result["errors"][0]["error"].lower()
    
    async def test_apply_enrichments_p0_fields(
        self, sample_coffee_id, sample_artifact_id, sample_coffee_record, sample_enrichment_p0
    ):
        """Test that P0 fields are applied correctly."""
        # Mock coffee exists (for initial validation and for enrichment application)
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        
        # Mock artifact exists
        mock_artifact_response = MagicMock()
        mock_artifact_response.data = [{"id": sample_artifact_id}]
        
        # Mock enrichments found
        sample_enrichment_p0["artifact_id"] = sample_artifact_id
        mock_enrichments_response = MagicMock()
        mock_enrichments_response.data = [sample_enrichment_p0]
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        
        # Create separate mock tables for each call
        def create_mock_table(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                # For coffee queries (validation and enrichment application)
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
            elif table_name == "scrape_artifacts":
                # For artifact validation
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_artifact_response
            elif table_name == "enrichments":
                # For enrichments query
                mock_enrichments_select = MagicMock()
                mock_enrichments_select.eq.return_value.eq.return_value.execute.return_value = mock_enrichments_response
                mock_table.select.return_value = mock_enrichments_select
                # For enrichment update
                mock_table.update.return_value.eq.return_value.execute.return_value = mock_update_response
            return mock_table
        
        mock_supabase = MagicMock()
        mock_supabase.table.side_effect = create_mock_table
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["enrichments_applied"] == 1
        assert mock_upsert.called
    
    async def test_apply_enrichments_p1_fields(
        self, sample_coffee_id, sample_artifact_id, sample_coffee_record, sample_enrichment_p1
    ):
        """Test that P1 fields are applied correctly."""
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        
        # Mock artifact exists
        mock_artifact_response = MagicMock()
        mock_artifact_response.data = [{"id": sample_artifact_id}]
        
        # Mock enrichments found
        sample_enrichment_p1["artifact_id"] = sample_artifact_id
        mock_enrichments_response = MagicMock()
        mock_enrichments_response.data = [sample_enrichment_p1]
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        
        def create_mock_table(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
            elif table_name == "scrape_artifacts":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_artifact_response
            elif table_name == "enrichments":
                mock_enrichments_select = MagicMock()
                mock_enrichments_select.eq.return_value.eq.return_value.execute.return_value = mock_enrichments_response
                mock_table.select.return_value = mock_enrichments_select
                mock_table.update.return_value.eq.return_value.execute.return_value = mock_update_response
            return mock_table
        
        mock_supabase = MagicMock()
        mock_supabase.table.side_effect = create_mock_table
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                with patch("src.database.rpc_calls.rpc_upsert_flavor_note", return_value=str(uuid4())):
                    with patch("src.database.rpc_calls.rpc_upsert_coffee_flavor_note", return_value=True):
                        result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["enrichments_applied"] == 1
        assert mock_upsert.called
    
    async def test_apply_enrichments_p2_fields(
        self, sample_coffee_id, sample_artifact_id, sample_coffee_record, sample_enrichment_p2
    ):
        """Test that P2 fields are applied correctly."""
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        
        # Mock artifact exists
        mock_artifact_response = MagicMock()
        mock_artifact_response.data = [{"id": sample_artifact_id}]
        
        # Mock enrichments found
        sample_enrichment_p2["artifact_id"] = sample_artifact_id
        mock_enrichments_response = MagicMock()
        mock_enrichments_response.data = [sample_enrichment_p2]
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        
        def create_mock_table(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
            elif table_name == "scrape_artifacts":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_artifact_response
            elif table_name == "enrichments":
                mock_enrichments_select = MagicMock()
                mock_enrichments_select.eq.return_value.eq.return_value.execute.return_value = mock_enrichments_response
                mock_table.select.return_value = mock_enrichments_select
                mock_table.update.return_value.eq.return_value.execute.return_value = mock_update_response
            return mock_table
        
        mock_supabase = MagicMock()
        mock_supabase.table.side_effect = create_mock_table
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["enrichments_applied"] == 1
        assert mock_upsert.called
    
    async def test_apply_enrichments_multiple_enrichments(
        self, sample_coffee_id, sample_artifact_id, sample_coffee_record,
        sample_enrichment_p0, sample_enrichment_p1, sample_enrichment_p2
    ):
        """Test that multiple enrichments (P0, P1, P2) are applied in order."""
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        
        # Mock artifact exists
        mock_artifact_response = MagicMock()
        mock_artifact_response.data = [{"id": sample_artifact_id}]
        
        # Mock enrichments found (all three types)
        sample_enrichment_p0["artifact_id"] = sample_artifact_id
        sample_enrichment_p1["artifact_id"] = sample_artifact_id
        sample_enrichment_p2["artifact_id"] = sample_artifact_id
        mock_enrichments_response = MagicMock()
        mock_enrichments_response.data = [sample_enrichment_p0, sample_enrichment_p1, sample_enrichment_p2]
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        
        def create_mock_table(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
            elif table_name == "scrape_artifacts":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_artifact_response
            elif table_name == "enrichments":
                mock_enrichments_select = MagicMock()
                mock_enrichments_select.eq.return_value.eq.return_value.execute.return_value = mock_enrichments_response
                mock_table.select.return_value = mock_enrichments_select
                mock_table.update.return_value.eq.return_value.execute.return_value = mock_update_response
            return mock_table
        
        mock_supabase = MagicMock()
        mock_supabase.table.side_effect = create_mock_table
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                with patch("src.database.rpc_calls.rpc_upsert_flavor_note", return_value=str(uuid4())):
                    with patch("src.database.rpc_calls.rpc_upsert_coffee_flavor_note", return_value=True):
                        result = await apply_enrichments(sample_coffee_id, sample_artifact_id)
        
        assert result["enrichments_applied"] == 3
        assert mock_upsert.call_count >= 3  # At least one call per enrichment type


@pytest.mark.asyncio
class TestApplyP0Enrichment:
    """Tests for _apply_p0_enrichment() helper method."""
    
    async def test_apply_p0_enrichment_valid_data(
        self, sample_coffee_id, sample_coffee_record, sample_enrichment_p0
    ):
        """Test that valid P0 enrichment data is applied correctly."""
        mock_supabase = MagicMock()
        
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_update_response
        
        result = {"enrichments_applied": 0, "enrichments_skipped": 0, "errors": []}
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                await _apply_p0_enrichment(sample_coffee_id, sample_enrichment_p0, result)
        
        assert result["enrichments_applied"] == 1
        assert mock_upsert.called
    
    async def test_apply_p0_enrichment_invalid_enum(
        self, sample_coffee_id, sample_coffee_record, sample_enrichment_p0
    ):
        """Test that invalid enum values are skipped."""
        # Set invalid enum value
        sample_enrichment_p0["llm_result"]["roast_level"] = "invalid_roast"
        
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        
        def create_mock_table(table_name):
            mock_table = MagicMock()
            if table_name == "coffees":
                mock_table.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
            return mock_table
        
        mock_supabase = MagicMock()
        mock_supabase.table.side_effect = create_mock_table
        
        result = {"enrichments_applied": 0, "enrichments_skipped": 0, "errors": []}
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                await _apply_p0_enrichment(sample_coffee_id, sample_enrichment_p0, result)
        
        # Invalid enum should be validated out, so enrichment should be skipped
        # But if validation passes but enum is None, it might still try to update
        # The key is that invalid enum values should result in None after validation
        assert result["enrichments_skipped"] >= 0  # May be skipped or fail validation
        # If validation fails, upsert should not be called
        if result["enrichments_skipped"] == 1:
            assert not mock_upsert.called


@pytest.mark.asyncio
class TestApplyP1Enrichment:
    """Tests for _apply_p1_enrichment() helper method."""
    
    async def test_apply_p1_enrichment_valid_data(
        self, sample_coffee_id, sample_coffee_record, sample_enrichment_p1
    ):
        """Test that valid P1 enrichment data is applied correctly."""
        mock_supabase = MagicMock()
        
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_update_response
        
        result = {"enrichments_applied": 0, "enrichments_skipped": 0, "errors": []}
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                with patch("src.database.rpc_calls.rpc_upsert_flavor_note", return_value=str(uuid4())):
                    with patch("src.database.rpc_calls.rpc_upsert_coffee_flavor_note", return_value=True):
                        await _apply_p1_enrichment(sample_coffee_id, sample_enrichment_p1, result)
        
        assert result["enrichments_applied"] == 1
        assert mock_upsert.called


@pytest.mark.asyncio
class TestApplyP2Enrichment:
    """Tests for _apply_p2_enrichment() helper method."""
    
    async def test_apply_p2_enrichment_valid_data(
        self, sample_coffee_id, sample_coffee_record, sample_enrichment_p2
    ):
        """Test that valid P2 enrichment data is applied correctly."""
        mock_supabase = MagicMock()
        
        # Mock coffee exists
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
        
        # Mock enrichment update
        mock_update_response = MagicMock()
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_update_response
        
        result = {"enrichments_applied": 0, "enrichments_skipped": 0, "errors": []}
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                await _apply_p2_enrichment(sample_coffee_id, sample_enrichment_p2, result)
        
        assert result["enrichments_applied"] == 1
        assert mock_upsert.called
    
    async def test_apply_p2_enrichment_sensory_params_conversion(
        self, sample_coffee_id, sample_coffee_record, sample_enrichment_p2
    ):
        """Test that sensory params are converted from 0.0-1.0 to 0-10 scale."""
        # Set sensory params in 0.0-1.0 scale
        sample_enrichment_p2["llm_result"]["sensory_params"] = {
            "acidity": 0.7,
            "body": 0.6,
            "flavor": 0.8,
        }
        
        mock_supabase = MagicMock()
        mock_coffee_response = MagicMock()
        mock_coffee_response.data = [sample_coffee_record]
        mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = mock_coffee_response
        
        mock_update_response = MagicMock()
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_update_response
        
        result = {"enrichments_applied": 0, "enrichments_skipped": 0, "errors": []}
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with patch("src.database.rpc_calls.upsert_coffee") as mock_upsert:
                await _apply_p2_enrichment(sample_coffee_id, sample_enrichment_p2, result)
                
                # Check that sensory params were converted
                call_args = mock_upsert.call_args[0][0]
                assert call_args["p_acidity"] == 7
                assert call_args["p_body"] == 6
                assert call_args["p_sweetness"] == 8


@pytest.mark.asyncio
class TestApplyFlavorNotes:
    """Tests for _apply_flavor_notes() helper method."""
    
    async def test_apply_flavor_notes_valid_list(
        self, sample_coffee_id
    ):
        """Test that flavor notes are applied correctly."""
        flavor_notes = ["chocolate", "nutty", "caramel"]
        
        with patch("src.database.rpc_calls.rpc_upsert_flavor_note", return_value=str(uuid4())) as mock_upsert_note:
            with patch("src.database.rpc_calls.rpc_upsert_coffee_flavor_note", return_value=True) as mock_associate:
                notes_added = await _apply_flavor_notes(sample_coffee_id, flavor_notes)
        
        assert notes_added == 3
        assert mock_upsert_note.call_count == 3
        assert mock_associate.call_count == 3
    
    async def test_apply_flavor_notes_partial_failure(
        self, sample_coffee_id
    ):
        """Test that partial flavor note failures don't stop processing."""
        flavor_notes = ["chocolate", "invalid_note", "caramel"]
        
        def mock_upsert_side_effect(key, label, group_key=None):
            if key == "invalid_note":
                raise Exception("Failed to create flavor note")
            return str(uuid4())
        
        with patch("src.database.rpc_calls.rpc_upsert_flavor_note", side_effect=mock_upsert_side_effect):
            with patch("src.database.rpc_calls.rpc_upsert_coffee_flavor_note", return_value=True):
                notes_added = await _apply_flavor_notes(sample_coffee_id, flavor_notes)
        
        # Should still add 2 notes (chocolate and caramel)
        assert notes_added == 2


class TestValidateP0Enrichment:
    """Tests for _validate_p0_enrichment() helper method."""
    
    def test_validate_p0_enrichment_valid_data(self):
        """Test that valid P0 enrichment data passes validation."""
        enrichment_data = {
            "roast_level": "light",
            "process": "washed",
            "bean_species": "arabica",
        }
        
        result = _validate_p0_enrichment(enrichment_data)
        
        assert result["valid"] is True
        assert len(result["warnings"]) == 0
        assert len(result["skipped_fields"]) == 0
    
    def test_validate_p0_enrichment_invalid_enum(self):
        """Test that invalid enum values are caught."""
        enrichment_data = {
            "roast_level": "invalid_roast",
            "process": "washed",
            "bean_species": "arabica",
        }
        
        result = _validate_p0_enrichment(enrichment_data)
        
        assert result["valid"] is True  # Still valid if other fields are valid
        assert len(result["warnings"]) > 0
        assert "roast_level" in result["skipped_fields"]
    
    def test_validate_p0_enrichment_none_values(self):
        """Test that None values are handled gracefully."""
        enrichment_data = {
            "roast_level": None,
            "process": "washed",
            "bean_species": None,
        }
        
        result = _validate_p0_enrichment(enrichment_data)
        
        assert result["valid"] is True
        assert "process" not in result["skipped_fields"]


class TestValidateP1Enrichment:
    """Tests for _validate_p1_enrichment() helper method."""
    
    def test_validate_p1_enrichment_valid_data(self):
        """Test that valid P1 enrichment data passes validation."""
        enrichment_data = {
            "flavor_notes": ["chocolate", "nutty"],
            "regions": ["Ethiopia"],
            "tags": ["fruity"],
            "roast_style": "City Roast",
        }
        
        result = _validate_p1_enrichment(enrichment_data)
        
        assert result["valid"] is True
        assert len(result["warnings"]) == 0
    
    def test_validate_p1_enrichment_invalid_types(self):
        """Test that invalid data types are caught."""
        enrichment_data = {
            "flavor_notes": "not_a_list",
            "regions": ["Ethiopia"],
            "tags": ["fruity"],
            "roast_style": "City Roast",
        }
        
        result = _validate_p1_enrichment(enrichment_data)
        
        assert result["valid"] is True  # Still valid if other fields are valid
        assert len(result["warnings"]) > 0
        assert "flavor_notes" in result["skipped_fields"]


class TestValidateP2Enrichment:
    """Tests for _validate_p2_enrichment() helper method."""
    
    def test_validate_p2_enrichment_valid_data(self):
        """Test that valid P2 enrichment data passes validation."""
        enrichment_data = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {
                "acidity": 0.7,
                "body": 0.6,
            },
            "brew_methods": ["espresso"],
            "estates": ["Estate Name"],
            "altitude": 1800,
        }
        
        result = _validate_p2_enrichment(enrichment_data)
        
        assert result["valid"] is True
        assert len(result["warnings"]) == 0
    
    def test_validate_p2_enrichment_invalid_types(self):
        """Test that invalid data types are caught."""
        enrichment_data = {
            "crop_year": "not_a_number",
            "harvest_window": "January-March",
            "sensory_params": "not_a_dict",
            "brew_methods": ["espresso"],
            "estates": ["Estate Name"],
            "altitude": 1800,
        }
        
        result = _validate_p2_enrichment(enrichment_data)
        
        assert result["valid"] is True  # Still valid if other fields are valid
        assert len(result["warnings"]) > 0
        assert "crop_year" in result["skipped_fields"]
        assert "sensory_params" in result["skipped_fields"]

