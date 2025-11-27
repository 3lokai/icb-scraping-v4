"""ImageKit CDN client for uploading and processing product images.

This module provides the ImageKitClient class for uploading images to ImageKit CDN,
checking for existing images (deduplication), and processing images for coffee records.
"""

import asyncio
import os
from typing import List, Optional

from imagekitio import ImageKit

from src.database.rpc_calls import upsert_coffee_image
from src.database.supabase_client import get_client
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


class ImageKitClient:
    """ImageKit CDN client for uploading and processing product images.
    
    This class provides methods for:
    - Uploading images from URL to ImageKit CDN
    - Processing images for coffee records with deduplication
    - Handling run type checks (skips image processing for price-only runs)
    - Graceful error handling with fallback to original URLs
    """
    
    def __init__(self):
        """Initialize ImageKit client using environment variables.
        
        Reads environment variables:
        - IMAGEKIT_PUBLIC_KEY: ImageKit public key (required)
        - IMAGEKIT_PRIVATE_KEY: ImageKit private key (required)
        - IMAGEKIT_URL_ENDPOINT: ImageKit URL endpoint (required)
        
        Raises:
            ValueError: If any required environment variable is missing.
            
        Example:
            >>> client = ImageKitClient()
            >>> imagekit_url = await client.upload_image_from_url("https://example.com/image.jpg")
        """
        # Read environment variables
        public_key = os.getenv("IMAGEKIT_PUBLIC_KEY")
        private_key = os.getenv("IMAGEKIT_PRIVATE_KEY")
        url_endpoint = os.getenv("IMAGEKIT_URL_ENDPOINT")
        
        # Validate all environment variables are present
        missing_vars = []
        if not public_key:
            missing_vars.append("IMAGEKIT_PUBLIC_KEY")
        if not private_key:
            missing_vars.append("IMAGEKIT_PRIVATE_KEY")
        if not url_endpoint:
            missing_vars.append("IMAGEKIT_URL_ENDPOINT")
        
        if missing_vars:
            error_msg = f"Missing required environment variables: {', '.join(missing_vars)}"
            _logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Initialize ImageKit client
        # Note: ImageKit SDK initialization is synchronous
        self._imagekit = ImageKit(
            private_key=private_key,
            public_key=public_key,
            url_endpoint=url_endpoint
        )
        
        # Log initialization
        _logger.info(
            "ImageKit client initialized",
            extra={
                "action": "imagekit_client_initialized",
                "url_endpoint": url_endpoint
            }
        )
    
    async def upload_image_from_url(self, image_url: str) -> Optional[str]:
        """Upload image from URL to ImageKit CDN.
        
        Uploads an image directly from a URL to ImageKit CDN without downloading
        the image locally. The ImageKit SDK handles fetching from the URL internally.
        
        **Retry Logic:**
        - Retries up to 3 times with exponential backoff (1s, 2s, 4s)
        - Handles rate limits by waiting and retrying
        - Handles API errors and network errors with retry
        - Invalid URLs are not retried (logged and returns None)
        
        Args:
            image_url: URL of the image to upload.
            
        Returns:
            ImageKit CDN URL on success, None on failure.
            Does not raise exceptions - returns None on all failures.
            
        Example:
            >>> client = ImageKitClient()
            >>> cdn_url = await client.upload_image_from_url("https://example.com/image.jpg")
            >>> if cdn_url:
            ...     print(f"Uploaded to: {cdn_url}")
        """
        # Validate image_url is not None or empty
        if not image_url or not isinstance(image_url, str) or not image_url.strip():
            _logger.warning(
                "Invalid image URL provided",
                extra={"image_url": image_url}
            )
            return None
        
        # Retry logic: 3 attempts with exponential backoff (1s, 2s, 4s)
        max_attempts = 3
        delays = [1, 2, 4]  # seconds
        
        for attempt in range(1, max_attempts + 1):
            try:
                # Extract filename from URL for ImageKit upload
                # Use last part of URL path as filename, or default to "image.jpg"
                filename = image_url.split("/")[-1] if "/" in image_url else "image.jpg"
                if not filename or "." not in filename:
                    filename = "image.jpg"
                
                # Wrap synchronous ImageKit SDK call in async executor
                # ImageKit SDK upload_file() accepts URL string directly
                response = await asyncio.to_thread(
                    self._imagekit.upload_file,
                    file=image_url,  # URL string - SDK handles fetching
                    file_name=filename
                )
                
                # Extract CDN URL from response
                # Response structure: {'fileId': '...', 'name': '...', 'url': 'https://ik.imagekit.io/...', ...}
                if isinstance(response, dict):
                    imagekit_url = response.get("url")
                elif hasattr(response, "url"):
                    imagekit_url = response.url
                else:
                    _logger.error(
                        "Unexpected ImageKit response format",
                        extra={"image_url": image_url, "response_type": type(response).__name__}
                    )
                    return None
                
                if not imagekit_url:
                    _logger.error(
                        "ImageKit response missing URL",
                        extra={"image_url": image_url, "attempt": attempt}
                    )
                    # Retry on next attempt
                    if attempt < max_attempts:
                        await asyncio.sleep(delays[attempt - 1])
                        continue
                    return None
                
                # Success - log and return CDN URL
                _logger.info(
                    "Image uploaded to ImageKit",
                    extra={
                        "image_url": image_url,
                        "success": True,
                        "imagekit_url": imagekit_url,
                        "attempt": attempt
                    }
                )
                return imagekit_url
                
            except Exception as e:
                error_type = type(e).__name__
                error_msg = str(e)
                
                # Check for rate limit errors
                if "rate limit" in error_msg.lower() or "429" in error_msg:
                    _logger.warning(
                        "ImageKit rate limit encountered",
                        extra={
                            "image_url": image_url,
                            "attempt": attempt,
                            "max_attempts": max_attempts,
                            "retry_delay": delays[attempt - 1] if attempt < max_attempts else None
                        }
                    )
                    # Wait and retry if not last attempt
                    if attempt < max_attempts:
                        await asyncio.sleep(delays[attempt - 1])
                        continue
                
                # Check for invalid URL errors (don't retry)
                if "invalid" in error_msg.lower() or "not found" in error_msg.lower() or "404" in error_msg:
                    _logger.error(
                        "Invalid image URL - not retrying",
                        extra={
                            "image_url": image_url,
                            "error": error_msg,
                            "error_type": error_type,
                            "attempt": attempt
                        }
                    )
                    return None
                
                # Log error and retry if not last attempt
                _logger.error(
                    "ImageKit upload failed",
                    extra={
                        "image_url": image_url,
                        "error": error_msg,
                        "error_type": error_type,
                        "attempt": attempt,
                        "max_attempts": max_attempts,
                        "retry_delay": delays[attempt - 1] if attempt < max_attempts else None
                    }
                )
                
                # Retry with exponential backoff if not last attempt
                if attempt < max_attempts:
                    await asyncio.sleep(delays[attempt - 1])
                    continue
        
        # All attempts failed
        _logger.error(
            "ImageKit upload failed after all retries",
            extra={
                "image_url": image_url,
                "max_attempts": max_attempts
            }
        )
        return None
    
    async def process_images_for_coffee(
        self,
        coffee_id: str,
        image_urls: List[str],
        run_type: str
    ) -> List[str]:
        """Process images for a coffee record during full cadence runs.
        
        This method processes each image URL by:
        1. Checking run_type - if "price_cadence", skips processing entirely
        2. For each image URL:
           a. Checks database for existing imagekit_url (deduplication)
           b. Uploads to ImageKit if needed
           c. Stores image record via RPC function with imagekit_url
        3. Returns list of image_ids (UUID strings) for created/updated image records
        
        **Run Type Guard:**
        - If run_type == "price_cadence": Returns empty list immediately
        - If run_type == "full_cadence": Continues with image processing
        
        **Deduplication:**
        - Queries database: SELECT imagekit_url FROM coffee_images WHERE coffee_id = ? AND url = ?
        - If imagekit_url exists: Reuses existing CDN URL (no upload needed)
        - If imagekit_url is NULL: Uploads to ImageKit
        
        **Error Handling:**
        - All errors are logged but don't block processing
        - Upload failures fallback to original URL
        - Always stores original URL even if ImageKit upload fails
        
        Args:
            coffee_id: UUID of coffee record.
            image_urls: List of image URLs from platform API.
            run_type: Run type string ("full_cadence", "price_cadence", "single_roaster", "manual").
            
        Returns:
            List of image_ids (UUID strings) for created/updated image records.
            Empty list if run_type is "price_cadence" or no images provided.
            
        Raises:
            ValueError: If required inputs are missing or invalid.
            
        Example:
            >>> client = ImageKitClient()
            >>> image_urls = [
            ...     "https://roaster.com/images/coffee1.jpg",
            ...     "https://roaster.com/images/coffee2.jpg"
            ... ]
            >>> image_ids = await client.process_images_for_coffee(
            ...     coffee_id="550e8400-e29b-41d4-a716-446655440000",
            ...     image_urls=image_urls,
            ...     run_type="full_cadence"
            ... )
            >>> print(image_ids)
            ["660e8400-e29b-41d4-a716-446655440001", "660e8400-e29b-41d4-a716-446655440002"]
        """
        # Validate inputs
        if not coffee_id or not isinstance(coffee_id, str) or not coffee_id.strip():
            raise ValueError("coffee_id must be a non-empty string")
        
        if image_urls is None:
            raise ValueError("image_urls cannot be None (can be empty list)")
        
        if not isinstance(image_urls, list):
            raise ValueError("image_urls must be a list")
        
        if run_type is None:
            raise ValueError("run_type cannot be None")
        
        if not isinstance(run_type, str) or not run_type.strip():
            raise ValueError("run_type must be a non-empty string")
        
        # Guard: Skip processing for price_cadence runs (AC: #3)
        # This guard provides defense-in-depth: even if process_images_for_coffee() is called
        # during a price cadence run (shouldn't happen due to orchestrator and associate_images guards),
        # this method will return immediately without making ImageKit API calls
        # or database queries for image deduplication.
        # See Story 7.2: Price-Only Runs Skip Image Processing (AC: #3)
        if run_type == "price_cadence":
            _logger.info(
                "Skipping image processing for price-only run",
                extra={
                    "coffee_id": coffee_id,
                    "run_type": "price_cadence",
                    "action": "skipped"
                }
            )
            return []
        
        # Log run type check
        _logger.info(
            "Run type check",
            extra={
                "run_type": run_type,
                "coffee_id": coffee_id
            }
        )
        
        # Handle empty image list
        if len(image_urls) == 0:
            _logger.info(
                "No images to process",
                extra={
                    "coffee_id": coffee_id,
                    "action": "no_images",
                    "message": "No images to process"
                }
            )
            return []
        
        # Track processing results
        result_image_ids = []
        images_processed = 0
        images_uploaded = 0
        images_reused = 0
        images_failed = 0
        
        # Process each image URL
        for idx, image_url in enumerate(image_urls):
            try:
                # Validate image URL
                if not isinstance(image_url, str) or not image_url.strip():
                    _logger.warning(
                        "Invalid image URL, skipping",
                        extra={
                            "coffee_id": coffee_id,
                            "url": image_url,
                            "index": idx
                        }
                    )
                    images_failed += 1
                    continue
                
                images_processed += 1
                
                # Check database for existing imagekit_url (deduplication) (AC: #5)
                imagekit_url = None
                try:
                    client = get_client()
                    response = client.table("coffee_images").select("imagekit_url").eq(
                        "coffee_id", coffee_id
                    ).eq("url", image_url).limit(1).execute()
                    
                    if response.data and len(response.data) > 0:
                        existing_imagekit_url = response.data[0].get("imagekit_url")
                        if existing_imagekit_url:
                            imagekit_url = existing_imagekit_url
                            images_reused += 1
                            _logger.info(
                                "Reusing existing ImageKit URL",
                                extra={
                                    "coffee_id": coffee_id,
                                    "url": image_url,
                                    "imagekit_url_exists": True,
                                    "imagekit_url": imagekit_url
                                }
                            )
                        else:
                            _logger.info(
                                "No existing ImageKit URL found",
                                extra={
                                    "coffee_id": coffee_id,
                                    "url": image_url,
                                    "imagekit_url_exists": False
                                }
                            )
                    else:
                        _logger.info(
                            "No existing image record found",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url_exists": False
                            }
                        )
                except Exception as db_error:
                    # Database query error - assume no existing imagekit_url, proceed with upload
                    _logger.warning(
                        "Database query error during deduplication check, proceeding with upload",
                        extra={
                            "coffee_id": coffee_id,
                            "url": image_url,
                            "error": str(db_error),
                            "error_type": type(db_error).__name__
                        }
                    )
                
                # Upload to ImageKit if needed (AC: #6, #7)
                if not imagekit_url:
                    imagekit_url = await self.upload_image_from_url(image_url)
                    if imagekit_url:
                        images_uploaded += 1
                        _logger.info(
                            "Image uploaded to ImageKit",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url": imagekit_url,
                                "upload_success": True
                            }
                        )
                    else:
                        images_failed += 1
                        _logger.warning(
                            "ImageKit upload failed, using original URL",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url": None,
                                "upload_success": False
                            }
                        )
                
                # Prepare image data dictionary for RPC call (AC: #3, #8)
                # Note: RPC function uses p_url (not p_image_url) and p_alt (not p_alt_text)
                image_data = {
                    "p_coffee_id": coffee_id,
                    "p_url": image_url,  # Original URL (always stored)
                    "p_imagekit_url": imagekit_url,  # CDN URL or None
                    "p_alt": "",  # Empty string if missing (RPC uses p_alt, not p_alt_text)
                    "p_sort_order": idx  # Sort order based on index
                }
                
                # Call RPC function to store image record
                try:
                    image_id = upsert_coffee_image(image_data)
                    if image_id:
                        result_image_ids.append(image_id)
                        
                        _logger.info(
                            "Image record stored",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url": imagekit_url,
                                "image_id": image_id
                            }
                        )
                    else:
                        _logger.error(
                            "RPC call returned empty image_id",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url
                            }
                        )
                        images_failed += 1
                except Exception as rpc_error:
                    # RPC call failure - log error, continue with next image
                    _logger.error(
                        "RPC call failed for image",
                        extra={
                            "coffee_id": coffee_id,
                            "url": image_url,
                            "error": str(rpc_error),
                            "error_type": type(rpc_error).__name__
                        }
                    )
                    images_failed += 1
                    continue
                    
            except Exception as e:
                # Handle any unexpected errors - log and continue with next image
                _logger.error(
                    "Unexpected error processing image",
                    extra={
                        "coffee_id": coffee_id,
                        "url": image_url if 'image_url' in locals() else None,
                        "error": str(e),
                        "error_type": type(e).__name__
                    }
                )
                images_failed += 1
                continue
        
        # Log summary (AC: #8)
        _logger.info(
            "Image processing completed",
            extra={
                "coffee_id": coffee_id,
                "images_processed": images_processed,
                "images_uploaded": images_uploaded,
                "images_reused": images_reused,
                "images_failed": images_failed
            }
        )
        
        return result_image_ids

