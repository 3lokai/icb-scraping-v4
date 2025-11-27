"""Custom exception hierarchy for ICB Scraping System v4.

This module defines the exception classes used throughout the scraping system
to provide clear error handling and debugging information.

Exception Hierarchy:
    ScrapingError (base exception)
        ├── AdapterError (platform-specific adapter errors)
        └── DatabaseError (database-related errors)
"""


class ScrapingError(Exception):
    """Base exception class for all scraping system errors.
    
    This is the root exception class that all other scraping-related
    exceptions inherit from. It provides a common base for error handling
    and allows catching all scraping errors with a single exception type.
    
    Attributes:
        message: Human-readable error message describing what went wrong.
    """
    
    def __init__(self, message: str):
        """Initialize ScrapingError.
        
        Args:
            message: Error message describing the issue.
        """
        self.message = message
        super().__init__(self.message)


class AdapterError(ScrapingError):
    """Exception raised for platform-specific adapter errors.
    
    This exception is raised when an adapter encounters an error specific
    to the platform it's interacting with (e.g., Shopify, WooCommerce).
    Examples include:
    - Invalid API responses
    - Platform-specific rate limiting violations
    - Malformed data from platform APIs
    - Network errors during API calls
    
    This exception should be caught and handled at the adapter level,
    with appropriate logging and retry logic as needed.
    
    Attributes:
        message: Error message describing the adapter-specific issue.
        platform: Optional platform name (e.g., "shopify", "woocommerce").
    """
    
    def __init__(self, message: str, platform: str | None = None):
        """Initialize AdapterError.
        
        Args:
            message: Error message describing the adapter-specific issue.
            platform: Optional platform name for context (e.g., "shopify").
        """
        self.platform = platform
        if platform:
            full_message = f"[{platform}] {message}"
        else:
            full_message = message
        super().__init__(full_message)


class DatabaseError(ScrapingError):
    """Exception raised for database-related errors.
    
    This exception is raised when database operations encounter errors,
    such as:
    - Missing or invalid database connection credentials
    - Connection failures to the database
    - Database query execution errors
    - RPC function call failures
    
    This exception should be caught and handled at the database layer,
    with appropriate logging and retry logic as needed.
    
    Attributes:
        message: Error message describing the database-related issue.
    """
    
    def __init__(self, message: str):
        """Initialize DatabaseError.
        
        Args:
            message: Error message describing the database-related issue.
        """
        super().__init__(message)

