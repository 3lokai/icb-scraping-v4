"""HTML artifact storage using Supabase Storage.

This module provides async storage functionality for HTML artifacts,
uploading them to Supabase Storage and recording metadata in the database.

The storage system uses Supabase Storage for scalable artifact management,
with graceful fallback if Storage upload fails (still records artifact in DB).
"""

import asyncio
import os
from typing import Dict, Optional

from src.database.rpc_calls import record_artifact
from src.database.supabase_client import get_client
from src.utils.errors import DatabaseError
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


class ArtifactStorage:
    """Handles storage of HTML artifacts to Supabase Storage.
    
    This class manages the upload of HTML content to Supabase Storage
    and records artifact metadata in the database. It implements retry
    logic for transient Storage failures and graceful fallback if Storage
    upload fails (continues with database record).
    
    Attributes:
        client: Supabase client instance.
        bucket_name: Name of the Supabase Storage bucket.
    """
    
    def __init__(self):
        """Initialize ArtifactStorage instance.
        
        Gets Supabase client and reads bucket name from environment
        variable SUPABASE_STORAGE_BUCKET (default: "scrape-artifacts").
        """
        self.client = get_client()
        self.bucket_name = os.getenv("SUPABASE_STORAGE_BUCKET", "scrape-artifacts")
    
    async def store_artifact(
        self,
        html_content: str,
        url: str,
        run_id: str,
        roaster_id: str,
        product_id: str,
        http_status: int,
    ) -> str:
        """Store HTML artifact in Supabase Storage and database.
        
        Uploads HTML content to Supabase Storage with retry logic, then
        records artifact metadata in the database. If Storage upload fails,
        still records artifact in database (graceful fallback).
        
        Args:
            html_content: HTML content to store (string).
            url: URL of the scraped page (string).
            run_id: Scraping run ID (UUID string, references scrape_runs.id).
            roaster_id: Roaster ID (string).
            product_id: Product ID (string).
            http_status: HTTP status code (integer).
        
        Returns:
            artifact_id: UUID string of the created artifact record.
        
        Raises:
            DatabaseError: If database RPC call fails (critical error).
        
        Example:
            >>> storage = ArtifactStorage()
            >>> artifact_id = await storage.store_artifact(
            ...     html_content="<html>...</html>",
            ...     url="https://example.com/product",
            ...     run_id="550e8400-e29b-41d4-a716-446655440000",
            ...     roaster_id="roaster-123",
            ...     product_id="product-456",
            ...     http_status=200
            ... )
        """
        # Build storage path: artifacts/{run_id}/{roaster_id}/{product_id}.html
        path = f"artifacts/{run_id}/{roaster_id}/{product_id}.html"
        
        # Try to upload to Supabase Storage with retry logic
        storage_url: Optional[str] = None
        saved_json: Optional[Dict] = None
        
        try:
            storage_url = await self._upload_to_storage(html_content, path)
            
            # Build p_saved_json dict with storage URL, bucket, and path
            saved_json = {
                "storage_url": storage_url,
                "bucket": self.bucket_name,
                "path": path,
            }
            
            _logger.info(
                "HTML artifact uploaded to Supabase Storage",
                extra={
                    "run_id": run_id,
                    "url": url,
                    "storage_url": storage_url,
                    "path": path,
                },
            )
            
        except Exception as e:
            # Graceful fallback: log error but continue with database record
            _logger.warning(
                "Supabase Storage upload failed, continuing with database record",
                extra={
                    "run_id": run_id,
                    "url": url,
                    "error": str(e),
                    "error_type": type(e).__name__,
                },
            )
            # saved_json remains None, will be omitted from RPC call
        
        # Prepare RPC parameters
        artifact_data = {
            "p_body_len": len(html_content),
            "p_http_status": http_status,
            "p_run_id": run_id,
            "p_url": url,
            "p_saved_html_path": None,  # Not used in production
        }
        
        # Add p_saved_json if Storage upload succeeded
        if saved_json is not None:
            artifact_data["p_saved_json"] = saved_json
        
        # Call record_artifact RPC function
        try:
            artifact_id = record_artifact(artifact_data)
            
            # Log successful artifact storage
            _logger.info(
                "HTML artifact stored successfully",
                extra={
                    "run_id": run_id,
                    "url": url,
                    "artifact_id": artifact_id,
                    "storage_url": storage_url,
                },
            )
            
            return artifact_id
            
        except DatabaseError:
            # Re-raise DatabaseError (critical error, should not continue)
            raise
        except Exception as e:
            # Wrap other exceptions in DatabaseError
            error_msg = (
                f"Failed to record artifact in database for run_id={run_id}, "
                f"url={url}: {str(e)}"
            )
            _logger.error(error_msg, exc_info=True)
            raise DatabaseError(error_msg) from e
    
    async def _upload_to_storage(self, html_content: str, path: str) -> str:
        """Upload HTML content to Supabase Storage with retry logic.
        
        Implements retry logic with exponential backoff (1s, 2s, 4s) for
        up to 3 attempts. Handles transient network errors and retries,
        but raises exception on final failure.
        
        Note: Supabase Python client storage methods are synchronous, so
        we wrap them in asyncio.to_thread to avoid blocking the event loop.
        
        Args:
            html_content: HTML content to upload (string).
            path: Storage path (string).
        
        Returns:
            storage_url: Public URL of the uploaded file (string).
        
        Raises:
            Exception: If upload fails after all retry attempts.
        """
        max_attempts = 3
        delays = [1.0, 2.0, 4.0]  # Exponential backoff: 1s, 2s, 4s
        
        last_exception = None
        
        for attempt in range(1, max_attempts + 1):
            try:
                # Encode HTML content to bytes (UTF-8)
                file_content = html_content.encode("utf-8")
                
                # Upload to Supabase Storage (synchronous call wrapped in async)
                # Supabase Storage API accepts bytes and file_options dict
                def _upload():
                    storage_api = self.client.storage.from_(self.bucket_name)
                    response = storage_api.upload(
                        path,
                        file_content,
                        file_options={"content-type": "text/html"}
                    )
                    # Check if upload was successful
                    # Supabase Storage upload may raise exception or return error response
                    if hasattr(response, "error") and response.error:
                        raise Exception(f"Storage upload error: {response.error}")
                    # Get public URL
                    storage_url = storage_api.get_public_url(path)
                    return storage_url
                
                # Run synchronous upload in thread pool to avoid blocking
                storage_url = await asyncio.to_thread(_upload)
                
                # Return public URL on success
                return storage_url
                
            except Exception as e:
                last_exception = e
                
                # Determine if error is retryable (network errors, timeouts)
                is_retryable = isinstance(
                    e,
                    (
                        ConnectionError,
                        TimeoutError,
                        OSError,  # Network-related OS errors
                    )
                ) or (
                    hasattr(e, "__class__") and
                    "timeout" in str(e).lower()
                )
                
                # If not retryable, raise immediately
                if not is_retryable:
                    _logger.warning(
                        "Non-retryable Storage error, raising immediately",
                        extra={
                            "attempt": attempt,
                            "error_type": type(e).__name__,
                            "error_message": str(e),
                            "path": path,
                        },
                    )
                    raise
                
                # If last attempt, raise the exception
                if attempt >= max_attempts:
                    _logger.error(
                        "All Storage upload retry attempts exhausted",
                        extra={
                            "attempt": attempt,
                            "max_attempts": max_attempts,
                            "error_type": type(e).__name__,
                            "error_message": str(e),
                            "path": path,
                        },
                    )
                    raise
                
                # Wait before retry (exponential backoff)
                delay = delays[attempt - 1]
                _logger.warning(
                    "Storage upload failed, retrying",
                    extra={
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "delay_seconds": delay,
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                        "path": path,
                    },
                )
                await asyncio.sleep(delay)
        
        # Should never reach here, but raise last exception if we do
        if last_exception:
            raise last_exception
        raise Exception("Storage upload failed: unknown error")

