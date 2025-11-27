"""Product filtering utilities for ICB Scraping System v4.

This module provides filtering functions to separate coffee products from
non-coffee products based on classification results. Filtering happens
immediately after classification (Story 2.3), BEFORE HTML fetching (Story 2.1),
reducing HTML scraping costs by 30-50% by preventing expensive HTML scraping
and LLM extraction of non-coffee products.

Functions:
    filter_coffee_products: Filters products based on classification results,
        returning only coffee products and filtering statistics.
"""

from typing import Dict, List, Optional

from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


async def filter_coffee_products(
    products: List[Dict],
    classification_results: Dict[str, Dict],
    roaster_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Dict:
    """Filter products based on classification results, keeping only coffee products.
    
    This function filters out non-coffee products (`is_coffee = false`) immediately
    after classification (Story 2.3), BEFORE HTML fetching (Story 2.1). This reduces
    HTML scraping costs by 30-50% by preventing expensive HTML scraping and LLM
    extraction of non-coffee products (merchandise, gift hampers, accessories, etc.).
    
    Filtering happens in the orchestrator workflow after classification completes,
    but before HTML fetching. Non-coffee products skip:
    - HTML fetching entirely (cost savings)
    - LLM extraction (Epic 3) - don't process
    - Data storage (Epic 4) - don't create coffee record
    
    Classification results are still stored (for later use in dashboard/manual override),
    but non-coffee products are not processed further.
    
    Args:
        products: List of product dictionaries. Each product should have at least
            an 'id' or 'product_id' field for matching with classification results.
        classification_results: Dictionary mapping product IDs to classification
            result dictionaries. Each classification result should have:
            {
                "is_coffee": bool,  # True if product is coffee, False otherwise
                "confidence": float,  # Confidence score (0.0-1.0)
                "reason": str,  # Classification explanation
                "success": bool,  # True if classification succeeded
                "error": Optional[str],  # Error message if success is False
            }
        roaster_id: Optional roaster ID for logging context.
        run_id: Optional run ID for logging context.
    
    Returns:
        Dictionary with the following structure:
        {
            "filtered_products": List[Dict],  # Only coffee products (is_coffee = true)
            "statistics": {
                "products_discovered": int,  # Total products processed
                "coffee_products": int,  # Number of coffee products
                "non_coffee_filtered": int,  # Number of non-coffee products filtered
            },
            "success": bool,  # True if filtering succeeded, False on error
            "error": Optional[str],  # Error message if success is False
        }
        
        On error, returns:
        {
            "filtered_products": [],
            "statistics": {
                "products_discovered": 0,
                "coffee_products": 0,
                "non_coffee_filtered": 0,
            },
            "success": False,
            "error": str,  # Error message
        }
    
    Note:
        - Filtering happens immediately after classification, BEFORE HTML fetching
        - Non-coffee products (is_coffee = false) skip HTML fetching entirely
        - Missing classification results are handled gracefully (log warning, treat as non-coffee)
        - Invalid is_coffee values are handled (log error, default to non-coffee)
        - Errors during filtering don't stop the entire run (continue with next product)
        - All errors are returned in response dict (never raises exceptions)
        - Manual override capability will be available in dashboard (Epic 6)
        - Filtering respects manual overrides if available (check for override flag)
    
    Example:
        >>> products = [
        ...     {"id": "prod-1", "name": "Ethiopian Coffee"},
        ...     {"id": "prod-2", "name": "Coffee Mug"},
        ... ]
        >>> classification_results = {
        ...     "prod-1": {"is_coffee": True, "confidence": 0.95, "reason": "...", "success": True},
        ...     "prod-2": {"is_coffee": False, "confidence": 1.0, "reason": "...", "success": True},
        ... }
        >>> result = await filter_coffee_products(products, classification_results, run_id="run-123")
        >>> print(result["statistics"]["coffee_products"])  # 1
        >>> print(result["statistics"]["non_coffee_filtered"])  # 1
        >>> print(len(result["filtered_products"]))  # 1 (only prod-1)
    """
    # Build logging context
    log_context = {}
    if roaster_id:
        log_context["roaster_id"] = roaster_id
    if run_id:
        log_context["run_id"] = run_id
    
    # Initialize statistics
    products_discovered = len(products)
    coffee_products = 0
    non_coffee_filtered = 0
    filtered_products = []
    errors = []
    
    # Validate inputs
    if not isinstance(products, list):
        error_msg = f"products must be a list, got {type(products).__name__}"
        _logger.error(
            "Invalid products input",
            extra={
                **log_context,
                "error": error_msg,
            }
        )
        return {
            "filtered_products": [],
            "statistics": {
                "products_discovered": 0,
                "coffee_products": 0,
                "non_coffee_filtered": 0,
            },
            "success": False,
            "error": error_msg,
        }
    
    if not isinstance(classification_results, dict):
        error_msg = f"classification_results must be a dict, got {type(classification_results).__name__}"
        _logger.error(
            "Invalid classification_results input",
            extra={
                **log_context,
                "error": error_msg,
            }
        )
        return {
            "filtered_products": [],
            "statistics": {
                "products_discovered": products_discovered,
                "coffee_products": 0,
                "non_coffee_filtered": 0,
            },
            "success": False,
            "error": error_msg,
        }
    
    # Log filtering start
    _logger.info(
        "Starting product filtering",
        extra={
            **log_context,
            "products_count": products_discovered,
            "status": "filtering",
        }
    )
    
    # Process each product
    for product in products:
        # Get product ID (support multiple field names)
        product_id = product.get("id") or product.get("product_id") or product.get("platform_product_id")
        
        if not product_id:
            # Product without ID - log warning and skip
            _logger.warning(
                "Product missing ID, skipping",
                extra={
                    **log_context,
                    "product": str(product)[:100],  # Truncate for logging
                    "status": "skipped",
                }
            )
            errors.append(f"Product missing ID: {str(product)[:100]}")
            continue
        
        # Get classification result for this product
        classification_result = classification_results.get(str(product_id))
        
        if classification_result is None:
            # Missing classification result - log warning, treat as non-coffee
            _logger.warning(
                "Missing classification result, treating as non-coffee",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "status": "missing_classification",
                }
            )
            non_coffee_filtered += 1
            continue
        
        # Validate classification result structure
        if not isinstance(classification_result, dict):
            _logger.error(
                "Invalid classification result type, treating as non-coffee",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "result_type": type(classification_result).__name__,
                    "status": "invalid_classification",
                }
            )
            non_coffee_filtered += 1
            errors.append(f"Invalid classification result for product {product_id}")
            continue
        
        # Check if classification was successful
        if not classification_result.get("success", False):
            # Classification failed - log warning, treat as non-coffee
            error_msg = classification_result.get("error", "Unknown classification error")
            _logger.warning(
                "Classification failed, treating as non-coffee",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "classification_error": error_msg,
                    "status": "classification_failed",
                }
            )
            non_coffee_filtered += 1
            continue
        
        # Get is_coffee flag
        is_coffee = classification_result.get("is_coffee")
        
        # Handle invalid is_coffee values
        if is_coffee is None:
            # Invalid is_coffee value - log error, default to non-coffee
            _logger.error(
                "Invalid is_coffee value (None), treating as non-coffee",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "classification_result": classification_result,
                    "status": "invalid_is_coffee",
                }
            )
            non_coffee_filtered += 1
            errors.append(f"Invalid is_coffee value (None) for product {product_id}")
            continue
        
        if not isinstance(is_coffee, bool):
            # Invalid is_coffee type - log error, default to non-coffee
            _logger.error(
                "Invalid is_coffee type, treating as non-coffee",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "is_coffee_type": type(is_coffee).__name__,
                    "is_coffee_value": is_coffee,
                    "status": "invalid_is_coffee",
                }
            )
            non_coffee_filtered += 1
            errors.append(f"Invalid is_coffee type for product {product_id}: {type(is_coffee).__name__}")
            continue
        
        # Check for manual override (Epic 6 - to be implemented)
        # For now, we just check if override flag exists in product context
        # This allows for future manual override capability in dashboard
        manual_override = product.get("manual_override_is_coffee")
        if manual_override is not None:
            # Manual override present - use override value instead of classification
            _logger.info(
                "Using manual override for is_coffee",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "classification_is_coffee": is_coffee,
                    "override_is_coffee": manual_override,
                    "status": "manual_override",
                }
            )
            is_coffee = bool(manual_override)
        
        # Filter based on is_coffee flag
        if is_coffee:
            # Coffee product - add to filtered list
            filtered_products.append(product)
            coffee_products += 1
            
            # Log coffee product
            _logger.info(
                "Product classified as coffee, proceeding",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "is_coffee": True,
                    "confidence": classification_result.get("confidence", 0.0),
                    "status": "coffee",
                }
            )
        else:
            # Non-coffee product - filter out
            non_coffee_filtered += 1
            
            # Log filtered product
            _logger.info(
                "Product classified as non-coffee, filtering out",
                extra={
                    **log_context,
                    "product_id": product_id,
                    "is_coffee": False,
                    "confidence": classification_result.get("confidence", 0.0),
                    "status": "filtered",
                }
            )
    
    # Build statistics dictionary
    statistics = {
        "products_discovered": products_discovered,
        "coffee_products": coffee_products,
        "non_coffee_filtered": non_coffee_filtered,
    }
    
    # Determine success status
    success = len(errors) == 0
    
    # Log filtering completion
    _logger.info(
        "Product filtering completed",
        extra={
            **log_context,
            "products_discovered": products_discovered,
            "coffee_products": coffee_products,
            "non_coffee_filtered": non_coffee_filtered,
            "filtered_count": non_coffee_filtered,
            "coffee_count": coffee_products,
            "errors_count": len(errors),
            "status": "completed",
        }
    )
    
    # Build result dictionary
    result = {
        "filtered_products": filtered_products,
        "statistics": statistics,
        "success": success,
        "error": None if success else f"Filtering completed with {len(errors)} errors: {', '.join(errors[:3])}"  # Show first 3 errors
    }
    
    return result

