"""Unit tests for RPC function wrappers - Artifact Storage.

Tests for record_artifact() function in src/database/rpc_calls.py.
"""

import json
import pytest
from unittest.mock import MagicMock, patch

from src.database.rpc_calls import record_artifact
from src.utils.errors import DatabaseError


class TestRecordArtifact:
    """Tests for record_artifact() function."""

    def test_imports_successfully(self):
        """Test that function can be imported."""
        from src.database.rpc_calls import record_artifact
        assert callable(record_artifact)

    def test_imports_from_package(self):
        """Test that function can be imported from src.database package."""
        from src.database import record_artifact
        assert callable(record_artifact)

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_and_returns_artifact_id(
        self, mock_logger, mock_get_client
    ):
        """Test record_artifact() successfully calls RPC and returns artifact_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare artifact data with required parameters
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        # Call function
        artifact_id = record_artifact(artifact_data)

        # Verify RPC was called correctly
        mock_client.rpc.assert_called_once_with("rpc_record_artifact", artifact_data)
        mock_client.rpc.return_value.execute.assert_called_once()

        # Verify return value
        assert artifact_id == "550e8400-e29b-41d4-a716-446655440000"

        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Artifact recorded"
        assert call_args[1]["extra"]["run_id"] == "run-123"
        assert call_args[1]["extra"]["url"] == "https://example.com/products"
        assert call_args[1]["extra"]["artifact_id"] == artifact_id

    @patch("src.database.rpc_calls.get_client")
    def test_successfully_calls_rpc_with_optional_parameters(self, mock_get_client):
        """Test record_artifact() with optional parameters."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare artifact data with required and optional parameters
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
            "p_saved_html_path": "/path/to/file.html",
            "p_saved_json": {"key": "value"},
        }

        # Call function
        artifact_id = record_artifact(artifact_data)

        # Verify RPC was called with serialized JSON
        call_args = mock_client.rpc.call_args
        assert call_args[0][0] == "rpc_record_artifact"
        rpc_params = call_args[0][1]
        assert rpc_params["p_saved_json"] == json.dumps({"key": "value"})
        assert rpc_params["p_saved_html_path"] == "/path/to/file.html"

        # Verify return value
        assert artifact_id == "550e8400-e29b-41d4-a716-446655440000"

    @patch("src.database.rpc_calls.get_client")
    def test_validates_p_body_len_is_int(self, mock_get_client):
        """Test record_artifact() validates p_body_len is int (raises TypeError for non-int)."""
        artifact_data = {
            "p_body_len": "12345",  # String instead of int
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        with pytest.raises(TypeError, match="p_body_len must be an integer"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_validates_p_http_status_is_int(self, mock_get_client):
        """Test record_artifact() validates p_http_status is int (raises TypeError for non-int)."""
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": "200",  # String instead of int
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        with pytest.raises(TypeError, match="p_http_status must be an integer"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_validates_p_run_id_missing(self, mock_get_client):
        """Test record_artifact() validates p_run_id (raises ValueError for missing)."""
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            # Missing p_run_id
            "p_url": "https://example.com/products",
        }

        with pytest.raises(ValueError, match="Missing required parameter: p_run_id"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_validates_p_run_id_empty(self, mock_get_client):
        """Test record_artifact() validates p_run_id (raises ValueError for empty)."""
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "",  # Empty string
            "p_url": "https://example.com/products",
        }

        with pytest.raises(ValueError, match="p_run_id must be a non-empty string"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_validates_p_url_missing(self, mock_get_client):
        """Test record_artifact() validates p_url (raises ValueError for missing)."""
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            # Missing p_url
        }

        with pytest.raises(ValueError, match="Missing required parameter: p_url"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_validates_p_url_empty(self, mock_get_client):
        """Test record_artifact() validates p_url (raises ValueError for empty)."""
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "",  # Empty string
        }

        with pytest.raises(ValueError, match="p_url must be a non-empty string"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_serializes_p_saved_json_dict_to_json(
        self, mock_logger, mock_get_client
    ):
        """Test record_artifact() serializes p_saved_json Dict to JSON."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare artifact data with Dict p_saved_json
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
            "p_saved_json": {"key": "value", "nested": {"data": 123}},
        }

        # Call function
        record_artifact(artifact_data)

        # Verify RPC was called with serialized JSON
        call_args = mock_client.rpc.call_args
        rpc_params = call_args[0][1]
        assert rpc_params["p_saved_json"] == json.dumps({"key": "value", "nested": {"data": 123}})
        assert isinstance(rpc_params["p_saved_json"], str)

    @patch("src.database.rpc_calls.get_client")
    def test_passes_through_p_saved_json_string_as_is(self, mock_get_client):
        """Test record_artifact() passes through p_saved_json string as-is."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare artifact data with string p_saved_json
        json_string = json.dumps({"key": "value"})
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
            "p_saved_json": json_string,
        }

        # Call function
        record_artifact(artifact_data)

        # Verify RPC was called with string as-is
        call_args = mock_client.rpc.call_args
        rpc_params = call_args[0][1]
        assert rpc_params["p_saved_json"] == json_string

    @patch("src.database.rpc_calls.get_client")
    def test_omits_p_saved_json_if_none(self, mock_get_client):
        """Test record_artifact() omits p_saved_json if None."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        # Prepare artifact data with None p_saved_json
        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
            "p_saved_json": None,
        }

        # Call function
        record_artifact(artifact_data)

        # Verify RPC was called without p_saved_json
        call_args = mock_client.rpc.call_args
        rpc_params = call_args[0][1]
        assert "p_saved_json" not in rpc_params

    @patch("src.database.rpc_calls.get_client")
    def test_handles_json_serialization_errors(self, mock_get_client):
        """Test record_artifact() handles JSON serialization errors (raises ValueError)."""
        # Create a non-serializable object
        class NonSerializable:
            pass

        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
            "p_saved_json": {"key": NonSerializable()},  # Non-serializable
        }

        with pytest.raises(ValueError, match="Failed to serialize p_saved_json to JSON"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_handles_empty_response(self, mock_get_client):
        """Test record_artifact() handles empty response (raises DatabaseError)."""
        # Setup mock with empty response
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = None
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        with pytest.raises(DatabaseError, match="RPC call returned empty response"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_handles_empty_array_response(self, mock_get_client):
        """Test record_artifact() handles empty array response (raises DatabaseError)."""
        # Setup mock with empty array
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        with pytest.raises(DatabaseError, match="RPC call returned empty array"):
            record_artifact(artifact_data)

    @patch("src.database.rpc_calls.get_client")
    def test_handles_string_response_format(self, mock_get_client):
        """Test record_artifact() handles string response format (not array)."""
        # Setup mock with string response
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = "550e8400-e29b-41d4-a716-446655440000"  # String, not array
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        artifact_id = record_artifact(artifact_data)
        assert artifact_id == "550e8400-e29b-41d4-a716-446655440000"

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_handles_rpc_errors(self, mock_logger, mock_get_client):
        """Test record_artifact() handles RPC errors (raises DatabaseError with context)."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("RPC error")
        mock_get_client.return_value = mock_client

        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        with pytest.raises(DatabaseError) as exc_info:
            record_artifact(artifact_data)

        # Verify error message includes context
        assert "run_id=run-123" in str(exc_info.value)
        assert "url=https://example.com/products" in str(exc_info.value)

        # Verify error logging
        mock_logger.error.assert_called_once()
        error_call = mock_logger.error.call_args
        assert "run_id=run-123" in error_call[0][0]
        assert "url=https://example.com/products" in error_call[0][0]

    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_logs_artifact_storage_with_correct_context(
        self, mock_logger, mock_get_client
    ):
        """Test record_artifact() logs artifact storage with correct context."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client

        artifact_data = {
            "p_body_len": 12345,
            "p_http_status": 200,
            "p_run_id": "run-123",
            "p_url": "https://example.com/products",
        }

        artifact_id = record_artifact(artifact_data)

        # Verify logging with correct context
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Artifact recorded"
        extra = call_args[1]["extra"]
        assert extra["run_id"] == "run-123"
        assert extra["url"] == "https://example.com/products"
        assert extra["artifact_id"] == artifact_id

