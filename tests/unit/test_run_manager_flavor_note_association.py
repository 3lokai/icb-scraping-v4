"""Unit tests for flavor note association (Epic 4 Story 4.6).

Tests for associate_flavor_notes() method in src/orchestrator/run_manager.py.
"""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from src.orchestrator.run_manager import associate_flavor_notes
from src.utils.errors import DatabaseError


@pytest.fixture
def sample_coffee_id():
    """Sample coffee ID for testing."""
    return str(uuid4())


@pytest.fixture
def sample_flavor_notes():
    """Sample flavor notes for testing."""
    return ["Chocolate", "Nutty", "Caramel", "Fruity"]


@pytest.fixture
def sample_flavor_note_id():
    """Sample flavor note ID for testing."""
    return str(uuid4())




class TestAssociateFlavorNotesInputValidation:
    """Tests for input validation (AC: #2)."""

    @pytest.mark.asyncio
    async def test_raises_error_if_coffee_id_is_none(self):
        """Test that ValueError is raised if coffee_id is None."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await associate_flavor_notes(
                coffee_id=None,
                flavor_notes=[]
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_coffee_id_is_empty(self):
        """Test that ValueError is raised if coffee_id is empty."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await associate_flavor_notes(
                coffee_id="",
                flavor_notes=[]
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_flavor_notes_is_none(self, sample_coffee_id):
        """Test that ValueError is raised if flavor_notes is None."""
        with pytest.raises(ValueError, match="flavor_notes parameter cannot be None"):
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=None
            )

    @pytest.mark.asyncio
    async def test_raises_error_if_flavor_notes_is_not_list(self, sample_coffee_id):
        """Test that ValueError is raised if flavor_notes is not a list."""
        with pytest.raises(ValueError, match="flavor_notes must be a list"):
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes={}
            )

    @pytest.mark.asyncio
    async def test_handles_empty_flavor_notes_list(self, sample_coffee_id):
        """Test that empty flavor notes list returns empty list (AC: #2, #6)."""
        with patch("src.orchestrator.run_manager._logger") as mock_logger:
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=[]
            )
            assert result == []
            # Verify info log for empty list
            mock_logger.info.assert_called()
            call_args = mock_logger.info.call_args
            assert "No flavor notes to associate" in call_args[0][0] or "no_flavor_notes" in str(call_args[1].get("extra", {}))

    @pytest.mark.asyncio
    async def test_skips_invalid_flavor_notes(self, sample_coffee_id):
        """Test that invalid flavor notes are skipped (AC: #2, #6)."""
        flavor_notes = ["Chocolate", None, "", "  ", "Nutty", 123]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should only process valid flavor notes (Chocolate, Nutty)
            assert len(result) == 2
            # Verify that rpc_upsert_flavor_note was called for valid notes
            assert mock_upsert_flavor.call_count == 2
            # Verify that flavor_note_ids are returned
            assert result == [flavor_note_id, flavor_note_id]


class TestAssociateFlavorNotesNormalization:
    """Tests for flavor note normalization (AC: #3)."""

    @pytest.mark.asyncio
    async def test_normalizes_flavor_note_names(self, sample_coffee_id):
        """Test that flavor note names are normalized (lowercase, trim whitespace) (AC: #3)."""
        flavor_notes = ["  Chocolate  ", "NUTTY", "  Caramel  "]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Verify normalization: key should be lowercase, label should preserve original
            calls = mock_upsert_flavor.call_args_list
            assert len(calls) == 3
            
            # Check first call: "  Chocolate  " -> key="chocolate", label="Chocolate"
            assert calls[0][1]["key"] == "chocolate"
            assert calls[0][1]["label"] == "Chocolate"
            
            # Check second call: "NUTTY" -> key="nutty", label="Nutty"
            assert calls[1][1]["key"] == "nutty"
            assert calls[1][1]["label"] == "NUTTY"
            
            # Check third call: "  Caramel  " -> key="caramel", label="Caramel"
            assert calls[2][1]["key"] == "caramel"
            assert calls[2][1]["label"] == "Caramel"

    @pytest.mark.asyncio
    async def test_preserves_original_name_for_label(self, sample_coffee_id):
        """Test that original flavor note name is preserved for p_label (AC: #3)."""
        flavor_notes = ["Chocolate"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Verify that label preserves original name
            mock_upsert_flavor.assert_called_once()
            call_kwargs = mock_upsert_flavor.call_args[1]
            assert call_kwargs["key"] == "chocolate"  # Normalized
            assert call_kwargs["label"] == "Chocolate"  # Original preserved


class TestAssociateFlavorNotesFlavorNoteCreation:
    """Tests for flavor note existence check and creation (AC: #4)."""

    @pytest.mark.asyncio
    async def test_calls_rpc_upsert_flavor_note(self, sample_coffee_id, sample_flavor_notes):
        """Test that rpc_upsert_flavor_note is called for each flavor note (AC: #4)."""
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=sample_flavor_notes
            )
            
            # Verify rpc_upsert_flavor_note was called for each flavor note
            assert mock_upsert_flavor.call_count == len(sample_flavor_notes)

    @pytest.mark.asyncio
    async def test_validates_flavor_note_id_not_empty(self, sample_coffee_id):
        """Test that empty flavor_note_id raises error (AC: #4)."""
        flavor_notes = ["Chocolate"]
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            
            mock_upsert_flavor.return_value = ""
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should skip this flavor note and log error
            assert result == []
            # Verify error was logged
            mock_logger.error.assert_called()

    @pytest.mark.asyncio
    async def test_handles_rpc_failure_for_flavor_note_creation(self, sample_coffee_id):
        """Test that RPC failure for flavor note creation is handled gracefully (AC: #4, #6)."""
        flavor_notes = ["Chocolate", "Nutty"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            
            # First call succeeds, second call fails
            mock_upsert_flavor.side_effect = [flavor_note_id, DatabaseError("RPC call failed")]
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should process first flavor note, skip second
            assert len(result) == 1
            assert result[0] == flavor_note_id
            # Verify error was logged for second flavor note
            error_calls = [call for call in mock_logger.error.call_args_list if "RPC call failed for flavor note creation" in str(call)]
            assert len(error_calls) > 0


class TestAssociateFlavorNotesAssociation:
    """Tests for flavor note association (AC: #5)."""

    @pytest.mark.asyncio
    async def test_calls_rpc_upsert_coffee_flavor_note(self, sample_coffee_id, sample_flavor_notes):
        """Test that rpc_upsert_coffee_flavor_note is called for each flavor note (AC: #5)."""
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=sample_flavor_notes
            )
            
            # Verify rpc_upsert_coffee_flavor_note was called for each flavor note
            assert mock_upsert_assoc.call_count == len(sample_flavor_notes)
            
            # Verify correct parameters
            for call in mock_upsert_assoc.call_args_list:
                assert call[1]["coffee_id"] == sample_coffee_id
                assert call[1]["flavor_note_id"] == flavor_note_id

    @pytest.mark.asyncio
    async def test_handles_duplicate_associations_gracefully(self, sample_coffee_id):
        """Test that duplicate associations are handled gracefully (AC: #5, #6)."""
        flavor_notes = ["Chocolate"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            # RPC function handles duplicates gracefully (returns True)
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should succeed without error
            assert len(result) == 1
            assert result[0] == flavor_note_id

    @pytest.mark.asyncio
    async def test_handles_rpc_failure_for_association(self, sample_coffee_id):
        """Test that RPC failure for association is handled gracefully (AC: #5, #6)."""
        flavor_notes = ["Chocolate", "Nutty"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            
            mock_upsert_flavor.return_value = flavor_note_id
            # First call succeeds, second call fails
            mock_upsert_assoc.side_effect = [True, DatabaseError("RPC call failed")]
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should process first flavor note, skip second
            assert len(result) == 1
            assert result[0] == flavor_note_id
            # Verify error was logged for second flavor note
            error_calls = [call for call in mock_logger.error.call_args_list if "RPC call failed for flavor note association" in str(call)]
            assert len(error_calls) > 0

    @pytest.mark.asyncio
    async def test_handles_false_return_from_rpc(self, sample_coffee_id):
        """Test that False return from RPC is handled gracefully (AC: #5)."""
        flavor_notes = ["Chocolate"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = False
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should skip this flavor note
            assert result == []
            # Verify warning was logged
            warning_calls = [call for call in mock_logger.warning.call_args_list if "RPC call returned False" in str(call)]
            assert len(warning_calls) > 0

    @pytest.mark.asyncio
    async def test_returns_flavor_note_id_on_success(self, sample_coffee_id):
        """Test that flavor_note_id is returned after successful RPC call (AC: #5)."""
        flavor_notes = ["Chocolate"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Verify flavor_note_id is returned (coffee_flavor_notes has no 'id' column)
            assert len(result) == 1
            assert result[0] == flavor_note_id


class TestAssociateFlavorNotesEdgeCases:
    """Tests for edge case handling (AC: #6)."""

    @pytest.mark.asyncio
    async def test_handles_missing_flavor_notes(self, sample_coffee_id):
        """Test that missing flavor notes are handled gracefully (AC: #6)."""
        # Empty list is valid, should return empty list
        result = await associate_flavor_notes(
            coffee_id=sample_coffee_id,
            flavor_notes=[]
        )
        assert result == []

    @pytest.mark.asyncio
    async def test_handles_invalid_flavor_notes(self, sample_coffee_id):
        """Test that invalid flavor notes are skipped (AC: #6)."""
        flavor_notes = [None, "", "  ", 123, "Valid"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should only process "Valid" flavor note
            assert len(result) == 1
            assert mock_upsert_flavor.call_count == 1

    @pytest.mark.asyncio
    async def test_handles_missing_coffee_id(self):
        """Test that missing coffee_id raises ValueError (AC: #6)."""
        with pytest.raises(ValueError, match="coffee_id must be a non-empty string"):
            await associate_flavor_notes(
                coffee_id=None,
                flavor_notes=["Chocolate"]
            )

    @pytest.mark.asyncio
    async def test_handles_false_return_from_rpc_association(self, sample_coffee_id):
        """Test that False return from RPC association is handled gracefully (AC: #6)."""
        flavor_notes = ["Chocolate"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = False
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should skip this flavor note when RPC returns False
            assert result == []



class TestAssociateFlavorNotesLogging:
    """Tests for structured logging (AC: #7)."""

    @pytest.mark.asyncio
    async def test_logs_flavor_note_association_summary(self, sample_coffee_id, sample_flavor_notes):
        """Test that flavor note association summary is logged (AC: #7)."""
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=sample_flavor_notes
            )
            
            # Verify summary log
            info_calls = mock_logger.info.call_args_list
            summary_call = None
            for call in info_calls:
                if "Flavor note association completed" in call[0][0]:
                    summary_call = call
                    break
            
            assert summary_call is not None
            extra = summary_call[1]["extra"]
            assert extra["coffee_id"] == sample_coffee_id
            assert extra["flavor_notes_associated"] == len(sample_flavor_notes)
            assert extra["total_flavor_notes"] == len(sample_flavor_notes)
            assert extra["flavor_notes"] == sample_flavor_notes

    @pytest.mark.asyncio
    async def test_logs_with_context_fields(self, sample_coffee_id):
        """Test that logs include context fields (AC: #7)."""
        flavor_notes = ["Chocolate"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc, \
             patch("src.orchestrator.run_manager._logger") as mock_logger:
            
            mock_upsert_flavor.return_value = flavor_note_id
            mock_upsert_assoc.return_value = True
            
            await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Verify logs include context fields
            info_calls = mock_logger.info.call_args_list
            for call in info_calls:
                if "extra" in call[1]:
                    extra = call[1]["extra"]
                    if "coffee_id" in extra:
                        assert extra["coffee_id"] == sample_coffee_id


class TestAssociateFlavorNotesIntegration:
    """Integration tests for complete flavor note association flow."""

    @pytest.mark.asyncio
    async def test_complete_flow_success(self, sample_coffee_id, sample_flavor_notes):
        """Test complete flow: normalization -> creation -> association (AC: #1)."""
        flavor_note_ids = [str(uuid4()) for _ in sample_flavor_notes]
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            # Return different flavor_note_id for each call
            mock_upsert_flavor.side_effect = flavor_note_ids
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=sample_flavor_notes
            )
            
            # Verify all flavor notes were processed
            assert len(result) == len(sample_flavor_notes)
            assert result == flavor_note_ids
            
            # Verify RPC calls
            assert mock_upsert_flavor.call_count == len(sample_flavor_notes)
            assert mock_upsert_assoc.call_count == len(sample_flavor_notes)

    @pytest.mark.asyncio
    async def test_partial_failure_continues_processing(self, sample_coffee_id):
        """Test that partial failures don't stop processing (AC: #1, #6)."""
        flavor_notes = ["Chocolate", "Nutty", "Caramel"]
        flavor_note_id = str(uuid4())
        
        with patch("src.orchestrator.run_manager.rpc_upsert_flavor_note") as mock_upsert_flavor, \
             patch("src.orchestrator.run_manager.rpc_upsert_coffee_flavor_note") as mock_upsert_assoc:
            
            # Second call fails, others succeed
            mock_upsert_flavor.side_effect = [flavor_note_id, DatabaseError("RPC failed"), flavor_note_id]
            mock_upsert_assoc.return_value = True
            
            result = await associate_flavor_notes(
                coffee_id=sample_coffee_id,
                flavor_notes=flavor_notes
            )
            
            # Should process first and third flavor notes, skip second
            assert len(result) == 2
            assert result == [flavor_note_id, flavor_note_id]

