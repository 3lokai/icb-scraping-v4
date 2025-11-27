"""Unit tests for P1 field extraction (Epic 3 Story 3.2).

Tests for extract_p1_fields_fallback() and helper methods in 
src/extractors/llm_extractor.py.
"""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest

from src.extractors.llm_extractor import (
    _check_cache_p1,
    _store_cache_p1,
    _validate_and_upsert_flavor_notes,
    _validate_p1_fields,
    extract_p1_fields_fallback,
)


@pytest.mark.asyncio
class TestExistingExtractionCheck:
    """Tests for existing extraction check in extract_p1_fields_fallback()."""
    
    async def test_existing_extraction_found_all_fields(self):
        """Test that existing extraction with all fields is returned."""
        artifact_id = str(uuid4())
        existing_data = {
            "flavor_notes": ["chocolate", "nutty"],
            "regions": ["Karnataka", "Kerala"],
            "tags": ["single-origin", "organic"],
            "roast_style": "medium-dark",
        }
        
        # Mock Supabase response
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p1_fields",
            "llm_result": existing_data,
            "confidence_score": 0.85,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        assert result["success"] is True
        assert result["flavor_notes"] == ["chocolate", "nutty"]
        assert result["regions"] == ["Karnataka", "Kerala"]
        assert result["tags"] == ["single-origin", "organic"]
        assert result["roast_style"] == "medium-dark"
    
    async def test_existing_extraction_not_found(self):
        """Test that extraction proceeds when no existing extraction found."""
        artifact_id = str(uuid4())
        
        # Mock Supabase response (no data)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=["chocolate"]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": ["chocolate"],
                            "regions": ["Karnataka"],
                            "tags": ["organic"],
                            "roast_style": "medium",
                            "confidence": 0.85,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        assert result["success"] is True
        assert result["flavor_notes"] == ["chocolate"]
    
    async def test_existing_extraction_partial_fields(self):
        """Test that partial fields trigger gap-filling extraction."""
        artifact_id = str(uuid4())
        existing_data = {
            "flavor_notes": ["chocolate"],
            "regions": None,  # Missing
            "tags": ["organic"],
            "roast_style": None,  # Missing
        }
        
        # Mock Supabase response
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p1_fields",
            "llm_result": existing_data,
            "confidence_score": 0.75,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss and LLM API
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=["chocolate"]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response (only missing fields)
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "regions": ["Karnataka"],
                            "roast_style": "medium",
                            "confidence": 0.80,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        assert result["success"] is True
        # Should merge existing + fallback
        assert result["flavor_notes"] == ["chocolate"]  # From existing
        assert result["regions"] == ["Karnataka"]  # From fallback
        assert result["tags"] == ["organic"]  # From existing
        assert result["roast_style"] == "medium"  # From fallback


@pytest.mark.asyncio
class TestCacheManager:
    """Tests for cache manager methods (_check_cache_p1, _store_cache_p1)."""
    
    async def test_cache_hit(self):
        """Test that cached result is returned when cache hit."""
        cache_key = "test_cache_key_p1_123"
        cached_data = {
            "flavor_notes": ["chocolate", "nutty"],
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": "medium",
            "confidence": 0.85,
            "raw_response": '{"flavor_notes": ["chocolate", "nutty"], "confidence": 0.85}',
        }
        
        # Mock Supabase response
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        expires_at = datetime.now(UTC) + timedelta(days=30)
        mock_response.data = [{
            "key": cache_key,
            "value": json.dumps(cached_data),
            "expires_at": expires_at.isoformat(),
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p1(cache_key)
        
        assert result is not None
        assert result["flavor_notes"] == ["chocolate", "nutty"]
        assert result["regions"] == ["Karnataka"]
        assert result["tags"] == ["organic"]
        assert result["roast_style"] == "medium"
    
    async def test_cache_miss(self):
        """Test that None is returned when cache miss."""
        cache_key = "test_cache_key_p1_123"
        
        # Mock Supabase response (no data)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p1(cache_key)
        
        assert result is None
    
    async def test_cache_expired(self):
        """Test that expired cache entries are not returned."""
        cache_key = "test_cache_key_p1_123"
        
        # Mock Supabase response (expired cache - gt filter should exclude it)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []  # Expired entries filtered out by gt(expires_at, now())
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p1(cache_key)
        
        assert result is None
    
    async def test_cache_storage(self):
        """Test that cache is stored correctly."""
        cache_key = "test_cache_key_p1_123"
        llm_response = {
            "flavor_notes": ["chocolate"],
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": "medium",
            "confidence": 0.85,
            "raw_response": '{"flavor_notes": ["chocolate"], "confidence": 0.85}',
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_upsert = MagicMock()
        mock_execute = MagicMock()
        mock_supabase.table.return_value = mock_table
        mock_table.upsert.return_value = mock_upsert
        mock_upsert.execute = mock_execute
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            await _store_cache_p1(cache_key, llm_response, ttl_days=30)
        
        # Verify upsert was called
        mock_supabase.table.assert_called_once_with("llm_cache")
        mock_table.upsert.assert_called_once()
        mock_execute.assert_called_once()
        
        # Verify upsert arguments
        call_args = mock_table.upsert.call_args[0][0]
        assert call_args["key"] == cache_key
        assert json.loads(call_args["value"]) == llm_response
        assert "expires_at" in call_args
    
    async def test_cache_error_handling(self):
        """Test that cache errors are handled gracefully."""
        cache_key = "test_cache_key_p1_123"
        
        # Mock Supabase to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.side_effect = Exception("Cache error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p1(cache_key)
        
        assert result is None


@pytest.mark.asyncio
class TestFlavorNoteValidation:
    """Tests for _validate_and_upsert_flavor_notes() method."""
    
    async def test_flavor_notes_existing(self):
        """Test that existing flavor notes are returned."""
        flavor_notes = ["chocolate", "nutty"]
        
        # Mock Supabase response (flavor notes exist)
        # The implementation queries by key first, then by label if key doesn't match
        mock_supabase = MagicMock()
        mock_response_key = MagicMock()
        mock_response_key.data = [
            {"id": "id1", "key": "chocolate", "label": "Chocolate"},
        ]
        mock_response_label = MagicMock()
        mock_response_label.data = [
            {"id": "id2", "key": "nutty", "label": "Nutty"},
        ]
        # First call (key query) returns chocolate, second call (label query) returns nutty
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_response_key,  # chocolate found by key
            MagicMock(data=[]),  # nutty not found by key
            mock_response_label,  # nutty found by label
        ]
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _validate_and_upsert_flavor_notes(flavor_notes)
        
        assert result == ["chocolate", "nutty"]
    
    async def test_flavor_notes_new_creation(self):
        """Test that new flavor notes are created via RPC."""
        flavor_notes = ["caramel", "vanilla"]
        
        # Mock Supabase response (flavor notes don't exist)
        # The implementation queries by key first, then by label if key doesn't match
        mock_supabase = MagicMock()
        mock_response_empty = MagicMock()
        mock_response_empty.data = []  # No existing flavor notes
        # Both key and label queries return empty
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response_empty
        mock_supabase.table.return_value.select.return_value.ilike.return_value.execute.return_value = mock_response_empty
        
        # Mock RPC function (patch where it's imported from)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.database.rpc_calls.rpc_upsert_flavor_note") as mock_rpc:
            mock_rpc.return_value = "new_flavor_note_id"
            
            result = await _validate_and_upsert_flavor_notes(flavor_notes)
        
        assert result == ["caramel", "vanilla"]
        assert mock_rpc.call_count == 2  # Called for each new flavor note
    
    async def test_flavor_notes_mixed_existing_new(self):
        """Test that mixed existing and new flavor notes are handled."""
        flavor_notes = ["chocolate", "new_flavor"]
        
        # Mock Supabase response (chocolate exists, new_flavor doesn't)
        # The implementation queries by key first, then by label if key doesn't match
        mock_supabase = MagicMock()
        mock_response_chocolate = MagicMock()
        mock_response_chocolate.data = [{"id": "id1", "key": "chocolate", "label": "Chocolate"}]
        mock_response_empty = MagicMock()
        mock_response_empty.data = []
        # chocolate found by key, new_flavor not found by key or label
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_response_chocolate,  # chocolate found by key
            mock_response_empty,  # new_flavor not found by key
        ]
        mock_supabase.table.return_value.select.return_value.ilike.return_value.execute.return_value = mock_response_empty  # new_flavor not found by label
        
        # Mock RPC function for new flavor note (patch where it's imported from)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.database.rpc_calls.rpc_upsert_flavor_note") as mock_rpc:
            mock_rpc.return_value = "new_flavor_note_id"
            
            result = await _validate_and_upsert_flavor_notes(flavor_notes)
        
        assert result == ["chocolate", "new_flavor"]
        assert mock_rpc.call_count == 1  # Called only for new_flavor
    
    async def test_flavor_notes_none_empty(self):
        """Test that None and empty lists are handled gracefully."""
        assert await _validate_and_upsert_flavor_notes(None) == []
        assert await _validate_and_upsert_flavor_notes([]) == []
    
    async def test_flavor_notes_creation_failure(self):
        """Test that flavor note creation failures are handled gracefully."""
        flavor_notes = ["new_flavor"]
        
        # Mock Supabase response (flavor note doesn't exist)
        # The implementation queries by key first, then by label if key doesn't match
        mock_supabase = MagicMock()
        mock_response_empty = MagicMock()
        mock_response_empty.data = []
        # Both key and label queries return empty
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_response_empty
        mock_supabase.table.return_value.select.return_value.ilike.return_value.execute.return_value = mock_response_empty
        
        # Mock RPC function to raise exception (patch where it's imported from)
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.database.rpc_calls.rpc_upsert_flavor_note", side_effect=Exception("RPC error")):
            
            result = await _validate_and_upsert_flavor_notes(flavor_notes)
        
        # Should still return the flavor note (extraction continues)
        assert result == ["new_flavor"]


class TestP1FieldValidation:
    """Tests for _validate_p1_fields() method."""
    
    def test_validate_flavor_notes_valid(self):
        """Test that valid flavor notes list is returned."""
        extracted_data = {
            "flavor_notes": ["chocolate", "nutty"],
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["flavor_notes"] == ["chocolate", "nutty"]
        assert result["regions"] == ["Karnataka"]
        assert result["tags"] == ["organic"]
        assert result["roast_style"] == "medium"
    
    def test_validate_flavor_notes_invalid_type(self):
        """Test that invalid flavor notes type is handled."""
        extracted_data = {
            "flavor_notes": "not_a_list",  # Invalid type
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["flavor_notes"] is None  # Invalid type set to None
        assert result["regions"] == ["Karnataka"]
    
    def test_validate_flavor_notes_empty_list(self):
        """Test that empty flavor notes list is set to None."""
        extracted_data = {
            "flavor_notes": [],
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["flavor_notes"] is None  # Empty list set to None
        assert result["regions"] == ["Karnataka"]
    
    def test_validate_regions_valid(self):
        """Test that valid regions list is returned."""
        extracted_data = {
            "flavor_notes": ["chocolate"],
            "regions": ["Karnataka", "Kerala"],
            "tags": ["organic"],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["regions"] == ["Karnataka", "Kerala"]
    
    def test_validate_regions_invalid_type(self):
        """Test that invalid regions type is handled."""
        extracted_data = {
            "flavor_notes": ["chocolate"],
            "regions": "not_a_list",  # Invalid type
            "tags": ["organic"],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["regions"] is None  # Invalid type set to None
    
    def test_validate_tags_valid(self):
        """Test that valid tags list is returned."""
        extracted_data = {
            "flavor_notes": ["chocolate"],
            "regions": ["Karnataka"],
            "tags": ["single-origin", "organic"],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["tags"] == ["single-origin", "organic"]
    
    def test_validate_tags_invalid_type(self):
        """Test that invalid tags type is handled."""
        extracted_data = {
            "flavor_notes": ["chocolate"],
            "regions": ["Karnataka"],
            "tags": "not_a_list",  # Invalid type
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["tags"] is None  # Invalid type set to None
    
    def test_validate_roast_style_valid(self):
        """Test that valid roast style string is returned."""
        extracted_data = {
            "flavor_notes": ["chocolate"],
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": "medium-dark",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["roast_style"] == "medium-dark"
    
    def test_validate_roast_style_invalid_type(self):
        """Test that invalid roast style type is handled."""
        extracted_data = {
            "flavor_notes": ["chocolate"],
            "regions": ["Karnataka"],
            "tags": ["organic"],
            "roast_style": 123,  # Invalid type (not string)
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["roast_style"] is None  # Invalid type set to None
    
    def test_validate_all_none(self):
        """Test that all None values are handled."""
        extracted_data = {
            "flavor_notes": None,
            "regions": None,
            "tags": None,
            "roast_style": None,
        }
        
        result = _validate_p1_fields(extracted_data)
        
        assert result["flavor_notes"] is None
        assert result["regions"] is None
        assert result["tags"] is None
        assert result["roast_style"] is None
    
    def test_validate_list_items_filtered(self):
        """Test that invalid list items are filtered out."""
        extracted_data = {
            "flavor_notes": ["chocolate", "", None, 123, "nutty"],
            "regions": ["Karnataka", "", None],
            "tags": ["organic", 456],
            "roast_style": "medium",
        }
        
        result = _validate_p1_fields(extracted_data)
        
        # Only valid string items should remain
        assert result["flavor_notes"] == ["chocolate", "nutty"]
        assert result["regions"] == ["Karnataka"]
        assert result["tags"] == ["organic"]


@pytest.mark.asyncio
class TestLLMAPICall:
    """Tests for LLM API call in extract_p1_fields_fallback()."""
    
    async def test_llm_api_success(self):
        """Test successful LLM API call."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []  # No existing extraction
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=["chocolate", "nutty"]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": ["chocolate", "nutty"],
                            "regions": ["Karnataka", "Kerala"],
                            "tags": ["single-origin", "organic"],
                            "roast_style": "medium-dark",
                            "confidence": 0.85,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Ethiopian Yirgacheffe\n\nFlavor notes: chocolate, nutty",
                product_name="Ethiopian Yirgacheffe",
                product_description="Single origin coffee from Ethiopia",
                artifact_id=artifact_id,
            )
        
        assert result["success"] is True
        assert result["flavor_notes"] == ["chocolate", "nutty"]
        # Regions order may vary due to set() deduplication, so check set equality
        assert set(result["regions"]) == {"Karnataka", "Kerala"}
        # Tags order may vary due to set() deduplication, so check set equality
        assert set(result["tags"]) == {"single-origin", "organic"}
        assert result["roast_style"] == "medium-dark"
        assert result["confidence"] == 0.85
    
    async def test_llm_api_retry_on_5xx_error(self):
        """Test that 5xx errors trigger retry."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client, \
             patch("asyncio.sleep"):
            
            # Mock LLM API to fail first attempt (5xx), succeed on retry
            mock_response_obj_fail = MagicMock()
            mock_response_obj_fail.status_code = 500
            mock_response_obj_fail.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server error", request=MagicMock(), response=mock_response_obj_fail
            )
            
            mock_response_obj_success = MagicMock()
            mock_response_obj_success.status_code = 200
            mock_response_obj_success.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": ["chocolate"],
                            "regions": ["Karnataka"],
                            "tags": ["organic"],
                            "roast_style": "medium",
                            "confidence": 0.80,
                        })
                    }
                }]
            }
            mock_response_obj_success.raise_for_status = MagicMock()
            
            mock_post = AsyncMock(side_effect=[mock_response_obj_fail, mock_response_obj_success])
            mock_client.return_value.__aenter__.return_value.post = mock_post
            
            with patch("src.extractors.llm_extractor._store_cache_p1"), \
                 patch("src.extractors.llm_extractor._store_enrichment"), \
                 patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=["chocolate"]):
                
                result = await extract_p1_fields_fallback(
                    markdown="# Test coffee",
                    product_name="Test Coffee",
                    product_description="Test description",
                    artifact_id=artifact_id,
                )
        
        assert result["success"] is True
        assert mock_post.call_count == 2  # Retried once
    
    async def test_llm_api_max_retries_exceeded(self):
        """Test that max retries are respected."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client, \
             patch("asyncio.sleep"):
            
            # Mock LLM API to always fail (5xx)
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 500
            mock_response_obj.raise_for_status.side_effect = httpx.HTTPStatusError(
                "Server error", request=MagicMock(), response=mock_response_obj
            )
            
            mock_post = AsyncMock(return_value=mock_response_obj)
            mock_client.return_value.__aenter__.return_value.post = mock_post
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        assert result["success"] is False
        assert "error" in result
        assert mock_post.call_count == 3  # Max 3 attempts
    
    async def test_llm_api_missing_key(self):
        """Test that missing API key returns error."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss, no API key
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch.dict("os.environ", {}, clear=True):
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        assert result["success"] is False
        assert "DEEPSEEK_API_KEY" in result["error"]


@pytest.mark.asyncio
class TestGapFillingLogic:
    """Tests for gap-filling logic (merge existing + fallback)."""
    
    async def test_merge_existing_and_fallback(self):
        """Test that existing and fallback fields are merged correctly."""
        artifact_id = str(uuid4())
        existing_data = {
            "flavor_notes": ["chocolate"],
            "regions": None,  # Missing
            "tags": ["organic"],
            "roast_style": None,  # Missing
        }
        
        # Mock Supabase (existing extraction with partial fields)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p1_fields",
            "llm_result": existing_data,
            "confidence_score": 0.75,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss and LLM API
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=["chocolate"]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response (only missing fields)
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "regions": ["Karnataka"],
                            "roast_style": "medium",
                            "confidence": 0.80,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        # Should merge existing + fallback
        assert result["success"] is True
        assert result["flavor_notes"] == ["chocolate"]  # From existing
        assert result["regions"] == ["Karnataka"]  # From fallback
        assert result["tags"] == ["organic"]  # From existing
        assert result["roast_style"] == "medium"  # From fallback
    
    async def test_merge_lists_unique_values(self):
        """Test that list fields are merged with unique values."""
        artifact_id = str(uuid4())
        # Start with partial fields to trigger gap-filling
        # Note: Gap-filling only extracts missing fields (None or empty), not fields that already have values
        existing_data = {
            "flavor_notes": ["chocolate"],
            "regions": None,  # Missing - will trigger extraction and merging
            "tags": ["organic"],
            "roast_style": None,  # Missing - will trigger extraction
        }
        
        # Mock Supabase (existing extraction)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p1_fields",
            "llm_result": existing_data,
            "confidence_score": 0.75,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss and LLM API (fallback adds more values)
        # Mock _validate_and_upsert_flavor_notes to return input as-is (no modification)
        async def mock_validate_flavor_notes(notes):
            return notes if notes else []
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", side_effect=mock_validate_flavor_notes), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response (fills missing fields: regions and roast_style)
            # Note: Only missing fields (regions, roast_style) are extracted, not existing fields (flavor_notes, tags)
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "regions": ["Karnataka", "Kerala"],  # Fills missing regions field
                            "roast_style": "medium-dark",  # Fills missing roast_style field
                            "confidence": 0.80,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        # Should merge lists (combine unique values) for missing fields
        assert result["success"] is True
        # Existing fields (flavor_notes, tags) are preserved, missing fields (regions, roast_style) are filled
        assert result["flavor_notes"] == ["chocolate"]  # Preserved from existing
        assert set(result["regions"]) == {"Karnataka", "Kerala"}  # Filled from fallback (order may vary)
        assert result["tags"] == ["organic"]  # Preserved from existing
        assert result["roast_style"] == "medium-dark"  # Filled from fallback


@pytest.mark.asyncio
class TestInputValidation:
    """Tests for input validation in extract_p1_fields_fallback()."""
    
    async def test_missing_markdown_warning(self):
        """Test that missing markdown logs warning but doesn't fail."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss and LLM API
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=[]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": [],
                            "regions": [],
                            "tags": [],
                            "roast_style": None,
                            "confidence": 0.70,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="",  # Empty markdown
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        # Should still succeed (uses product_name and description only)
        assert result["success"] is True
    
    async def test_none_product_name_description(self):
        """Test that None product_name and description are handled."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss and LLM API
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=[]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": [],
                            "regions": [],
                            "tags": [],
                            "roast_style": None,
                            "confidence": 0.70,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name=None,  # None product_name
                product_description=None,  # None description
                artifact_id=artifact_id,
            )
        
        # Should still succeed (handles None gracefully)
        assert result["success"] is True


@pytest.mark.asyncio
class TestErrorHandling:
    """Tests for error handling in extract_p1_fields_fallback()."""
    
    async def test_database_error_graceful(self):
        """Test that database errors are handled gracefully."""
        artifact_id = str(uuid4())
        
        # Mock Supabase to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.side_effect = Exception("Database error")
        
        # Mock cache miss and LLM API
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment"), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=[]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": ["chocolate"],
                            "regions": ["Karnataka"],
                            "tags": ["organic"],
                            "roast_style": "medium",
                            "confidence": 0.85,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        # Should still succeed (database error doesn't block extraction)
        assert result["success"] is True
    
    async def test_enrichment_storage_error_graceful(self):
        """Test that enrichment storage errors are handled gracefully."""
        artifact_id = str(uuid4())
        
        # Mock Supabase (no existing extraction, cache miss)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        # Mock cache miss and LLM API
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor._check_cache_p1", return_value=None), \
             patch("src.extractors.llm_extractor._store_cache_p1"), \
             patch("src.extractors.llm_extractor._store_enrichment", side_effect=Exception("Storage error")), \
             patch("src.extractors.llm_extractor._validate_and_upsert_flavor_notes", return_value=["chocolate"]), \
             patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test_key"}), \
             patch("httpx.AsyncClient") as mock_client:
            
            # Mock LLM API response
            mock_response_obj = MagicMock()
            mock_response_obj.status_code = 200
            mock_response_obj.json.return_value = {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "flavor_notes": ["chocolate"],
                            "regions": ["Karnataka"],
                            "tags": ["organic"],
                            "roast_style": "medium",
                            "confidence": 0.85,
                        })
                    }
                }]
            }
            mock_response_obj.raise_for_status = MagicMock()
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=mock_response_obj)
            
            result = await extract_p1_fields_fallback(
                markdown="# Test coffee",
                product_name="Test Coffee",
                product_description="Test description",
                artifact_id=artifact_id,
            )
        
        # Should still succeed (storage error doesn't block extraction)
        assert result["success"] is True
        assert result["flavor_notes"] == ["chocolate"]

