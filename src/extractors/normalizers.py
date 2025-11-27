"""Data normalization utilities for ICB Scraping System v4.

This module provides functions to normalize platform-specific data formats
to consistent internal formats for storage and comparison.
"""

import re
from typing import Dict, List, Optional, Union

from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)


def normalize_weight(weight_value: Union[str, int, float], unit: str) -> int:
    """Normalize weight to grams (integer).
    
    Converts weight values from various units (g, kg, oz, lb) to grams,
    handling both string inputs (e.g., "250g", "1.5kg", "12 oz") and
    numeric inputs with separate unit parameters.
    
    Args:
        weight_value: Weight value as string (e.g., "250g", "1.5kg", "12 oz")
            or numeric (int/float) with separate unit parameter.
        unit: Unit string (e.g., "g", "kg", "oz", "lb", "lbs", "gram", "grams",
            "kilogram", "kilograms", "ounce", "ounces", "pound", "pounds").
            If empty or None, assumes grams.
    
    Returns:
        Integer weight in grams (rounded to nearest integer for non-gram units).
    
    Raises:
        TypeError: If weight_value is not str, int, or float, or if unit is not str.
        ValueError: If weight_value is negative or zero, or if weight_value string cannot be parsed.
    
    Note:
        If unit is not recognized, logs a warning and defaults to grams (graceful degradation).
    
    Example:
        >>> normalize_weight("250g", "")
        250
        >>> normalize_weight("1.5kg", "")
        1500
        >>> normalize_weight(12, "oz")
        340
        >>> normalize_weight(1.5, "kg")
        1500
    """
    # Validate input types
    if not isinstance(weight_value, (str, int, float)):
        raise TypeError(
            f"weight_value must be str, int, or float, got {type(weight_value).__name__}"
        )
    
    if not isinstance(unit, str):
        raise TypeError(f"unit must be str, got {type(unit).__name__}")
    
    # Handle string inputs: extract number and unit
    if isinstance(weight_value, str):
        # Strip whitespace
        weight_value = weight_value.strip()
        
        # Use regex to extract number and unit from strings like "250g", "1.5kg", "12 oz"
        # Pattern: optional whitespace, optional minus sign, number (int or float), optional whitespace, unit (letters)
        match = re.match(r"^\s*([-]?[\d.]+)\s*([a-zA-Z]+)?\s*$", weight_value)
        if match:
            num_str, extracted_unit = match.groups()
            try:
                numeric_value = float(num_str)
            except ValueError:
                raise ValueError(f"Could not parse numeric value from '{weight_value}'")
            
            # Use extracted unit if provided, otherwise use unit parameter
            if extracted_unit:
                unit = extracted_unit
        else:
            # Try to parse as pure number (no unit in string)
            try:
                numeric_value = float(weight_value)
            except ValueError:
                raise ValueError(f"Could not parse weight value from '{weight_value}'")
    else:
        # Numeric input: use directly
        numeric_value = float(weight_value)
    
    # Validate weight value is positive
    if numeric_value <= 0:
        raise ValueError(f"weight_value must be positive, got {numeric_value}")
    
    # Handle missing unit: assume grams
    if not unit or unit.strip() == "":
        unit = "g"
    else:
        unit = unit.strip().lower()
    
    # Unit conversion mapping
    # Handle plural forms and variations
    unit_map = {
        # Grams
        "g": 1.0,
        "gram": 1.0,
        "grams": 1.0,
        # Kilograms
        "kg": 1000.0,
        "kilogram": 1000.0,
        "kilograms": 1000.0,
        # Ounces
        "oz": 28.3495,
        "ounce": 28.3495,
        "ounces": 28.3495,
        # Pounds
        "lb": 453.592,
        "lbs": 453.592,
        "pound": 453.592,
        "pounds": 453.592,
    }
    
    # Get conversion factor
    conversion_factor = unit_map.get(unit)
    
    if conversion_factor is None:
        # Unrecognized unit: log warning and default to grams
        _logger.warning(
            f"Unrecognized unit '{unit}', defaulting to grams",
            extra={"unit": unit, "weight_value": numeric_value}
        )
        conversion_factor = 1.0  # Default to grams
    
    # Convert to grams and round to nearest integer
    grams = round(numeric_value * conversion_factor)
    
    return int(grams)


def normalize_grind(grind_value: Optional[str]) -> Optional[str]:
    """Normalize grind/brewing method to enum value.
    
    Maps platform-specific grind/brewing method values to consistent
    grind_enum values from the database schema. Handles Shopify format
    (title case, spaces), WooCommerce format (kebab-case), common variations,
    and multiple methods separated by "/" (splits and takes first method).
    
    Args:
        grind_value: Grind/brewing method value as string (e.g., "Whole Beans",
            "aero-press", "Cold Brew / Channi / French Press") or None.
    
    Returns:
        Normalized enum value (string) or None if input is None, empty, or
        unrecognized. Enum values: "whole", "filter", "espresso", "omni",
        "other", "turkish", "moka pot", "cold_brew", "aeropress", "channi",
        "coffee filter", "french press", "south indian filter", "pour over",
        "syphon".
    
    Raises:
        TypeError: If grind_value is not str or None.
    
    Note:
        If grind_value is unrecognized, logs a warning and returns None
        (graceful degradation).
    
    Example:
        >>> normalize_grind("Whole Beans")
        'whole'
        >>> normalize_grind("aero-press")
        'aeropress'
        >>> normalize_grind("Cold Brew / Channi / French Press")
        'cold_brew'
        >>> normalize_grind(None)
        None
        >>> normalize_grind("")
        None
    """
    # Validate input type
    if grind_value is not None and not isinstance(grind_value, str):
        raise TypeError(
            f"grind_value must be str or None, got {type(grind_value).__name__}"
        )
    
    # Handle None and empty string
    if grind_value is None:
        return None
    
    # Strip whitespace and check if empty after stripping
    grind_value = grind_value.strip()
    if not grind_value:
        return None
    
    # Handle multiple methods separated by "/"
    # Split by "/" and take first method
    if "/" in grind_value:
        methods = [m.strip() for m in grind_value.split("/")]
        if len(methods) > 1:
            _logger.warning(
                f"Multiple grind methods detected, using first: '{methods[0]}' from '{grind_value}'",
                extra={"grind_value": grind_value, "methods": methods}
            )
        grind_value = methods[0].strip()
        if not grind_value:
            return None
    
    # Normalize input: lowercase, handle hyphens and multiple spaces
    normalized_input = grind_value.lower().strip()
    # Replace hyphens with spaces for matching (we'll handle kebab-case variations)
    normalized_input = normalized_input.replace("-", " ")
    # Normalize multiple spaces to single space
    normalized_input = " ".join(normalized_input.split())
    
    # Comprehensive mapping dictionary
    # Maps all variations to exact enum values from docs/db/enums.md
    # First, ensure all enum values map to themselves
    grind_map = {
        # Enum values (map to themselves)
        "whole": "whole",
        "filter": "filter",
        "espresso": "espresso",
        "omni": "omni",
        "other": "other",
        "turkish": "turkish",
        "moka pot": "moka pot",
        "cold_brew": "cold_brew",
        "aeropress": "aeropress",
        "channi": "channi",
        "coffee filter": "coffee filter",
        "french press": "french press",
        "south indian filter": "south indian filter",
        "pour over": "pour over",
        "syphon": "syphon",
        
        # Whole bean variations
        "whole bean": "whole",
        "whole beans": "whole",
        "wholebean": "whole",
        "whole-bean": "whole",
        "whole-beans": "whole",
        
        # Filter variations (must check "coffee filter" before "filter")
        "coffee filter": "coffee filter",
        "coffee filter grind": "coffee filter",
        "filter": "filter",
        "filter grind": "filter",
        "drip": "filter",
        "drip grind": "filter",
        "drip machine": "filter",
        
        # Espresso variations (all map to single "espresso" value)
        "espresso": "espresso",
        "home espresso": "espresso",
        "commercial espresso": "espresso",
        
        # Omni variations
        "omni": "omni",
        "omni grind": "omni",
        "universal": "omni",
        "multi purpose": "omni",  # After hyphen normalization
        "multi-purpose": "omni",
        "multipurpose": "omni",
        
        # Turkish variations
        "turkish": "turkish",
        "turkish grind": "turkish",
        "turksh": "turkish",  # Handle typo
        
        # Moka pot variations
        "moka pot": "moka pot",
        "mokapot": "moka pot",
        "moka": "moka pot",
        "mocha pot": "moka pot",
        "mocha-pot": "moka pot",
        
        # Cold brew variations
        "cold brew": "cold_brew",
        "cold-brew": "cold_brew",
        "coldbrew": "cold_brew",
        "cold_brew": "cold_brew",  # Enum value itself
        
        # Aeropress variations
        "aeropress": "aeropress",
        "aero-press": "aeropress",
        "aero press": "aeropress",
        "inverted aeropress": "aeropress",
        "inverted aero press": "aeropress",  # After hyphen normalization
        "inverted aero-press": "aeropress",
        
        # Channi variations
        "channi": "channi",
        "channi grind": "channi",
        
        # French press variations
        "french press": "french press",
        "french-press": "french press",
        "frenchpress": "french press",
        
        # South Indian filter variations
        "south indian filter": "south indian filter",
        "south indian": "south indian filter",
        
        # Pour over variations
        "pour over": "pour over",
        "pour over grind": "pour over",
        "pourover": "pour over",
        "pour-over": "pour over",
        "v60": "pour over",
        "v 60": "pour over",
        "chemex": "pour over",
        
        # Syphon variations
        "syphon": "syphon",
        "syphon grind": "syphon",
        "siphon": "syphon",
        "vacuum": "syphon",
        
        # Other variations
        "other": "other",
        "custom": "other",
        "specialty": "other",
    }
    
    # Check mapping dictionary for match
    mapped_value = grind_map.get(normalized_input)
    
    if mapped_value is not None:
        return mapped_value
    
    # Unrecognized value: log warning and return None
    _logger.warning(
        f"Unrecognized grind value '{grind_value}', returning None",
        extra={"grind_value": grind_value}
    )
    return None


def normalize_price(price_value: Union[str, int, float], platform: str) -> float:
    """Normalize price to INR (float).
    
    Converts platform-specific prices to INR (float). Handles Shopify format
    (strings like "599.00") and WooCommerce format (integers in paise).
    
    Args:
        price_value: Price value as string (e.g., "599.00" for Shopify),
            integer (e.g., 59900 for WooCommerce in paise), or float.
        platform: Platform identifier, must be exactly "shopify" or "woocommerce"
            (case-sensitive).
    
    Returns:
        Float price in INR.
    
    Raises:
        TypeError: If price_value is not str, int, or float, or if platform is not str.
        ValueError: If price_value is negative, if platform is not "shopify" or "woocommerce",
            or if string cannot be converted to float.
    
    Example:
        >>> normalize_price("599.00", "shopify")
        599.0
        >>> normalize_price(59900, "woocommerce")
        599.0
        >>> normalize_price("599.50", "shopify")
        599.5
        >>> normalize_price(0, "woocommerce")
        0.0
    """
    # Validate input types
    if not isinstance(price_value, (str, int, float)):
        raise TypeError(
            f"price_value must be str, int, or float, got {type(price_value).__name__}"
        )
    
    if not isinstance(platform, str):
        raise TypeError(f"platform must be str, got {type(platform).__name__}")
    
    # Validate platform value (case-sensitive)
    if platform not in ("shopify", "woocommerce"):
        raise ValueError(
            f"platform must be 'shopify' or 'woocommerce', got '{platform}'"
        )
    
    # Convert price to float based on platform
    try:
        if platform == "shopify":
            # Shopify: prices are strings like "599.00", convert directly to float
            price_float = float(price_value)
        elif platform == "woocommerce":
            # WooCommerce: prices are in paise (integer), divide by 100 to get INR
            price_float = float(price_value) / 100.0
        else:
            # This should never happen due to validation above, but included for completeness
            raise ValueError(
                f"platform must be 'shopify' or 'woocommerce', got '{platform}'"
            )
    except ValueError as e:
        # Handle string conversion errors
        raise ValueError(
            f"Could not convert price_value '{price_value}' to float: {e}"
        )
    
    # Validate price value is not negative
    if price_float < 0:
        raise ValueError(f"price_value must be non-negative, got {price_float}")
    
    # Zero prices are valid (returns 0.0)
    # Very large prices are allowed (no upper limit)
    return price_float


def detect_sale_price(price: float, compare_at_price: Optional[float]) -> bool:
    """Detect if product is on sale by comparing price and compare_at_price.
    
    Returns True if compare_at_price exists and is greater than price,
    indicating the product is on sale. Returns False otherwise.
    
    Args:
        price: Current price (float, in INR).
        compare_at_price: Compare-at price (float, in INR) or None.
    
    Returns:
        True if product is on sale (compare_at_price > price), False otherwise.
        Returns False if compare_at_price is None or compare_at_price <= price.
    
    Example:
        >>> detect_sale_price(599.0, 799.0)
        True
        >>> detect_sale_price(599.0, 599.0)
        False
        >>> detect_sale_price(599.0, 500.0)
        False
        >>> detect_sale_price(599.0, None)
        False
    """
    # Handle None compare_at_price
    if compare_at_price is None:
        return False
    
    # Product is on sale if compare_at_price > price
    # Edge case: compare_at_price == price is not a sale (returns False)
    return compare_at_price > price


def normalize_variants(variants: List[Dict], platform: str) -> List[Dict]:
    """Normalize variant data from platform APIs.
    
    Processes variant data from Shopify or WooCommerce platforms, extracting
    and normalizing weight, grind, price, SKU, stock status, and other variant
    attributes using Epic 1 normalizers (normalize_weight, normalize_grind,
    normalize_price).
    
    Args:
        variants: List of variant dictionaries from platform API. For Shopify,
            this is the `variants` array. For WooCommerce, this is the
            `variations` array.
        platform: Platform identifier, must be exactly "shopify" or "woocommerce"
            (case-sensitive).
    
    Returns:
        List of normalized variant dictionaries with consistent structure:
        - weight_g (int): Weight in grams, required, must be > 0
        - grind (Optional[str]): Grind enum value or None
        - price (float): Normalized price in INR
        - platform_variant_id (Optional[str]): Platform variant ID
        - sku (str): SKU string, can be empty string if missing
        - pack_count (int): Pack count, defaults to 1
        - compare_at_price (Optional[float]): Compare-at price in INR or None
        - in_stock (bool): Stock availability status
        - stock_qty (Optional[int]): Stock quantity or None
    
    Note:
        Handles missing fields gracefully (uses defaults or None). Logs warnings
        for invalid data types or missing required fields. Does not raise exceptions
        for edge cases (graceful degradation).
    
    Example:
        >>> shopify_variants = [
        ...     {
        ...         "id": 41710635548727,
        ...         "title": "250g / Whole Bean",
        ...         "price": "700.00",
        ...         "compare_at_price": None,
        ...         "sku": None,
        ...         "available": True,
        ...         "inventory_quantity": 10
        ...     }
        ... ]
        >>> normalize_variants(shopify_variants, "shopify")
        [{
            "weight_g": 250,
            "grind": "whole",
            "price": 700.0,
            "platform_variant_id": "41710635548727",
            "sku": "",
            "pack_count": 1,
            "compare_at_price": None,
            "in_stock": True,
            "stock_qty": 10
        }]
    """
    # Handle missing variants: Return empty list if None or empty
    if variants is None or not variants:
        _logger.info(
            "No variants to normalize",
            extra={"variants_count": 0, "platform": platform}
        )
        return []
    
    # Validate platform
    if platform not in ("shopify", "woocommerce"):
        _logger.warning(
            f"Unrecognized platform '{platform}', attempting generic extraction",
            extra={"platform": platform, "variants_count": len(variants)}
        )
        # Attempt generic extraction (fallback)
        platform = "generic"
    
    # Platform-specific field mapping
    if platform == "shopify":
        field_map = {
            "variant_id": "id",
            "title_field": "title",
            "price": "price",
            "compare_at_price": "compare_at_price",
            "sku": "sku",
            "stock_qty": "inventory_quantity",
            "in_stock": "available"
        }
    elif platform == "woocommerce":
        field_map = {
            "variant_id": "id",
            "title_field": "name",
            "price": "price",
            "compare_at_price": "regular_price",
            "sku": "sku",
            "stock_qty": "stock_quantity",
            "in_stock": "in_stock"
        }
    else:
        # Generic fallback (attempts common field names)
        field_map = {
            "variant_id": "id",
            "title_field": "title",
            "price": "price",
            "compare_at_price": "compare_at_price",
            "sku": "sku",
            "stock_qty": "stock_quantity",
            "in_stock": "in_stock"
        }
    
    normalized_variants = []
    
    # Process each variant
    for variant in variants:
        if not isinstance(variant, dict):
            _logger.warning(
                f"Invalid variant type, expected dict, got {type(variant).__name__}",
                extra={"variant": variant, "platform": platform}
            )
            continue
        
        try:
            # Extract platform variant ID
            platform_variant_id = variant.get(field_map["variant_id"])
            if platform_variant_id is not None:
                platform_variant_id = str(platform_variant_id)
            
            # Extract SKU (use empty string if missing)
            sku = variant.get(field_map["sku"])
            if sku is None:
                sku = ""
            else:
                sku = str(sku)
            
            # Extract pack count (defaults to 1 if missing)
            pack_count = variant.get("pack_count") or variant.get("quantity")
            if pack_count is None:
                pack_count = 1
            else:
                try:
                    pack_count = int(pack_count)
                    if pack_count <= 0:
                        pack_count = 1
                except (ValueError, TypeError):
                    pack_count = 1
            
            # Extract title/name field for weight and grind extraction
            title_field = variant.get(field_map["title_field"], "")
            if title_field is None:
                title_field = ""
            else:
                title_field = str(title_field)
            
            # Extract weight - try multiple sources
            weight_g = None
            
            # First, try to use grams field (Shopify) if available and > 0
            if platform == "shopify" and "grams" in variant:
                grams_value = variant.get("grams")
                if grams_value is not None:
                    try:
                        grams_int = int(grams_value)
                        if grams_int > 0:
                            weight_g = grams_int
                    except (ValueError, TypeError):
                        pass
            
            # If weight not found from grams field, extract from title/name field
            if weight_g is None:
                weight_match = re.search(r'(\d+(?:\.\d+)?)\s*(g|kg|oz|lb|lbs|gram|grams|kilogram|kilograms|ounce|ounces|pound|pounds)', title_field, re.IGNORECASE)
                if weight_match:
                    weight_value_str = weight_match.group(1)
                    weight_unit = weight_match.group(2)
                    try:
                        weight_g = normalize_weight(weight_value_str, weight_unit)
                    except (ValueError, TypeError) as e:
                        _logger.warning(
                            f"Invalid weight value '{weight_value_str} {weight_unit}': {e}",
                            extra={"variant_id": platform_variant_id, "title": title_field, "platform": platform}
                        )
                        weight_g = None
            
            # Extract grind from title/name field
            grind = None
            # Try to extract grind from title (e.g., "Whole Bean", "Espresso Grind")
            # Common patterns: "Whole Bean", "Whole Beans", "Espresso", "Aeropress", etc.
            grind_patterns = [
                r'whole\s+bean[s]?',
                r'espresso',
                r'aeropress|aero[\s-]?press',
                r'channi',
                r'french[\s-]?press',
                r'cold[\s-]?brew',
                r'filter',
                r'coarse',
                r'medium',
                r'fine',
                r'omni',
                r'turkish',
                r'moka[\s-]?pot',
                r'syphon|siphon',
                r'pour[\s-]?over',
                r'south[\s-]?indian[\s-]?filter'
            ]
            for pattern in grind_patterns:
                match = re.search(pattern, title_field, re.IGNORECASE)
                if match:
                    grind_text = match.group(0)
                    grind = normalize_grind(grind_text)
                    break
            
            # Extract and normalize price
            price = 0.0
            price_value = variant.get(field_map["price"])
            if price_value is not None:
                try:
                    price = normalize_price(price_value, platform)
                except (ValueError, TypeError) as e:
                    _logger.warning(
                        f"Invalid price value '{price_value}': {e}",
                        extra={"variant_id": platform_variant_id, "platform": platform}
                    )
                    price = 0.0
            else:
                _logger.warning(
                    "Missing price field",
                    extra={"variant_id": platform_variant_id, "platform": platform}
                )
            
            # Extract and normalize compare-at-price
            compare_at_price = None
            compare_at_price_value = variant.get(field_map["compare_at_price"])
            if compare_at_price_value is not None:
                try:
                    compare_at_price = normalize_price(compare_at_price_value, platform)
                except (ValueError, TypeError) as e:
                    _logger.warning(
                        f"Invalid compare-at-price value '{compare_at_price_value}': {e}",
                        extra={"variant_id": platform_variant_id, "platform": platform}
                    )
                    compare_at_price = None
            
            # Extract stock status
            in_stock = variant.get(field_map["in_stock"])
            if in_stock is None:
                in_stock = True  # Default to True if missing
            else:
                # Ensure boolean
                if isinstance(in_stock, str):
                    in_stock = in_stock.lower() in ("true", "1", "yes", "available")
                else:
                    in_stock = bool(in_stock)
            
            # Extract stock quantity (optional)
            stock_qty = variant.get(field_map["stock_qty"])
            if stock_qty is not None:
                try:
                    stock_qty = int(stock_qty)
                    if stock_qty < 0:
                        stock_qty = None
                except (ValueError, TypeError):
                    stock_qty = None
            
            # Validate required fields
            if weight_g is None or weight_g <= 0:
                _logger.warning(
                    f"Invalid or missing weight_g: {weight_g}",
                    extra={"variant_id": platform_variant_id, "platform": platform, "title": title_field}
                )
                # Continue processing but weight_g will be None (validation will catch this)
            
            # Validate SKU (must be string, can be empty)
            if not isinstance(sku, str):
                _logger.warning(
                    f"Invalid SKU type, expected str, got {type(sku).__name__}",
                    extra={"variant_id": platform_variant_id, "platform": platform}
                )
                sku = ""
            
            # Build normalized variant dictionary
            normalized_variant = {
                "weight_g": weight_g,
                "grind": grind,
                "price": price,
                "platform_variant_id": platform_variant_id,
                "sku": sku,
                "pack_count": pack_count,
                "compare_at_price": compare_at_price,
                "in_stock": in_stock,
                "stock_qty": stock_qty
            }
            
            normalized_variants.append(normalized_variant)
            
        except Exception as e:
            # Handle any unexpected errors gracefully
            _logger.warning(
                f"Error processing variant: {e}",
                extra={"variant": variant, "platform": platform, "error": str(e)}
            )
            continue
    
    # Log normalization results
    _logger.info(
        "Variants normalized",
        extra={
            "variants_normalized": len(normalized_variants),
            "platform": platform,
            "input_count": len(variants)
        }
    )
    
    return normalized_variants
