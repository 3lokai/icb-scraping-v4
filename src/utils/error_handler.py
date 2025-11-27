"""Error handling utilities for ICB Scraping System v4.

This module provides standard error handling utilities with retry logic and
backoff strategies for consistent error handling across all components.

Functions:
    retry_with_backoff: Retries function calls with exponential backoff.
    handle_network_error: Handles network-related errors.
    handle_database_error: Handles database-related errors.
    handle_api_error: Handles API-related errors.

All error handlers return error dictionaries instead of raising exceptions,
allowing callers to decide the appropriate handling strategy.
"""

import time
from typing import Any, Callable, Dict, Optional

import requests

from src.utils.errors import AdapterError, DatabaseError, ScrapingError
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


def retry_with_backoff(
    func: Callable,
    max_attempts: int = 3,
    initial_delay: float = 1.0,
) -> Any:
    """Retry a function call with exponential backoff.
    
    This function implements retry logic with exponential backoff delays.
    It retries on transient errors (ConnectionError, TimeoutError) and
    raises immediately on permanent errors (ValueError, TypeError).
    
    Backoff delays:
        - Attempt 1: initial_delay seconds (default: 1.0s)
        - Attempt 2: initial_delay * 2 seconds (default: 2.0s)
        - Attempt 3: initial_delay * 4 seconds (default: 4.0s)
    
    Args:
        func: Function to retry. Must be a callable that takes no arguments.
        max_attempts: Maximum number of retry attempts (default: 3).
        initial_delay: Initial delay in seconds before first retry (default: 1.0).
    
    Returns:
        Result of the function call on success.
    
    Raises:
        Exception: The last exception raised by the function if all retries
            are exhausted, or if a non-retryable error occurs.
    
    Example:
        >>> def fetch_data():
        ...     response = requests.get("https://api.example.com/data")
        ...     response.raise_for_status()
        ...     return response.json()
        ...
        >>> # Retry with default settings (3 attempts, 1s initial delay)
        >>> data = retry_with_backoff(fetch_data)
        ...
        >>> # Custom retry settings
        >>> data = retry_with_backoff(fetch_data, max_attempts=5, initial_delay=2.0)
    
    Note:
        - Transient errors (ConnectionError, TimeoutError) are retried.
        - Permanent errors (ValueError, TypeError) are not retried.
        - Uses time.sleep() for synchronous delays (not asyncio.sleep()).
    """
    last_exception = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            result = func()
            return result
        except Exception as e:
            last_exception = e
            
            # Determine if error is retryable
            is_retryable = _is_retryable_error(e)
            
            # If not retryable, raise immediately
            if not is_retryable:
                _logger.warning(
                    "Non-retryable error encountered, raising immediately",
                    extra={
                        "attempt": attempt,
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                    }
                )
                raise
            
            # If last attempt, raise the exception
            if attempt >= max_attempts:
                _logger.error(
                    "All retry attempts exhausted",
                    extra={
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                    }
                )
                raise
            
            # Calculate exponential backoff delay
            delay = initial_delay * (2 ** (attempt - 1))
            
            # Log retry attempt
            _logger.warning(
                "Retrying after error",
                extra={
                    "attempt": attempt,
                    "delay": delay,
                    "error": str(e),
                    "error_type": type(e).__name__,
                }
            )
            
            # Wait before retry
            time.sleep(delay)
    
    # This should never be reached, but included for type safety
    if last_exception:
        raise last_exception


def handle_network_error(error: Exception, context: Dict[str, Any]) -> Dict[str, Any]:
    """Handle network-related errors.
    
    This function handles network-related errors such as ConnectionError,
    TimeoutError, and requests.exceptions.RequestException. It determines
    if the error is retryable and returns an error dictionary with context.
    
    Network errors are generally considered retryable (transient) because
    they often indicate temporary connectivity issues that may resolve
    on retry.
    
    Args:
        error: The exception that occurred.
        context: Dictionary containing context information (e.g., roaster_id,
            product_id, run_id, url, etc.).
    
    Returns:
        Error dictionary with the following structure:
        {
            "type": "network_error",
            "message": str,  # Human-readable error message
            "retryable": bool,  # Whether the error is retryable
            "context": Dict,  # Original context dictionary
        }
    
    Example:
        >>> try:
        ...     response = requests.get("https://api.example.com/data", timeout=5)
        ... except requests.exceptions.ConnectionError as e:
        ...     error_dict = handle_network_error(
        ...         e,
        ...         {"roaster_id": "123", "url": "https://api.example.com/data"}
        ...     )
        ...     if error_dict["retryable"]:
        ...         # Retry the operation
        ...         pass
    
    Note:
        - Network errors are generally retryable (transient).
        - Returns error dictionary, does not raise exceptions.
        - Logs error with structured JSON format.
    """
    error_type = type(error).__name__
    error_message = str(error)
    
    # Network errors are generally retryable (transient)
    retryable = True
    
    # Build error dictionary
    error_dict = {
        "type": "network_error",
        "message": f"Network error: {error_message}",
        "retryable": retryable,
        "context": context,
    }
    
    # Log error with structured logging
    _logger.error(
        "Network error encountered",
        extra={
            "error_type": "network_error",
            "error_class": error_type,
            "error_message": error_message,
            "context": context,
            "retryable": retryable,
        }
    )
    
    return error_dict


def handle_database_error(error: Exception, context: Dict[str, Any]) -> Dict[str, Any]:
    """Handle database-related errors.
    
    This function handles database-related errors such as DatabaseError,
    psycopg2.Error, and connection failures. It determines if the error
    is retryable based on the error type.
    
    Retryability:
        - Connection failures are retryable (transient).
        - Query errors (syntax errors, constraint violations) are not retryable.
        - DatabaseError exceptions are checked for connection-related messages.
    
    Args:
        error: The exception that occurred.
        context: Dictionary containing context information (e.g., roaster_id,
            product_id, run_id, query, etc.).
    
    Returns:
        Error dictionary with the following structure:
        {
            "type": "database_error",
            "message": str,  # Human-readable error message
            "retryable": bool,  # Whether the error is retryable
            "context": Dict,  # Original context dictionary
        }
    
    Example:
        >>> try:
        ...     result = supabase_client.rpc("upsert_coffee", data)
        ... except DatabaseError as e:
        ...     error_dict = handle_database_error(
        ...         e,
        ...         {"roaster_id": "123", "run_id": "run-456"}
        ...     )
        ...     if error_dict["retryable"]:
        ...         # Retry the operation
        ...         pass
    
    Note:
        - Connection failures are retryable, query errors may not be.
        - Returns error dictionary, does not raise exceptions.
        - Logs error with structured JSON format.
    """
    error_type = type(error).__name__
    error_message = str(error)
    
    # Determine retryability based on error type and message
    retryable = False
    
    # Connection failures are retryable
    if isinstance(error, DatabaseError):
        error_lower = error_message.lower()
        if any(keyword in error_lower for keyword in [
            "connection", "connect", "timeout", "network", "unreachable"
        ]):
            retryable = True
    
    # Check for psycopg2 connection errors (if psycopg2 is available)
    try:
        import psycopg2
        if isinstance(error, (psycopg2.OperationalError, psycopg2.InterfaceError)):
            retryable = True
    except ImportError:
        # psycopg2 not available, skip this check
        pass
    
    # Build error dictionary
    error_dict = {
        "type": "database_error",
        "message": f"Database error: {error_message}",
        "retryable": retryable,
        "context": context,
    }
    
    # Log error with structured logging
    _logger.error(
        "Database error encountered",
        extra={
            "error_type": "database_error",
            "error_class": error_type,
            "error_message": error_message,
            "context": context,
            "retryable": retryable,
        }
    )
    
    return error_dict


def handle_api_error(error: Exception, context: Dict[str, Any]) -> Dict[str, Any]:
    """Handle API-related errors.
    
    This function handles API-related errors such as HTTP errors, rate limits,
    and requests.exceptions.HTTPError. It determines if the error is retryable
    based on the HTTP status code.
    
    Retryability by status code:
        - 429 (Rate Limit): Retryable with longer backoff
        - 5xx (Server Errors): Retryable (transient server issues)
        - 4xx (Client Errors): Not retryable (except 429)
        - Other errors: Determined by error type
    
    Args:
        error: The exception that occurred.
        context: Dictionary containing context information (e.g., roaster_id,
            product_id, run_id, url, status_code, etc.).
    
    Returns:
        Error dictionary with the following structure:
        {
            "type": "api_error",
            "message": str,  # Human-readable error message
            "retryable": bool,  # Whether the error is retryable
            "status_code": Optional[int],  # HTTP status code if available
            "context": Dict,  # Original context dictionary
        }
    
    Example:
        >>> try:
        ...     response = requests.get("https://api.example.com/data")
        ...     response.raise_for_status()
        ... except requests.exceptions.HTTPError as e:
        ...     error_dict = handle_api_error(
        ...         e,
        ...         {"roaster_id": "123", "url": "https://api.example.com/data"}
        ...     )
        ...     if error_dict["retryable"]:
        ...         # Retry the operation
        ...         pass
    
    Note:
        - Rate limit errors (429) are retryable with longer backoff.
        - Server errors (5xx) are retryable.
        - Client errors (4xx) are generally not retryable (except 429).
        - Returns error dictionary, does not raise exceptions.
        - Logs error with structured JSON format.
    """
    error_type = type(error).__name__
    error_message = str(error)
    status_code = None
    retryable = False
    
    # Extract status code from HTTPError
    if isinstance(error, requests.exceptions.HTTPError):
        if hasattr(error, "response") and error.response is not None:
            status_code = error.response.status_code
    elif "status_code" in context:
        status_code = context.get("status_code")
    
    # Determine retryability based on status code
    if status_code is not None:
        if status_code == 429:
            # Rate limit - retryable with longer backoff
            retryable = True
        elif 500 <= status_code < 600:
            # Server errors - retryable
            retryable = True
        elif 400 <= status_code < 500:
            # Client errors - not retryable (except 429, already handled)
            retryable = False
        else:
            # Other status codes - generally not retryable
            retryable = False
    else:
        # No status code - check error type
        if isinstance(error, (requests.exceptions.Timeout, requests.exceptions.ConnectionError)):
            retryable = True
        elif isinstance(error, requests.exceptions.RequestException):
            # Other request exceptions - may be retryable
            retryable = True
    
    # Build error dictionary
    error_dict = {
        "type": "api_error",
        "message": f"API error: {error_message}",
        "retryable": retryable,
        "status_code": status_code,
        "context": context,
    }
    
    # Log error with structured logging
    _logger.error(
        "API error encountered",
        extra={
            "error_type": "api_error",
            "error_class": error_type,
            "error_message": error_message,
            "status_code": status_code,
            "context": context,
            "retryable": retryable,
        }
    )
    
    return error_dict


def _is_retryable_error(error: Exception) -> bool:
    """Determine if an error is retryable.
    
    This helper function determines if an error is transient (retryable)
    or permanent (not retryable). Transient errors are typically network
    issues, timeouts, or temporary server problems. Permanent errors are
    typically validation errors, type errors, or other issues that won't
    be resolved by retrying.
    
    Args:
        error: The exception to check.
    
    Returns:
        True if the error is retryable (transient), False otherwise.
    
    Note:
        - Transient errors: ConnectionError, TimeoutError, network issues
        - Permanent errors: ValueError, TypeError, validation errors
    """
    # Transient errors (retryable)
    if isinstance(error, (ConnectionError, TimeoutError)):
        return True
    
    # Requests library exceptions (generally retryable)
    if isinstance(error, (
        requests.exceptions.ConnectionError,
        requests.exceptions.Timeout,
        requests.exceptions.RequestException,
    )):
        # Check if it's an HTTPError - will be handled by handle_api_error
        if isinstance(error, requests.exceptions.HTTPError):
            if hasattr(error, "response") and error.response is not None:
                status_code = error.response.status_code
                # 429 and 5xx are retryable
                if status_code == 429 or (500 <= status_code < 600):
                    return True
                # 4xx (except 429) are not retryable
                if 400 <= status_code < 500:
                    return False
        return True
    
    # Database connection errors (retryable)
    if isinstance(error, DatabaseError):
        error_message = str(error).lower()
        if any(keyword in error_message for keyword in [
            "connection", "connect", "timeout", "network", "unreachable"
        ]):
            return True
    
    # Check for psycopg2 connection errors (if available)
    try:
        import psycopg2
        if isinstance(error, (psycopg2.OperationalError, psycopg2.InterfaceError)):
            return True
    except ImportError:
        pass
    
    # Permanent errors (not retryable)
    if isinstance(error, (ValueError, TypeError, AttributeError, KeyError)):
        return False
    
    # Custom exceptions - check if they're retryable
    if isinstance(error, ScrapingError):
        # AdapterError and DatabaseError are checked above
        # Other ScrapingError subclasses are generally not retryable
        if not isinstance(error, (AdapterError, DatabaseError)):
            return False
    
    # Default: assume not retryable for unknown errors
    return False

