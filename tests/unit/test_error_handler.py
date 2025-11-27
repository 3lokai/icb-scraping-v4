"""Unit tests for error handling utilities.

Tests for retry_with_backoff(), handle_network_error(), handle_database_error(),
and handle_api_error() functions in src/utils/error_handler.py.
"""

import time
from unittest.mock import MagicMock, Mock, patch

import pytest
import requests

from src.utils.error_handler import (
    handle_api_error,
    handle_database_error,
    handle_network_error,
    retry_with_backoff,
)
from src.utils.errors import AdapterError, DatabaseError, ScrapingError


class TestErrorHandlerImports:
    """Tests for function imports."""
    
    def test_imports_from_module(self):
        """Test that functions can be imported from module."""
        from src.utils.error_handler import (
            handle_api_error,
            handle_database_error,
            handle_network_error,
            retry_with_backoff,
        )
        assert callable(retry_with_backoff)
        assert callable(handle_network_error)
        assert callable(handle_database_error)
        assert callable(handle_api_error)


class TestRetryWithBackoff:
    """Tests for retry_with_backoff() function."""
    
    def test_successful_function_call_no_retries(self):
        """Test successful function call requires no retries."""
        def success_func():
            return "success"
        
        result = retry_with_backoff(success_func)
        assert result == "success"
    
    def test_retry_on_transient_error_connection_error(self):
        """Test retry on transient error (ConnectionError)."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 3:
                raise ConnectionError("Connection failed")
            return "success"
        
        with patch("time.sleep"):  # Mock sleep to speed up test
            result = retry_with_backoff(failing_func, max_attempts=3, initial_delay=0.1)
        
        assert result == "success"
        assert call_count[0] == 3
    
    def test_retry_on_transient_error_timeout_error(self):
        """Test retry on transient error (TimeoutError)."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 2:
                raise TimeoutError("Request timeout")
            return "success"
        
        with patch("time.sleep"):
            result = retry_with_backoff(failing_func, max_attempts=3, initial_delay=0.1)
        
        assert result == "success"
        assert call_count[0] == 2
    
    def test_failure_after_max_attempts(self):
        """Test failure after max attempts exhausted."""
        call_count = [0]
        
        def always_failing_func():
            call_count[0] += 1
            raise ConnectionError("Connection failed")
        
        with patch("time.sleep"):
            with pytest.raises(ConnectionError) as exc_info:
                retry_with_backoff(always_failing_func, max_attempts=3, initial_delay=0.1)
        
        assert call_count[0] == 3
        assert "Connection failed" in str(exc_info.value)
    
    def test_exponential_backoff_timing(self):
        """Test exponential backoff timing (verify delays)."""
        call_count = [0]
        sleep_calls = []
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 3:
                raise ConnectionError("Connection failed")
            return "success"
        
        with patch("time.sleep", side_effect=lambda delay: sleep_calls.append(delay)):
            retry_with_backoff(failing_func, max_attempts=3, initial_delay=1.0)
        
        # Should have 2 sleep calls (before attempt 2 and attempt 3)
        assert len(sleep_calls) == 2
        assert sleep_calls[0] == 1.0  # initial_delay * (2 ** 0) = 1.0
        assert sleep_calls[1] == 2.0  # initial_delay * (2 ** 1) = 2.0
    
    def test_non_retryable_error_value_error(self):
        """Test non-retryable error (ValueError) - should not retry."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            raise ValueError("Invalid value")
        
        with patch("time.sleep"):
            with pytest.raises(ValueError) as exc_info:
                retry_with_backoff(failing_func, max_attempts=3, initial_delay=0.1)
        
        # Should only be called once (no retries for non-retryable errors)
        assert call_count[0] == 1
        assert "Invalid value" in str(exc_info.value)
    
    def test_non_retryable_error_type_error(self):
        """Test non-retryable error (TypeError) - should not retry."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            raise TypeError("Invalid type")
        
        with patch("time.sleep"):
            with pytest.raises(TypeError) as exc_info:
                retry_with_backoff(failing_func, max_attempts=3, initial_delay=0.1)
        
        assert call_count[0] == 1
        assert "Invalid type" in str(exc_info.value)
    
    def test_custom_max_attempts(self):
        """Test custom max_attempts parameter."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 5:
                raise ConnectionError("Connection failed")
            return "success"
        
        with patch("time.sleep"):
            result = retry_with_backoff(failing_func, max_attempts=5, initial_delay=0.1)
        
        assert result == "success"
        assert call_count[0] == 5
    
    def test_custom_initial_delay(self):
        """Test custom initial_delay parameter."""
        call_count = [0]
        sleep_calls = []
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 3:
                raise ConnectionError("Connection failed")
            return "success"
        
        with patch("time.sleep", side_effect=lambda delay: sleep_calls.append(delay)):
            retry_with_backoff(failing_func, max_attempts=3, initial_delay=2.0)
        
        assert len(sleep_calls) == 2
        assert sleep_calls[0] == 2.0  # initial_delay * (2 ** 0) = 2.0
        assert sleep_calls[1] == 4.0  # initial_delay * (2 ** 1) = 4.0
    
    def test_retry_on_requests_connection_error(self):
        """Test retry on requests.exceptions.ConnectionError."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 2:
                raise requests.exceptions.ConnectionError("Connection failed")
            return "success"
        
        with patch("time.sleep"):
            result = retry_with_backoff(failing_func, max_attempts=3, initial_delay=0.1)
        
        assert result == "success"
        assert call_count[0] == 2
    
    def test_retry_on_requests_timeout(self):
        """Test retry on requests.exceptions.Timeout."""
        call_count = [0]
        
        def failing_func():
            call_count[0] += 1
            if call_count[0] < 2:
                raise requests.exceptions.Timeout("Request timeout")
            return "success"
        
        with patch("time.sleep"):
            result = retry_with_backoff(failing_func, max_attempts=3, initial_delay=0.1)
        
        assert result == "success"
        assert call_count[0] == 2


class TestHandleNetworkError:
    """Tests for handle_network_error() function."""
    
    def test_with_connection_error_retryable(self):
        """Test with ConnectionError (retryable)."""
        error = ConnectionError("Connection failed")
        context = {"roaster_id": "123", "url": "https://api.example.com"}
        
        error_dict = handle_network_error(error, context)
        
        assert error_dict["type"] == "network_error"
        assert "Connection failed" in error_dict["message"]
        assert error_dict["retryable"] is True
        assert error_dict["context"] == context
    
    def test_with_timeout_error_retryable(self):
        """Test with TimeoutError (retryable)."""
        error = TimeoutError("Request timeout")
        context = {"product_id": "456", "run_id": "run-789"}
        
        error_dict = handle_network_error(error, context)
        
        assert error_dict["type"] == "network_error"
        assert "Request timeout" in error_dict["message"]
        assert error_dict["retryable"] is True
        assert error_dict["context"] == context
    
    def test_with_requests_connection_error(self):
        """Test with requests.exceptions.ConnectionError."""
        error = requests.exceptions.ConnectionError("Connection failed")
        context = {"roaster_id": "123"}
        
        error_dict = handle_network_error(error, context)
        
        assert error_dict["type"] == "network_error"
        assert error_dict["retryable"] is True
        assert error_dict["context"] == context
    
    def test_error_dictionary_structure(self):
        """Test error dictionary structure."""
        error = ConnectionError("Test error")
        context = {"test": "value"}
        
        error_dict = handle_network_error(error, context)
        
        assert "type" in error_dict
        assert "message" in error_dict
        assert "retryable" in error_dict
        assert "context" in error_dict
        assert isinstance(error_dict["retryable"], bool)
        assert isinstance(error_dict["context"], dict)
    
    def test_logging_verification(self):
        """Test that logging is called (verify logger calls)."""
        error = ConnectionError("Test error")
        context = {"roaster_id": "123"}
        
        with patch("src.utils.error_handler._logger") as mock_logger:
            handle_network_error(error, context)
            
            # Verify error was logged
            mock_logger.error.assert_called_once()
            call_args = mock_logger.error.call_args
            assert "Network error encountered" in call_args[0][0]
            assert "error_type" in call_args[1]["extra"]


class TestHandleDatabaseError:
    """Tests for handle_database_error() function."""
    
    def test_with_database_error_connection_failure_retryable(self):
        """Test with DatabaseError (connection failure - retryable)."""
        error = DatabaseError("Connection to database failed")
        context = {"roaster_id": "123", "run_id": "run-456"}
        
        error_dict = handle_database_error(error, context)
        
        assert error_dict["type"] == "database_error"
        assert "Connection to database failed" in error_dict["message"]
        assert error_dict["retryable"] is True
        assert error_dict["context"] == context
    
    def test_with_database_error_query_error_not_retryable(self):
        """Test with DatabaseError (query error - may not be retryable)."""
        error = DatabaseError("Syntax error in SQL query")
        context = {"roaster_id": "123"}
        
        error_dict = handle_database_error(error, context)
        
        assert error_dict["type"] == "database_error"
        assert "Syntax error" in error_dict["message"]
        # Query errors are generally not retryable
        assert error_dict["retryable"] is False
        assert error_dict["context"] == context
    
    def test_with_database_error_timeout_retryable(self):
        """Test with DatabaseError (timeout - retryable)."""
        error = DatabaseError("Database connection timeout")
        context = {"product_id": "456"}
        
        error_dict = handle_database_error(error, context)
        
        assert error_dict["type"] == "database_error"
        assert error_dict["retryable"] is True
        assert error_dict["context"] == context
    
    def test_error_dictionary_structure(self):
        """Test error dictionary structure."""
        error = DatabaseError("Test error")
        context = {"test": "value"}
        
        error_dict = handle_database_error(error, context)
        
        assert "type" in error_dict
        assert "message" in error_dict
        assert "retryable" in error_dict
        assert "context" in error_dict
        assert isinstance(error_dict["retryable"], bool)
        assert isinstance(error_dict["context"], dict)
    
    def test_logging_verification(self):
        """Test that logging is called."""
        error = DatabaseError("Test error")
        context = {"roaster_id": "123"}
        
        with patch("src.utils.error_handler._logger") as mock_logger:
            handle_database_error(error, context)
            
            # Verify error was logged
            mock_logger.error.assert_called_once()
            call_args = mock_logger.error.call_args
            assert "Database error encountered" in call_args[0][0]


class TestHandleApiError:
    """Tests for handle_api_error() function."""
    
    def test_with_http_error_429_rate_limit_retryable(self):
        """Test with HTTPError 429 (rate limit - retryable)."""
        # Create a mock response with status 429
        mock_response = Mock()
        mock_response.status_code = 429
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"roaster_id": "123", "url": "https://api.example.com"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is True
        assert error_dict["status_code"] == 429
        assert error_dict["context"] == context
    
    def test_with_http_error_500_server_error_retryable(self):
        """Test with HTTPError 500 (server error - retryable)."""
        mock_response = Mock()
        mock_response.status_code = 500
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"product_id": "456"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is True
        assert error_dict["status_code"] == 500
        assert error_dict["context"] == context
    
    def test_with_http_error_404_client_error_not_retryable(self):
        """Test with HTTPError 404 (client error - not retryable)."""
        mock_response = Mock()
        mock_response.status_code = 404
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"roaster_id": "123"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is False
        assert error_dict["status_code"] == 404
        assert error_dict["context"] == context
    
    def test_with_http_error_400_client_error_not_retryable(self):
        """Test with HTTPError 400 (client error - not retryable)."""
        mock_response = Mock()
        mock_response.status_code = 400
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"product_id": "456"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is False
        assert error_dict["status_code"] == 400
    
    def test_with_http_error_503_server_error_retryable(self):
        """Test with HTTPError 503 (server error - retryable)."""
        mock_response = Mock()
        mock_response.status_code = 503
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"run_id": "run-789"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is True
        assert error_dict["status_code"] == 503
    
    def test_status_code_extraction_from_context(self):
        """Test status code extraction from context."""
        error = Exception("Generic error")
        context = {"status_code": 429, "roaster_id": "123"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["status_code"] == 429
        assert error_dict["retryable"] is True
    
    def test_with_requests_timeout_retryable(self):
        """Test with requests.exceptions.Timeout (retryable)."""
        error = requests.exceptions.Timeout("Request timeout")
        context = {"url": "https://api.example.com"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is True
        assert error_dict["status_code"] is None
    
    def test_with_requests_connection_error_retryable(self):
        """Test with requests.exceptions.ConnectionError (retryable)."""
        error = requests.exceptions.ConnectionError("Connection failed")
        context = {"roaster_id": "123"}
        
        error_dict = handle_api_error(error, context)
        
        assert error_dict["type"] == "api_error"
        assert error_dict["retryable"] is True
    
    def test_error_dictionary_structure(self):
        """Test error dictionary structure."""
        mock_response = Mock()
        mock_response.status_code = 500
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"test": "value"}
        
        error_dict = handle_api_error(error, context)
        
        assert "type" in error_dict
        assert "message" in error_dict
        assert "retryable" in error_dict
        assert "status_code" in error_dict
        assert "context" in error_dict
        assert isinstance(error_dict["retryable"], bool)
        assert isinstance(error_dict["status_code"], (int, type(None)))
        assert isinstance(error_dict["context"], dict)
    
    def test_logging_verification(self):
        """Test that logging is called."""
        mock_response = Mock()
        mock_response.status_code = 500
        error = requests.exceptions.HTTPError(response=mock_response)
        context = {"roaster_id": "123"}
        
        with patch("src.utils.error_handler._logger") as mock_logger:
            handle_api_error(error, context)
            
            # Verify error was logged
            mock_logger.error.assert_called_once()
            call_args = mock_logger.error.call_args
            assert "API error encountered" in call_args[0][0]
            assert "status_code" in call_args[1]["extra"]


class TestErrorHandlerIntegration:
    """Tests for integration with existing code."""
    
    def test_imports_work(self):
        """Test that imports work correctly."""
        from src.utils.error_handler import (
            handle_api_error,
            handle_database_error,
            handle_network_error,
            retry_with_backoff,
        )
        
        assert callable(retry_with_backoff)
        assert callable(handle_network_error)
        assert callable(handle_database_error)
        assert callable(handle_api_error)
    
    def test_compatibility_with_existing_exceptions_scraping_error(self):
        """Test compatibility with existing exceptions (ScrapingError)."""
        error = ScrapingError("Test error")
        context = {"roaster_id": "123"}
        
        # Should handle gracefully (not raise)
        error_dict = handle_network_error(error, context)
        assert error_dict["type"] == "network_error"
    
    def test_compatibility_with_existing_exceptions_adapter_error(self):
        """Test compatibility with existing exceptions (AdapterError)."""
        error = AdapterError("Test error", platform="shopify")
        context = {"roaster_id": "123"}
        
        # Should handle gracefully
        error_dict = handle_network_error(error, context)
        assert error_dict["type"] == "network_error"
    
    def test_compatibility_with_existing_exceptions_database_error(self):
        """Test compatibility with existing exceptions (DatabaseError)."""
        error = DatabaseError("Test error")
        context = {"roaster_id": "123"}
        
        # Should handle with database error handler
        error_dict = handle_database_error(error, context)
        assert error_dict["type"] == "database_error"
    
    def test_no_component_specific_dependencies(self):
        """Test that functions have no component-specific dependencies."""
        # All functions should be importable without any component-specific imports
        from src.utils.error_handler import (
            handle_api_error,
            handle_database_error,
            handle_network_error,
            retry_with_backoff,
        )
        
        # Functions should work with standard Python types
        def test_func():
            return "test"
        
        result = retry_with_backoff(test_func)
        assert result == "test"
    
    def test_error_handlers_return_dicts_not_raise(self):
        """Test that error handlers return dicts (not raise exceptions)."""
        error = ConnectionError("Test error")
        context = {"roaster_id": "123"}
        
        # Should return dict, not raise
        error_dict = handle_network_error(error, context)
        assert isinstance(error_dict, dict)
        assert "retryable" in error_dict
        
        # Caller can decide handling based on error dict
        if error_dict["retryable"]:
            # Would retry here
            pass
        else:
            # Would handle differently
            pass

