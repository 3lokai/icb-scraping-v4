"""Run lifecycle management for ICB Scraping System v4.

This module provides functions for managing scraping run lifecycle,
including coffee record creation from normalized product data.
"""

import asyncio
import json
import re
from decimal import Decimal
from typing import Dict, Optional, Any, List

from src.adapters.base import Product
from src.database.rpc_calls import (
    upsert_coffee,
    upsert_variant,
    insert_price,
    upsert_coffee_image,
    rpc_upsert_flavor_note,
    rpc_upsert_coffee_flavor_note,
    start_scrape_run,
)
from src.database.supabase_client import get_client
from src.extractors.llm_extractor import apply_enrichments
from src.utils.errors import DatabaseError
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


def _generate_slug(name: str) -> str:
    """Generate URL-friendly slug from product name.
    
    Converts product name to lowercase, replaces spaces and special
    characters with hyphens, and removes consecutive hyphens.
    
    Args:
        name: Product name string.
        
    Returns:
        URL-friendly slug string.
    """
    if not name:
        return ""
    
    # Convert to lowercase
    slug = name.lower()
    
    # Replace spaces and special characters with hyphens
    slug = re.sub(r'[^\w\s-]', '', slug)
    slug = re.sub(r'[-\s]+', '-', slug)
    
    # Remove leading/trailing hyphens
    slug = slug.strip('-')
    
    return slug


def _detect_decaf_from_text(text: str) -> bool:
    """Detect if a product is decaffeinated from text.
    
    Checks product name or description for decaf indicators like
    "decaf", "decaffeinated", "half-caff", "half caff", etc.
    
    Args:
        text: Product name or description text to analyze.
        
    Returns:
        True if decaf indicators found, False otherwise.
    """
    if not text:
        return False
    
    text_lower = text.lower()
    
    # Decaf indicators (using word boundaries to avoid false positives)
    decaf_patterns = [
        r'\bdecaf\b',
        r'\bdecaffeinated\b',
        r'\bhalf[- ]caff\b',
        r'\bhalf[- ]caf\b',
    ]
    
    for pattern in decaf_patterns:
        if re.search(pattern, text_lower):
            return True
    
    return False


def _validate_enum_value(value: Optional[str], valid_values: list, field_name: str) -> Optional[str]:
    """Validate enum value against valid values list.
    
    Args:
        value: Enum value to validate (can be None).
        valid_values: List of valid enum values.
        field_name: Name of the field for error messages.
        
    Returns:
        Validated enum value or None if invalid/missing.
    """
    if value is None:
        return None
    
    if value.lower() in [v.lower() for v in valid_values]:
        # Return the canonical value (from valid_values list)
        for v in valid_values:
            if v.lower() == value.lower():
                return v
    
    _logger.warning(
        f"Invalid {field_name} enum value",
        extra={"field_name": field_name, "value": value, "valid_values": valid_values}
    )
    return None


async def create_coffee_record(
    product: Product,
    roaster_id: str,
    classification: Dict,
    availability: Optional[Dict] = None,
    enrichments: Optional[Dict] = None,
) -> Optional[str]:
    """Create a coffee record from normalized product data.
    
    This function prepares coffee data from product, classification,
    availability, and enrichment data, then creates/updates the coffee
    record via RPC call and applies enrichments.
    
    **Flow:**
    1. Validate inputs (product, roaster_id, classification, enrichments)
    2. Check classification["is_coffee"] - return None if False
    3. Prepare coffee data dictionary with required and optional fields
    4. Map availability status to p_status
    5. Extract enrichment fields (P0/P1/P2)
    6. Call RPC function to upsert coffee record
    7. Apply enrichments to coffee record
    8. Return coffee_id
    
    Args:
        product: Product dataclass instance with product data.
        roaster_id: Roaster ID (UUID string).
        classification: Classification result dictionary with "is_coffee" boolean.
        availability: Optional availability verification result dictionary with "status" field.
        enrichments: Enrichment data dictionary (can be empty, but not None).
        
    Returns:
        Coffee ID (UUID string) if coffee record was created, None if product
        is not coffee (is_coffee = False).
        
    Raises:
        ValueError: If required inputs are missing or invalid.
        DatabaseError: If RPC call fails.
        
    Example:
        >>> product = Product(
        ...     platform_product_id="prod_123",
        ...     name="Ethiopian Yirgacheffe",
        ...     handle="ethiopian-yirgacheffe",
        ...     description="A bright and fruity coffee",
        ...     variants=[],
        ...     images=[],
        ...     url="https://roaster.com/coffee/ethiopian"
        ... )
        >>> classification = {"is_coffee": True, "confidence": 0.95}
        >>> enrichments = {
        ...     "bean_species": "arabica",
        ...     "process": "washed",
        ...     "roast_level": "light"
        ... }
        >>> coffee_id = await create_coffee_record(
        ...     product=product,
        ...     roaster_id="550e8400-e29b-41d4-a716-446655440000",
        ...     classification=classification,
        ...     availability=None,
        ...     enrichments=enrichments
        ... )
        >>> print(coffee_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Input validation (AC: #9)
    if product is None:
        raise ValueError("product parameter cannot be None")
    
    if not roaster_id or not isinstance(roaster_id, str) or not roaster_id.strip():
        raise ValueError("roaster_id must be a non-empty string")
    
    if classification is None:
        raise ValueError("classification parameter cannot be None")
    
    if not isinstance(classification, dict):
        raise ValueError("classification must be a dictionary")
    
    if "is_coffee" not in classification:
        raise ValueError("classification must contain 'is_coffee' field")
    
    if not isinstance(classification["is_coffee"], bool):
        raise ValueError("classification['is_coffee'] must be a boolean")
    
    if enrichments is None:
        raise ValueError("enrichments parameter cannot be None (can be empty dict)")
    
    if not isinstance(enrichments, dict):
        raise ValueError("enrichments must be a dictionary")
    
    # Validate required product fields
    if not product.platform_product_id:
        raise ValueError("product.platform_product_id is required")
    
    if not product.name:
        raise ValueError("product.name is required")
    
    # Check classification - return None if not coffee (AC: #10)
    is_coffee = classification.get("is_coffee", True)  # Default to True if missing
    
    if not is_coffee:
        _logger.info(
            "Skipping non-coffee product",
            extra={
                "product_name": product.name,
                "platform_product_id": product.platform_product_id,
                "is_coffee": False
            }
        )
        return None
    
    # Log classification integration (AC: #2)
    _logger.info(
        "Classification integration",
        extra={
            "is_coffee": classification["is_coffee"],
            "product_name": product.name
        }
    )
    
    # Prepare coffee data dictionary with required fields (AC: #1)
    coffee_data = {
        "p_roaster_id": roaster_id,
        "p_platform_product_id": product.platform_product_id,
        "p_name": product.name,
        "p_slug": product.handle if product.handle else _generate_slug(product.name),
        "p_description_md": product.description or "",
        "p_direct_buy_url": product.url or "",
    }
    
    # Extract P0 fields from enrichments (AC: #4)
    # Bean species enum: arabica, robusta, liberica, excelsa
    bean_species = enrichments.get("bean_species") or enrichments.get("species")
    coffee_data["p_bean_species"] = _validate_enum_value(
        bean_species,
        ["arabica", "robusta", "liberica", "excelsa"],
        "bean_species"
    )
    
    # Process enum: washed, natural, honey, anaerobic, etc.
    process = enrichments.get("process") or enrichments.get("processing_method")
    coffee_data["p_process"] = _validate_enum_value(
        process,
        ["washed", "natural", "honey", "anaerobic", "semi-washed", "wet-hulled", "pulp-natural"],
        "process"
    )
    
    # Roast level enum: light, medium, medium-dark, dark
    roast_level = enrichments.get("roast_level") or enrichments.get("roast")
    coffee_data["p_roast_level"] = _validate_enum_value(
        roast_level,
        ["light", "medium", "medium-dark", "dark"],
        "roast_level"
    )
    
    # Raw process/roast fields
    coffee_data["p_process_raw"] = enrichments.get("process_raw") or process or ""
    coffee_data["p_roast_level_raw"] = enrichments.get("roast_level_raw") or roast_level or ""
    coffee_data["p_roast_style_raw"] = enrichments.get("roast_style_raw") or enrichments.get("roast_style") or ""
    
    # Map availability status to p_status (AC: #3)
    if availability is not None and isinstance(availability, dict):
        availability_status = availability.get("status")
        
        if availability_status == "not_found":
            p_status = "discontinued"
        elif availability_status in ("sold_out", "unavailable"):
            p_status = "active"  # Product exists but temporarily unavailable
        elif availability_status in ("available", "unknown"):
            p_status = "active"  # Default to active
        else:
            p_status = "active"  # Default to active for unknown statuses
        
        # Log availability mapping
        _logger.info(
            "Availability mapping",
            extra={
                "availability_status": availability_status,
                "mapped_status": p_status
            }
        )
    else:
        p_status = "active"  # Default if availability not provided
    
    coffee_data["p_status"] = p_status
    
    # Set p_is_coffee from classification (AC: #2)
    coffee_data["p_is_coffee"] = is_coffee
    
    # Extract optional fields from enrichments (AC: #4)
    # P1 fields
    tags = enrichments.get("tags") or enrichments.get("flavor_tags")
    if tags and isinstance(tags, list):
        coffee_data["p_tags"] = tags
    elif tags and isinstance(tags, str):
        # If tags is a string, split by comma
        coffee_data["p_tags"] = [tag.strip() for tag in tags.split(",") if tag.strip()]
    
    region = enrichments.get("region")
    if region:
        coffee_data["p_region"] = region
    
    country = enrichments.get("country")
    if country:
        coffee_data["p_country"] = country
    
    # P2 fields
    altitude = enrichments.get("altitude") or enrichments.get("elevation")
    if altitude is not None:
        try:
            coffee_data["p_altitude"] = int(altitude)
        except (ValueError, TypeError):
            _logger.warning(
                "Invalid altitude value",
                extra={"altitude": altitude, "product_name": product.name}
            )
    
    # Sensory parameters (0-10 scale)
    sensory_params = enrichments.get("sensory_params")
    if sensory_params and isinstance(sensory_params, dict):
        # Convert from 0.0-1.0 scale to 0-10 scale if needed
        for param in ["acidity", "body", "sweetness", "bitterness", "aftertaste", "clarity"]:
            value = sensory_params.get(param)
            if value is not None:
                try:
                    # If value is between 0 and 1, multiply by 10
                    float_val = float(value)
                    if 0.0 <= float_val <= 1.0:
                        float_val = float_val * 10.0
                    # Ensure it's in 0-10 range
                    float_val = max(0.0, min(10.0, float_val))
                    coffee_data[f"p_{param}"] = float_val
                except (ValueError, TypeError):
                    _logger.warning(
                        f"Invalid {param} value",
                        extra={"param": param, "value": value, "product_name": product.name}
                    )
    else:
        # Check for individual sensory parameter fields
        for param in ["acidity", "body", "sweetness", "bitterness", "aftertaste", "clarity"]:
            value = enrichments.get(param)
            if value is not None:
                try:
                    float_val = float(value)
                    if 0.0 <= float_val <= 1.0:
                        float_val = float_val * 10.0
                    float_val = max(0.0, min(10.0, float_val))
                    coffee_data[f"p_{param}"] = float_val
                except (ValueError, TypeError):
                    _logger.warning(
                        f"Invalid {param} value",
                        extra={"param": param, "value": value, "product_name": product.name}
                    )
    
    crop_year = enrichments.get("crop_year") or enrichments.get("harvest_year")
    if crop_year is not None:
        try:
            coffee_data["p_crop_year"] = int(crop_year)
        except (ValueError, TypeError):
            _logger.warning(
                "Invalid crop_year value",
                extra={"crop_year": crop_year, "product_name": product.name}
            )
    
    # Extract decaf flag (required field - database constraint)
    # Priority: 1) enrichments, 2) product name/description detection, 3) default False
    decaf = enrichments.get("decaf") or enrichments.get("is_decaf") or enrichments.get("decaffeinated")
    if decaf is None:
        # Try to detect from product name or description
        product_text = f"{product.name} {product.description or ''}"
        decaf = _detect_decaf_from_text(product_text)
    else:
        # Convert to boolean if not already
        if isinstance(decaf, str):
            decaf = decaf.lower() in ("true", "1", "yes", "decaf", "decaffeinated")
        else:
            decaf = bool(decaf)
    
    coffee_data["p_decaf"] = decaf
    
    # Set notes_raw to empty array if not provided (required by database constraint)
    # The database has a check constraint requiring notes_raw to be a JSON array
    if "p_notes_raw" not in coffee_data:
        coffee_data["p_notes_raw"] = []
    
    # Store raw product data as JSON (AC: #1)
    try:
        # Convert product dataclass to dict for JSON serialization
        product_dict = {
            "platform_product_id": product.platform_product_id,
            "name": product.name,
            "handle": product.handle,
            "description": product.description,
            "variants": product.variants,
            "images": product.images,
            "url": product.url,
        }
        coffee_data["p_source_raw"] = json.dumps(product_dict)
    except (TypeError, ValueError) as e:
        _logger.warning(
            "Failed to serialize product data to JSON",
            extra={"error": str(e), "product_name": product.name}
        )
        coffee_data["p_source_raw"] = None
    
    # Handle missing required fields gracefully (AC: #7)
    if not coffee_data.get("p_slug"):
        _logger.warning(
            "Missing slug, using empty string",
            extra={"product_name": product.name}
        )
        coffee_data["p_slug"] = ""
    
    # Call RPC function to upsert coffee record (AC: #5)
    try:
        coffee_id = upsert_coffee(coffee_data)
        
        if not coffee_id:
            raise ValueError("RPC call returned empty coffee_id")
        
        # Log RPC call (AC: #5)
        _logger.info(
            "Coffee record created",
            extra={
                "coffee_id": coffee_id,
                "product_name": product.name,
                "roaster_id": roaster_id,
                "platform_product_id": product.platform_product_id
            }
        )
    except Exception as e:
        # Log RPC call failure (AC: #7)
        _logger.error(
            "RPC call failed",
            extra={
                "product_name": product.name,
                "roaster_id": roaster_id,
                "platform_product_id": product.platform_product_id,
                "error": str(e)
            },
            exc_info=True
        )
        raise
    
    # Apply enrichments (AC: #6)
    # artifact_id can come from enrichments dict or be passed separately
    artifact_id = enrichments.get("artifact_id")
    
    if artifact_id:
        try:
            enrichment_result = await apply_enrichments(coffee_id, artifact_id)
            
            # Log enrichment application (AC: #6)
            _logger.info(
                "Enrichments applied",
                extra={
                    "coffee_id": coffee_id,
                    "artifact_id": artifact_id,
                    "enrichments_applied": enrichment_result.get("enrichments_applied", 0)
                }
            )
        except Exception as e:
            # Log enrichment application failure (AC: #7)
            _logger.warning(
                "Enrichment application failed (non-critical)",
                extra={
                    "coffee_id": coffee_id,
                    "artifact_id": artifact_id,
                    "error": str(e)
                },
                exc_info=True
            )
            # Continue processing - enrichments can be applied later
    else:
        _logger.warning(
            "Missing artifact_id, skipping enrichment application",
            extra={
                "coffee_id": coffee_id,
                "product_name": product.name
            }
        )
    
    # Log coffee creation results (AC: #8)
    _logger.info(
        "Coffee record creation completed",
        extra={
            "coffee_id": coffee_id,
            "product_name": product.name,
            "is_coffee": classification["is_coffee"],
            "status": p_status,
            "availability_status": availability.get("status") if availability else None,
            "roaster_id": roaster_id,
            "platform_product_id": product.platform_product_id
        }
    )
    
    return coffee_id


async def create_variant_records(
    coffee_id: str,
    variants: List[Dict],
    availability: Optional[Dict] = None,
) -> List[str]:
    """Create variant records from normalized variant data.
    
    This function processes each normalized variant from the variants list,
    prepares variant data dictionary with required and optional fields, maps
    availability to p_in_stock, validates platform_variant_id conflicts
    (application-level), calls rpc_upsert_variant(), and returns list of
    variant_ids.
    
    **Flow:**
    1. Validate inputs (coffee_id, variants)
    2. Handle empty variant list (return empty list)
    3. For each variant:
       a. Prepare variant data dictionary with required fields (p_coffee_id, p_sku, p_weight_g)
       b. Prepare variant data dictionary with optional fields
       c. Map availability to p_in_stock (if availability provided)
       d. Validate platform_variant_id conflicts (application-level)
       e. Call RPC function to upsert variant record
       f. Collect variant_id from response
    4. Return list of variant_ids
    5. Log variant creation summary
    
    Args:
        coffee_id: Coffee ID (UUID string) for variant association.
        variants: List of normalized variant dictionaries from Story 4.1.
            Each variant should have: weight_g (int), sku (str), and optionally:
            platform_variant_id, grind, pack_count, price, compare_at_price,
            in_stock, stock_qty, subscription_available, source_raw.
        availability: Optional availability verification result dictionary from
            Story 2.4 with "available" boolean field. If provided, overrides
            platform stock status for accuracy.
        
    Returns:
        List of variant_ids (UUID strings) for created/updated variants.
        Empty list if no variants provided or all variants skipped.
        
    Raises:
        ValueError: If required inputs are missing or invalid.
        
    Example:
        >>> variants = [
        ...     {
        ...         "weight_g": 250,
        ...         "sku": "ETH-WHOLE-250",
        ...         "platform_variant_id": "41710635548727",
        ...         "grind": "whole_bean",
        ...         "pack_count": 1,
        ...         "compare_at_price": 700.0,
        ...         "in_stock": True,
        ...         "source_raw": {"id": 41710635548727, "title": "250g / Whole Bean"}
        ...     }
        ... ]
        >>> availability = {"available": True, "status": "available", "confidence": 0.95}
        >>> variant_ids = await create_variant_records(
        ...     coffee_id="550e8400-e29b-41d4-a716-446655440000",
        ...     variants=variants,
        ...     availability=availability
        ... )
        >>> print(variant_ids)
        ["660e8400-e29b-41d4-a716-446655440001"]
    """
    # Input validation (AC: #2)
    if not coffee_id or not isinstance(coffee_id, str) or not coffee_id.strip():
        raise ValueError("coffee_id must be a non-empty string")
    
    if variants is None:
        raise ValueError("variants parameter cannot be None (can be empty list)")
    
    if not isinstance(variants, list):
        raise ValueError("variants must be a list")
    
    # Handle empty variant list (AC: #8)
    if len(variants) == 0:
        _logger.info(
            "No variants to create",
            extra={
                "coffee_id": coffee_id,
                "action": "no_variants",
                "message": "No variants to create"
            }
        )
        return []
    
    # Log availability mapping (AC: #3)
    if availability is not None:
        _logger.info(
            "Availability mapping",
            extra={
                "availability_status": availability.get("available") if availability else None,
                "variants_count": len(variants)
            }
        )
    
    # Track variant creation results
    variant_ids = []
    variants_created = 0
    variants_skipped = 0
    variants_failed = 0
    
    # Process each normalized variant (AC: #1)
    for variant in variants:
        if not isinstance(variant, dict):
            _logger.warning(
                "Invalid variant type, expected dict",
                extra={
                    "coffee_id": coffee_id,
                    "variant_type": type(variant).__name__
                }
            )
            variants_skipped += 1
            continue
        
        try:
            # Validate required fields (AC: #2, #6)
            weight_g = variant.get("weight_g")
            if weight_g is None:
                _logger.error(
                    "Missing required field: weight_g",
                    extra={
                        "coffee_id": coffee_id,
                        "variant": variant.get("platform_variant_id", "unknown")
                    }
                )
                variants_skipped += 1
                continue
            
            if not isinstance(weight_g, int) or weight_g <= 0:
                _logger.error(
                    "Invalid weight_g (must be integer > 0)",
                    extra={
                        "coffee_id": coffee_id,
                        "weight_g": weight_g,
                        "variant": variant.get("platform_variant_id", "unknown")
                    }
                )
                variants_skipped += 1
                continue
            
            sku = variant.get("sku")
            if sku is None:
                _logger.warning(
                    "Missing sku, using empty string",
                    extra={
                        "coffee_id": coffee_id,
                        "variant": variant.get("platform_variant_id", "unknown")
                    }
                )
                sku = ""
            
            if not isinstance(sku, str):
                _logger.warning(
                    "Invalid sku type, converting to string",
                    extra={
                        "coffee_id": coffee_id,
                        "sku": sku,
                        "variant": variant.get("platform_variant_id", "unknown")
                    }
                )
                sku = str(sku)
            
            # Prepare variant data dictionary with required fields (AC: #1)
            variant_data = {
                "p_coffee_id": coffee_id,
                "p_sku": sku,
                "p_weight_g": weight_g,
            }
            
            # Prepare variant data dictionary with optional fields (AC: #1)
            platform_variant_id = variant.get("platform_variant_id")
            if platform_variant_id is not None:
                variant_data["p_platform_variant_id"] = str(platform_variant_id)
            
            grind = variant.get("grind")
            if grind is not None:
                # Validate grind enum value (AC: #6)
                valid_grinds = ["whole_bean", "coarse", "medium", "fine", "espresso", "whole"]
                validated_grind = _validate_enum_value(grind, valid_grinds, "grind")
                if validated_grind:
                    variant_data["p_grind"] = validated_grind
            
            pack_count = variant.get("pack_count")
            if pack_count is not None:
                try:
                    variant_data["p_pack_count"] = int(pack_count)
                except (ValueError, TypeError):
                    _logger.warning(
                        "Invalid pack_count, using default 1",
                        extra={
                            "coffee_id": coffee_id,
                            "pack_count": pack_count,
                            "variant": variant.get("platform_variant_id", "unknown")
                        }
                    )
                    variant_data["p_pack_count"] = 1
            else:
                variant_data["p_pack_count"] = 1  # Default to 1 if missing
            
            compare_at_price = variant.get("compare_at_price")
            if compare_at_price is not None:
                try:
                    variant_data["p_compare_at_price"] = float(compare_at_price)
                except (ValueError, TypeError):
                    _logger.warning(
                        "Invalid compare_at_price, skipping",
                        extra={
                            "coffee_id": coffee_id,
                            "compare_at_price": compare_at_price,
                            "variant": variant.get("platform_variant_id", "unknown")
                        }
                    )
            
            variant_data["p_currency"] = variant.get("currency", "INR")  # Default to INR
            
            stock_qty = variant.get("stock_qty")
            if stock_qty is not None:
                try:
                    variant_data["p_stock_qty"] = int(stock_qty)
                except (ValueError, TypeError):
                    _logger.warning(
                        "Invalid stock_qty, skipping",
                        extra={
                            "coffee_id": coffee_id,
                            "stock_qty": stock_qty,
                            "variant": variant.get("platform_variant_id", "unknown")
                        }
                    )
            
            subscription_available = variant.get("subscription_available")
            if subscription_available is not None:
                variant_data["p_subscription_available"] = bool(subscription_available)
            
            source_raw = variant.get("source_raw")
            if source_raw is not None:
                try:
                    variant_data["p_source_raw"] = json.dumps(source_raw) if isinstance(source_raw, dict) else str(source_raw)
                except (TypeError, ValueError) as e:
                    _logger.warning(
                        "Failed to serialize source_raw to JSON",
                        extra={
                            "coffee_id": coffee_id,
                            "error": str(e),
                            "variant": variant.get("platform_variant_id", "unknown")
                        }
                    )
            
            # Map availability to p_in_stock (AC: #3)
            if availability is not None and isinstance(availability, dict):
                # Availability verification result overrides platform stock status
                available = availability.get("available")
                if isinstance(available, bool):
                    variant_data["p_in_stock"] = available
                else:
                    # Fallback to platform stock status if availability.available is not boolean
                    variant_data["p_in_stock"] = variant.get("in_stock", False)
            else:
                # Use platform stock status if availability not provided
                variant_data["p_in_stock"] = variant.get("in_stock", False)
            
            # Application-level conflict validation (AC: #4)
            if platform_variant_id is not None:
                try:
                    client = get_client()
                    weight_g = variant_data.get("p_weight_g")
                    pack_count = variant_data.get("p_pack_count", 1)
                    grind = variant_data.get("p_grind")
                    
                    # Edge Case 2: NULL Transition Detection
                    # Check if variant exists without platform_variant_id (by matching attributes)
                    # This detects if we're trying to attach platform_variant_id to existing NULL variant
                    existing_variant_query = client.table("variants").select("id, platform_variant_id").eq(
                        "coffee_id", coffee_id
                    ).eq("weight_g", weight_g).eq("pack_count", pack_count)
                    
                    if grind is not None:
                        existing_variant_query = existing_variant_query.eq("grind", grind)
                    else:
                        existing_variant_query = existing_variant_query.is_("grind", "null")
                    
                    existing_variant_result = existing_variant_query.execute()
                    is_null_transition = False
                    
                    if existing_variant_result.data and len(existing_variant_result.data) > 0:
                        existing_variant = existing_variant_result.data[0]
                        if existing_variant.get("platform_variant_id") is None:
                            # Variant exists without platform_variant_id - this is NULL transition
                            is_null_transition = True
                    
                    # Edge Case 1: Platform Variant ID Conflicts (Different Coffee)
                    # Query variants table to check for conflicts
                    conflict_result = client.table("variants").select("coffee_id").eq(
                        "platform_variant_id", str(platform_variant_id)
                    ).neq("coffee_id", coffee_id).execute()
                    
                    if conflict_result.data and len(conflict_result.data) > 0:
                        existing_coffee_id = conflict_result.data[0].get("coffee_id")
                        
                        if is_null_transition:
                            # Edge Case 2: NULL Transition with Conflict
                            # Log WARNING, keep platform_variant_id as NULL (don't attach)
                            _logger.warning(
                                "Platform variant ID conflict detected during NULL transition - keeping NULL",
                                extra={
                                    "platform_variant_id": platform_variant_id,
                                    "existing_coffee_id": existing_coffee_id,
                                    "attempted_coffee_id": coffee_id,
                                    "weight_g": weight_g,
                                    "pack_count": pack_count,
                                    "grind": grind,
                                    "action": "kept_null"
                                }
                            )
                            # Remove platform_variant_id from variant_data to keep it NULL
                            variant_data.pop("p_platform_variant_id", None)
                        else:
                            # Edge Case 1: New variant with conflicting platform_variant_id
                            # Log ERROR, skip variant creation
                            _logger.error(
                                "Platform variant ID conflict detected",
                                extra={
                                    "platform_variant_id": platform_variant_id,
                                    "existing_coffee_id": existing_coffee_id,
                                    "attempted_coffee_id": coffee_id,
                                    "action": "skipped"
                                }
                            )
                            variants_skipped += 1
                            continue
                    elif is_null_transition:
                        # NULL transition with no conflict - proceed with RPC call
                        # RPC will handle the attachment automatically
                        _logger.info(
                            "NULL transition detected - attaching platform_variant_id to existing variant",
                            extra={
                                "coffee_id": coffee_id,
                                "platform_variant_id": platform_variant_id,
                                "weight_g": weight_g,
                                "pack_count": pack_count,
                                "grind": grind
                            }
                        )
                except Exception as e:
                    _logger.warning(
                        "Failed to validate platform_variant_id conflict (continuing)",
                        extra={
                            "coffee_id": coffee_id,
                            "platform_variant_id": platform_variant_id,
                            "error": str(e)
                        }
                    )
                    # Continue with RPC call if conflict validation fails
            
            # Call RPC function to upsert variant record (AC: #5)
            try:
                variant_id = upsert_variant(variant_data)
                
                if not variant_id or not isinstance(variant_id, str) or not variant_id.strip():
                    raise ValueError("RPC call returned empty or invalid variant_id")
                
                variant_ids.append(variant_id)
                variants_created += 1
                
                # Log RPC call (AC: #5)
                _logger.info(
                    "Variant record created",
                    extra={
                        "variant_id": variant_id,
                        "coffee_id": coffee_id,
                        "platform_variant_id": variant.get("platform_variant_id"),
                        "weight_g": variant.get("weight_g")
                    }
                )
            except Exception as e:
                # Handle RPC call failure (AC: #5, #6)
                variants_failed += 1
                _logger.error(
                    "RPC call failed for variant",
                    extra={
                        "coffee_id": coffee_id,
                        "platform_variant_id": variant.get("platform_variant_id"),
                        "weight_g": variant.get("weight_g"),
                        "error": str(e)
                    },
                    exc_info=True
                )
                # Continue with next variant (doesn't stop processing)
        
        except Exception as e:
            # Handle unexpected errors (AC: #6)
            variants_failed += 1
            _logger.error(
                "Unexpected error processing variant",
                extra={
                    "coffee_id": coffee_id,
                    "variant": variant.get("platform_variant_id", "unknown"),
                    "error": str(e)
                },
                exc_info=True
            )
            # Continue with next variant (doesn't stop processing)
    
    # Log variant creation summary (AC: #7)
    _logger.info(
        "Variant record creation completed",
        extra={
            "coffee_id": coffee_id,
            "variants_created": variants_created,
            "variants_skipped": variants_skipped,
            "variants_failed": variants_failed,
            "availability_applied": availability is not None,
            "total_variants": len(variants)
        }
    )
    
    return variant_ids


async def store_price_history(
    variant_id: str,
    price: float,
    currency: str,
    compare_at_price: Optional[float] = None,
) -> str:
    """Store price history for a variant.
    
    This function prepares price data dictionary with required and optional
    fields, calls rpc_insert_price() via insert_price() wrapper, validates
    the response, and returns the price_id. The database automatically
    updates variants.price_current via trigger/view when prices are inserted.
    
    **Flow:**
    1. Validate inputs (variant_id, price, currency, compare_at_price)
    2. Prepare price data dictionary with required fields (p_variant_id, p_price, p_currency)
    3. Prepare price data dictionary with optional fields (p_compare_at_price, p_recorded_at)
    4. Convert price and compare_at_price to Decimal for precision
    5. Call RPC function via insert_price() wrapper
    6. Validate price_id from response
    7. Optionally verify price_current update in variants table
    8. Return price_id
    
    Args:
        variant_id: Variant ID (UUID string) for price association.
        price: Price value (numeric, must be > 0).
        currency: Currency code (e.g., "INR"). Defaults to "INR" if not provided.
        compare_at_price: Optional compare-at price (numeric, must be > 0 if provided).
            Can be None.
        
    Returns:
        The price_id (UUID string) for the newly created price record.
        
    Raises:
        ValueError: If required inputs are missing or invalid.
        DatabaseError: If the RPC call fails or returns an invalid response.
        
    Example:
        >>> price_id = await store_price_history(
        ...     variant_id="550e8400-e29b-41d4-a716-446655440000",
        ...     price=450.00,
        ...     currency="INR",
        ...     compare_at_price=500.00
        ... )
        >>> print(price_id)
        "660e8400-e29b-41d4-a716-446655440001"
    """
    # Input validation (AC: #3)
    if not variant_id or not isinstance(variant_id, str) or not variant_id.strip():
        _logger.error(
            "Missing or invalid variant_id",
            extra={"variant_id": variant_id}
        )
        raise ValueError("variant_id must be a non-empty string")
    
    if price is None:
        _logger.error(
            "Missing price",
            extra={"variant_id": variant_id}
        )
        raise ValueError("price is required and cannot be None")
    
    try:
        price_decimal = Decimal(str(price))
        if price_decimal <= 0:
            _logger.error(
                "Invalid price (must be > 0)",
                extra={"variant_id": variant_id, "price": price}
            )
            raise ValueError("price must be numeric and > 0")
    except (ValueError, TypeError) as e:
        _logger.error(
            "Invalid price (not numeric)",
            extra={"variant_id": variant_id, "price": price, "error": str(e)}
        )
        raise ValueError("price must be numeric and > 0") from e
    
    if not currency or not isinstance(currency, str) or not currency.strip():
        _logger.warning(
            "Missing or invalid currency, defaulting to INR",
            extra={"variant_id": variant_id, "currency": currency}
        )
        currency = "INR"
    
    if compare_at_price is not None:
        try:
            compare_at_price_decimal = Decimal(str(compare_at_price))
            if compare_at_price_decimal <= 0:
                _logger.warning(
                    "Invalid compare_at_price (must be > 0), setting to None",
                    extra={"variant_id": variant_id, "compare_at_price": compare_at_price}
                )
                compare_at_price = None
            else:
                compare_at_price = float(compare_at_price_decimal)
        except (ValueError, TypeError) as e:
            _logger.warning(
                "Invalid compare_at_price (not numeric), setting to None",
                extra={"variant_id": variant_id, "compare_at_price": compare_at_price, "error": str(e)}
            )
            compare_at_price = None
    
    # Prepare price data dictionary with required fields (AC: #1)
    price_data = {
        "p_variant_id": variant_id,
        "p_price": float(price_decimal),
        "p_currency": currency,
    }
    
    # Prepare price data dictionary with optional fields (AC: #1)
    if compare_at_price is not None:
        price_data["p_compare_at_price"] = compare_at_price
    
    # Note: p_recorded_at defaults to NOW() in database, so we don't set it
    # If needed in future, we can add: price_data["p_recorded_at"] = timestamp
    
    # Call RPC function via insert_price() wrapper (AC: #2)
    try:
        price_id = insert_price(price_data)
        
        if not price_id or not isinstance(price_id, str) or not price_id.strip():
            _logger.error(
                "RPC call returned empty or invalid price_id",
                extra={
                    "variant_id": variant_id,
                    "price": price,
                    "currency": currency,
                    "price_id": price_id
                }
            )
            raise ValueError("RPC call returned empty or invalid price_id")
        
        # Log RPC call (AC: #2, #7)
        _logger.info(
            "Price history stored",
            extra={
                "variant_id": variant_id,
                "price": price,
                "currency": currency,
                "compare_at_price": compare_at_price,
                "price_id": price_id
            }
        )
        
        # Optional verification: Check price_current update (AC: #4)
        try:
            client = get_client()
            variant_result = client.table("variants").select("price_current").eq(
                "id", variant_id
            ).execute()
            
            if variant_result.data and len(variant_result.data) > 0:
                price_current = variant_result.data[0].get("price_current")
                _logger.info(
                    "Price current update verified",
                    extra={
                        "variant_id": variant_id,
                        "price_current": price_current,
                        "new_price": price
                    }
                )
        except Exception as e:
            # Verification is optional, log warning but don't fail
            _logger.warning(
                "Failed to verify price_current update (optional check)",
                extra={
                    "variant_id": variant_id,
                    "error": str(e)
                }
            )
        
        return price_id
        
    except ValueError:
        # Re-raise validation errors as-is
        raise
    except Exception as e:
        # Handle RPC call failure (AC: #2, #5)
        error_msg = (
            f"Failed to store price history for variant_id={variant_id}, "
            f"price={price}: {str(e)}"
        )
        _logger.error(
            error_msg,
            extra={
                "variant_id": variant_id,
                "price": price,
                "currency": currency,
                "error": str(e)
            },
            exc_info=True
        )
        from src.utils.errors import DatabaseError
        raise DatabaseError(error_msg) from e


async def create_variant_records_with_prices(
    coffee_id: str,
    variants: List[Dict],
    availability: Optional[Dict] = None,
) -> List[str]:
    """Create variant records and store price history for each variant.
    
    This is a convenience wrapper that combines `create_variant_records()` and
    `store_price_history()` to complete the variant creation workflow with
    price history storage (Story 4.4 integration with Story 4.3).
    
    **Flow:**
    1. Call `create_variant_records()` to create variant records
    2. For each variant_id returned:
       - Extract price from normalized variant data
       - Extract compare_at_price from normalized variant data (if available)
       - Extract currency from normalized variant data (defaults to "INR")
       - Call `store_price_history()` to store price history
    3. Handle errors gracefully (log error, continue with next variant)
    4. Log integration summary
    
    Args:
        coffee_id: Coffee ID (UUID string) for variant association.
        variants: List of normalized variant dictionaries from Story 4.1.
            Each variant should have: weight_g (int), sku (str), price (float),
            and optionally: compare_at_price, currency, in_stock, etc.
        availability: Optional availability verification result dictionary from
            Story 2.4 with "available" boolean field.
        
    Returns:
        List of variant_ids (UUID strings) for created/updated variants.
        Empty list if no variants provided or all variants skipped.
        
    Raises:
        ValueError: If required inputs are missing or invalid.
        
    Example:
        >>> variants = [
        ...     {
        ...         "weight_g": 250,
        ...         "sku": "ETH-WHOLE-250",
        ...         "price": 450.00,
        ...         "compare_at_price": 500.00,
        ...         "currency": "INR"
        ...     }
        ... ]
        >>> variant_ids = await create_variant_records_with_prices(
        ...     coffee_id="550e8400-e29b-41d4-a716-446655440000",
        ...     variants=variants
        ... )
        >>> print(variant_ids)
        ["660e8400-e29b-41d4-a716-446655440001"]
    """
    # Create variant records first (AC: #8)
    variant_ids = await create_variant_records(
        coffee_id=coffee_id,
        variants=variants,
        availability=availability
    )
    
    if not variant_ids:
        # No variants created, nothing to do
        return []
    
    # Store price history for each variant (AC: #8)
    prices_stored = 0
    prices_failed = 0
    variants_with_prices = 0
    
    # Create mapping of variant_id to variant data
    # We need to match variant_ids with their original variant data
    # Since create_variant_records processes variants in order and returns variant_ids in order,
    # we can match by index
    for idx, variant_id in enumerate(variant_ids):
        if idx < len(variants):
            variant = variants[idx]
            
            # Extract price from normalized variant data (AC: #8)
            price = variant.get("price")
            if price is None:
                _logger.warning(
                    "Missing price in variant data, skipping price history storage",
                    extra={
                        "coffee_id": coffee_id,
                        "variant_id": variant_id,
                        "variant": variant.get("platform_variant_id", "unknown")
                    }
                )
                continue
            
            # Extract compare_at_price from normalized variant data (if available) (AC: #8)
            compare_at_price = variant.get("compare_at_price")
            
            # Extract currency from normalized variant data (defaults to "INR") (AC: #8)
            currency = variant.get("currency", "INR")
            
            # Call store_price_history() (AC: #8)
            try:
                await store_price_history(
                    variant_id=variant_id,
                    price=price,
                    currency=currency,
                    compare_at_price=compare_at_price
                )
                prices_stored += 1
                variants_with_prices += 1
            except Exception as e:
                # Handle errors gracefully (log error, continue with next variant) (AC: #8)
                prices_failed += 1
                _logger.error(
                    "Failed to store price history for variant",
                    extra={
                        "coffee_id": coffee_id,
                        "variant_id": variant_id,
                        "price": price,
                        "currency": currency,
                        "error": str(e)
                    },
                    exc_info=True
                )
                # Continue with next variant (doesn't stop processing)
    
    # Log integration summary (AC: #8)
    _logger.info(
        "Variant creation with price history completed",
        extra={
            "coffee_id": coffee_id,
            "variants_with_prices": variants_with_prices,
            "prices_stored": prices_stored,
            "prices_failed": prices_failed,
            "total_variants": len(variant_ids)
        }
    )
    
    return variant_ids


async def associate_images(
    coffee_id: str,
    images: List[str],
    run_type: str,
) -> List[str]:
    """Associate images with a coffee record.
    
    This function processes each image URL from product data, checks for existing
    ImageKit CDN URLs in the database, optionally uploads to ImageKit CDN if needed,
    prepares image data dictionary, and calls RPC function to store image records.
    
    **Flow:**
    1. Validate inputs (coffee_id, images, run_type)
    2. Check run_type - if "price_cadence", skip processing entirely (return empty list)
    3. Handle empty image list (return empty list, log info)
    4. For each image URL:
       a. Validate image URL (string, not empty)
       b. Check database for existing imagekit_url (deduplication)
       c. Upload to ImageKit CDN if needed (optional, Epic 7)
       d. Prepare image data dictionary (required and optional fields)
       e. Mark first image as primary (p_is_primary - note: not supported by RPC, tracked for logging)
       f. Set sort order based on image index
       g. Call RPC function to upsert image record
       h. Collect image_id from response
    5. Return list of image_ids
    6. Log image association summary
    
    Args:
        coffee_id: Coffee ID (UUID string) for image association.
        images: List of image URLs (strings) from product data.
            Can be empty list, but not None.
        run_type: Run type string ("price_cadence" or "full_cadence").
            If "price_cadence", skips processing entirely.
        
    Returns:
        List of image_ids (UUID strings) for created/updated images.
        Empty list if run_type is "price_cadence" or no images provided.
        
    Raises:
        ValueError: If required inputs are missing or invalid.
        
    Example:
        >>> images = [
        ...     "https://roaster.com/images/coffee1.jpg",
        ...     "https://roaster.com/images/coffee2.jpg"
        ... ]
        >>> image_ids = await associate_images(
        ...     coffee_id="550e8400-e29b-41d4-a716-446655440000",
        ...     images=images,
        ...     run_type="full_cadence"
        ... )
        >>> print(image_ids)
        ["660e8400-e29b-41d4-a716-446655440001", "660e8400-e29b-41d4-a716-446655440002"]
    """
    # Input validation (AC: #2, #3)
    if not coffee_id or not isinstance(coffee_id, str) or not coffee_id.strip():
        _logger.error(
            "Missing or invalid coffee_id",
            extra={"coffee_id": coffee_id}
        )
        raise ValueError("coffee_id must be a non-empty string")
    
    if images is None:
        _logger.error(
            "Missing images parameter",
            extra={"coffee_id": coffee_id}
        )
        raise ValueError("images parameter cannot be None (can be empty list)")
    
    if not isinstance(images, list):
        _logger.error(
            "Invalid images type, expected list",
            extra={"coffee_id": coffee_id, "images_type": type(images).__name__}
        )
        raise ValueError("images must be a list")
    
    if run_type is None:
        _logger.error(
            "Missing run_type parameter",
            extra={"coffee_id": coffee_id}
        )
        raise ValueError("run_type parameter cannot be None")
    
    if not isinstance(run_type, str) or not run_type.strip():
        _logger.error(
            "Invalid run_type parameter",
            extra={"coffee_id": coffee_id, "run_type": run_type}
        )
        raise ValueError("run_type must be a non-empty string")
    
    # Guard: Skip processing for price_cadence runs (AC: #2)
    # This guard provides defense-in-depth: even if associate_images() is called
    # during a price cadence run (shouldn't happen due to orchestrator guard),
    # this function will return immediately without making ImageKit API calls
    # or database queries for image deduplication.
    # See Story 7.2: Price-Only Runs Skip Image Processing (AC: #2)
    if run_type == "price_cadence":
        _logger.info(
            "Skipping image processing for price-only run",
            extra={
                "coffee_id": coffee_id,
                "run_type": "price_cadence",
                "action": "skipped",
                "message": "Skipping image processing for price-only run"
            }
        )
        return []
    
    # Log run type check (AC: #2)
    _logger.info(
        "Run type check",
        extra={
            "run_type": run_type,
            "coffee_id": coffee_id
        }
    )
    
    # Handle empty image list (AC: #3)
    if len(images) == 0:
        _logger.info(
            "No images to associate",
            extra={
                "coffee_id": coffee_id,
                "action": "no_images",
                "message": "No images to associate"
            }
        )
        return []
    
    # Track image association results
    image_ids = []
    images_associated = 0
    images_skipped = 0
    images_failed = 0
    imagekit_uploads = 0
    
    # Try to import ImageKit client (optional, Epic 7 Story 7.1)
    imagekit_client = None
    try:
        from src.imagekit.imagekit_client import ImageKitClient
        imagekit_client = ImageKitClient()
    except (ImportError, AttributeError, Exception) as e:
        _logger.warning(
            "ImageKit client not available, using fallback logic",
            extra={
                "coffee_id": coffee_id,
                "error": str(e) if e else "ImportError"
            }
        )
        # Continue without ImageKit - will use original URLs only
    
    # Use ImageKitClient.process_images_for_coffee() if available (Epic 7 Story 7.1)
    if imagekit_client:
        try:
            # Process images using ImageKit client (handles deduplication, upload, RPC calls)
            image_ids = await imagekit_client.process_images_for_coffee(
                coffee_id=coffee_id,
                image_urls=images,
                run_type=run_type
            )
            
            # Count successful associations
            images_associated = len(image_ids)
            
            # Log summary
            _logger.info(
                "Image association completed via ImageKit client",
                extra={
                    "coffee_id": coffee_id,
                    "images_associated": images_associated,
                    "total_images": len(images)
                }
            )
            
            return image_ids
            
        except Exception as e:
            _logger.error(
                "ImageKit client processing failed, falling back to manual processing",
                extra={
                    "coffee_id": coffee_id,
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                exc_info=True
            )
            # Fall through to manual processing as fallback
    
    # Fallback: Manual processing (when ImageKit client not available or failed)
    # Process each image URL (AC: #1, #3, #4, #5, #6, #7)
    for idx, image_url in enumerate(images):
        # Validate image URL (AC: #3)
        if not isinstance(image_url, str) or not image_url.strip():
            _logger.warning(
                "Invalid image URL, skipping",
                extra={
                    "coffee_id": coffee_id,
                    "image_url": image_url,
                    "image_index": idx
                }
            )
            images_skipped += 1
            continue
        
        image_url = image_url.strip()
        
        try:
            # Check database for existing imagekit_url (AC: #4)
            imagekit_url = None
            try:
                client = get_client()
                result = client.table("coffee_images").select("imagekit_url").eq(
                    "coffee_id", coffee_id
                ).eq("url", image_url).limit(1).execute()
                
                if result.data and len(result.data) > 0:
                    imagekit_url = result.data[0].get("imagekit_url")
                    if imagekit_url:
                        _logger.info(
                            "Found existing ImageKit URL, reusing",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url": imagekit_url,
                                "imagekit_url_exists": True
                            }
                        )
                
                # Log deduplication check (AC: #4)
                _logger.debug(
                    "Deduplication check",
                    extra={
                        "coffee_id": coffee_id,
                        "url": image_url,
                        "imagekit_url_exists": imagekit_url is not None
                    }
                )
            except Exception as e:
                _logger.warning(
                    "Failed to check for existing ImageKit URL, proceeding with upload",
                    extra={
                        "coffee_id": coffee_id,
                        "url": image_url,
                        "error": str(e)
                    }
                )
                # Continue - will try to upload if ImageKit client available
            
            # Upload to ImageKit CDN if needed (AC: #5)
            if imagekit_url is None and imagekit_client is not None:
                try:
                    uploaded_url = await imagekit_client.upload_image_from_url(image_url)
                    if uploaded_url:
                        imagekit_url = uploaded_url
                        imagekit_uploads += 1
                        _logger.info(
                            "ImageKit upload successful",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url": imagekit_url,
                                "upload_success": True
                            }
                        )
                    else:
                        _logger.warning(
                            "ImageKit upload failed, using original URL",
                            extra={
                                "coffee_id": coffee_id,
                                "url": image_url,
                                "imagekit_url": None,
                                "upload_success": False
                            }
                        )
                except Exception as e:
                    _logger.warning(
                        "ImageKit upload error, using original URL",
                        extra={
                            "coffee_id": coffee_id,
                            "url": image_url,
                            "error": str(e),
                            "upload_success": False
                        }
                    )
                    # Continue with original URL only
            elif imagekit_url is None and imagekit_client is None:
                # ImageKit client not available - log warning, continue with original URL
                _logger.debug(
                    "ImageKit client not available, using original URL only",
                    extra={
                        "coffee_id": coffee_id,
                        "url": image_url
                    }
                )
            
            # Prepare image data dictionary (AC: #6, #7)
            # Required fields
            image_data = {
                "p_coffee_id": coffee_id,
                "p_url": image_url,
            }
            
            # Optional fields
            if imagekit_url:
                image_data["p_imagekit_url"] = imagekit_url
            
            # Note: p_alt is not available from product data, use empty string
            image_data["p_alt"] = ""  # RPC uses p_alt, not p_alt_text
            
            # Sort order based on image index (AC: #7)
            image_data["p_sort_order"] = idx
            
            # Note: p_is_primary is not supported by RPC function (per rpc-misalignments-report.md)
            # We track it internally for logging purposes only
            is_primary = (idx == 0)
            
            # Log primary image marking (AC: #7)
            if is_primary:
                _logger.info(
                    "Marking first image as primary",
                    extra={
                        "coffee_id": coffee_id,
                        "primary_image_url": image_url,
                        "total_images": len(images)
                    }
                )
            
            # Call RPC function to upsert image record (AC: #6)
            try:
                image_id = upsert_coffee_image(image_data)
                
                if not image_id or not isinstance(image_id, str) or not image_id.strip():
                    raise ValueError("RPC call returned empty or invalid image_id")
                
                image_ids.append(image_id)
                images_associated += 1
                
                # Log RPC call (AC: #6)
                _logger.info(
                    "Image record created",
                    extra={
                        "image_id": image_id,
                        "coffee_id": coffee_id,
                        "url": image_url,
                        "imagekit_url": imagekit_url,
                        "is_primary": is_primary,
                        "sort_order": idx
                    }
                )
            except Exception as e:
                # Handle RPC call failure (AC: #6, #8)
                images_failed += 1
                _logger.error(
                    "RPC call failed for image",
                    extra={
                        "coffee_id": coffee_id,
                        "url": image_url,
                        "error": str(e)
                    },
                    exc_info=True
                )
                # Continue with next image (doesn't stop processing)
        
        except Exception as e:
            # Handle unexpected errors (AC: #8)
            images_failed += 1
            _logger.error(
                "Unexpected error processing image",
                extra={
                    "coffee_id": coffee_id,
                    "url": image_url,
                    "image_index": idx,
                    "error": str(e)
                },
                exc_info=True
            )
            # Continue with next image (doesn't stop processing)
    
    # Log image association summary (AC: #9)
    _logger.info(
        "Image association completed",
        extra={
            "coffee_id": coffee_id,
            "images_associated": images_associated,
            "images_skipped": images_skipped,
            "images_failed": images_failed,
            "imagekit_uploads": imagekit_uploads,
            "total_images": len(images)
        }
    )
    
    return image_ids


async def associate_flavor_notes(
    coffee_id: str,
    flavor_notes: List[str],
) -> List[str]:
    """Associate flavor notes with a coffee record.
    
    This function processes each flavor note from P1 enrichments, normalizes
    flavor note names, ensures flavor notes exist in the database, and associates
    them with the coffee record.
    
    **Flow:**
    1. Validate inputs (coffee_id, flavor_notes)
    2. Handle empty flavor notes list (return empty list, log info)
    3. For each flavor note:
       a. Normalize flavor note name (lowercase, trim whitespace)
       b. Ensure flavor note exists (call rpc_upsert_flavor_note)
       c. Associate flavor note with coffee (call rpc_upsert_coffee_flavor_note)
       d. If RPC succeeds, add flavor_note_id to results list
    4. Return list of flavor_note_ids (coffee_flavor_notes has no 'id' column)
    5. Log flavor note association summary
    
    Args:
        coffee_id: Coffee ID (UUID string) for flavor note association.
        flavor_notes: List of flavor note names (strings) from P1 enrichments.
            Can be empty list, but not None.
        
    Returns:
        List of flavor_note_ids (UUID strings) for successfully associated flavor notes.
        Empty list if no flavor notes provided or all flavor notes skipped.
        Note: coffee_flavor_notes table has no 'id' column, so we return flavor_note_ids.
        
    Raises:
        ValueError: If required inputs are missing or invalid.
        
    Example:
        >>> flavor_notes = ["Chocolate", "Nutty", "Caramel"]
        >>> flavor_note_ids = await associate_flavor_notes(
        ...     coffee_id="550e8400-e29b-41d4-a716-446655440000",
        ...     flavor_notes=flavor_notes
        ... )
        >>> print(flavor_note_ids)
        ["660e8400-e29b-41d4-a716-446655440001", "660e8400-e29b-41d4-a716-446655440002", ...]
    """
    # Input validation (AC: #2)
    if not coffee_id or not isinstance(coffee_id, str) or not coffee_id.strip():
        _logger.error(
            "Missing or invalid coffee_id",
            extra={"coffee_id": coffee_id}
        )
        raise ValueError("coffee_id must be a non-empty string")
    
    if flavor_notes is None:
        _logger.error(
            "Missing flavor_notes parameter",
            extra={"coffee_id": coffee_id}
        )
        raise ValueError("flavor_notes parameter cannot be None (can be empty list)")
    
    if not isinstance(flavor_notes, list):
        _logger.error(
            "Invalid flavor_notes type, expected list",
            extra={"coffee_id": coffee_id, "flavor_notes_type": type(flavor_notes).__name__}
        )
        raise ValueError("flavor_notes must be a list")
    
    # Handle empty flavor notes list (AC: #2, #6)
    if len(flavor_notes) == 0:
        _logger.info(
            "No flavor notes to associate",
            extra={
                "coffee_id": coffee_id,
                "action": "no_flavor_notes",
                "message": "No flavor notes to associate"
            }
        )
        return []
    
    # Track flavor note association results
    # Note: coffee_flavor_notes table has no 'id' column, so we return flavor_note_ids
    associated_flavor_note_ids = []
    flavor_notes_associated = 0
    flavor_notes_skipped = 0
    flavor_notes_failed = 0
    
    # Process each flavor note (AC: #1)
    for flavor_note in flavor_notes:
        # Validate each flavor note (AC: #2)
        if not isinstance(flavor_note, str) or not flavor_note.strip():
            _logger.warning(
                "Invalid flavor note, skipping",
                extra={
                    "coffee_id": coffee_id,
                    "flavor_note": flavor_note,
                    "flavor_note_type": type(flavor_note).__name__ if flavor_note is not None else "None"
                }
            )
            flavor_notes_skipped += 1
            continue
        
        original_name = flavor_note.strip()
        
        try:
            # Normalize flavor note name (AC: #3)
            normalized_name = original_name.lower().strip()
            
            # Log normalization (AC: #3)
            _logger.debug(
                "Flavor note normalization",
                extra={
                    "coffee_id": coffee_id,
                    "original": original_name,
                    "normalized": normalized_name
                }
            )
            
            # Ensure flavor note exists (AC: #4)
            try:
                flavor_note_id = rpc_upsert_flavor_note(
                    key=normalized_name,
                    label=original_name,
                    group_key=None
                )
                
                if not flavor_note_id or not isinstance(flavor_note_id, str) or not flavor_note_id.strip():
                    _logger.error(
                        "RPC call returned empty or invalid flavor_note_id",
                        extra={
                            "coffee_id": coffee_id,
                            "flavor_note": original_name,
                            "normalized_name": normalized_name,
                            "flavor_note_id": flavor_note_id
                        }
                    )
                    raise ValueError("RPC call returned empty or invalid flavor_note_id")
                
                # Log flavor note creation/lookup (AC: #4)
                _logger.debug(
                    "Flavor note ensured",
                    extra={
                        "coffee_id": coffee_id,
                        "flavor_note_key": normalized_name,
                        "flavor_note_id": flavor_note_id,
                        "action": "created_or_found"
                    }
                )
            except Exception as e:
                # Handle RPC call failure for flavor note creation (AC: #4, #6)
                flavor_notes_failed += 1
                _logger.error(
                    "RPC call failed for flavor note creation",
                    extra={
                        "coffee_id": coffee_id,
                        "flavor_note": original_name,
                        "normalized_name": normalized_name,
                        "error": str(e)
                    },
                    exc_info=True
                )
                # Continue with next flavor note (doesn't stop processing)
                continue
            
            # Associate flavor note with coffee (AC: #5)
            try:
                success = rpc_upsert_coffee_flavor_note(
                    coffee_id=coffee_id,
                    flavor_note_id=flavor_note_id
                )
                
                if not success:
                    _logger.warning(
                        "RPC call returned False for association",
                        extra={
                            "coffee_id": coffee_id,
                            "flavor_note_id": flavor_note_id,
                            "flavor_note": original_name
                        }
                    )
                    flavor_notes_failed += 1
                    continue
                
                # Association successful - add flavor_note_id to results (AC: #5)
                # Note: coffee_flavor_notes table has no 'id' column, so we return flavor_note_ids
                associated_flavor_note_ids.append(flavor_note_id)
                flavor_notes_associated += 1
                
                # Log association (AC: #5)
                _logger.debug(
                    "Flavor note associated",
                    extra={
                        "coffee_id": coffee_id,
                        "flavor_note_id": flavor_note_id,
                        "flavor_note": original_name
                    }
                )
                
            except Exception as e:
                # Handle RPC call failure for association (AC: #5, #6)
                flavor_notes_failed += 1
                _logger.error(
                    "RPC call failed for flavor note association",
                    extra={
                        "coffee_id": coffee_id,
                        "flavor_note_id": flavor_note_id,
                        "flavor_note": original_name,
                        "error": str(e)
                    },
                    exc_info=True
                )
                # Continue with next flavor note (doesn't stop processing)
        
        except Exception as e:
            # Handle unexpected errors (AC: #6)
            flavor_notes_failed += 1
            _logger.error(
                "Unexpected error processing flavor note",
                extra={
                    "coffee_id": coffee_id,
                    "flavor_note": original_name,
                    "error": str(e)
                },
                exc_info=True
            )
            # Continue with next flavor note (doesn't stop processing)
    
    # Log flavor note association summary (AC: #7)
    _logger.info(
        "Flavor note association completed",
        extra={
            "coffee_id": coffee_id,
            "flavor_notes_associated": flavor_notes_associated,
            "flavor_notes_skipped": flavor_notes_skipped,
            "flavor_notes_failed": flavor_notes_failed,
            "total_flavor_notes": len(flavor_notes),
            "flavor_notes": flavor_notes
        }
    )
    
    return associated_flavor_note_ids


async def trigger_manual_run(roaster_id: str, user_id: Optional[str] = None) -> str:
    """Manually trigger a scraping run for a specific roaster.
    
    This function allows operations team members to manually trigger scraping
    runs for specific roasters on demand. The function queries the product_sources
    table to find the source_id for the given roaster_id, starts a run record,
    and then triggers the orchestrator to execute the run asynchronously.
    
    **Flow:**
    1. Validate roaster_id input (not None or empty)
    2. Query product_sources table for roaster_id to get source_id
    3. Validate source_id exists (raises ValueError if not found)
    4. Start run via start_scrape_run(source_id) to get run_id
    5. Create orchestrator task with asyncio.create_task() for fire-and-forget execution
    6. Return run_id immediately (before orchestrator execution completes)
    7. Log manual trigger with structured JSON logging
    
    **Error Handling:**
    - Missing roaster_id: Logs error, raises ValueError
    - Missing source_id (roaster not found): Logs error, raises ValueError
    - Orchestrator call failure: Logs error, returns run_id anyway (run record created, status will be "fail")
    - Database errors: Logs error, raises DatabaseError
    
    **Async Execution:**
    - Uses asyncio.create_task() for fire-and-forget execution
    - Doesn't await orchestrator call (returns immediately)
    - Run executes in background via asyncio.create_task()
    - Run status visible in dashboard (Epic 6)
    
    Args:
        roaster_id: The roaster ID (UUID string) that references roasters.id.
            Used to query product_sources table to find the corresponding source_id.
        user_id: Optional user ID (UUID string) for tracking who triggered the run.
            Can be None if not available. Used in logging for audit trail.
    
    Returns:
        The run_id (UUID string) for the triggered scraping run. Returns immediately,
        before orchestrator execution completes. The run executes asynchronously
        in the background.
    
    Raises:
        ValueError: If roaster_id is None, empty, or if source_id is not found
            in the database (roaster has no product source configured).
        DatabaseError: If critical database operations fail (querying product_sources
            or starting the run record).
    
    Example:
        >>> # Trigger a manual run for a specific roaster
        >>> run_id = await trigger_manual_run(
        ...     roaster_id="550e8400-e29b-41d4-a716-446655440000",
        ...     user_id="user-123"
        ... )
        >>> print(f"Run triggered: {run_id}")
        Run triggered: 660e8400-e29b-41d4-a716-446655440001
        >>> # Run executes asynchronously in background
    """
    # Validate roaster_id input (AC: #3)
    if not roaster_id or not roaster_id.strip():
        error_msg = "roaster_id cannot be None or empty"
        _logger.error(
            error_msg,
            extra={"roaster_id": roaster_id}
        )
        raise ValueError(error_msg)
    
    # Query product_sources table for roaster_id to get source_id (AC: #1)
    try:
        supabase = get_client()
        response = supabase.table("product_sources").select("*").eq("roaster_id", roaster_id).execute()
        
        # Extract source_id from response
        if not response.data or len(response.data) == 0:
            error_msg = (
                f"No product source found for roaster_id: {roaster_id}. "
                "Please create a product_sources record for this roaster before triggering runs. "
                "See docs/getting-started-scraping.md for setup instructions."
            )
            _logger.error(
                error_msg,
                extra={"roaster_id": roaster_id}
            )
            raise ValueError(error_msg)
        
        source = response.data[0]
        source_id = source.get("id")
        
        # Validate source_id exists (AC: #3)
        if not source_id:
            error_msg = f"Product source found but source_id is missing for roaster_id: {roaster_id}"
            _logger.error(
                error_msg,
                extra={"roaster_id": roaster_id, "source": source}
            )
            raise ValueError(error_msg)
        
        source_id = str(source_id)
        
    except ValueError:
        # Re-raise ValueError as-is (validation errors)
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError
        error_msg = f"Failed to query product_sources for roaster_id {roaster_id}: {str(e)}"
        _logger.error(error_msg, exc_info=True, extra={"roaster_id": roaster_id})
        raise DatabaseError(error_msg) from e
    
    # Start run via start_scrape_run(source_id) to get run_id (AC: #1, #4)
    try:
        run_id = start_scrape_run(source_id)
        
        # Validate run_id is not None or empty (AC: #4)
        if not run_id or not run_id.strip():
            error_msg = f"start_scrape_run returned empty run_id for source_id: {source_id}"
            _logger.error(
                error_msg,
                extra={"source_id": source_id, "roaster_id": roaster_id}
            )
            raise DatabaseError(error_msg)
        
        run_id = str(run_id)
        
        # Update run record to set run_type="single_roaster" (AC: #2)
        # The RPC function doesn't accept run_type, so we update it after creation
        try:
            supabase = get_client()
            supabase.table("scrape_runs").update({"run_type": "single_roaster"}).eq("id", run_id).execute()
            _logger.debug(
                "Set run_type to single_roaster for manual run",
                extra={"run_id": run_id, "source_id": source_id}
            )
        except Exception as e:
            # Log warning but don't fail - run_type update is not critical
            _logger.warning(
                f"Failed to set run_type for run_id {run_id}: {str(e)}",
                extra={"run_id": run_id, "source_id": source_id},
                exc_info=True
            )
        
    except DatabaseError:
        # Re-raise DatabaseError as-is
        raise
    except Exception as e:
        # Wrap other exceptions in DatabaseError
        error_msg = f"Failed to start scrape run for source_id {source_id}: {str(e)}"
        _logger.error(error_msg, exc_info=True, extra={"source_id": source_id, "roaster_id": roaster_id})
        raise DatabaseError(error_msg) from e
    
    # Create orchestrator instance and trigger async execution (AC: #2, #5)
    # Import here to avoid circular import (scraping_orchestrator imports from run_manager)
    try:
        from src.orchestrator.scraping_orchestrator import ScrapingOrchestrator
        import threading
        
        # Log orchestrator task creation (AC: #6)
        _logger.info(
            "Creating orchestrator task for manual run",
            extra={
                "source_id": source_id,
                "run_type": "single_roaster",
                "run_id": run_id,
                "roaster_id": roaster_id
            }
        )
        
        # Check if we're in a context where the event loop might be closed
        # (e.g., when called from asyncio.run() or a script that will exit)
        # In such cases, we need to run the orchestrator in a background thread
        # with its own event loop to prevent task cancellation
        
        # Strategy: Detect if we're in a script context (asyncio.run()) vs long-running process (Streamlit)
        # Check the call stack to see if we're being called from a script file
        use_threading = False
        try:
            import inspect
            stack = inspect.stack()
            # Look through the call stack for script files
            for frame_info in stack[3:10]:  # Skip our own frames, check caller frames
                filename = frame_info.filename
                # Check if called from trigger_run.py or any __main__ script
                if 'trigger_run.py' in filename:
                    use_threading = True
                    _logger.info(
                        "Detected trigger_run.py script context, using threading",
                        extra={"run_id": run_id, "source_id": source_id}
                    )
                    break
        except Exception as e:
            _logger.debug(f"Could not inspect call stack: {e}")
        
        try:
            loop = asyncio.get_running_loop()
            # We have a running loop
            if use_threading:
                # Force threading even though we have a running loop
                # (because we're in asyncio.run() which will close the loop)
                raise RuntimeError("Force threading mode for script context")
            else:
                # Use create_task (safe for long-running processes like Streamlit)
                asyncio.create_task(
                    orchestrator.run_scrape(source_id, run_type="single_roaster", run_id=run_id)
                )
                _logger.debug(
                    "Orchestrator task created on running event loop",
                    extra={"run_id": run_id, "source_id": source_id}
                )
        except RuntimeError:
            # No running event loop - we're likely in a script that will exit
            # Run orchestrator in a background thread with its own event loop
            def run_orchestrator_in_thread():
                """Run orchestrator in background thread with its own event loop."""
                # Get logger - Python's logging is thread-safe and loggers are shared by name
                # The logger was already set up globally with file handlers, so we just get it
                from src.utils.logging import get_logger
                import logging
                
                thread_logger = get_logger(__name__)
                
                # Ensure file handlers are flushed (important for background threads)
                for handler in thread_logger.handlers:
                    if isinstance(handler, logging.FileHandler):
                        handler.flush()
                
                # Log that thread started
                thread_logger.info(
                    "Background thread started for orchestrator",
                    extra={"run_id": run_id, "source_id": source_id, "roaster_id": roaster_id}
                )
                # Flush immediately after first log
                for handler in thread_logger.handlers:
                    if isinstance(handler, logging.FileHandler):
                        handler.flush()
                
                async def run_orchestrator():
                    try:
                        # IMPORTANT: Create orchestrator in the background thread
                        # This ensures Playwright browser instances are created in the thread's context
                        # and won't be killed when the main script exits
                        thread_logger.info(
                            "Creating orchestrator instance in background thread",
                            extra={
                                "run_id": run_id,
                                "source_id": source_id,
                                "roaster_id": roaster_id
                            }
                        )
                        
                        orchestrator = ScrapingOrchestrator()
                        
                        thread_logger.info(
                            "Starting orchestrator in background thread",
                            extra={
                                "run_id": run_id,
                                "source_id": source_id,
                                "roaster_id": roaster_id,
                                "run_type": "single_roaster"
                            }
                        )
                        
                        result = await orchestrator.run_scrape(
                            source_id=source_id,
                            run_type="single_roaster",
                            run_id=run_id
                        )
                        thread_logger.info(
                            "Orchestrator completed in background thread",
                            extra={
                                "run_id": run_id,
                                "status": result.get("status"),
                                "stats": result.get("stats", {})
                            }
                        )
                        # Flush logs after completion
                        import logging
                        for handler in thread_logger.handlers:
                            if isinstance(handler, logging.FileHandler):
                                handler.flush()
                    except Exception as e:
                        thread_logger.error(
                            "Orchestrator failed in background thread",
                            extra={
                                "run_id": run_id,
                                "source_id": source_id,
                                "roaster_id": roaster_id,
                                "error": str(e)
                            },
                            exc_info=True
                        )
                        # Flush logs after error
                        import logging
                        for handler in thread_logger.handlers:
                            if isinstance(handler, logging.FileHandler):
                                handler.flush()
                
                # Create new event loop for this thread with its own executor
                # This prevents "interpreter shutdown" errors
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                # Set a custom executor for this loop to avoid shutdown issues
                # This executor will be used for DNS lookups and other blocking operations
                import concurrent.futures
                executor = concurrent.futures.ThreadPoolExecutor(
                    max_workers=4, 
                    thread_name_prefix="orchestrator-exec"
                )
                loop.set_default_executor(executor)
                
                try:
                    loop.run_until_complete(run_orchestrator())
                except Exception as e:
                    thread_logger.error(
                        "Event loop error in background thread",
                        extra={"run_id": run_id, "error": str(e)},
                        exc_info=True
                    )
                finally:
                    # Clean up the event loop
                    try:
                        # Cancel all pending tasks
                        pending = asyncio.all_tasks(loop)
                        for task in pending:
                            task.cancel()
                        
                        # Wait for tasks to be cancelled
                        if pending:
                            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                    except Exception:
                        pass
                    finally:
                        # Shutdown executor before closing loop
                        try:
                            executor.shutdown(wait=True)  # Wait for all tasks to complete
                        except Exception:
                            pass
                        loop.close()
                        thread_logger.info("Background thread event loop closed", extra={"run_id": run_id})
            
            # Start orchestrator in background thread
            # Use daemon=False so the thread continues even after main thread exits
            # The custom executor prevents "interpreter shutdown" errors
            thread = threading.Thread(
                target=run_orchestrator_in_thread,
                daemon=False  # Keep thread alive even if main thread exits
            )
            thread.start()
            
            _logger.info(
                "Orchestrator thread started (non-daemon with custom executor)",
                extra={"run_id": run_id, "source_id": source_id, "thread_name": thread.name}
            )
        
    except Exception as e:
        # Handle orchestrator call failure gracefully (AC: #4)
        # Log error but don't block - return run_id anyway (run record created, status will be "fail")
        error_msg = f"Failed to create orchestrator task for source_id {source_id}: {str(e)}"
        _logger.error(
            error_msg,
            exc_info=True,
            extra={
                "source_id": source_id,
                "run_id": run_id,
                "roaster_id": roaster_id,
                "run_type": "single_roaster"
            }
        )
        # Continue - return run_id even if orchestrator call fails
    
    # Log manual trigger (AC: #6)
    _logger.info(
        "Manual run triggered",
        extra={
            "roaster_id": roaster_id,
            "run_id": run_id,
            "triggered_by": user_id,
            "source_id": source_id,
            "run_type": "single_roaster"
        }
    )
    
    # Return run_id immediately (before orchestrator execution completes) (AC: #1, #5)
    return run_id

