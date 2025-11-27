"""Supabase client singleton for ICB Scraping System v4.

This module provides a singleton Supabase client instance that manages
database connections. The client is initialized once and reused across
all database operations.

The client uses the service role key for RPC calls and handles connection
pooling automatically through the Supabase client library.
"""

import os
from typing import Optional

from dotenv import load_dotenv
from supabase import Client, create_client

from src.notifications.slack import SlackNotifier
from src.utils.errors import DatabaseError
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)

# Singleton client instance
_client: Optional[Client] = None


def get_client() -> Client:
    """Get the singleton Supabase client instance.
    
    On first call, initializes the client using environment variables:
    - SUPABASE_URL: Supabase project URL
    - SUPABASE_SERVICE_ROLE_KEY: Supabase service role key
    
    Subsequent calls return the cached client instance.
    
    Returns:
        Supabase client instance.
        
    Raises:
        DatabaseError: If environment variables are missing or client
            initialization fails.
            
    Example:
        >>> client = get_client()
        >>> response = client.table('roasters').select('*').execute()
    """
    global _client
    
    # Return cached client if already initialized
    if _client is not None:
        return _client
    
    # Load environment variables from .env file (if exists)
    load_dotenv()
    
    # Get required environment variables
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    
    # Validate environment variables
    if not url or not key:
        error_msg = "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY"
        _logger.error(error_msg)
        raise DatabaseError(error_msg)
    
    try:
        # Create Supabase client
        _client = create_client(url, key)
        _logger.info("Supabase client initialized successfully", extra={
            "supabase_url": url,
        })
        return _client
        
    except Exception as e:
        # Wrap any connection errors in DatabaseError
        error_msg = f"Failed to initialize Supabase client: {str(e)}"
        _logger.error(error_msg, exc_info=True)
        
        # Send Slack alert for database connection failure (AC: #8)
        try:
            alert_message = f"System failure: Database connection failed during client_initialization: {error_msg}"
            alert_context = {
                "error_type": type(e).__name__,
                "error_message": str(e),
                "operation": "client_initialization",
            }
            notifier = SlackNotifier()
            notifier.send_alert(level="error", message=alert_message, context=alert_context)
        except Exception as alert_error:
            # Don't let alert failures prevent DatabaseError from being raised
            _logger.warning(
                f"Failed to send Slack alert for database connection failure: {str(alert_error)}",
                exc_info=True
            )
        
        raise DatabaseError(error_msg) from e

