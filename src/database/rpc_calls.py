"""RPC function wrappers for ICB Scraping System v4.

This module provides Python wrapper functions for Supabase RPC functions,
handling validation, error handling, and structured logging.

The wrappers abstract away the details of Supabase RPC calls and provide
a clean Python interface for run management and data operations.
"""

import json
from typing import Dict, Optional

from src.database.supabase_client import get_client
from src.utils.errors import DatabaseError
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


def start_scrape_run(source_id: str) -> str:
    """Start a new scraping run.
    
    Calls the Supabase RPC function `rpc_scrape_run_start` to create a new
    scraping run record and returns the generated run_id.
    
    **Important:** The `source_id` parameter references `product_sources.id`,
    not `roasters.id` directly. The `product_sources` table links roasters
    to their scraping endpoints (base_url, products_endpoint), allowing a
    single roaster to have multiple product sources if needed.
    
    Args:
        source_id: The product source ID (UUID string) that references
            `product_sources.id` in the database. This links to a specific
            scraping endpoint configuration for a roaster.
        
    Returns:
        The run_id (UUID string) for the newly created scraping run.
        
    Raises:
        DatabaseError: If the RPC call fails or returns an empty response.
        
    Example:
        >>> run_id = start_scrape_run("550e8400-e29b-41d4-a716-446655440000")
        >>> print(run_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    try:
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        result = client.rpc("rpc_scrape_run_start", {"p_source_id": source_id}).execute()
        
        # Extract run_id from response
        # Supabase RPC may return data as string or array
        # Handle both string and array responses
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_scrape_run_start returned empty array for source_id: {source_id}"
                )
            run_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_scrape_run_start returned empty response for source_id: {source_id}"
            )
        else:
            run_id = result.data
        
        # Convert to string if needed
        run_id = str(run_id)
        
        # Log run start with structured context
        _logger.info(
            "Scrape run started",
            extra={"source_id": source_id, "run_id": run_id}
        )
        
        return run_id
        
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = f"Failed to start scrape run for source_id {source_id}: {str(e)}"
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def finish_scrape_run(run_id: str, stats: Dict, status: str) -> None:
    """Finish a scraping run with statistics and status.
    
    Calls the Supabase RPC function `rpc_scrape_run_finish` to update the
    scraping run record with completion information. Updates the `scrape_runs`
    table with `finished_at` timestamp, `stats_json`, and `status`.
    
    Args:
        run_id: The run ID (UUID string) of the run to finish, as returned
            by `start_scrape_run()`.
        stats: Dictionary containing run statistics (e.g., products_found,
            products_processed, errors). This is stored as JSON in the database.
        status: Run status, must be one of: "ok", "partial", "fail"
            (case-sensitive). These values correspond to the `run_status_enum`
            in the database:
            - "ok": Run completed successfully
            - "partial": Run completed with some issues (warnings, but not fatal)
            - "fail": Run failed
            
    Raises:
        ValueError: If status is not one of the valid enum values.
        TypeError: If stats is not a dictionary.
        DatabaseError: If the RPC call fails.
        
    Example:
        >>> finish_scrape_run(
        ...     run_id="550e8400-e29b-41d4-a716-446655440000",
        ...     stats={"products_found": 50, "products_processed": 48, "errors": 2},
        ...     status="partial"
        ... )
    """
    # Validate status parameter
    valid_statuses = ["ok", "partial", "fail"]
    if status not in valid_statuses:
        raise ValueError(
            f"Invalid status: {status}. Must be one of: 'ok', 'partial', 'fail'"
        )
    
    # Validate stats parameter
    if not isinstance(stats, dict):
        raise TypeError(
            f"stats must be a dictionary, got {type(stats).__name__}"
        )
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        client.rpc(
            "rpc_scrape_run_finish",
            {
                "p_run_id": run_id,
                "p_stats": stats,
                "p_status": status
            }
        ).execute()
        
        # Log run completion with structured context
        _logger.info(
            "Scrape run finished",
            extra={"run_id": run_id, "status": status, "stats": stats}
        )
        
    except (ValueError, TypeError):
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to finish scrape run run_id={run_id}, status={status}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def upsert_coffee(coffee_data: Dict) -> str:
    """Upsert a coffee record.
    
    Calls the Supabase RPC function `rpc_upsert_coffee` to create or update
    a coffee record and returns the generated coffee_id.
    
    **Required Parameters:**
    - `p_roaster_id`: Roaster ID (UUID string)
    - `p_platform_product_id`: Platform-specific product ID
    - `p_name`: Coffee name
    - `p_slug`: URL-friendly slug
    - `p_description_md`: Markdown description
    - `p_direct_buy_url`: Direct purchase URL
    - `p_bean_species`: Bean species enum (arabica, robusta, liberica, excelsa)
    - `p_process`: Process enum (washed, natural, honey, etc.)
    - `p_roast_level`: Roast level enum (light, medium, dark, etc.)
    - `p_process_raw`: Raw process string from platform
    - `p_roast_level_raw`: Raw roast level string from platform
    - `p_roast_style_raw`: Raw roast style string from platform
    
    **Optional Parameters:**
    - `p_status`: Coffee status enum
    - `p_is_limited`: Boolean flag for limited edition
    - `p_decaf`: Boolean flag for decaffeinated
    - `p_vendor_sku`: Vendor SKU
    - `p_tags`: Array of tag strings
    - `p_varieties`: Array of variety strings
    - `p_region`: Region name (Migration 005: automatically creates/links region records)
    - `p_country`: Country name (Migration 005: used with p_region for geographic data)
    - `p_altitude`: Altitude in meters (Migration 005: used for estate/region data)
    - `p_acidity`: Acidity rating (0-10) (Migration 006: sensory parameter)
    - `p_body`: Body rating (0-10) (Migration 006: sensory parameter)
    - `p_sweetness`: Sweetness rating (0-10) (Migration 006: sensory parameter)
    - `p_bitterness`: Bitterness rating (0-10) (Migration 006: sensory parameter)
    - `p_aftertaste`: Aftertaste rating (0-10) (Migration 006: sensory parameter)
    - `p_clarity`: Clarity rating (0-10) (Migration 006: sensory parameter)
    - `p_flavors`: Array of flavor strings
    - `p_default_grind`: Default grind enum
    - `p_description_cleaned`: Cleaned description text
    - `p_title_cleaned`: Cleaned title text
    - `p_content_hash`: Content hash for deduplication
    - `p_raw_hash`: Raw data hash
    - `p_source_raw`: Raw source data as JSON
    - `p_notes_raw`: Raw notes as JSON
    - `p_is_coffee`: Boolean flag for coffee classification (defaults to true on INSERT if NULL)
    
    **Note:** Migrations 004, 005, and 006 have been applied. Geographic parameters
    (p_region, p_country, p_altitude) automatically populate geographic tables, and all
    6 sensory parameters (p_acidity, p_body, p_sweetness, p_bitterness, p_aftertaste,
    p_clarity) are available for sensory_params table population.
    
    Args:
        coffee_data: Dictionary containing coffee data with keys matching
            RPC parameter names (e.g., "p_roaster_id", "p_name", etc.).
            All 12 required parameters must be present.
        
    Returns:
        The coffee_id (UUID string) for the created or updated coffee record.
        
    Raises:
        ValueError: If any required parameter is missing from coffee_data.
        DatabaseError: If the RPC call fails or returns an empty response.
        
    Example:
        >>> coffee_data = {
        ...     "p_roaster_id": "550e8400-e29b-41d4-a716-446655440000",
        ...     "p_platform_product_id": "prod_123",
        ...     "p_name": "Ethiopian Yirgacheffe",
        ...     "p_slug": "ethiopian-yirgacheffe",
        ...     "p_description_md": "A bright and fruity coffee",
        ...     "p_direct_buy_url": "https://roaster.com/coffee/ethiopian",
        ...     "p_bean_species": "arabica",
        ...     "p_process": "washed",
        ...     "p_roast_level": "light",
        ...     "p_process_raw": "Washed Process",
        ...     "p_roast_level_raw": "Light Roast",
        ...     "p_roast_style_raw": "City Roast",
        ...     "p_tags": ["fruity", "bright"],
        ...     "p_is_coffee": True
        ... }
        >>> coffee_id = upsert_coffee(coffee_data)
        >>> print(coffee_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Required parameters for rpc_upsert_coffee
    required_params = [
        "p_roaster_id",
        "p_platform_product_id",
        "p_name",
        "p_slug",
        "p_description_md",
        "p_direct_buy_url",
        "p_bean_species",
        "p_process",
        "p_roast_level",
        "p_process_raw",
        "p_roast_level_raw",
        "p_roast_style_raw",
    ]
    
    # Validate required parameters
    missing_params = [param for param in required_params if param not in coffee_data]
    if missing_params:
        raise ValueError(
            f"Missing required parameters for upsert_coffee: {', '.join(missing_params)}"
        )
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        result = client.rpc("rpc_upsert_coffee", coffee_data).execute()
        
        # Extract coffee_id from response
        # Supabase RPC may return data as string or array
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_upsert_coffee returned empty array for "
                    f"roaster_id={coffee_data.get('p_roaster_id')}, "
                    f"platform_product_id={coffee_data.get('p_platform_product_id')}"
                )
            coffee_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_upsert_coffee returned empty response for "
                f"roaster_id={coffee_data.get('p_roaster_id')}, "
                f"platform_product_id={coffee_data.get('p_platform_product_id')}"
            )
        else:
            coffee_id = result.data
        
        # Convert to string if needed
        coffee_id = str(coffee_id)
        
        # Log coffee upsert with structured context
        _logger.info(
            "Coffee upserted",
            extra={
                "roaster_id": coffee_data.get("p_roaster_id"),
                "platform_product_id": coffee_data.get("p_platform_product_id"),
                "coffee_id": coffee_id,
            },
        )
        
        return coffee_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to upsert coffee for roaster_id={coffee_data.get('p_roaster_id')}, "
            f"platform_product_id={coffee_data.get('p_platform_product_id')}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def upsert_variant(variant_data: Dict) -> str:
    """Upsert a coffee variant record.
    
    Calls the Supabase RPC function `rpc_upsert_variant` to create or update
    a variant record and returns the generated variant_id.
    
    **Required Parameters:**
    - `p_coffee_id`: Coffee ID (UUID string)
    - `p_sku`: SKU string (use empty string "" if not available from platform)
    - `p_weight_g`: Weight in grams
    
    **Optional Parameters:**
    - `p_platform_variant_id`: Platform-specific variant ID (can be NULL)
    - `p_grind`: Grind enum (whole, coarse, medium, fine, etc.)
      **Note:** Migration 004 applied - When `p_grind` is provided, brew methods are
      automatically created/linked based on the grind type. The `coffee_brew_methods`
      junction table is populated automatically.
    - `p_pack_count`: Number of packs
    - `p_compare_at_price`: Compare at price
    - `p_currency`: Currency code (e.g., "INR")
    - `p_in_stock`: Boolean stock availability flag
    - `p_stock_qty`: Stock quantity
    - `p_subscription_available`: Boolean subscription flag
    - `p_source_raw`: Raw source data as JSON
    
    **Conflict Resolution:**
    - If `p_platform_variant_id` is NOT NULL: Uses `(coffee_id, platform_variant_id)` for conflict resolution
    - If `p_platform_variant_id` IS NULL: Uses `(coffee_id, weight_g, pack_count, grind)` for conflict resolution
    
    Args:
        variant_data: Dictionary containing variant data with keys matching
            RPC parameter names (e.g., "p_coffee_id", "p_sku", etc.).
            Required parameters must be present.
        
    Returns:
        The variant_id (UUID string) for the created or updated variant record.
        
    Raises:
        ValueError: If any required parameter is missing from variant_data.
        DatabaseError: If the RPC call fails or returns an empty response.
        
    Example:
        >>> variant_data = {
        ...     "p_coffee_id": "550e8400-e29b-41d4-a716-446655440000",
        ...     "p_sku": "ETH-WHOLE-250",
        ...     "p_weight_g": 250,
        ...     "p_grind": "whole",
        ...     "p_currency": "INR",
        ...     "p_in_stock": True
        ... }
        >>> variant_id = upsert_variant(variant_data)
        >>> print(variant_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Required parameters for rpc_upsert_variant
    required_params = ["p_coffee_id", "p_sku", "p_weight_g"]
    
    # Validate required parameters
    missing_params = [param for param in required_params if param not in variant_data]
    if missing_params:
        raise ValueError(
            f"Missing required parameters for upsert_variant: {', '.join(missing_params)}"
        )
    
    # Validate p_sku is present (can be empty string)
    if "p_sku" not in variant_data:
        raise ValueError("Missing required parameter for upsert_variant: p_sku")
    
    # Log warning if SKU is empty string
    if variant_data.get("p_sku") == "":
        _logger.warning(
            "SKU is empty string (platform doesn't provide SKU)",
            extra={
                "coffee_id": variant_data.get("p_coffee_id"),
                "weight_g": variant_data.get("p_weight_g"),
            },
        )
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        result = client.rpc("rpc_upsert_variant", variant_data).execute()
        
        # Extract variant_id from response
        # Supabase RPC may return data as string or array
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_upsert_variant returned empty array for "
                    f"coffee_id={variant_data.get('p_coffee_id')}, "
                    f"sku={variant_data.get('p_sku')}"
                )
            variant_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_upsert_variant returned empty response for "
                f"coffee_id={variant_data.get('p_coffee_id')}, "
                f"sku={variant_data.get('p_sku')}"
            )
        else:
            variant_id = result.data
        
        # Convert to string if needed
        variant_id = str(variant_id)
        
        # Log variant upsert with structured context
        _logger.info(
            "Variant upserted",
            extra={
                "coffee_id": variant_data.get("p_coffee_id"),
                "variant_id": variant_id,
                "sku": variant_data.get("p_sku"),
            },
        )
        
        return variant_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to upsert variant for coffee_id={variant_data.get('p_coffee_id')}, "
            f"sku={variant_data.get('p_sku')}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def upsert_coffee_image(image_data: Dict) -> str:
    """Upsert a coffee image record.
    
    Calls the Supabase RPC function `rpc_upsert_coffee_image` to create or update
    a coffee image record and returns the generated image_id.
    
    **Required Parameters:**
    - `p_coffee_id`: Coffee ID (UUID string)
    - `p_url`: Image URL (note: RPC uses `p_url`, not `p_image_url`)
    
    **Optional Parameters:**
    - `p_alt`: Alt text (can be empty string or None; note: RPC uses `p_alt`, not `p_alt_text`)
    - `p_sort_order`: Sort order number
    - `p_content_hash`: Content hash for deduplication
    - `p_height`: Image height in pixels
    - `p_width`: Image width in pixels
    - `p_imagekit_url`: ImageKit CDN URL
    - `p_source_raw`: Raw source data as JSON
    
    **Note:** The RPC function uses parameter names `p_url` and `p_alt` (not `p_image_url` and `p_alt_text`).
    
    Args:
        image_data: Dictionary containing image data with keys matching
            RPC parameter names (e.g., "p_coffee_id", "p_url", etc.).
            Required parameters must be present.
        
    Returns:
        The image_id (UUID string) for the created or updated image record.
        
    Raises:
        ValueError: If any required parameter is missing from image_data.
        DatabaseError: If the RPC call fails or returns an empty response.
        
    Example:
        >>> image_data = {
        ...     "p_coffee_id": "550e8400-e29b-41d4-a716-446655440000",
        ...     "p_url": "https://roaster.com/images/coffee.jpg",
        ...     "p_alt": "Ethiopian Yirgacheffe coffee bag",
        ...     "p_sort_order": 1
        ... }
        >>> image_id = upsert_coffee_image(image_data)
        >>> print(image_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Required parameters for rpc_upsert_coffee_image
    required_params = ["p_coffee_id", "p_url"]
    
    # Validate required parameters
    missing_params = [param for param in required_params if param not in image_data]
    if missing_params:
        raise ValueError(
            f"Missing required parameters for upsert_coffee_image: {', '.join(missing_params)}"
        )
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        result = client.rpc("rpc_upsert_coffee_image", image_data).execute()
        
        # Extract image_id from response
        # Supabase RPC may return data as string or array
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_upsert_coffee_image returned empty array for "
                    f"coffee_id={image_data.get('p_coffee_id')}, "
                    f"url={image_data.get('p_url')}"
                )
            image_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_upsert_coffee_image returned empty response for "
                f"coffee_id={image_data.get('p_coffee_id')}, "
                f"url={image_data.get('p_url')}"
            )
        else:
            image_id = result.data
        
        # Convert to string if needed
        image_id = str(image_id)
        
        # Log image upsert with structured context
        _logger.info(
            "Coffee image upserted",
            extra={
                "coffee_id": image_data.get("p_coffee_id"),
                "image_id": image_id,
                "url": image_data.get("p_url"),
            },
        )
        
        return image_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to upsert coffee image for coffee_id={image_data.get('p_coffee_id')}, "
            f"url={image_data.get('p_url')}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def insert_price(price_data: Dict) -> str:
    """Insert a price record.
    
    Calls the Supabase RPC function `rpc_insert_price` to insert a new
    price record and returns the generated price_id.
    
    **Note:** This function updates `variants.price_current` via database
    trigger/view automatically. No separate update is needed.
    
    **Required Parameters:**
    - `p_variant_id`: Variant ID (UUID string)
    - `p_price`: Price value (numeric)
    - `p_currency`: Currency code (e.g., "INR")
    
    **Optional Parameters:**
    - `p_scraped_at`: Scraped timestamp (ISO format string)
    - `p_is_sale`: Boolean flag for sale price
    - `p_source_url`: Source URL where price was scraped
    - `p_source_raw`: Raw source data as JSON
    
    Args:
        price_data: Dictionary containing price data with keys matching
            RPC parameter names (e.g., "p_variant_id", "p_price", etc.).
            Required parameters must be present.
        
    Returns:
        The price_id (UUID string) for the newly created price record.
        
    Raises:
        ValueError: If any required parameter is missing from price_data.
        DatabaseError: If the RPC call fails or returns an empty response.
        
    Example:
        >>> price_data = {
        ...     "p_variant_id": "550e8400-e29b-41d4-a716-446655440000",
        ...     "p_price": 450.00,
        ...     "p_currency": "INR",
        ...     "p_is_sale": False
        ... }
        >>> price_id = insert_price(price_data)
        >>> print(price_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Required parameters for rpc_insert_price
    required_params = ["p_variant_id", "p_price", "p_currency"]
    
    # Validate required parameters
    missing_params = [param for param in required_params if param not in price_data]
    if missing_params:
        raise ValueError(
            f"Missing required parameters for insert_price: {', '.join(missing_params)}"
        )
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        result = client.rpc("rpc_insert_price", price_data).execute()
        
        # Extract price_id from response
        # Supabase RPC may return data as string or array
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_insert_price returned empty array for "
                    f"variant_id={price_data.get('p_variant_id')}, "
                    f"price={price_data.get('p_price')}"
                )
            price_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_insert_price returned empty response for "
                f"variant_id={price_data.get('p_variant_id')}, "
                f"price={price_data.get('p_price')}"
            )
        else:
            price_id = result.data
        
        # Convert to string if needed
        price_id = str(price_id)
        
        # Log price insertion with structured context
        _logger.info(
            "Price inserted",
            extra={
                "variant_id": price_data.get("p_variant_id"),
                "price_id": price_id,
                "price": price_data.get("p_price"),
                "currency": price_data.get("p_currency"),
            },
        )
        
        return price_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to insert price for variant_id={price_data.get('p_variant_id')}, "
            f"price={price_data.get('p_price')}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def record_artifact(artifact_data: Dict) -> str:
    """Record a scraping artifact in the database.
    
    Calls the Supabase RPC function `rpc_record_artifact` to store an HTML
    artifact with metadata. The artifact is associated with a scraping run
    and can include optional JSON data and a local file path.
    
    **Important:** The `p_run_id` parameter references `scrape_runs.id` and
    is stored in the `scrape_artifacts.scrape_run_id` column (not `run_id`).
    The `p_saved_json` parameter is stored in the `artifact_data` JSON field
    of the `scrape_artifacts` table.
    
    Args:
        artifact_data: Dictionary containing artifact parameters:
            - `p_body_len` (int, required): Length of the HTML body in bytes
            - `p_http_status` (int, required): HTTP status code
            - `p_run_id` (str, required): Scraping run ID (references `scrape_runs.id`)
            - `p_url` (str, required): URL of the scraped page
            - `p_saved_html_path` (str, optional): Local filesystem path to saved HTML file
            - `p_saved_json` (Dict or str, optional): JSON data to store in `artifact_data` column.
                If Dict, will be serialized to JSON string. If str, passed through as-is.
                If None, omitted from RPC call.
    
    Returns:
        The artifact_id (UUID string) for the newly created artifact record.
        
    Raises:
        TypeError: If `p_body_len` or `p_http_status` are not integers.
        ValueError: If required parameters are missing, empty, or if JSON
            serialization fails.
        DatabaseError: If the RPC call fails or returns an empty response.
        
    Example:
        >>> artifact_data = {
        ...     "p_body_len": 12345,
        ...     "p_http_status": 200,
        ...     "p_run_id": "550e8400-e29b-41d4-a716-446655440000",
        ...     "p_url": "https://example.com/products",
        ...     "p_saved_json": {"key": "value"}
        ... }
        >>> artifact_id = record_artifact(artifact_data)
        >>> print(artifact_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    try:
        # Extract values for validation and logging
        run_id = artifact_data.get("p_run_id")
        url = artifact_data.get("p_url")
        
        # Validate required parameters
        # Validate p_body_len is int
        if "p_body_len" not in artifact_data:
            raise ValueError("Missing required parameter: p_body_len")
        if not isinstance(artifact_data["p_body_len"], int):
            raise TypeError(
                f"p_body_len must be an integer, got {type(artifact_data['p_body_len']).__name__}"
            )
        
        # Validate p_http_status is int
        if "p_http_status" not in artifact_data:
            raise ValueError("Missing required parameter: p_http_status")
        if not isinstance(artifact_data["p_http_status"], int):
            raise TypeError(
                f"p_http_status must be an integer, got {type(artifact_data['p_http_status']).__name__}"
            )
        
        # Validate p_run_id is non-empty string
        if "p_run_id" not in artifact_data:
            raise ValueError("Missing required parameter: p_run_id")
        if not isinstance(artifact_data["p_run_id"], str) or not artifact_data["p_run_id"]:
            raise ValueError("p_run_id must be a non-empty string")
        
        # Validate p_url is non-empty string
        if "p_url" not in artifact_data:
            raise ValueError("Missing required parameter: p_url")
        if not isinstance(artifact_data["p_url"], str) or not artifact_data["p_url"]:
            raise ValueError("p_url must be a non-empty string")
        
        # Handle p_saved_json parameter
        rpc_params = artifact_data.copy()
        if "p_saved_json" in rpc_params:
            saved_json = rpc_params["p_saved_json"]
            if saved_json is None:
                # Omit from RPC call if None
                del rpc_params["p_saved_json"]
            elif isinstance(saved_json, dict):
                # Serialize Dict to JSON string
                try:
                    rpc_params["p_saved_json"] = json.dumps(saved_json)
                except (TypeError, ValueError) as e:
                    raise ValueError(
                        f"Failed to serialize p_saved_json to JSON: {str(e)}"
                    ) from e
            # If string, pass through as-is (already handled by copy)
        
        # Get Supabase client
        client = get_client()
        
        # Call RPC function
        result = client.rpc("rpc_record_artifact", rpc_params).execute()
        
        # Extract artifact_id from response
        # Handle both string and array response formats
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call returned empty array for run_id={run_id}, url={url}"
                )
            artifact_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call returned empty response for run_id={run_id}, url={url}"
            )
        else:
            artifact_id = result.data
        
        # Ensure artifact_id is a string
        artifact_id = str(artifact_id)
        
        # Log artifact storage with structured context
        _logger.info(
            "Artifact recorded",
            extra={
                "run_id": run_id,
                "url": url,
                "artifact_id": artifact_id,
            },
        )
        
        return artifact_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except TypeError:
        # Re-raise type errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to record artifact for run_id={run_id}, "
            f"url={url}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def rpc_upsert_flavor_note(key: str, label: str, group_key: Optional[str] = None) -> str:
    """Upsert a flavor note definition.
    
    Calls the Supabase RPC function `rpc_upsert_flavor_note` to create or update
    a flavor note record and returns the generated flavor note ID.
    
    **Required Parameters:**
    - `key`: Flavor note key (unique identifier, e.g., "chocolate", "nutty")
    - `label`: Flavor note label (display name, e.g., "Chocolate", "Nutty")
    
    **Optional Parameters:**
    - `group_key`: Group key for categorization (optional, e.g., "sweet", "fruity")
    
    Args:
        key: Flavor note key (unique identifier).
        label: Flavor note label (display name).
        group_key: Optional group key for categorization.
    
    Returns:
        The flavor note ID (UUID string) for the created or updated flavor note record.
    
    Raises:
        ValueError: If key or label is missing or empty.
        DatabaseError: If the RPC call fails or returns an empty response.
    
    Example:
        >>> flavor_note_id = rpc_upsert_flavor_note("chocolate", "Chocolate")
        >>> print(flavor_note_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Validate required parameters
    if not key or not isinstance(key, str) or not key.strip():
        raise ValueError("key must be a non-empty string")
    if not label or not isinstance(label, str) or not label.strip():
        raise ValueError("label must be a non-empty string")
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Build RPC parameters
        rpc_params = {
            "p_key": key.strip(),
            "p_label": label.strip(),
        }
        if group_key is not None:
            rpc_params["p_group_key"] = group_key.strip() if isinstance(group_key, str) else None
        
        # Call RPC function
        result = client.rpc("rpc_upsert_flavor_note", rpc_params).execute()
        
        # Extract flavor_note_id from response
        # Supabase RPC may return data as string or array
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_upsert_flavor_note returned empty array for key={key}, label={label}"
                )
            flavor_note_id = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_upsert_flavor_note returned empty response for key={key}, label={label}"
            )
        else:
            flavor_note_id = result.data
        
        # Convert to string if needed
        flavor_note_id = str(flavor_note_id)
        
        # Log flavor note upsert with structured context
        _logger.info(
            "Flavor note upserted",
            extra={
                "flavor_note_id": flavor_note_id,
                "key": key,
                "label": label,
                "group_key": group_key,
            },
        )
        
        return flavor_note_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to upsert flavor note for key={key}, label={label}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e


def rpc_upsert_coffee_flavor_note(coffee_id: str, flavor_note_id: str) -> bool:
    """Associate a flavor note with a coffee.
    
    Calls the Supabase RPC function `rpc_upsert_coffee_flavor_note` to create
    an association between a coffee and a flavor note.
    
    **Required Parameters:**
    - `coffee_id`: Coffee ID (UUID string)
    - `flavor_note_id`: Flavor note ID (UUID string)
    
    Args:
        coffee_id: Coffee ID (UUID string).
        flavor_note_id: Flavor note ID (UUID string).
    
    Returns:
        True if the association was created successfully.
    
    Raises:
        ValueError: If coffee_id or flavor_note_id is missing or empty.
        DatabaseError: If the RPC call fails or returns an empty response.
    
    Example:
        >>> success = rpc_upsert_coffee_flavor_note(
        ...     "550e8400-e29b-41d4-a716-446655440000",
        ...     "660e8400-e29b-41d4-a716-446655440001"
        ... )
        >>> print(success)
        True
    """
    # Validate required parameters
    if not coffee_id or not isinstance(coffee_id, str) or not coffee_id.strip():
        raise ValueError("coffee_id must be a non-empty string")
    if not flavor_note_id or not isinstance(flavor_note_id, str) or not flavor_note_id.strip():
        raise ValueError("flavor_note_id must be a non-empty string")
    
    try:
        # Get Supabase client
        client = get_client()
        
        # Build RPC parameters
        rpc_params = {
            "p_coffee_id": coffee_id.strip(),
            "p_flavor_note_id": flavor_note_id.strip(),
        }
        
        # Call RPC function
        result = client.rpc("rpc_upsert_coffee_flavor_note", rpc_params).execute()
        
        # Extract boolean result from response
        # Supabase RPC may return data as boolean or array
        if isinstance(result.data, list):
            if len(result.data) == 0:
                raise DatabaseError(
                    f"RPC call rpc_upsert_coffee_flavor_note returned empty array for coffee_id={coffee_id}, flavor_note_id={flavor_note_id}"
                )
            success = result.data[0]
        elif result.data is None:
            raise DatabaseError(
                f"RPC call rpc_upsert_coffee_flavor_note returned empty response for coffee_id={coffee_id}, flavor_note_id={flavor_note_id}"
            )
        else:
            success = result.data
        
        # Convert to boolean if needed
        if isinstance(success, bool):
            return success
        elif isinstance(success, str):
            return success.lower() in ("true", "1", "yes")
        else:
            return bool(success)
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError with context
        error_msg = (
            f"Failed to associate flavor note with coffee for coffee_id={coffee_id}, flavor_note_id={flavor_note_id}: {str(e)}"
        )
        _logger.error(error_msg, exc_info=True)
        raise DatabaseError(error_msg) from e
