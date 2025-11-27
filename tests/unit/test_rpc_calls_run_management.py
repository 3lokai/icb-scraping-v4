"""Unit tests for RPC function wrappers - Run Management.

Tests for start_scrape_run() and finish_scrape_run() functions in
src/database/rpc_calls.py.
"""

import pytest
from unittest.mock import MagicMock, patch

from src.database.rpc_calls import finish_scrape_run, start_scrape_run
from src.utils.errors import DatabaseError


class TestStartScrapeRun:
    """Tests for start_scrape_run() function."""
    
    def test_imports_successfully(self):
        """Test that functions can be imported."""
        from src.database.rpc_calls import start_scrape_run, finish_scrape_run
        assert callable(start_scrape_run)
        assert callable(finish_scrape_run)
    
    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_and_returns_run_id(self, mock_logger, mock_get_client):
        """Test start_scrape_run() successfully calls RPC and returns run_id."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["550e8400-e29b-41d4-a716-446655440000"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client
        
        # Call function
        run_id = start_scrape_run("source-123")
        
        # Verify RPC was called correctly
        mock_client.rpc.assert_called_once_with(
            "rpc_scrape_run_start",
            {"p_source_id": "source-123"}
        )
        mock_client.rpc.return_value.execute.assert_called_once()
        
        # Verify return value
        assert run_id == "550e8400-e29b-41d4-a716-446655440000"
        
        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Scrape run started"
        assert call_args[1]["extra"]["source_id"] == "source-123"
        assert call_args[1]["extra"]["run_id"] == run_id
    
    @patch("src.database.rpc_calls.get_client")
    def test_handles_string_response(self, mock_get_client):
        """Test start_scrape_run() handles string response (not array)."""
        # Setup mock with string response
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = "550e8400-e29b-41d4-a716-446655440000"
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client
        
        # Call function
        run_id = start_scrape_run("source-123")
        
        # Verify return value
        assert run_id == "550e8400-e29b-41d4-a716-446655440000"
    
    @patch("src.database.rpc_calls.get_client")
    def test_handles_empty_response_raises_database_error(self, mock_get_client):
        """Test start_scrape_run() handles empty response (raises DatabaseError)."""
        # Setup mock with empty response
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = None
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            start_scrape_run("source-123")
        
        assert "empty response" in str(exc_info.value).lower()
        assert "source-123" in str(exc_info.value)
    
    @patch("src.database.rpc_calls.get_client")
    def test_handles_empty_array_raises_database_error(self, mock_get_client):
        """Test start_scrape_run() handles empty array response."""
        # Setup mock with empty array
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = []
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            start_scrape_run("source-123")
        
        assert "empty array" in str(exc_info.value).lower()
        assert "source-123" in str(exc_info.value)
    
    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_handles_rpc_errors_raises_database_error(self, mock_logger, mock_get_client):
        """Test start_scrape_run() handles RPC errors (raises DatabaseError with context)."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("Connection failed")
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        with pytest.raises(DatabaseError) as exc_info:
            start_scrape_run("source-123")
        
        # Verify error message includes context
        assert "source-123" in str(exc_info.value)
        assert "Failed to start scrape run" in str(exc_info.value)
        
        # Verify exception chaining
        assert exc_info.value.__cause__ is not None
        
        # Verify error logging
        mock_logger.error.assert_called_once()
    
    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_logs_run_start_with_correct_context(self, mock_logger, mock_get_client):
        """Test start_scrape_run() logs run start with correct context."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_result.data = ["run-id-123"]
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client
        
        # Call function
        start_scrape_run("source-456")
        
        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Scrape run started"
        assert call_args[1]["extra"]["source_id"] == "source-456"
        assert call_args[1]["extra"]["run_id"] == "run-id-123"


class TestFinishScrapeRun:
    """Tests for finish_scrape_run() function."""
    
    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_successfully_calls_rpc_with_valid_status(self, mock_logger, mock_get_client):
        """Test finish_scrape_run() successfully calls RPC with valid status."""
        # Setup mock
        mock_client = MagicMock()
        mock_result = MagicMock()
        mock_client.rpc.return_value.execute.return_value = mock_result
        mock_get_client.return_value = mock_client
        
        # Call function
        stats = {"products_found": 50, "products_processed": 48, "errors": 2}
        finish_scrape_run("run-id-123", stats, "ok")
        
        # Verify RPC was called correctly
        mock_client.rpc.assert_called_once_with(
            "rpc_scrape_run_finish",
            {
                "p_run_id": "run-id-123",
                "p_stats": stats,
                "p_status": "ok"
            }
        )
        mock_client.rpc.return_value.execute.assert_called_once()
        
        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Scrape run finished"
        assert call_args[1]["extra"]["run_id"] == "run-id-123"
        assert call_args[1]["extra"]["status"] == "ok"
        assert call_args[1]["extra"]["stats"] == stats
    
    def test_validates_status_raises_value_error_for_invalid(self):
        """Test finish_scrape_run() validates status (raises ValueError for invalid status)."""
        # Test invalid status values
        invalid_statuses = ["invalid", "OK", "Partial", "FAIL", "", "success"]
        
        for invalid_status in invalid_statuses:
            with pytest.raises(ValueError) as exc_info:
                finish_scrape_run("run-id", {}, invalid_status)
            
            assert "Invalid status" in str(exc_info.value)
            assert invalid_status in str(exc_info.value)
            assert "Must be one of: 'ok', 'partial', 'fail'" in str(exc_info.value)
    
    def test_validates_status_accepts_all_valid_values(self):
        """Test finish_scrape_run() accepts all valid status values."""
        valid_statuses = ["ok", "partial", "fail"]
        
        with patch("src.database.rpc_calls.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client
            
            for status in valid_statuses:
                finish_scrape_run("run-id", {}, status)
                # Reset mock for next iteration
                mock_client.rpc.reset_mock()
    
    def test_validates_stats_raises_type_error_for_non_dict(self):
        """Test finish_scrape_run() validates stats (raises TypeError for non-dict)."""
        # Test invalid stats types
        invalid_stats = [None, [], "string", 123, True]
        
        for invalid_stat in invalid_stats:
            with pytest.raises(TypeError) as exc_info:
                finish_scrape_run("run-id", invalid_stat, "ok")
            
            assert "stats must be a dictionary" in str(exc_info.value)
            assert type(invalid_stat).__name__ in str(exc_info.value)
    
    def test_validates_stats_accepts_dict(self):
        """Test finish_scrape_run() accepts dictionary stats."""
        valid_stats = [
            {},
            {"products_found": 50},
            {"products_found": 50, "products_processed": 48, "errors": 2}
        ]
        
        with patch("src.database.rpc_calls.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client
            
            for stats in valid_stats:
                finish_scrape_run("run-id", stats, "ok")
                # Reset mock for next iteration
                mock_client.rpc.reset_mock()
    
    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_handles_rpc_errors_raises_database_error(self, mock_logger, mock_get_client):
        """Test finish_scrape_run() handles RPC errors (raises DatabaseError with context)."""
        # Setup mock to raise exception
        mock_client = MagicMock()
        mock_client.rpc.return_value.execute.side_effect = Exception("Connection failed")
        mock_get_client.return_value = mock_client
        
        # Call function and verify exception
        stats = {"products_found": 50}
        with pytest.raises(DatabaseError) as exc_info:
            finish_scrape_run("run-id-123", stats, "partial")
        
        # Verify error message includes context
        assert "run-id-123" in str(exc_info.value)
        assert "partial" in str(exc_info.value)
        assert "Failed to finish scrape run" in str(exc_info.value)
        
        # Verify exception chaining
        assert exc_info.value.__cause__ is not None
        
        # Verify error logging
        mock_logger.error.assert_called_once()
    
    @patch("src.database.rpc_calls.get_client")
    @patch("src.database.rpc_calls._logger")
    def test_logs_run_completion_with_correct_context(self, mock_logger, mock_get_client):
        """Test finish_scrape_run() logs run completion with correct context."""
        # Setup mock
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Call function
        stats = {"products_found": 50, "products_processed": 48, "errors": 2}
        finish_scrape_run("run-id-456", stats, "fail")
        
        # Verify logging
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert call_args[0][0] == "Scrape run finished"
        assert call_args[1]["extra"]["run_id"] == "run-id-456"
        assert call_args[1]["extra"]["status"] == "fail"
        assert call_args[1]["extra"]["stats"] == stats
    
    def test_error_messages_include_context(self):
        """Test error messages include context (source_id, run_id, status)."""
        # Test DatabaseError from start_scrape_run includes source_id
        with patch("src.database.rpc_calls.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.rpc.return_value.execute.side_effect = Exception("Test error")
            mock_get_client.return_value = mock_client
            
            with pytest.raises(DatabaseError) as exc_info:
                start_scrape_run("source-789")
            
            assert "source-789" in str(exc_info.value)
        
        # Test DatabaseError from finish_scrape_run includes run_id and status
        with patch("src.database.rpc_calls.get_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.rpc.return_value.execute.side_effect = Exception("Test error")
            mock_get_client.return_value = mock_client
            
            with pytest.raises(DatabaseError) as exc_info:
                finish_scrape_run("run-id-999", {}, "ok")
            
            assert "run-id-999" in str(exc_info.value)
            assert "ok" in str(exc_info.value)

