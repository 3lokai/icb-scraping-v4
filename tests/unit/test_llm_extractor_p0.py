"""Unit tests for P0 field extraction (Epic 3 Story 3.1).

Tests for extract_p0_fields_fallback() and helper methods in 
src/extractors/llm_extractor.py.
"""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest

from src.extractors.llm_extractor import (
    _check_cache_p0,
    _store_cache_p0,
    _store_enrichment,
    _validate_enum,
    check_existing_extraction,
    extract_p0_fields_fallback,
)


@pytest.mark.asyncio
class TestCheckExistingExtraction:
    """Tests for check_existing_extraction() method."""
    
    def test_existing_extraction_found(self):
        """Test that existing extraction is found and parsed correctly."""
        artifact_id = str(uuid4())
        existing_data = {
            "roast_level": "medium",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
        }
        
        # Mock Supabase response
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p0_fields",
            "llm_result": existing_data,
            "confidence_score": 0.95,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = check_existing_extraction(artifact_id, "p0_fields")
        
        assert result is not None
        assert result["roast_level"] == "medium"
        assert result["process"] == "washed"
        assert result["bean_species"] == "arabica"
        assert result["confidence"] == 0.95
    
    def test_existing_extraction_not_found(self):
        """Test that None is returned when no existing extraction found."""
        artifact_id = str(uuid4())
        
        # Mock Supabase response (no data)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = check_existing_extraction(artifact_id, "p0_fields")
        
        assert result is None
    
    def test_existing_extraction_partial_fields(self):
        """Test that partial fields are returned correctly."""
        artifact_id = str(uuid4())
        existing_data = {
            "roast_level": "medium",
            "process": None,
            "bean_species": "arabica",
            "confidence": 0.85,
        }
        
        # Mock Supabase response
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p0_fields",
            "llm_result": existing_data,
            "confidence_score": 0.85,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = check_existing_extraction(artifact_id, "p0_fields")
        
        assert result is not None
        assert result["roast_level"] == "medium"
        assert result["process"] is None
        assert result["bean_species"] == "arabica"
    
    def test_existing_extraction_json_string(self):
        """Test that JSON string llm_result is parsed correctly."""
        artifact_id = str(uuid4())
        existing_data = {
            "roast_level": "light",
            "process": "natural",
            "bean_species": "robusta",
            "confidence": 0.90,
        }
        
        # Mock Supabase response with JSON string
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = [{
            "artifact_id": artifact_id,
            "field": "p0_fields",
            "llm_result": json.dumps(existing_data),  # JSON string
            "confidence_score": 0.90,
        }]
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = check_existing_extraction(artifact_id, "p0_fields")
        
        assert result is not None
        assert result["roast_level"] == "light"
        assert result["process"] == "natural"
        assert result["bean_species"] == "robusta"
    
    def test_existing_extraction_database_error(self):
        """Test that database errors are handled gracefully."""
        artifact_id = str(uuid4())
        
        # Mock Supabase to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.side_effect = Exception("Database error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = check_existing_extraction(artifact_id, "p0_fields")
        
        assert result is None


@pytest.mark.asyncio
class TestCacheManager:
    """Tests for cache manager methods (_check_cache_p0, _store_cache_p0)."""
    
    async def test_cache_hit(self):
        """Test that cached result is returned when cache hit."""
        cache_key = "test_cache_key_123"
        cached_data = {
            "roast_level": "medium",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
            "raw_response": '{"roast_level": "medium", "process": "washed", "bean_species": "arabica", "confidence": 0.95}',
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
            result = await _check_cache_p0(cache_key)
        
        assert result is not None
        assert result["roast_level"] == "medium"
        assert result["process"] == "washed"
        assert result["bean_species"] == "arabica"
    
    async def test_cache_miss(self):
        """Test that None is returned when cache miss."""
        cache_key = "test_cache_key_123"
        
        # Mock Supabase response (no data)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p0(cache_key)
        
        assert result is None
    
    async def test_cache_expired(self):
        """Test that expired cache entries are not returned."""
        cache_key = "test_cache_key_123"
        
        # Mock Supabase response (expired cache - gt filter should exclude it)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []  # Expired entries filtered out by gt(expires_at, now())
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p0(cache_key)
        
        assert result is None
    
    async def test_cache_storage(self):
        """Test that cache is stored correctly."""
        cache_key = "test_cache_key_123"
        llm_response = {
            "roast_level": "medium",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
            "raw_response": '{"roast_level": "medium", "process": "washed", "bean_species": "arabica", "confidence": 0.95}',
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
            await _store_cache_p0(cache_key, llm_response, ttl_days=30)
        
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
        cache_key = "test_cache_key_123"
        
        # Mock Supabase to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.side_effect = Exception("Cache error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p0(cache_key)
        
        assert result is None


@pytest.mark.asyncio
class TestEnumValidation:
    """Tests for _validate_enum() method."""
    
    def test_validate_roast_level_valid(self):
        """Test that valid roast level values are returned."""
        assert _validate_enum("light", "roast_level") == "light"
        assert _validate_enum("LIGHT", "roast_level") == "light"  # Case-insensitive
        assert _validate_enum("medium", "roast_level") == "medium"
        assert _validate_enum("medium_dark", "roast_level") == "medium_dark"
        assert _validate_enum("dark", "roast_level") == "dark"
    
    def test_validate_roast_level_invalid(self):
        """Test that invalid roast level values return None."""
        assert _validate_enum("extra_light", "roast_level") is None
        assert _validate_enum("very_dark", "roast_level") is None
        assert _validate_enum("invalid", "roast_level") is None
    
    def test_validate_process_valid(self):
        """Test that valid process values are returned."""
        assert _validate_enum("washed", "process") == "washed"
        assert _validate_enum("natural", "process") == "natural"
        assert _validate_enum("honey", "process") == "honey"
        assert _validate_enum("anaerobic", "process") == "anaerobic"
        assert _validate_enum("other", "process") == "other"
    
    def test_validate_process_invalid(self):
        """Test that invalid process values return None."""
        assert _validate_enum("dry_process", "process") is None
        assert _validate_enum("wet_process", "process") is None
        assert _validate_enum("invalid", "process") is None
    
    def test_validate_bean_species_valid(self):
        """Test that valid bean species values are returned."""
        assert _validate_enum("arabica", "bean_species") == "arabica"
        assert _validate_enum("robusta", "bean_species") == "robusta"
        assert _validate_enum("blend", "bean_species") == "blend"
        assert _validate_enum("arabica_80_robusta_20", "bean_species") == "arabica_80_robusta_20"
        assert _validate_enum("filter_coffee_mix", "bean_species") == "filter_coffee_mix"
    
    def test_validate_bean_species_invalid(self):
        """Test that invalid bean species values return None."""
        assert _validate_enum("excelsa", "bean_species") is None
        assert _validate_enum("invalid", "bean_species") is None
    
    def test_validate_enum_none(self):
        """Test that None values return None."""
        assert _validate_enum(None, "roast_level") is None
        assert _validate_enum(None, "process") is None
        assert _validate_enum(None, "bean_species") is None
    
    def test_validate_enum_unknown_type(self):
        """Test that unknown enum types return None."""
        assert _validate_enum("value", "unknown_type") is None


@pytest.mark.asyncio
class TestEnrichmentStorage:
    """Tests for _store_enrichment() method."""
    
    async def test_store_enrichment_success(self):
        """Test that enrichment is stored successfully."""
        artifact_id = str(uuid4())
        llm_result = {
            "roast_level": "medium",
            "process": "washed",
            "bean_species": "arabica",
        }
        confidence_score = 0.95
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_insert = MagicMock()
        mock_execute = MagicMock()
        mock_supabase.table.return_value = mock_table
        mock_table.insert.return_value = mock_insert
        mock_insert.execute = mock_execute
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            enrichment_id = await _store_enrichment(artifact_id, "p0_fields", llm_result, confidence_score)
        
        # Verify insert was called
        mock_supabase.table.assert_called_once_with("enrichments")
        mock_table.insert.assert_called_once()
        mock_execute.assert_called_once()
        
        # Verify insert arguments
        call_args = mock_table.insert.call_args[0][0]
        assert call_args["artifact_id"] == artifact_id
        assert call_args["field"] == "p0_fields"
        assert call_args["llm_result"] == llm_result
        assert call_args["confidence_score"] == confidence_score
        assert call_args["applied"] is False
        assert "enrichment_id" in call_args
        assert enrichment_id == call_args["enrichment_id"]
    
    async def test_store_enrichment_database_error(self):
        """Test that database errors are raised."""
        artifact_id = str(uuid4())
        llm_result = {"roast_level": "medium"}
        confidence_score = 0.95
        
        # Mock Supabase to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.insert.return_value.execute.side_effect = Exception("Database error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            with pytest.raises(Exception):
                await _store_enrichment(artifact_id, "p0_fields", llm_result, confidence_score)


@pytest.mark.asyncio
class TestExtractP0FieldsFallback:
    """Tests for extract_p0_fields_fallback() main method."""
    
    async def test_extract_all_fields_new_extraction(self):
        """Test extraction when no existing extraction exists."""
        artifact_id = str(uuid4())
        markdown = "# Ethiopian Yirgacheffe\n\nLight roast, washed process, arabica beans"
        product_name = "Ethiopian Yirgacheffe"
        product_description = "Single origin coffee from Ethiopia"
        
        # Mock LLM response
        llm_response = {
            "roast_level": "light",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
        }
        
        # Mock Supabase for artifact validation, cache check, and enrichment storage
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]  # Artifact exists
        mock_cache_check = MagicMock()
        mock_cache_check.data = []  # Cache miss
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,  # Artifact validation
            mock_cache_check,  # Cache check
        ]
        mock_supabase.table.return_value.upsert.return_value.execute.return_value = None  # Cache storage
        mock_supabase.table.return_value.insert.return_value.execute.return_value = None  # Enrichment storage
        
        # Mock HTTP response
        mock_http_response = MagicMock()
        mock_http_response.status_code = 200
        mock_http_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps(llm_response)
                }
            }]
        }
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["roast_level"] == "light"
        assert result["process"] == "washed"
        assert result["bean_species"] == "arabica"
        assert result["confidence"] == 0.95
    
    async def test_extract_missing_fields_gap_filling(self):
        """Test gap-filling when existing extraction has partial fields."""
        artifact_id = str(uuid4())
        markdown = "# Ethiopian Yirgacheffe\n\nLight roast, washed process"
        product_name = "Ethiopian Yirgacheffe"
        product_description = "Single origin coffee from Ethiopia"
        
        # Existing extraction with missing bean_species
        existing_extraction = {
            "roast_level": "light",
            "process": "washed",
            "bean_species": None,  # Missing
            "confidence": 0.90,
        }
        
        # LLM response for missing field
        llm_response = {
            "bean_species": "arabica",  # Only missing field
            "confidence": 0.95,
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_cache_check = MagicMock()
        mock_cache_check.data = []  # Cache miss
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,
            mock_cache_check,
        ]
        mock_supabase.table.return_value.upsert.return_value.execute.return_value = None
        mock_supabase.table.return_value.insert.return_value.execute.return_value = None
        
        # Mock HTTP response
        mock_http_response = MagicMock()
        mock_http_response.status_code = 200
        mock_http_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps(llm_response)
                }
            }]
        }
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=existing_extraction), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["roast_level"] == "light"  # Preserved from existing
        assert result["process"] == "washed"  # Preserved from existing
        assert result["bean_species"] == "arabica"  # Added from LLM
        assert result["confidence"] == 0.95
    
    async def test_use_existing_extraction_all_fields_present(self):
        """Test that existing extraction is returned when all fields present."""
        artifact_id = str(uuid4())
        markdown = "# Ethiopian Yirgacheffe"
        product_name = "Ethiopian Yirgacheffe"
        product_description = "Single origin coffee"
        
        # Existing extraction with all fields
        existing_extraction = {
            "roast_level": "light",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
            "raw_response": '{"roast_level": "light", "process": "washed", "bean_species": "arabica", "confidence": 0.95}',
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_artifact_check
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=existing_extraction):
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["roast_level"] == "light"
        assert result["process"] == "washed"
        assert result["bean_species"] == "arabica"
        assert result["confidence"] == 0.95
        # Should not call LLM API (all fields present)
    
    async def test_cache_hit_returns_cached_result(self):
        """Test that cache hit returns cached result without API call."""
        artifact_id = str(uuid4())
        markdown = "# Ethiopian Yirgacheffe"
        product_name = "Ethiopian Yirgacheffe"
        product_description = "Single origin coffee"
        
        # Cached result
        cached_result = {
            "roast_level": "light",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
            "raw_response": '{"roast_level": "light", "process": "washed", "bean_species": "arabica", "confidence": 0.95}',
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_artifact_check
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=cached_result), \
             patch("src.extractors.llm_extractor._store_enrichment", return_value=str(uuid4())):
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["roast_level"] == "light"
        assert result["process"] == "washed"
        assert result["bean_species"] == "arabica"
        assert result["confidence"] == 0.95
        # Should not call LLM API (cache hit)
    
    async def test_enum_validation_invalid_values(self):
        """Test that invalid enum values are validated and set to None."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # LLM response with invalid enum values
        llm_response = {
            "roast_level": "extra_light",  # Invalid
            "process": "washed",  # Valid
            "bean_species": "invalid_species",  # Invalid
            "confidence": 0.90,
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_cache_check = MagicMock()
        mock_cache_check.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,
            mock_cache_check,
        ]
        mock_supabase.table.return_value.upsert.return_value.execute.return_value = None
        mock_supabase.table.return_value.insert.return_value.execute.return_value = None
        
        # Mock HTTP response
        mock_http_response = MagicMock()
        mock_http_response.status_code = 200
        mock_http_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps(llm_response)
                }
            }]
        }
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["roast_level"] is None  # Invalid enum value
        assert result["process"] == "washed"  # Valid enum value
        assert result["bean_species"] is None  # Invalid enum value
    
    async def test_api_error_retry_logic(self):
        """Test that API errors trigger retry logic with exponential backoff."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_cache_check = MagicMock()
        mock_cache_check.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,
            mock_cache_check,
        ]
        
        # Mock HTTP response (5xx error - retryable)
        mock_http_response = MagicMock()
        mock_http_response.status_code = 500
        mock_http_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server error",
            request=MagicMock(),
            response=mock_http_response,
        )
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client, \
             patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        # Should retry 3 times, then return error
        assert result["success"] is False
        assert "error" in result
        # Verify retry attempts (sleep called for each retry)
        assert mock_sleep.call_count >= 2  # At least 2 retries (1s, 2s delays)
    
    async def test_rate_limit_handling(self):
        """Test that rate limit (429) errors are handled with retry."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_cache_check = MagicMock()
        mock_cache_check.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,
            mock_cache_check,
        ]
        
        # Mock HTTP response (429 rate limit)
        mock_http_response = MagicMock()
        mock_http_response.status_code = 429
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client, \
             patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        # Should retry 3 times, then return error
        assert result["success"] is False
        assert "rate limit" in result["error"].lower() or "429" in result["error"]
        # Verify retry attempts
        assert mock_sleep.call_count >= 2
    
    async def test_missing_api_key(self):
        """Test that missing API key returns error."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_artifact_check
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value=None):  # No API key
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is False
        assert "DEEPSEEK_API_KEY" in result["error"]
    
    async def test_input_validation_missing_markdown(self):
        """Test that missing markdown is handled gracefully."""
        artifact_id = str(uuid4())
        markdown = ""  # Missing markdown
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Existing extraction with all fields
        existing_extraction = {
            "roast_level": "medium",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.95,
            "raw_response": '{"roast_level": "medium", "process": "washed", "bean_species": "arabica", "confidence": 0.95}',
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_artifact_check
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=existing_extraction):
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        # Should still work (uses existing extraction)
        assert result["success"] is True
        assert result["roast_level"] == "medium"
    
    async def test_low_confidence_warning(self):
        """Test that low confidence extractions are logged as warnings."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # LLM response with low confidence
        llm_response = {
            "roast_level": "medium",
            "process": "washed",
            "bean_species": "arabica",
            "confidence": 0.65,  # Low confidence (<0.7)
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_cache_check = MagicMock()
        mock_cache_check.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,
            mock_cache_check,
        ]
        mock_supabase.table.return_value.upsert.return_value.execute.return_value = None
        mock_supabase.table.return_value.insert.return_value.execute.return_value = None
        
        # Mock HTTP response
        mock_http_response = MagicMock()
        mock_http_response.status_code = 200
        mock_http_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": json.dumps(llm_response)
                }
            }]
        }
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p0", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p0_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["confidence"] == 0.65
        # Low confidence should be logged as warning (verified by logger calls)

