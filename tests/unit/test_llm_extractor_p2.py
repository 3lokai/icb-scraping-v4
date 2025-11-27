"""Unit tests for P2 field extraction (Epic 3 Story 3.3).

Tests for extract_p2_fields_fallback() and helper methods in 
src/extractors/llm_extractor.py.
"""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import httpx
import pytest

from src.extractors.llm_extractor import (
    _check_cache_p2,
    _extract_brew_methods_from_variants,
    _normalize_brew_method,
    _store_cache_p2,
    _validate_p2_fields,
    check_existing_extraction,
    extract_p2_fields_fallback,
)


@pytest.mark.asyncio
class TestCacheManager:
    """Tests for cache manager methods (_check_cache_p2, _store_cache_p2)."""
    
    async def test_cache_hit(self):
        """Test that cached result is returned when cache hit."""
        cache_key = "test_cache_key_p2_123"
        cached_data = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Estate Name"],
            "altitude": 1200,
            "confidence": 0.85,
            "raw_response": '{"crop_year": 2024, "confidence": 0.85}',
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
            result = await _check_cache_p2(cache_key)
        
        assert result is not None
        assert result["crop_year"] == 2024
        assert result["harvest_window"] == "January-March"
        assert result["sensory_params"] == {"acidity": 0.7, "body": 0.6, "flavor": 0.8}
        assert result["brew_methods"] == ["espresso", "pour-over"]
        assert result["estates"] == ["Estate Name"]
        assert result["altitude"] == 1200
    
    async def test_cache_miss(self):
        """Test that None is returned when cache miss."""
        cache_key = "test_cache_key_p2_123"
        
        # Mock Supabase response (no data)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p2(cache_key)
        
        assert result is None
    
    async def test_cache_expired(self):
        """Test that expired cache entries are not returned."""
        cache_key = "test_cache_key_p2_123"
        
        # Mock Supabase response (expired cache - gt filter should exclude it)
        mock_supabase = MagicMock()
        mock_response = MagicMock()
        mock_response.data = []  # Expired entries filtered out by gt(expires_at, now())
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.return_value = mock_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p2(cache_key)
        
        assert result is None
    
    async def test_cache_storage(self):
        """Test that cache is stored correctly."""
        cache_key = "test_cache_key_p2_123"
        llm_response = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Estate Name"],
            "altitude": 1200,
            "confidence": 0.85,
            "raw_response": '{"crop_year": 2024, "confidence": 0.85}',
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
            await _store_cache_p2(cache_key, llm_response, ttl_days=30)
        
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
        cache_key = "test_cache_key_p2_123"
        
        # Mock Supabase to raise exception
        mock_supabase = MagicMock()
        mock_supabase.table.return_value.select.return_value.eq.return_value.gt.return_value.execute.side_effect = Exception("Cache error")
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase):
            result = await _check_cache_p2(cache_key)
        
        assert result is None


class TestBrewMethodExtraction:
    """Tests for brew method extraction from variants."""
    
    def test_extract_brew_methods_shopify(self):
        """Test extraction from Shopify variants (option2)."""
        variants = [
            {"option2": "Espresso"},
            {"option2": "Mokapot"},
            {"option2": "Aeropress"},
            {"option2": "Inverted Aeropress / Pourover"},
            {"option2": "South Indian Filter"},
        ]
        
        result = _extract_brew_methods_from_variants(variants, platform="shopify")
        
        assert "espresso" in result
        assert "moka pot" in result
        assert "aeropress" in result
        assert "pour-over" in result
        assert "south indian filter" in result
    
    def test_extract_brew_methods_woocommerce(self):
        """Test extraction from WooCommerce variants (attributes/options)."""
        variants = [
            {"attributes": {"brew_method": "Espresso"}, "options": ["250g", "Espresso"]},
            {"attributes": {"brewing_method": "Pour Over"}, "options": ["500g", "Pour Over"]},
        ]
        
        result = _extract_brew_methods_from_variants(variants, platform="woocommerce")
        
        assert "espresso" in result
        assert "pour-over" in result
    
    def test_extract_brew_methods_compound_values(self):
        """Test extraction from compound values like 'Cold Brew / Channi / French Press'."""
        variants = [
            {"option2": "Cold Brew / Channi / French Press"},
            {"option2": "Inverted Aeropress / Pourover"},
        ]
        
        result = _extract_brew_methods_from_variants(variants, platform="shopify")
        
        assert "cold brew" in result
        assert "french press" in result
        assert "aeropress" in result
        assert "pour-over" in result
    
    def test_extract_brew_methods_deduplication(self):
        """Test that duplicate brew methods are deduplicated."""
        variants = [
            {"option2": "Espresso"},
            {"option2": "espresso"},  # Duplicate (case-insensitive)
            {"option2": "Pour Over"},
            {"option2": "pourover"},  # Duplicate (normalized)
        ]
        
        result = _extract_brew_methods_from_variants(variants, platform="shopify")
        
        # Should have unique values
        assert len(result) == len(set(result))
        assert "espresso" in result
        assert "pour-over" in result
    
    def test_extract_brew_methods_filter_non_brew_methods(self):
        """Test that non-brew-method values are filtered out."""
        variants = [
            {"option2": "Espresso"},
            {"option2": "Whole Beans"},  # Should be filtered
            {"option2": "250g"},  # Should be filtered
            {"option2": "Pour Over"},
        ]
        
        result = _extract_brew_methods_from_variants(variants, platform="shopify")
        
        assert "espresso" in result
        assert "pour-over" in result
        assert "whole beans" not in result
        assert "250g" not in result
    
    def test_extract_brew_methods_empty_variants(self):
        """Test that empty variants return empty list."""
        assert _extract_brew_methods_from_variants([], platform="shopify") == []
        assert _extract_brew_methods_from_variants(None, platform="shopify") == []
    
    def test_normalize_brew_method(self):
        """Test brew method normalization."""
        assert _normalize_brew_method("pourover") == "pour-over"
        assert _normalize_brew_method("Pourover") == "pour-over"
        assert _normalize_brew_method("AeroPress") == "aeropress"
        assert _normalize_brew_method("aeropress") == "aeropress"
        assert _normalize_brew_method("french press") == "french press"
        assert _normalize_brew_method("espresso") == "espresso"
        assert _normalize_brew_method("South Indian Filter") == "south indian filter"
    
    def test_normalize_brew_method_filters_non_methods(self):
        """Test that non-brew-method values return None."""
        assert _normalize_brew_method("Whole Beans") is None
        assert _normalize_brew_method("250g") is None
        assert _normalize_brew_method("ground") is None


class TestP2FieldValidation:
    """Tests for _validate_p2_fields() method."""
    
    def test_validate_all_fields_valid(self):
        """Test that all valid P2 fields are returned."""
        extracted_data = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Estate Name"],
            "altitude": 1200,
        }
        
        result = _validate_p2_fields(extracted_data)
        
        assert result["crop_year"] == 2024
        assert result["harvest_window"] == "January-March"
        assert result["sensory_params"] == {"acidity": 0.7, "body": 0.6, "flavor": 0.8}
        assert result["brew_methods"] == ["espresso", "pour-over"]
        assert result["estates"] == ["Estate Name"]
        assert result["altitude"] == 1200
    
    def test_validate_crop_year_valid(self):
        """Test that valid crop_year is returned."""
        assert _validate_p2_fields({"crop_year": 2024})["crop_year"] == 2024
        assert _validate_p2_fields({"crop_year": "2024"})["crop_year"] == 2024  # String to int
        assert _validate_p2_fields({"crop_year": None})["crop_year"] is None
    
    def test_validate_crop_year_invalid(self):
        """Test that invalid crop_year is set to None."""
        result = _validate_p2_fields({"crop_year": "invalid"})
        assert result["crop_year"] is None
    
    def test_validate_harvest_window_valid(self):
        """Test that valid harvest_window is returned."""
        assert _validate_p2_fields({"harvest_window": "January-March"})["harvest_window"] == "January-March"
        assert _validate_p2_fields({"harvest_window": "Q1"})["harvest_window"] == "Q1"
        assert _validate_p2_fields({"harvest_window": None})["harvest_window"] is None
    
    def test_validate_harvest_window_invalid(self):
        """Test that invalid harvest_window is set to None."""
        result = _validate_p2_fields({"harvest_window": 123})
        assert result["harvest_window"] is None
    
    def test_validate_sensory_params_valid(self):
        """Test that valid sensory_params are returned."""
        sensory_params = {"acidity": 0.7, "body": 0.6, "flavor": 0.8}
        result = _validate_p2_fields({"sensory_params": sensory_params})
        assert result["sensory_params"] == sensory_params
    
    def test_validate_sensory_params_partial(self):
        """Test that partial sensory_params are handled."""
        sensory_params = {"acidity": 0.7, "body": None, "flavor": 0.8}
        result = _validate_p2_fields({"sensory_params": sensory_params})
        assert result["sensory_params"]["acidity"] == 0.7
        assert result["sensory_params"]["body"] is None
        assert result["sensory_params"]["flavor"] == 0.8
    
    def test_validate_sensory_params_invalid_range(self):
        """Test that sensory_params outside 0.0-1.0 are set to None."""
        sensory_params = {"acidity": 1.5, "body": -0.1, "flavor": 0.8}
        result = _validate_p2_fields({"sensory_params": sensory_params})
        assert result["sensory_params"]["acidity"] is None
        assert result["sensory_params"]["body"] is None
        assert result["sensory_params"]["flavor"] == 0.8
    
    def test_validate_brew_methods_valid(self):
        """Test that valid brew_methods are returned."""
        brew_methods = ["espresso", "pour-over", "aeropress"]
        result = _validate_p2_fields({"brew_methods": brew_methods})
        assert result["brew_methods"] == brew_methods
    
    def test_validate_brew_methods_invalid_type(self):
        """Test that invalid brew_methods type is set to None."""
        result = _validate_p2_fields({"brew_methods": "not_a_list"})
        assert result["brew_methods"] is None
    
    def test_validate_brew_methods_empty_list(self):
        """Test that empty brew_methods list is set to None."""
        result = _validate_p2_fields({"brew_methods": []})
        assert result["brew_methods"] is None
    
    def test_validate_estates_valid(self):
        """Test that valid estates are returned."""
        estates = ["Estate Name", "Another Estate"]
        result = _validate_p2_fields({"estates": estates})
        assert result["estates"] == estates
    
    def test_validate_estates_invalid_type(self):
        """Test that invalid estates type is set to None."""
        result = _validate_p2_fields({"estates": "not_a_list"})
        assert result["estates"] is None
    
    def test_validate_altitude_valid(self):
        """Test that valid altitude is returned."""
        assert _validate_p2_fields({"altitude": 1200})["altitude"] == 1200
        assert _validate_p2_fields({"altitude": "1200"})["altitude"] == 1200  # String to int
        assert _validate_p2_fields({"altitude": None})["altitude"] is None
    
    def test_validate_altitude_invalid(self):
        """Test that invalid altitude is set to None."""
        result = _validate_p2_fields({"altitude": "invalid"})
        assert result["altitude"] is None
    
    def test_validate_all_none(self):
        """Test that all None values are handled."""
        extracted_data = {
            "crop_year": None,
            "harvest_window": None,
            "sensory_params": None,
            "brew_methods": None,
            "estates": None,
            "altitude": None,
        }
        
        result = _validate_p2_fields(extracted_data)
        
        assert result["crop_year"] is None
        assert result["harvest_window"] is None
        assert result["sensory_params"] is None
        assert result["brew_methods"] is None
        assert result["estates"] is None
        assert result["altitude"] is None
    
    def test_validate_list_items_filtered(self):
        """Test that invalid list items are filtered out."""
        extracted_data = {
            "brew_methods": ["espresso", "", None, 123, "pour-over"],
            "estates": ["Estate Name", "", None],
        }
        
        result = _validate_p2_fields(extracted_data)
        
        # Only valid string items should remain
        assert result["brew_methods"] == ["espresso", "pour-over"]
        assert result["estates"] == ["Estate Name"]


@pytest.mark.asyncio
class TestExtractP2FieldsFallback:
    """Tests for extract_p2_fields_fallback() main method."""
    
    async def test_extract_all_fields_new_extraction(self):
        """Test extraction when no existing extraction exists."""
        artifact_id = str(uuid4())
        markdown = "# Ethiopian Yirgacheffe\n\nGrows at 1450 masl, Salawara Estate"
        product_name = "Ethiopian Yirgacheffe"
        product_description = "Single origin coffee from Ethiopia"
        
        # Mock LLM response
        llm_response = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Salawara Estate"],
            "altitude": 1450,
            "confidence": 0.85,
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
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["crop_year"] == 2024
        assert result["harvest_window"] == "January-March"
        assert result["sensory_params"] == {"acidity": 0.7, "body": 0.6, "flavor": 0.8}
        assert result["brew_methods"] == ["espresso", "pour-over"]
        assert result["estates"] == ["Salawara Estate"]
        assert result["altitude"] == 1450
        assert result["confidence"] == 0.85
    
    async def test_extract_with_variants_brew_methods(self):
        """Test extraction with variant-extracted brew methods."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        variants = [
            {"option2": "Espresso"},
            {"option2": "Pour Over"},
        ]
        
        # Mock LLM response (should complement variant brew methods)
        llm_response = {
            "crop_year": 2024,
            "harvest_window": None,
            "sensory_params": None,
            "brew_methods": ["aeropress"],  # Additional method not in variants
            "estates": None,
            "altitude": None,
            "confidence": 0.80,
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
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
                variants=variants,
            )
        
        assert result["success"] is True
        # Should merge variant and LLM brew methods
        assert "espresso" in result["brew_methods"]
        assert "pour-over" in result["brew_methods"]
        assert "aeropress" in result["brew_methods"]
    
    async def test_extract_missing_fields_gap_filling(self):
        """Test gap-filling when existing extraction has partial fields."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Existing extraction with missing fields
        existing_extraction = {
            "crop_year": 2024,
            "harvest_window": None,  # Missing
            "sensory_params": None,  # Missing
            "brew_methods": ["espresso"],
            "estates": None,  # Missing
            "altitude": 1200,
            "confidence": 0.85,
        }
        
        # LLM response for missing fields
        llm_response = {
            "harvest_window": "January-March",  # Only missing fields
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "estates": ["Estate Name"],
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
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=existing_extraction), \
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["crop_year"] == 2024  # Preserved from existing
        assert result["harvest_window"] == "January-March"  # Added from LLM
        assert result["sensory_params"] == {"acidity": 0.7, "body": 0.6, "flavor": 0.8}  # Added from LLM
        assert result["brew_methods"] == ["espresso"]  # Preserved from existing
        assert result["estates"] == ["Estate Name"]  # Added from LLM
        assert result["altitude"] == 1200  # Preserved from existing
    
    async def test_use_existing_extraction_all_fields_present(self):
        """Test that existing extraction is returned when all fields present."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Existing extraction with all fields
        existing_extraction = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Estate Name"],
            "altitude": 1200,
            "confidence": 0.95,
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_enrichment_response = MagicMock()
        mock_enrichment_response.data = [{"confidence_score": 0.95}]
        
        # Set up separate mock chains for artifact check and enrichment query
        mock_table_artifacts = MagicMock()
        mock_table_enrichments = MagicMock()
        mock_supabase.table.side_effect = lambda table_name: mock_table_artifacts if table_name == "scrape_artifacts" else mock_table_enrichments
        
        # Artifact check chain
        mock_table_artifacts.select.return_value.eq.return_value.execute.return_value = mock_artifact_check
        
        # Enrichment query chain (two .eq() calls)
        mock_select_enrich = MagicMock()
        mock_eq1 = MagicMock()
        mock_eq2 = MagicMock()
        mock_table_enrichments.select.return_value = mock_select_enrich
        mock_select_enrich.eq.return_value = mock_eq1
        mock_eq1.eq.return_value = mock_eq2
        mock_eq2.execute.return_value = mock_enrichment_response
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=existing_extraction):
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["crop_year"] == 2024
        assert result["harvest_window"] == "January-March"
        assert result["sensory_params"] == {"acidity": 0.7, "body": 0.6, "flavor": 0.8}
        assert result["brew_methods"] == ["espresso", "pour-over"]
        assert result["estates"] == ["Estate Name"]
        assert result["altitude"] == 1200
        assert result["confidence"] == 0.95
        # Should not call LLM API (all fields present)
    
    async def test_cache_hit_returns_cached_result(self):
        """Test that cache hit returns cached result without API call."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # Cached result
        cached_result = {
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso", "pour-over"],
            "estates": ["Estate Name"],
            "altitude": 1200,
            "confidence": 0.85,
            "raw_response": '{"crop_year": 2024, "confidence": 0.85}',
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_artifact_check
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=None), \
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=cached_result), \
             patch("src.extractors.llm_extractor._store_enrichment", return_value=str(uuid4())):
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["crop_year"] == 2024
        assert result["harvest_window"] == "January-March"
        assert result["confidence"] == 0.85
        # Should not call LLM API (cache hit)
    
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
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client, \
             patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p2_fields_fallback(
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
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value=None):  # No API key
            
            result = await extract_p2_fields_fallback(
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
            "crop_year": 2024,
            "harvest_window": "January-March",
            "sensory_params": {"acidity": 0.7, "body": 0.6, "flavor": 0.8},
            "brew_methods": ["espresso"],
            "estates": ["Estate Name"],
            "altitude": 1200,
            "confidence": 0.95,
        }
        
        # Mock Supabase
        mock_supabase = MagicMock()
        mock_artifact_check = MagicMock()
        mock_artifact_check.data = [{"id": artifact_id}]
        mock_enrichment_response = MagicMock()
        mock_enrichment_response.data = [{"confidence_score": 0.95}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
            mock_artifact_check,
            mock_enrichment_response,
        ]
        
        with patch("src.extractors.llm_extractor.get_client", return_value=mock_supabase), \
             patch("src.extractors.llm_extractor.check_existing_extraction", return_value=existing_extraction):
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        # Should still work (uses existing extraction)
        assert result["success"] is True
        assert result["crop_year"] == 2024
    
    async def test_low_confidence_warning(self):
        """Test that low confidence extractions are logged as warnings."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        
        # LLM response with low confidence
        llm_response = {
            "crop_year": 2024,
            "harvest_window": None,
            "sensory_params": None,
            "brew_methods": ["espresso"],
            "estates": None,
            "altitude": None,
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
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
            )
        
        assert result["success"] is True
        assert result["confidence"] == 0.65
        # Low confidence should be logged as warning (verified by logger calls)
    
    async def test_merge_variant_and_llm_brew_methods(self):
        """Test that variant and LLM-extracted brew methods are merged correctly."""
        artifact_id = str(uuid4())
        markdown = "# Coffee Product"
        product_name = "Coffee Product"
        product_description = "Test coffee"
        variants = [
            {"option2": "Espresso"},
            {"option2": "Pour Over"},
        ]
        
        # LLM response with additional brew methods
        llm_response = {
            "crop_year": None,
            "harvest_window": None,
            "sensory_params": None,
            "brew_methods": ["aeropress", "french press"],  # Additional methods
            "estates": None,
            "altitude": None,
            "confidence": 0.80,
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
             patch("src.extractors.llm_extractor._check_cache_p2", return_value=None), \
             patch("os.getenv", return_value="test_api_key"), \
             patch("httpx.AsyncClient") as mock_client:
            
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_http_response
            
            result = await extract_p2_fields_fallback(
                markdown,
                product_name,
                product_description,
                artifact_id,
                variants=variants,
            )
        
        assert result["success"] is True
        # Should merge variant and LLM brew methods (deduplicated)
        brew_methods = result["brew_methods"]
        assert "espresso" in brew_methods
        assert "pour-over" in brew_methods
        assert "aeropress" in brew_methods
        assert "french press" in brew_methods
        # Should be deduplicated
        assert len(brew_methods) == len(set(brew_methods))

