"""Unit tests for Supabase client singleton.

Tests verify singleton pattern, environment variable loading, error handling,
and logging for the Supabase client module.
"""

import os
from unittest.mock import MagicMock, patch

import pytest

from src.database.supabase_client import get_client
from src.utils.errors import DatabaseError


class TestSupabaseClientSingleton:
    """Test cases for Supabase client singleton pattern."""
    
    def test_get_client_can_be_imported(self):
        """Test that get_client() can be imported (AC2)."""
        from src.database.supabase_client import get_client
        assert get_client is not None
        assert callable(get_client)
    
    def test_get_client_import_from_package(self):
        """Test that get_client can be imported from package __init__ (AC2)."""
        from src.database import get_client
        assert get_client is not None
        assert callable(get_client)
    
    @patch.dict(os.environ, {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "test-key"
    })
    @patch("src.database.supabase_client.create_client")
    def test_singleton_pattern_multiple_calls_return_same_instance(self, mock_create_client):
        """Test that multiple calls to get_client() return the same instance (AC3)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        # Mock client instance
        mock_client = MagicMock()
        mock_create_client.return_value = mock_client
        
        # Call get_client multiple times
        client1 = get_client()
        client2 = get_client()
        client3 = get_client()
        
        # All should be the same instance
        assert client1 is client2
        assert client2 is client3
        assert id(client1) == id(client2) == id(client3)
        
        # create_client should only be called once
        assert mock_create_client.call_count == 1
    
    @patch.dict(os.environ, {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "test-key"
    })
    @patch("src.database.supabase_client.create_client")
    def test_client_initialization_success(self, mock_create_client):
        """Test successful client initialization (AC1)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        # Mock client instance
        mock_client = MagicMock()
        mock_create_client.return_value = mock_client
        
        client = get_client()
        
        # Verify client is returned
        assert client is not None
        assert client is mock_client
        
        # Verify create_client was called with correct arguments
        mock_create_client.assert_called_once_with(
            "https://test.supabase.co",
            "test-key"
        )


class TestEnvironmentVariables:
    """Test cases for environment variable handling."""
    
    def test_missing_supabase_url_raises_database_error(self):
        """Test that missing SUPABASE_URL raises DatabaseError (AC4)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        with patch.dict(os.environ, {}, clear=True):
            with patch("src.database.supabase_client.load_dotenv"):
                with pytest.raises(DatabaseError) as exc_info:
                    get_client()
                
                assert "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY" in str(exc_info.value)
    
    def test_missing_service_role_key_raises_database_error(self):
        """Test that missing SUPABASE_SERVICE_ROLE_KEY raises DatabaseError (AC4)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        with patch.dict(os.environ, {"SUPABASE_URL": "https://test.supabase.co"}, clear=True):
            with patch("src.database.supabase_client.load_dotenv"):
                with pytest.raises(DatabaseError) as exc_info:
                    get_client()
                
                assert "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY" in str(exc_info.value)
    
    def test_missing_both_env_vars_raises_database_error(self):
        """Test that missing both environment variables raises DatabaseError (AC4)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        with patch.dict(os.environ, {}, clear=True):
            with patch("src.database.supabase_client.load_dotenv"):
                with pytest.raises(DatabaseError) as exc_info:
                    get_client()
                
                assert "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY" in str(exc_info.value)
    
    @patch.dict(os.environ, {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "test-key"
    })
    @patch("src.database.supabase_client.load_dotenv")
    @patch("src.database.supabase_client.create_client")
    def test_load_dotenv_called(self, mock_create_client, mock_load_dotenv):
        """Test that load_dotenv() is called to load .env file (AC8)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        mock_client = MagicMock()
        mock_create_client.return_value = mock_client
        
        get_client()
        
        # Verify load_dotenv was called
        mock_load_dotenv.assert_called_once()


class TestErrorHandling:
    """Test cases for error handling."""
    
    @patch.dict(os.environ, {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "invalid-key"
    })
    @patch("src.database.supabase_client.create_client")
    def test_invalid_credentials_raises_database_error(self, mock_create_client):
        """Test that invalid credentials raise DatabaseError with error details (AC5)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        # Mock create_client to raise an exception
        connection_error = Exception("Connection failed: Invalid credentials")
        mock_create_client.side_effect = connection_error
        
        with pytest.raises(DatabaseError) as exc_info:
            get_client()
        
        # Verify error message includes connection error details
        assert "Failed to initialize Supabase client" in str(exc_info.value)
        assert "Connection failed" in str(exc_info.value)


class TestLogging:
    """Test cases for logging behavior."""
    
    @patch.dict(os.environ, {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "test-key"
    })
    @patch("src.database.supabase_client.create_client")
    @patch("src.database.supabase_client._logger")
    def test_successful_initialization_logs_info(self, mock_logger, mock_create_client):
        """Test that successful initialization logs INFO message (AC6)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        mock_client = MagicMock()
        mock_create_client.return_value = mock_client
        
        get_client()
        
        # Verify INFO log was called
        mock_logger.info.assert_called_once()
        call_args = mock_logger.info.call_args
        assert "Supabase client initialized successfully" in call_args[0][0]
    
    @patch.dict(os.environ, {}, clear=True)
    @patch("src.database.supabase_client.load_dotenv")
    @patch("src.database.supabase_client._logger")
    def test_missing_env_vars_logs_error(self, mock_logger, mock_load_dotenv):
        """Test that missing environment variables logs ERROR message (AC6)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        with pytest.raises(DatabaseError):
            get_client()
        
        # Verify ERROR log was called
        mock_logger.error.assert_called_once()
        call_args = mock_logger.error.call_args
        assert "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY" in call_args[0][0]
    
    @patch.dict(os.environ, {
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "invalid-key"
    })
    @patch("src.database.supabase_client.create_client")
    @patch("src.database.supabase_client._logger")
    def test_connection_failure_logs_error(self, mock_logger, mock_create_client):
        """Test that connection failure logs ERROR message (AC6)."""
        # Reset the module-level client
        import src.database.supabase_client
        src.database.supabase_client._client = None
        
        connection_error = Exception("Connection failed")
        mock_create_client.side_effect = connection_error
        
        with pytest.raises(DatabaseError):
            get_client()
        
        # Verify ERROR log was called with exc_info
        mock_logger.error.assert_called_once()
        call_args = mock_logger.error.call_args
        assert "Failed to initialize Supabase client" in call_args[0][0]
        assert call_args[1].get("exc_info") is True


class TestDatabaseError:
    """Test cases for DatabaseError exception."""
    
    def test_database_error_can_be_imported(self):
        """Test that DatabaseError can be imported (AC7)."""
        from src.utils.errors import DatabaseError
        assert DatabaseError is not None
    
    def test_database_error_is_exception(self):
        """Test that DatabaseError is an Exception (AC7)."""
        from src.utils.errors import DatabaseError
        assert issubclass(DatabaseError, Exception)
    
    def test_database_error_can_be_raised(self):
        """Test that DatabaseError can be raised and caught (AC7)."""
        from src.utils.errors import DatabaseError
        
        with pytest.raises(DatabaseError) as exc_info:
            raise DatabaseError("Test error message")
        
        assert "Test error message" in str(exc_info.value)

