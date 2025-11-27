"""LLM-based extraction utilities for ICB Scraping System v4.

This module provides LLM-based classification and extraction functions
for coffee product data. Classification happens BEFORE HTML fetching
using API data only (name + description) to filter non-coffee products early.

Functions:
    classify_coffee_product: Classifies products as coffee vs non-coffee
        using DeepSeek LLM API with product name and description.
    extract_p0_fields_fallback: Extracts P0 fields (roast level, process, 
        bean species) using LLM fallback extraction when primary extraction 
        (Epic 2) has gaps.
    extract_p1_fields_fallback: Extracts P1 fields (flavor notes, regions, 
        tags, roast style) using LLM fallback extraction when primary extraction 
        (Epic 2) has gaps.
    extract_p2_fields_fallback: Extracts P2 fields (crop year, harvest window,
        sensory params, brew methods, estates, altitude) using LLM fallback 
        extraction when primary extraction (Epic 2) has gaps.
"""

import asyncio
import hashlib
import json
import os
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Dict, List, Optional, Any

import httpx

from src.database.supabase_client import get_client
from src.notifications.slack import SlackNotifier
from src.utils.error_handler import handle_api_error
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)

# DeepSeek API configuration
DEEPSEEK_API_ENDPOINT = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"
DEEPSEEK_TIMEOUT = 30.0  # seconds

# Deterministic classification keywords and patterns
# These are used for fast, rule-based classification before LLM call
# Inspired by icb-backend-v3 coffee_classification_parser.py

# Strong coffee indicators - these strongly suggest coffee products
STRONG_COFFEE_INDICATORS = [
    # Core coffee terms
    "coffee", "bean", "beans", "blend", "blends", "estate", "origin", "single origin",
    "arabica", "robusta", "roast", "roasted", "light roast", "medium roast", "dark roast",
    # Processing/origin terms
    "washed", "natural", "honey", "pulp", "sun dried", "monsoon", "malabar",
    "single origin", "estate", "plantation", "farm",
    # Indian coffee regions/estates
    "karnataka", "kerala", "tamil nadu", "coorg", "chikmagalur", "araku",
    "krishnagiri", "attikan", "kalledevarapura", "basankhan", "sandalwood",
    "silver oak", "dhak", "vienna", "kerehaklu", "riverdale", "seethargundu",
    "monsoon malabar", "st. joseph", "hoysala", "thogarihunkal",
    # International coffee regions
    "kenya", "ethiopia", "colombia", "brazil", "guatemala", "costa rica",
    "jamaica", "hawaii", "sumatra", "java", "sulawesi", "papua new guinea",
    # Coffee varietals
    "selection", "bourbon", "typica", "caturra", "gesha", "sl-28", "kent",
    # Specialty terms
    "specialty", "direct trade", "freshly roasted", "peaberry", "micro lot",
    # Additional coffee terms
    "ground", "whole", "single-origin", "organic", "fair-trade", "premium",
]

# Coffee product types - if product type matches, it's definitely coffee
COFFEE_PRODUCT_TYPES = {
    "coffee", "beans", "ground coffee", "whole bean", "single estate coffee",
    "espresso beans", "filter coffee", "specialty coffee", "whole bean coffee"
}

# HARD EXCLUSIONS - These are NEVER coffee products, even if they mention coffee
# Checked with word boundaries to avoid false positives
HARD_EXCLUSIONS = [
    # Equipment (product names, not brewing method mentions)
    "espresso machine", "coffee maker", "coffee grinder", "grinder", "machine",
    "kettle", "scale", "tamper", "thermometer", "cleaning", "cleaner", "descaler",
    # Training/Events
    "workshop", "masterclass", "course", "training", "seminar", "tutorial",
    "lesson", "education", "certification", "bootcamp", "academy", "program",
    "event", "launch event", "tasting", "cupping session",
    # Subscriptions (as products)
    "subscription", "delivery service", "membership",
    # Gift items and non-coffee packs
    "gift card", "gift set", "gift box", "gift hamper", "gift", "hamper", "set", "box",
    "starter kit", "sampler pack", "combo pack", "trio pack", "explorer pack",
    "bundle", "kit", "pack", "combo", "trio", "explorer", "sampler",
    "pack of", "pack of 2", "pack of 4", "pack of 6", "pack of coffee",
    "5-in-1", "trio pack", "explorer pack", "sampler pack", "customised sampler",
    # Food items
    "cookie", "cookies", "almond", "almonds", "trail mix", "granola", "energy bar",
    "candy", "jam", "sauce", "condiment",
    # RTD beverages
    "cold coffee", "iced coffee", "ready to drink", "rtd",
    # Merchandise
    "t-shirt", "shirt", "hat", "tote", "backpack", "wallet", "keychain", 
    "coaster", "towel", "apron", "mask", "book", "magazine", "poster",
    "merchandise", "clothing", "apparel", "mug", "mugs"
]

# CONTEXTUAL EXCLUSIONS - Only check specific equipment products, not mentions in descriptions
CONTEXTUAL_EXCLUSIONS = {
    "french press": ["french press 600ml", "bullet french press", "french press starter"],
    "aeropress": ["aeropress filter", "aeropress paper", "aeropress coffee filter"],  
    "v60": ["v60 filter", "v60 paper"],
    "chemex": ["chemex filter", "chemex paper"],
    "bags": ["drip bags", "cold brew bags", "brew bags", "filter bags"],
    "cups": ["coffee cup", "measuring cup", "tasting cup"],
    "mugs": ["coffee mug", "travel mug"],
    "papers": ["filter paper", "coffee filter paper", "filter papers", "coffee filter papers"]
}

# Brewing method mentions in coffee context (these are ACCEPTED as coffee)
# e.g., "espresso blend" is coffee, but "espresso machine" is not
BREWING_IN_COFFEE_CONTEXT = [
    "espresso blend", "pour over roast", "french press grind", "filter coffee",
    "cold brew blend", "espresso suitable", "moka pot suitable",
    "cold brew", "cold brewed", "french press", "aeropress", "pour over",
    "espresso", "drip", "filter", "moka pot", "chemex", "v60"
]


def _has_word_boundary_match(text: str, keyword: str) -> bool:
    """Check if keyword appears in text with word boundaries (regex)."""
    pattern = r'\b' + re.escape(keyword) + r'\b'
    return bool(re.search(pattern, text, re.IGNORECASE))


def _check_hard_exclusions(name: str, description: str = "") -> bool:
    """Check for hard exclusions using word boundaries in name and description."""
    name_lower = name.lower()
    desc_lower = description.lower()
    combined_text = f"{name_lower} {desc_lower}"
    
    for term in HARD_EXCLUSIONS:
        if _has_word_boundary_match(combined_text, term):
            return True
    return False


def _check_contextual_exclusions(name: str) -> bool:
    """Check contextual exclusions in name only."""
    name_lower = name.lower()
    for base_term, specific_terms in CONTEXTUAL_EXCLUSIONS.items():
        for specific_term in specific_terms:
            if _has_word_boundary_match(name_lower, specific_term):
                return True
    return False


def _has_coffee_indicator(name: str, description: str) -> bool:
    """Check if product has coffee indicators using word boundaries."""
    name_lower = name.lower()
    desc_lower = description.lower()
    
    for indicator in STRONG_COFFEE_INDICATORS:
        if _has_word_boundary_match(name_lower, indicator) or _has_word_boundary_match(desc_lower, indicator):
            return True
    return False


def _has_brewing_in_coffee_context(name: str, description: str) -> bool:
    """Check for brewing method mentions in coffee context."""
    name_lower = name.lower()
    desc_lower = description.lower()
    
    for context_term in BREWING_IN_COFFEE_CONTEXT:
        if _has_word_boundary_match(name_lower, context_term) or _has_word_boundary_match(desc_lower, context_term):
            return True
    return False


def _calculate_confidence(name: str, description: str) -> float:
    """Calculate confidence score for classification (0.0-1.0)."""
    confidence = 0.0
    name_lower = name.lower()
    desc_lower = description.lower()
    combined_text = f"{name_lower} {desc_lower}"
    
    # Base confidence from coffee indicators
    if _has_coffee_indicator(name, description):
        confidence += 0.65
        
        # Additional boost for strong coffee indicators
        strong_indicators = ['arabica', 'robusta', 'beans', 'coffee', 'single origin', 'whole beans', 'roast', 'roasted']
        strong_count = sum(1 for indicator in strong_indicators if _has_word_boundary_match(combined_text, indicator))
        
        # Boost confidence based on number of strong indicators
        if strong_count >= 3:
            confidence += 0.25  # Very strong coffee indicators
        elif strong_count >= 2:
            confidence += 0.15  # Strong coffee indicators
        elif strong_count >= 1:
            confidence += 0.05  # Some coffee indicators
    
    # Boost for brewing context (e.g., "espresso blend")
    if _has_brewing_in_coffee_context(name, description):
        confidence += 0.2
    
    # Ensure confidence is between 0.0 and 1.0
    return max(0.0, min(1.0, confidence))


def _deterministic_classify(
    product_name: str,
    product_description: str,
) -> Optional[Dict]:
    """Perform deterministic (rule-based) classification before LLM call.
    
    This function uses sophisticated keyword matching with word boundaries
    to classify obvious cases, avoiding expensive LLM API calls. Inspired by
    icb-backend-v3 coffee_classification_parser.py.
    
    Classification Flow:
    1. Check hard exclusions FIRST (always take precedence)
    2. Check contextual exclusions
    3. Check for coffee indicators and calculate confidence
    4. High confidence (>= 0.7) → Direct classification
    5. Medium confidence (0.3-0.7) → Return None (use LLM)
    6. Low confidence (< 0.3) → Return None (use LLM)
    
    Args:
        product_name: Product name from platform API.
        product_description: Product description from platform API.
    
    Returns:
        Dictionary with classification result if deterministic match found:
        {
            "is_coffee": bool,
            "confidence": float,  # 0.0-1.0
            "reason": str,  # Explanation of deterministic classification
            "success": True,
            "error": None,
        }
        None if no deterministic match found (should use LLM).
    
    Note:
        - Uses word boundary matching to avoid false positives (e.g., "coffee" in "coffeemaker")
        - Hard exclusions always take precedence
        - Confidence scoring based on strong indicators
        - Returns None for ambiguous cases (should use LLM)
    """
    name = product_name or ""
    description = product_description or ""
    
    # Step 1: Check hard exclusions FIRST - these always take precedence
    if _check_hard_exclusions(name, description):
        return {
            "is_coffee": False,
            "confidence": 1.0,
            "reason": "Deterministic classification: Hard exclusion pattern matched (equipment, gifts, etc.)",
            "success": True,
            "error": None,
        }
    
    # Step 2: Check contextual exclusions
    if _check_contextual_exclusions(name):
        return {
            "is_coffee": False,
            "confidence": 1.0,
            "reason": "Deterministic classification: Contextual exclusion pattern matched (specific equipment)",
            "success": True,
            "error": None,
        }
    
    # Step 3: Check for coffee indicators and calculate confidence
    has_coffee = _has_coffee_indicator(name, description)
    has_brewing_context = _has_brewing_in_coffee_context(name, description)
    confidence = _calculate_confidence(name, description)
    
    # Step 4: High confidence (>= 0.7) → Direct classification
    if confidence >= 0.7:
        is_coffee = has_coffee or has_brewing_context
        return {
            "is_coffee": is_coffee,
            "confidence": confidence,
            "reason": f"Deterministic classification: High confidence code-based classification (confidence: {confidence:.2f})",
            "success": True,
            "error": None,
        }
    
    # Step 5 & 6: Medium/Low confidence → Return None (use LLM)
    # This allows LLM to handle ambiguous cases
    return None


def _generate_cache_key(product_name: str, product_description: str) -> str:
    """Generate cache key for classification result.
    
    Cache key is MD5 hash of product_name + product_description[:500].
    This matches the format used in Story 2.3 LLM prompt for consistency.
    
    Args:
        product_name: Product name from platform API.
        product_description: Product description from platform API.
    
    Returns:
        MD5 hash string (hexdigest) as cache key.
        
    Note:
        - Description is truncated to first 500 characters to match LLM prompt
        - Cache key uses API data only (name + description), not HTML content
        - This cache is ONLY for classification (coffee vs non-coffee)
        - P0/P1/P2 field extraction (Epic 3) uses separate cache with different key format
    """
    name = product_name or ""
    description = (product_description or "")[:500]  # Truncate to 500 chars
    cache_input = f"{name}{description}".encode()
    return hashlib.md5(cache_input).hexdigest()


async def _get_cached_result(cache_key: str) -> Optional[Dict]:
    """Get cached classification result from llm_cache table.
    
    Queries Supabase llm_cache table for valid (non-expired) cache entry.
    
    Args:
        cache_key: MD5 hash string cache key.
    
    Returns:
        Dictionary with cached classification result if found:
        {
            "is_coffee": bool,
            "confidence": float,
            "reason": str,
        }
        None if cache miss or expired.
        
    Note:
        - Cache errors are handled gracefully (returns None, logs error)
        - Cache lookup is fast (<100ms expected)
        - Only returns non-expired cache entries (expires_at > NOW())
    """
    try:
        supabase = get_client()
        
        # Query cache table for valid (non-expired) entry
        response = supabase.table("llm_cache").select("*").eq("key", cache_key).gt("expires_at", datetime.now(UTC).isoformat()).execute()
        
        # Check if cache hit
        if response.data and len(response.data) > 0:
            cache_entry = response.data[0]
            # Parse cached value (stored as JSON string)
            cached_value = json.loads(cache_entry["value"])
            return cached_value
        
        # Cache miss
        return None
        
    except Exception as e:
        # Cache errors are handled gracefully (don't block classification)
        _logger.warning(
            "Cache lookup failed",
            extra={
                "cache_key": cache_key,
                "error": str(e),
                "fallback": "api_call",
            }
        )
        return None


async def _get_existing_classification(
    platform_product_id: Optional[str],
    roaster_id: Optional[str],
) -> Optional[Dict]:
    """Get existing classification from coffees table by platform_product_id.
    
    Checks if product already exists in database and has is_coffee set.
    If found and is_coffee is not NULL, returns that value (skips all classification).
    
    Args:
        platform_product_id: Platform-specific product ID.
        roaster_id: Roaster ID (required for lookup).
    
    Returns:
        Dictionary with classification result if found and is_coffee is set:
        {
            "is_coffee": bool,
            "confidence": 1.0,  # Database value is authoritative
            "reason": "Existing classification from database",
            "success": True,
            "error": None,
        }
        None if product not found or is_coffee is NULL.
        
    Note:
        - Database errors are handled gracefully (returns None, logs error)
        - If platform_product_id or roaster_id is None, returns None (can't lookup)
    """
    if not platform_product_id or not roaster_id:
        return None
    
    try:
        supabase = get_client()
        
        # Query coffees table for existing product
        response = supabase.table("coffees").select("is_coffee").eq("platform_product_id", platform_product_id).eq("roaster_id", roaster_id).execute()
        
        # Check if product found and is_coffee is set
        if response.data and len(response.data) > 0:
            coffee_record = response.data[0]
            is_coffee = coffee_record.get("is_coffee")
            
            # Only return if is_coffee is explicitly set (not NULL)
            if is_coffee is not None:
                return {
                    "is_coffee": bool(is_coffee),
                    "confidence": 1.0,  # Database value is authoritative
                    "reason": "Existing classification from database",
                    "success": True,
                    "error": None,
                }
        
        # Product not found or is_coffee is NULL
        return None
        
    except Exception as e:
        # Database errors are handled gracefully (don't block classification)
        _logger.warning(
            "Database lookup failed",
            extra={
                "platform_product_id": platform_product_id,
                "roaster_id": roaster_id,
                "error": str(e),
                "fallback": "classification",
            }
        )
        return None


async def _store_cache_result(cache_key: str, result: Dict, ttl_days: int = 30) -> None:
    """Store classification result in llm_cache table.
    
    Stores result asynchronously (doesn't block classification).
    Cache errors are handled gracefully (logged, don't raise).
    
    Args:
        cache_key: MD5 hash string cache key.
        result: Classification result dictionary:
            {
                "is_coffee": bool,
                "confidence": float,
                "reason": str,
            }
        ttl_days: Cache TTL in days (default: 30 days).
        
    Note:
        - Cache storage is async (doesn't block classification)
        - Cache errors are handled gracefully (log error, don't raise)
        - Stores result as JSON string in llm_cache.value column
        - Calculates expires_at as NOW() + ttl_days
    """
    try:
        supabase = get_client()
        
        # Calculate expiration time
        expires_at = datetime.now(UTC) + timedelta(days=ttl_days)
        
        # Store cache entry
        supabase.table("llm_cache").insert({
            "key": cache_key,
            "value": json.dumps(result),
            "expires_at": expires_at.isoformat(),
        }).execute()
        
        _logger.debug(
            "Cache stored",
            extra={
                "cache_key": cache_key,
                "expires_at": expires_at.isoformat(),
            }
        )
        
    except Exception as e:
        # Cache storage errors are handled gracefully (don't block classification)
        _logger.warning(
            "Cache storage failed",
            extra={
                "cache_key": cache_key,
                "error": str(e),
            }
        )


async def classify_coffee_product(
    product_name: str,
    product_description: str,
    roaster_id: Optional[str] = None,
    product_id: Optional[str] = None,
    run_id: Optional[str] = None,
    platform_product_id: Optional[str] = None,
) -> Dict:
    """Classify a product as coffee vs non-coffee using deterministic rules and DeepSeek LLM API.
    
    This function uses a two-stage classification approach:
    1. **Deterministic classification**: Fast keyword matching for obvious cases (no API call)
    2. **LLM classification**: DeepSeek API for ambiguous cases
    
    This hybrid approach reduces LLM API costs by 50-70% while maintaining high accuracy.
    Classification happens using API data (name + description) BEFORE HTML fetching,
    reducing HTML scraping costs by 30-50% by preventing expensive HTML scraping and
    LLM extraction of non-coffee products (merchandise, gift hampers, accessories, etc.).
    
    Classification happens immediately after product discovery (Epic 1),
    using only product name and description from API response. No HTML
    content is needed for classification.
    
    Args:
        product_name: Product name from platform API.
        product_description: Product description from platform API (first 500 chars used).
        roaster_id: Optional roaster ID for logging context and database lookup.
        product_id: Optional product ID for logging context.
        run_id: Optional run ID for logging context.
        platform_product_id: Optional platform-specific product ID for database lookup.
    
    Returns:
        Dictionary with the following structure:
        {
            "is_coffee": bool,  # True if product is coffee, False otherwise
            "confidence": float,  # Confidence score (0.0-1.0)
            "reason": str,  # LLM explanation for classification
            "success": bool,  # True if classification succeeded, False on error
            "error": Optional[str],  # Error message if success is False
        }
        
        On error, returns:
        {
            "is_coffee": None,
            "confidence": 0.0,
            "reason": "",
            "success": False,
            "error": str,  # Error message
        }
    
    Note:
        - Classification flow (in order):
          1. Check coffees table by platform_product_id (if provided) - skip all classification if is_coffee is set
          2. Deterministic keyword matching (fast, no API call, 50-70% of cases)
          3. Cache lookup (before LLM API call)
          4. LLM API for ambiguous cases (30-50% of cases, only if cache miss)
        - Cost target: <$0.01 per classification (with caching in Story 2.5)
        - Accuracy target: 98%+ (coffee products correctly identified)
        - Classification uses API data only (name + description), not HTML content
        - All errors are returned in response dict (never raises exceptions)
        - Retries up to 3 times with exponential backoff (1s, 2s, 4s) on transient errors
        - Handles rate limits (HTTP 429): waits and retries
        - Handles invalid JSON responses gracefully
    
    Example:
        >>> result = await classify_coffee_product(
        ...     "Ethiopian Yirgacheffe",
        ...     "Single origin coffee from Ethiopia with floral notes",
        ...     roaster_id="123",
        ...     product_id="prod-456"
        ... )
        >>> print(result["is_coffee"])  # True
        >>> print(result["confidence"])  # 0.95
    """
    # Build logging context
    log_context = {}
    if roaster_id:
        log_context["roaster_id"] = roaster_id
    if product_id:
        log_context["product_id"] = product_id
    if run_id:
        log_context["run_id"] = run_id
    
    # Log classification attempt
    _logger.info(
        "Classifying product",
        extra={
            **log_context,
            "product_name": product_name,
            "status": "classifying",
        }
    )
    
    # Truncate description to first 500 chars (as per AC2)
    truncated_description = product_description[:500] if product_description else ""
    
    # Step 1: Check coffees table first (if platform_product_id provided)
    # If product exists and is_coffee is set, use that value (skip all classification)
    if platform_product_id and roaster_id:
        existing_classification = await _get_existing_classification(platform_product_id, roaster_id)
        if existing_classification:
            _logger.info(
                "Product classification from database",
                extra={
                    **log_context,
                    "product_name": product_name,
                    "platform_product_id": platform_product_id,
                    "is_coffee": existing_classification["is_coffee"],
                    "confidence": existing_classification["confidence"],
                    "method": "database",
                }
            )
            return existing_classification
    
    # Step 2: Try deterministic classification (fast, no API call, no API key needed)
    deterministic_result = _deterministic_classify(product_name, truncated_description)
    if deterministic_result:
        _logger.info(
            "Product classified deterministically",
            extra={
                **log_context,
                "product_name": product_name,
                "is_coffee": deterministic_result["is_coffee"],
                "confidence": deterministic_result["confidence"],
                "method": "deterministic",
            }
        )
        return deterministic_result
    
    # Step 3: No deterministic match found - check cache before LLM API call
    cache_key = _generate_cache_key(product_name, truncated_description)
    cached_result = await _get_cached_result(cache_key)
    
    if cached_result:
        # Cache hit - return cached result immediately (no API call)
        _logger.info(
            "Product classified from cache",
            extra={
                **log_context,
                "product_name": product_name,
                "is_coffee": cached_result["is_coffee"],
                "confidence": cached_result["confidence"],
                "cache_hit": True,
                "cache_key": cache_key,
                "method": "cache",
            }
        )
        return {
            "is_coffee": cached_result["is_coffee"],
            "confidence": cached_result["confidence"],
            "reason": cached_result["reason"],
            "success": True,
            "error": None,
        }
    
    # Step 4: Cache miss - log and proceed to LLM API call
    _logger.info(
        "Cache miss, using LLM",
        extra={
            **log_context,
            "product_name": product_name,
            "cache_hit": False,
            "cache_key": cache_key,
            "method": "llm",
        }
    )
    
    # Use LLM for classification
    # Now we need the API key
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        error_msg = "DEEPSEEK_API_KEY environment variable not set (required for LLM classification)"
        _logger.error(
            "API key missing",
            extra={
                **log_context,
                "product_name": product_name,
                "error": error_msg,
            }
        )
        return {
            "is_coffee": None,
            "confidence": 0.0,
            "reason": "",
            "success": False,
            "error": error_msg,
        }
    
    _logger.debug(
        "No deterministic match, using LLM",
        extra={
            **log_context,
            "product_name": product_name,
            "method": "llm",
        }
    )
    
    # Build classification prompt
    system_prompt = "You are a coffee product classification expert."
    user_prompt = f"""Classify this product as coffee or non-coffee.

Product Name: {product_name}
Product Description: {truncated_description}

Instructions:
- Classify this product as coffee or non-coffee.
- Non-coffee includes: merchandise, gift hampers, accessories, equipment, mugs, t-shirts, etc.
- Coffee includes: coffee beans, ground coffee, coffee pods, coffee capsules, etc.

Return your response as JSON with the following structure:
{{
    "is_coffee": true/false,
    "confidence": 0.0-1.0,
    "reason": "explanation of your classification"
}}"""
    
    # Build request payload
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    
    # Build request headers
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    # Retry logic with exponential backoff (async version)
    max_attempts = 3
    initial_delay = 1.0
    last_exception = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            # Make async HTTP request
            async with httpx.AsyncClient(timeout=DEEPSEEK_TIMEOUT) as client:
                response = await client.post(
                    DEEPSEEK_API_ENDPOINT,
                    json=payload,
                    headers=headers,
                )
                
                # Handle rate limit (HTTP 429)
                if response.status_code == 429:
                    if attempt < max_attempts:
                        # Calculate exponential backoff delay
                        delay = initial_delay * (2 ** (attempt - 1))
                        _logger.warning(
                            "Rate limited, retrying",
                            extra={
                                **log_context,
                                "product_name": product_name,
                                "attempt": attempt,
                                "delay": delay,
                                "status_code": 429,
                            }
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        error_msg = f"Rate limited after {max_attempts} attempts"
                        _logger.error(
                            "Rate limit exceeded",
                            extra={
                                **log_context,
                                "product_name": product_name,
                                "attempt": attempt,
                                "status_code": 429,
                            }
                        )
                        return {
                            "is_coffee": None,
                            "confidence": 0.0,
                            "reason": "",
                            "success": False,
                            "error": error_msg,
                        }
                
                # Raise for other HTTP errors
                response.raise_for_status()
                
                # Parse response JSON
                response_data = response.json()
                
                # Extract content from response
                content = response_data.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                if not content:
                    error_msg = "Empty response content from LLM API"
                    _logger.error(
                        "Empty response content",
                        extra={
                            **log_context,
                            "product_name": product_name,
                            "response_data": response_data,
                        }
                    )
                    return {
                        "is_coffee": None,
                        "confidence": 0.0,
                        "reason": "",
                        "success": False,
                        "error": error_msg,
                    }
                
                # Parse JSON from content string
                try:
                    classification_result = json.loads(content)
                except json.JSONDecodeError as e:
                    error_msg = f"Invalid JSON response from LLM: {str(e)}"
                    _logger.error(
                        "Invalid JSON response",
                        extra={
                            **log_context,
                            "product_name": product_name,
                            "content": content[:200],  # Log first 200 chars
                            "error": str(e),
                        }
                    )
                    return {
                        "is_coffee": None,
                        "confidence": 0.0,
                        "reason": "",
                        "success": False,
                        "error": error_msg,
                    }
                
                # Extract and validate fields
                is_coffee = classification_result.get("is_coffee", False)
                confidence = classification_result.get("confidence", 0.0)
                reason = classification_result.get("reason", "")
                
                # Validate confidence score (0.0-1.0 range)
                if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
                    _logger.warning(
                        "Invalid confidence score, clamping to valid range",
                        extra={
                            **log_context,
                            "product_name": product_name,
                            "confidence": confidence,
                        }
                    )
                    confidence = max(0.0, min(1.0, float(confidence)))
                
                # Ensure boolean type for is_coffee
                is_coffee = bool(is_coffee)
                
                # Build classification result
                classification_result = {
                    "is_coffee": is_coffee,
                    "confidence": float(confidence),
                    "reason": str(reason),
                    "success": True,
                    "error": None,
                }
                
                # Store result in cache (async, doesn't block)
                # Cache storage errors are handled gracefully in _store_cache_result
                await _store_cache_result(cache_key, {
                    "is_coffee": is_coffee,
                    "confidence": float(confidence),
                    "reason": str(reason),
                })
                
                # Log successful classification
                _logger.info(
                    "Product classified",
                    extra={
                        **log_context,
                        "product_name": product_name,
                        "is_coffee": is_coffee,
                        "confidence": confidence,
                        "cache_stored": True,
                        "cache_key": cache_key,
                    }
                )
                
                # Return successful classification result
                return classification_result
                
        except httpx.HTTPStatusError as e:
            # HTTP error (non-429, already handled above)
            last_exception = e
            status_code = e.response.status_code if e.response else None
            
            # Check if retryable (5xx server errors)
            is_retryable = status_code is not None and 500 <= status_code < 600
            
            if not is_retryable or attempt >= max_attempts:
                error_dict = handle_api_error(e, {
                    **log_context,
                    "product_name": product_name,
                    "url": DEEPSEEK_API_ENDPOINT,
                })
                _logger.error(
                    "API error during classification",
                    extra={
                        **log_context,
                        "product_name": product_name,
                        "attempt": attempt,
                        "status_code": status_code,
                        "error": str(e),
                    }
                )
                return {
                    "is_coffee": None,
                    "confidence": 0.0,
                    "reason": "",
                    "success": False,
                    "error": error_dict.get("message", str(e)),
                }
            
            # Retry on 5xx errors
            delay = initial_delay * (2 ** (attempt - 1))
            _logger.warning(
                "Retrying after HTTP error",
                extra={
                    **log_context,
                    "product_name": product_name,
                    "attempt": attempt,
                    "delay": delay,
                    "status_code": status_code,
                }
            )
            await asyncio.sleep(delay)
            
        except (httpx.RequestError, httpx.TimeoutException, ConnectionError, TimeoutError) as e:
            # Network/connection errors (retryable)
            last_exception = e
            
            if attempt >= max_attempts:
                error_dict = handle_api_error(e, {
                    **log_context,
                    "product_name": product_name,
                    "url": DEEPSEEK_API_ENDPOINT,
                })
                _logger.error(
                    "Network error during classification",
                    extra={
                        **log_context,
                        "product_name": product_name,
                        "attempt": attempt,
                        "error": str(e),
                    }
                )
                return {
                    "is_coffee": None,
                    "confidence": 0.0,
                    "reason": "",
                    "success": False,
                    "error": error_dict.get("message", str(e)),
                }
            
            # Retry with exponential backoff
            delay = initial_delay * (2 ** (attempt - 1))
            _logger.warning(
                "Retrying after network error",
                extra={
                    **log_context,
                    "product_name": product_name,
                    "attempt": attempt,
                    "delay": delay,
                    "error": str(e),
                }
            )
            await asyncio.sleep(delay)
            
        except Exception as e:
            # Unexpected errors (not retryable)
            error_msg = f"Unexpected error during classification: {str(e)}"
            _logger.error(
                "Unexpected error during classification",
                extra={
                    **log_context,
                    "product_name": product_name,
                    "attempt": attempt,
                    "error": str(e),
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            return {
                "is_coffee": None,
                "confidence": 0.0,
                "reason": "",
                "success": False,
                "error": error_msg,
            }
    
    # This should never be reached, but included for type safety
    if last_exception:
        error_msg = f"All retry attempts exhausted: {str(last_exception)}"
        _logger.error(
            "All retry attempts exhausted",
            extra={
                **log_context,
                "product_name": product_name,
                "max_attempts": max_attempts,
                "error": str(last_exception),
            }
        )
        
        # Send Slack alert for critical API failure (AC: #9)
        # Only alert on critical failures (5xx, timeouts, connection errors), not rate limits
        try:
            is_critical_failure = (
                isinstance(last_exception, (httpx.HTTPStatusError, httpx.RequestError, 
                                          httpx.TimeoutException, ConnectionError, TimeoutError))
                and not (isinstance(last_exception, httpx.HTTPStatusError) 
                        and last_exception.response 
                        and last_exception.response.status_code == 429)  # Not rate limit
            )
            
            if is_critical_failure:
                alert_message = (
                    f"System failure: API failure for {DEEPSEEK_API_ENDPOINT} "
                    f"after {max_attempts} retries: {str(last_exception)}"
                )
                alert_context = {
                    "error_type": type(last_exception).__name__,
                    "error_message": str(last_exception),
                    "api_endpoint": DEEPSEEK_API_ENDPOINT,
                    "retry_count": max_attempts,
                }
                notifier = SlackNotifier()
                notifier.send_alert(level="error", message=alert_message, context=alert_context)
        except Exception as alert_error:
            # Don't let alert failures prevent error from being returned
            _logger.warning(
                f"Failed to send Slack alert for API failure: {str(alert_error)}",
                exc_info=True
            )
        
        return {
            "is_coffee": None,
            "confidence": 0.0,
            "reason": "",
            "success": False,
            "error": error_msg,
        }
    
    # Fallback (should never reach here)
    return {
        "is_coffee": None,
        "confidence": 0.0,
        "reason": "",
        "success": False,
        "error": "Unknown error during classification",
    }


# ============================================================================
# P0 Field Extraction (Epic 3 Story 3.1)
# ============================================================================

# Enum values for validation
# Source: docs/db/enums.md
# These values MUST match the database enum definitions exactly.
# 
# roast_level_enum: Used in coffees.roast_level column
# process_enum: Used in coffees.process column
# species_enum: Used in coffees.bean_species column
#
# If database enum values change, update these constants accordingly.

ROAST_LEVEL_ENUM_VALUES = [
    "light",           # Light roast
    "light_medium",    # Light medium roast
    "medium",          # Medium roast
    "medium_dark",     # Medium dark roast
    "dark"             # Dark roast
]

PROCESS_ENUM_VALUES = [
    "washed",                  # Washed process
    "natural",                 # Natural/dry process
    "honey",                   # Honey process
    "pulped_natural",          # Pulped natural process
    "monsooned",               # Monsooned process
    "wet_hulled",              # Wet hulled process
    "anaerobic",               # Anaerobic process
    "carbonic_maceration",     # Carbonic maceration
    "double_fermented",        # Double fermented process
    "experimental",            # Experimental process
    "other"                    # Other processing methods
]

SPECIES_ENUM_VALUES = [
    "arabica",                 # Arabica coffee species
    "robusta",                 # Robusta coffee species
    "liberica",                # Liberica coffee species
    "blend",                   # Blend of multiple species
    "arabica_80_robusta_20",   # 80% Arabica, 20% Robusta blend
    "arabica_70_robusta_30",   # 70% Arabica, 30% Robusta blend
    "arabica_60_robusta_40",   # 60% Arabica, 40% Robusta blend
    "arabica_50_robusta_50",   # 50% Arabica, 50% Robusta blend
    "robusta_80_arabica_20",   # 80% Robusta, 20% Arabica blend
    "arabica_chicory",         # Arabica coffee with chicory
    "robusta_chicory",         # Robusta coffee with chicory
    "blend_chicory",           # Mixed blend with chicory
    "filter_coffee_mix"        # Traditional South Indian filter coffee mix
]


def _infer_bean_species_from_grading(text: str) -> Optional[str]:
    """Infer bean species from coffee grading terms.
    
    Coffee grading terms like "AA", "AB", "PB" (Peaberry) typically indicate
    Arabica beans, especially in African and Indian coffee regions.
    
    Args:
        text: Product name or description text to analyze.
    
    Returns:
        "arabica" if grading terms found, None otherwise.
        
    Note:
        - Checks for standalone grading terms (not part of other words)
        - Common patterns: "AA", "AB", "PB", "AA lot", "AB grade", etc.
        - Only infers if no explicit species is mentioned
    """
    if not text:
        return None
    
    text_lower = text.lower()
    
    # Check for coffee grading terms that typically indicate Arabica
    # Pattern: standalone "AA", "AB", "PB" (not part of other words)
    grading_patterns = [
        r'\baa\b',  # AA grade
        r'\bab\b',  # AB grade
        r'\bpb\b',  # PB (Peaberry)
        r'\baa\s+lot',  # "AA lot"
        r'\bab\s+lot',  # "AB lot"
        r'\bpb\s+lot',  # "PB lot"
        r'\baa\s+grade',  # "AA grade"
        r'\bab\s+grade',  # "AB grade"
        r'\bpeaberry\b',  # "Peaberry" (explicit)
    ]
    
    for pattern in grading_patterns:
        if re.search(pattern, text_lower):
            return "arabica"
    
    return None


def check_existing_extraction(artifact_id: str, field_type: str) -> Optional[Dict]:
    """Check for existing extraction from Epic 2 in enrichments table.
    
    Queries enrichments table for existing extraction: field = field_type 
    and artifact_id = artifact_id. Parses llm_result JSON and returns the 
    full extraction data as a dictionary.
    
    This is a generic helper function that works for any field type (p0_fields, 
    p1_fields, p2_fields, etc.). The caller is responsible for extracting 
    specific fields from the returned dictionary.
    
    Args:
        artifact_id: UUID string linking to scrape_artifacts.id.
        field_type: Field type to check (e.g., "p0_fields", "p1_fields").
    
    Returns:
        Dictionary with existing extraction data if found (the full llm_result dict).
        The dictionary structure depends on the field_type:
        - For "p0_fields": {"roast_level": ..., "process": ..., "bean_species": ..., "confidence": ...}
        - For "p1_fields": {"flavor_notes": ..., "regions": ..., "tags": ..., "roast_style": ..., "confidence": ...}
        None if not found.
        
    Note:
        - Uses direct Supabase client call (not RPC function)
        - Handles database errors gracefully (returns None, logs warning)
        - Returns None if llm_result JSON parsing fails
        - Returns the full llm_result dict (caller extracts specific fields)
    """
    try:
        supabase = get_client()
        
        # Query enrichments table for existing extraction
        response = supabase.table("enrichments").select("*").eq("artifact_id", artifact_id).eq("field", field_type).execute()
        
        # Check if existing extraction found
        if response.data and len(response.data) > 0:
            enrichment = response.data[0]
            llm_result = enrichment.get("llm_result")
            
            # Parse llm_result JSON
            if isinstance(llm_result, str):
                llm_result = json.loads(llm_result)
            elif isinstance(llm_result, dict):
                # Already a dict, use as-is
                pass
            else:
                _logger.warning(
                    "Invalid llm_result type in existing extraction",
                    extra={
                        "artifact_id": artifact_id,
                        "field_type": field_type,
                        "llm_result_type": type(llm_result).__name__,
                    }
                )
                return None
            
            # Return the full llm_result dict (caller extracts specific fields)
            return llm_result
        
        # No existing extraction found
        return None
        
    except Exception as e:
        # Database errors are handled gracefully (don't block extraction)
        _logger.warning(
            "Failed to check existing extraction",
            extra={
                "artifact_id": artifact_id,
                "field_type": field_type,
                "error": str(e),
                "fallback": "extract_all_fields",
            }
        )
        return None


async def _check_cache_p0(cache_key: str) -> Optional[Dict]:
    """Check llm_cache table for cached P0 extraction response.
    
    Queries llm_cache table for existing cache entry: key = cache_key 
    and expires_at > now(). Returns cached response JSON or None if cache miss/expired.
    
    Args:
        cache_key: MD5 hash string cache key.
    
    Returns:
        Dictionary with cached P0 extraction result if found:
        {
            "roast_level": Optional[str],
            "process": Optional[str],
            "bean_species": Optional[str],
            "confidence": float,
            "raw_response": str,
        }
        None if cache miss or expired.
        
    Note:
        - Cache errors are handled gracefully (returns None, logs warning)
        - Cache lookup is fast (<100ms expected)
        - Only returns non-expired cache entries (expires_at > NOW())
    """
    try:
        supabase = get_client()
        
        # Query cache table for valid (non-expired) entry
        response = supabase.table("llm_cache").select("*").eq("key", cache_key).gt("expires_at", datetime.now(UTC).isoformat()).execute()
        
        # Check if cache hit
        if response.data and len(response.data) > 0:
            cache_entry = response.data[0]
            # Parse cached value (stored as JSON string)
            cached_value = json.loads(cache_entry["value"])
            return cached_value
        
        # Cache miss
        return None
        
    except Exception as e:
        # Cache errors are handled gracefully (don't block extraction)
        _logger.warning(
            "Cache lookup failed for P0 extraction",
            extra={
                "cache_key": cache_key,
                "error": str(e),
                "fallback": "api_call",
            }
        )
        return None


async def _store_cache_p0(cache_key: str, llm_response: Dict, ttl_days: int = 30) -> None:
    """Store P0 extraction LLM response in llm_cache table with 30-day TTL.
    
    Stores result asynchronously (doesn't block extraction).
    Cache errors are handled gracefully (logged, don't raise).
    
    Args:
        cache_key: MD5 hash string cache key.
        llm_response: LLM response dictionary:
            {
                "roast_level": Optional[str],
                "process": Optional[str],
                "bean_species": Optional[str],
                "confidence": float,
                "raw_response": str,
            }
        ttl_days: Cache TTL in days (default: 30 days).
        
    Note:
        - Cache storage is async (doesn't block extraction)
        - Cache errors are handled gracefully (log error, don't raise)
        - Stores result as JSON string in llm_cache.value column
        - Calculates expires_at as NOW() + ttl_days
    """
    try:
        supabase = get_client()
        
        # Calculate expiration time
        expires_at = datetime.now(UTC) + timedelta(days=ttl_days)
        
        # Store cache entry (upsert to handle duplicate keys)
        supabase.table("llm_cache").upsert({
            "key": cache_key,
            "value": json.dumps(llm_response),
            "expires_at": expires_at.isoformat(),
        }).execute()
        
        _logger.debug(
            "P0 extraction cache stored",
            extra={
                "cache_key": cache_key,
                "expires_at": expires_at.isoformat(),
            }
        )
        
    except Exception as e:
        # Cache storage errors are handled gracefully (don't block extraction)
        _logger.warning(
            "P0 extraction cache storage failed",
            extra={
                "cache_key": cache_key,
                "error": str(e),
            }
        )


def _validate_enum(value: Optional[str], enum_type: str) -> Optional[str]:
    """Validate extracted value against database enum.
    
    Validates extracted value against enum values from database:
    - roast_level_enum: light, light_medium, medium, medium_dark, dark
    - process_enum: washed, natural, honey, pulped_natural, monsooned, wet_hulled, 
                    anaerobic, carbonic_maceration, double_fermented, experimental, other
    - species_enum: arabica, robusta, liberica, blend, arabica_80_robusta_20, etc.
    
    Args:
        value: Extracted field value to validate (can be None).
        enum_type: Enum type to validate against ("roast_level", "process", "bean_species").
    
    Returns:
        Validated enum value if valid, None if invalid or None.
        
    Note:
        - Logs warnings for invalid enum values (doesn't fail extraction)
        - Returns None for invalid enum values (doesn't raise exceptions)
        - Case-insensitive matching (converts to lowercase)
    """
    if value is None:
        return None
    
    # Normalize value to lowercase for comparison
    value_lower = value.lower().strip()
    
    # Get enum values based on type
    if enum_type == "roast_level":
        enum_values = ROAST_LEVEL_ENUM_VALUES
    elif enum_type == "process":
        enum_values = PROCESS_ENUM_VALUES
    elif enum_type == "bean_species":
        enum_values = SPECIES_ENUM_VALUES
    else:
        _logger.warning(
            "Unknown enum type for validation",
            extra={
                "enum_type": enum_type,
                "value": value,
            }
        )
        return None
    
    # Check if value matches enum (case-insensitive)
    for enum_value in enum_values:
        if value_lower == enum_value.lower():
            return enum_value
    
    # Invalid enum value - log warning but don't fail
    _logger.warning(
        "Invalid enum value",
        extra={
            "enum_type": enum_type,
            "value": value,
            "valid_values": enum_values,
        }
    )
    return None


async def _store_enrichment(artifact_id: str, field: str, llm_result: Dict, confidence_score: float) -> str:
    """Store enrichment in enrichments table using direct Supabase client call.
    
    Stores enrichment with artifact_id linking to scrape_artifacts.id.
    Generates unique enrichment_id UUID. Sets applied = False initially 
    (applied in Epic 4).
    
    Args:
        artifact_id: UUID string linking to scrape_artifacts.id.
        field: Field type ("p0_fields", "p1_fields", "p2_fields", or specific field name).
        llm_result: Extracted data as dictionary (will be stored as JSON).
        confidence_score: Confidence score (0.0-1.0, average of field confidences).
    
    Returns:
        enrichment_id (UUID string).
        
    Note:
        - Uses direct Supabase client call (not RPC function, by design)
        - Handles existing enrichment: Updates existing or stores additional enrichment
        - Handles database errors gracefully (logs error, raises exception for caller to handle)
    """
    try:
        supabase = get_client()
        
        # Generate unique enrichment_id
        enrichment_id = str(uuid.uuid4())
        
        # Store enrichment
        supabase.table("enrichments").insert({
            "artifact_id": artifact_id,
            "enrichment_id": enrichment_id,
            "field": field,
            "llm_result": llm_result,  # Supabase client handles JSON serialization
            "confidence_score": confidence_score,
            "applied": False,  # Applied in Epic 4
        }).execute()
        
        _logger.debug(
            "Enrichment stored",
            extra={
                "artifact_id": artifact_id,
                "enrichment_id": enrichment_id,
                "field": field,
                "confidence_score": confidence_score,
            }
        )
        
        return enrichment_id
        
    except Exception as e:
        # Database errors are logged and re-raised for caller to handle
        _logger.error(
            "Failed to store enrichment",
            extra={
                "artifact_id": artifact_id,
                "field": field,
                "error": str(e),
            },
            exc_info=True,
        )
        raise


async def extract_p0_fields_fallback(
    markdown: str,
    product_name: str,
    product_description: str,
    artifact_id: str,
    existing_extraction: Optional[Dict] = None,
    roaster_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Dict:
    """Extract P0 fields (roast level, process, bean species) using LLM fallback extraction.
    
    This function implements fallback LLM extraction for P0 fields when primary 
    extraction (Epic 2) has gaps. It checks existing extraction from Epic 2 in 
    enrichments table, identifies missing fields, and only extracts missing fields 
    via direct DeepSeek LLM call. Merges fallback extraction with existing extraction.
    
    Extraction Flow:
    1. Check existing extraction from Epic 2 in enrichments table
    2. If existing extraction found: Parse llm_result JSON, identify missing fields
    3. If all fields present: Return existing extraction, skip LLM call
    4. If some fields missing: Extract only missing fields via direct DeepSeek LLM call
    5. Merge fallback extraction with existing extraction (preserves existing fields, adds missing ones)
    6. Validate extracted values against database enums
    7. Store enrichment in enrichments table
    8. Return merged extraction result
    
    Args:
        markdown: Markdown content from Epic 2 (first 2000 chars used, token-efficient).
        product_name: Product name from platform API.
        product_description: Product description from platform API (full text used).
        artifact_id: UUID string linking to scrape_artifacts.id.
        existing_extraction: Optional existing extraction dictionary (if already checked).
        roaster_id: Optional roaster ID for logging context.
        run_id: Optional run ID for logging context.
    
    Returns:
        Dictionary with the following structure:
        {
            "roast_level": Optional[str],  # Enum value or None
            "process": Optional[str],  # Enum value or None
            "bean_species": Optional[str],  # Enum value or None
            "confidence": float,  # 0.0-1.0, average of field confidences
            "raw_response": str,  # Raw LLM response
            "success": bool,  # True if extraction succeeded, False on error
            "error": Optional[str],  # Error message if success is False
        }
        
        On error, returns:
        {
            "success": False,
            "error": error_message,
            "roast_level": None,
            "process": None,
            "bean_species": None,
            "confidence": 0.0,
            "raw_response": "",
        }
        
    Note:
        - Function only processes products where is_coffee = true (filtered in Epic 2)
        - Uses markdown content (not raw HTML) to reduce token costs by 40-60%
        - Checks LLM cache before API call (cache key: md5(markdown[:2000] + product_name + product_description[:500]))
        - Validates extracted values against database enums (logs warnings for invalid values, doesn't fail)
        - Retries up to 3 times with exponential backoff (1s, 2s, 4s) for API failures
        - All errors are returned in response dict (never raises exceptions)
        - Cost target: <$0.01 per product (with caching, markdown usage)
        - Accuracy target: 95%+ for P0 fields
        
    Example:
        >>> result = await extract_p0_fields_fallback(
        ...     markdown="# Ethiopian Yirgacheffe\\n\\nLight roast, washed process...",
        ...     product_name="Ethiopian Yirgacheffe",
        ...     product_description="Single origin coffee from Ethiopia",
        ...     artifact_id="123e4567-e89b-12d3-a456-426614174000"
        ... )
        >>> print(result["roast_level"])  # "light"
        >>> print(result["process"])  # "washed"
        >>> print(result["bean_species"])  # "arabica"
    """
    # Build logging context
    log_context = {}
    if roaster_id:
        log_context["roaster_id"] = roaster_id
    if run_id:
        log_context["run_id"] = run_id
    log_context["artifact_id"] = artifact_id
    log_context["product_name"] = product_name
    
    # Log extraction attempt
    _logger.info(
        "Extracting P0 fields",
        extra={
            **log_context,
            "status": "extracting",
        }
    )
    
    # Input validation
    # Note: is_coffee check should be done before calling this function (filtered in Epic 2)
    # We log a warning if markdown is missing, but don't fail
    if not markdown or not markdown.strip():
        _logger.warning(
            "Markdown content missing for P0 extraction",
            extra={
                **log_context,
            }
        )
        # Continue with empty markdown (will use product_name and description only)
        markdown = ""
    
    # Validate product_name and product_description are strings (handle None gracefully)
    product_name = product_name or ""
    product_description = product_description or ""
    
    # Validate artifact_id exists in scrape_artifacts table (log warning if not found, doesn't fail)
    try:
        supabase = get_client()
        artifact_check = supabase.table("scrape_artifacts").select("id").eq("id", artifact_id).execute()
        if not artifact_check.data or len(artifact_check.data) == 0:
            _logger.warning(
                "Artifact ID not found in scrape_artifacts table",
                extra={
                    **log_context,
                }
            )
    except Exception as e:
        _logger.warning(
            "Failed to validate artifact_id",
            extra={
                **log_context,
                "error": str(e),
            }
        )
    
    # Step 1: Check existing extraction from Epic 2
    if existing_extraction is None:
        existing_extraction_data = check_existing_extraction(artifact_id, "p0_fields")
    else:
        existing_extraction_data = existing_extraction
    
    # If existing extraction found, parse and identify missing fields
    existing_fields = {}
    missing_fields = []
    p0_fields = ["roast_level", "process", "bean_species"]
    
    if existing_extraction_data:
        existing_fields = {
            "roast_level": existing_extraction_data.get("roast_level"),
            "process": existing_extraction_data.get("process"),
            "bean_species": existing_extraction_data.get("bean_species"),
        }
        
        # Identify missing fields (where value is None)
        for field in p0_fields:
            if existing_fields.get(field) is None:
                missing_fields.append(field)
        
        # If all fields present, return existing extraction
        if not missing_fields:
            _logger.info(
                "P0 fields already extracted, using existing extraction",
                extra={
                    **log_context,
                    "p0_roast_level": existing_fields.get("roast_level"),
                    "p0_process": existing_fields.get("process"),
                    "p0_bean_species": existing_fields.get("bean_species"),
                    "confidence": existing_extraction_data.get("confidence", 0.0),
                    "source": "existing",
                }
            )
            return {
                "roast_level": existing_fields.get("roast_level"),
                "process": existing_fields.get("process"),
                "bean_species": existing_fields.get("bean_species"),
                "confidence": existing_extraction_data.get("confidence", 0.0),
                "raw_response": json.dumps(existing_extraction_data) if isinstance(existing_extraction_data, dict) else str(existing_extraction_data),
                "success": True,
                "error": None,
            }
    else:
        # No existing extraction - all fields are missing
        missing_fields = p0_fields
    
    # Step 2: Generate cache key and check cache
    # Cache key: md5(f"p0_{markdown[:2000]}{product_name}{product_description[:500]}".encode()).hexdigest()
    # Prefix "p0_" ensures P0 and P1 cache entries don't collide
    markdown_truncated = markdown[:2000] if markdown else ""
    description_truncated = product_description[:500] if product_description else ""
    cache_input = f"p0_{markdown_truncated}{product_name}{description_truncated}".encode()
    cache_key = hashlib.md5(cache_input).hexdigest()
    
    cached_result = await _check_cache_p0(cache_key)
    if cached_result:
        # Cache hit - merge with existing extraction (if any)
        _logger.info(
            "P0 extraction cache hit",
            extra={
                **log_context,
                "cache_key": cache_key,
                "cache_hit": True,
            }
        )
        
        # Merge cached result with existing fields (preserve existing, add from cache)
        merged_result = {**existing_fields}
        # If no existing fields, use all fields from cache; otherwise only add missing fields
        if not existing_fields:
            # No existing extraction - use all fields from cache
            for field in p0_fields:
                if field in cached_result:
                    merged_result[field] = cached_result.get(field)
        else:
            # Existing extraction - only add missing fields from cache
            for field in missing_fields:
                if field in cached_result:
                    merged_result[field] = cached_result.get(field)
        
        # Validate enum values
        validated_result = {
            "roast_level": _validate_enum(merged_result.get("roast_level"), "roast_level"),
            "process": _validate_enum(merged_result.get("process"), "process"),
            "bean_species": _validate_enum(merged_result.get("bean_species"), "bean_species"),
        }
        
        # Calculate confidence (average of field confidences, or use cached confidence)
        confidence = cached_result.get("confidence", 0.0)
        
        # Store enrichment (merged result)
        try:
            await _store_enrichment(
                artifact_id,
                "p0_fields",
                validated_result,
                confidence,
            )
        except Exception as e:
            _logger.warning(
                "Failed to store enrichment from cache",
                extra={
                    **log_context,
                    "error": str(e),
                }
            )
        
        _logger.info(
            "P0 fields extracted from cache",
            extra={
                **log_context,
                "p0_roast_level": validated_result.get("roast_level"),
                "p0_process": validated_result.get("process"),
                "p0_bean_species": validated_result.get("bean_species"),
                "confidence": confidence,
                "source": "cache",
            }
        )
        
        return {
            "roast_level": validated_result.get("roast_level"),
            "process": validated_result.get("process"),
            "bean_species": validated_result.get("bean_species"),
            "confidence": confidence,
            "raw_response": cached_result.get("raw_response", ""),
            "success": True,
            "error": None,
        }
    
    # Step 3: Cache miss - call DeepSeek LLM API
    _logger.info(
        "P0 extraction cache miss, calling LLM API",
        extra={
            **log_context,
            "cache_key": cache_key,
            "cache_hit": False,
            "missing_fields": missing_fields if missing_fields else "all_fields",
        }
    )
    
    # Get API key
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        error_msg = "DEEPSEEK_API_KEY environment variable not set (required for P0 extraction)"
        _logger.error(
            "API key missing",
            extra={
                **log_context,
                "error": error_msg,
            }
        )
        return {
            "success": False,
            "error": error_msg,
            "roast_level": None,
            "process": None,
            "bean_species": None,
            "confidence": 0.0,
            "raw_response": "",
        }
    
    # Build extraction prompt
    # If existing extraction, prompt to extract only missing fields
    if missing_fields:
        fields_to_extract = ", ".join(missing_fields)
        extraction_instruction = f"Extract only the following missing fields: {fields_to_extract}. Do not extract fields that are already known."
    else:
        extraction_instruction = "Extract all P0 fields: roast_level, process, bean_species."
    
    system_prompt = "You are a coffee product data extraction expert. Extract P0 fields (roast level, process, bean species) from product information."
    user_prompt = f"""Extract P0 fields (roast level, process, bean species) from this coffee product.

Product Name: {product_name}
Product Description: {product_description}
Markdown Content (first 2000 chars): {markdown_truncated}

{extraction_instruction}

**Important Coffee Grading Context:**
- Coffee grading terms like "AA", "AB", "PB" (Peaberry) typically indicate Arabica beans
- "AA" is a common grading term for high-quality Arabica beans, especially in African and Indian coffee regions
- If you see grading terms like "AA", "AB", "PB" without explicit species mention, infer "arabica"
- "Robusta" beans are typically not graded with AA/AB/PB terms

Return your response as JSON with the following structure:
{{
    "roast_level": "light" | "light_medium" | "medium" | "medium_dark" | "dark" | null,
    "process": "washed" | "natural" | "honey" | "pulped_natural" | "monsooned" | "wet_hulled" | "anaerobic" | "carbonic_maceration" | "double_fermented" | "experimental" | "other" | null,
    "bean_species": "arabica" | "robusta" | "liberica" | "blend" | "arabica_80_robusta_20" | "arabica_70_robusta_30" | "arabica_60_robusta_40" | "arabica_50_robusta_50" | "robusta_80_arabica_20" | "arabica_chicory" | "robusta_chicory" | "blend_chicory" | "filter_coffee_mix" | null,
    "confidence": 0.0-1.0
}}

If a field cannot be determined from the provided information, set it to null."""
    
    # Build request payload
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,  # Low temperature for consistent extraction
    }
    
    # Build request headers
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    # Retry logic with exponential backoff (async version)
    max_attempts = 3
    initial_delay = 1.0
    last_exception = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            # Make async HTTP request
            async with httpx.AsyncClient(timeout=DEEPSEEK_TIMEOUT) as client:
                response = await client.post(
                    DEEPSEEK_API_ENDPOINT,
                    json=payload,
                    headers=headers,
                )
                
                # Handle rate limit (HTTP 429)
                if response.status_code == 429:
                    if attempt < max_attempts:
                        delay = initial_delay * (2 ** (attempt - 1))
                        _logger.warning(
                            "Rate limited, retrying",
                            extra={
                                **log_context,
                                "attempt": attempt,
                                "delay": delay,
                                "status_code": 429,
                            }
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        error_msg = f"Rate limited after {max_attempts} attempts"
                        _logger.error(
                            "Rate limit exceeded",
                            extra={
                                **log_context,
                                "attempt": attempt,
                                "status_code": 429,
                            }
                        )
                        return {
                            "success": False,
                            "error": error_msg,
                            "roast_level": None,
                            "process": None,
                            "bean_species": None,
                            "confidence": 0.0,
                            "raw_response": "",
                        }
                
                # Raise for other HTTP errors
                response.raise_for_status()
                
                # Parse response JSON
                response_data = response.json()
                
                # Extract content from response
                content = response_data.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                if not content:
                    error_msg = "Empty response content from LLM API"
                    _logger.error(
                        "Empty response content",
                        extra={
                            **log_context,
                            "response_data": response_data,
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "roast_level": None,
                        "process": None,
                        "bean_species": None,
                        "confidence": 0.0,
                        "raw_response": "",
                    }
                
                # Parse JSON from content string
                try:
                    llm_result = json.loads(content)
                except json.JSONDecodeError as e:
                    error_msg = f"Invalid JSON response from LLM: {str(e)}"
                    _logger.error(
                        "Invalid JSON response",
                        extra={
                            **log_context,
                            "content": content[:200],  # Log first 200 chars
                            "error": str(e),
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "roast_level": None,
                        "process": None,
                        "bean_species": None,
                        "confidence": 0.0,
                        "raw_response": content,
                    }
                
                # Extract P0 fields from LLM response
                # If existing extraction, only extract missing fields
                extracted_fields = {}
                if missing_fields:
                    # Only extract missing fields
                    for field in missing_fields:
                        extracted_fields[field] = llm_result.get(field)
                else:
                    # Extract all fields
                    extracted_fields = {
                        "roast_level": llm_result.get("roast_level"),
                        "process": llm_result.get("process"),
                        "bean_species": llm_result.get("bean_species"),
                    }
                
                # Merge with existing extraction (preserve existing fields, add missing ones)
                merged_fields = {**existing_fields}
                for field, value in extracted_fields.items():
                    if value is not None:  # Only add non-None values
                        merged_fields[field] = value
                
                # Post-process: Infer bean_species from grading terms if still missing
                if merged_fields.get("bean_species") is None:
                    # Check product name and description for grading terms
                    combined_text = f"{product_name} {product_description} {markdown_truncated}"
                    inferred_species = _infer_bean_species_from_grading(combined_text)
                    if inferred_species:
                        merged_fields["bean_species"] = inferred_species
                        _logger.debug(
                            "Inferred bean species from grading term",
                            extra={
                                **log_context,
                                "inferred_species": inferred_species,
                                "source": "grading_term_inference",
                            }
                        )
                
                # Validate enum values
                validated_result = {
                    "roast_level": _validate_enum(merged_fields.get("roast_level"), "roast_level"),
                    "process": _validate_enum(merged_fields.get("process"), "process"),
                    "bean_species": _validate_enum(merged_fields.get("bean_species"), "bean_species"),
                }
                
                # Calculate confidence (average of field confidences, or use LLM confidence)
                confidence = llm_result.get("confidence", 0.0)
                if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
                    confidence = 0.0
                
                # Store cache after API call
                await _store_cache_p0(cache_key, {
                    "roast_level": validated_result.get("roast_level"),
                    "process": validated_result.get("process"),
                    "bean_species": validated_result.get("bean_species"),
                    "confidence": confidence,
                    "raw_response": content,
                })
                
                # Store enrichment (merged result)
                try:
                    await _store_enrichment(
                        artifact_id,
                        "p0_fields",
                        validated_result,
                        confidence,
                    )
                except Exception as e:
                    _logger.warning(
                        "Failed to store enrichment after LLM extraction",
                        extra={
                            **log_context,
                            "error": str(e),
                        }
                    )
                
                # Log extraction results
                source = "fallback" if existing_fields else "new"
                _logger.info(
                    "P0 fields extracted",
                    extra={
                        **log_context,
                        "p0_roast_level": validated_result.get("roast_level"),
                        "p0_process": validated_result.get("process"),
                        "p0_bean_species": validated_result.get("bean_species"),
                        "confidence": confidence,
                        "source": source,
                        "cache_stored": True,
                    }
                )
                
                # Log low confidence extractions as warnings
                if confidence < 0.7:
                    _logger.warning(
                        "Low confidence P0 extraction",
                        extra={
                            **log_context,
                            "confidence": confidence,
                            "p0_roast_level": validated_result.get("roast_level"),
                            "p0_process": validated_result.get("process"),
                            "p0_bean_species": validated_result.get("bean_species"),
                        }
                    )
                
                # Return successful extraction result
                return {
                    "roast_level": validated_result.get("roast_level"),
                    "process": validated_result.get("process"),
                    "bean_species": validated_result.get("bean_species"),
                    "confidence": confidence,
                    "raw_response": content,
                    "success": True,
                    "error": None,
                }
                
        except httpx.HTTPStatusError as e:
            # HTTP error (non-429, already handled above)
            last_exception = e
            status_code = e.response.status_code if e.response else None
            
            # Check if retryable (5xx server errors)
            is_retryable = status_code is not None and 500 <= status_code < 600
            
            if not is_retryable or attempt >= max_attempts:
                error_dict = handle_api_error(e, {
                    **log_context,
                    "url": DEEPSEEK_API_ENDPOINT,
                })
                _logger.error(
                    "API error during P0 extraction",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "status_code": status_code,
                        "error": str(e),
                    }
                )
                return {
                    "success": False,
                    "error": error_dict.get("message", str(e)),
                    "roast_level": None,
                    "process": None,
                    "bean_species": None,
                    "confidence": 0.0,
                    "raw_response": "",
                }
            
            # Retry on 5xx errors
            delay = initial_delay * (2 ** (attempt - 1))
            _logger.warning(
                "Retrying after HTTP error",
                extra={
                    **log_context,
                    "attempt": attempt,
                    "delay": delay,
                    "status_code": status_code,
                }
            )
            await asyncio.sleep(delay)
            
        except (httpx.RequestError, httpx.TimeoutException, ConnectionError, TimeoutError) as e:
            # Network/connection errors (retryable)
            last_exception = e
            
            if attempt >= max_attempts:
                error_dict = handle_api_error(e, {
                    **log_context,
                    "url": DEEPSEEK_API_ENDPOINT,
                })
                _logger.error(
                    "Network error during P0 extraction",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "error": str(e),
                    }
                )
                return {
                    "success": False,
                    "error": error_dict.get("message", str(e)),
                    "roast_level": None,
                    "process": None,
                    "bean_species": None,
                    "confidence": 0.0,
                    "raw_response": "",
                }
            
            # Retry with exponential backoff
            delay = initial_delay * (2 ** (attempt - 1))
            _logger.warning(
                "Retrying after network error",
                extra={
                    **log_context,
                    "attempt": attempt,
                    "delay": delay,
                    "error": str(e),
                }
            )
            await asyncio.sleep(delay)
            
        except Exception as e:
            # Unexpected errors (not retryable)
            error_msg = f"Unexpected error during P0 extraction: {str(e)}"
            _logger.error(
                "Unexpected error during P0 extraction",
                extra={
                    **log_context,
                    "attempt": attempt,
                    "error": str(e),
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            return {
                "success": False,
                "error": error_msg,
                "roast_level": None,
                "process": None,
                "bean_species": None,
                "confidence": 0.0,
                "raw_response": "",
            }
    
    # This should never be reached, but included for type safety
    if last_exception:
        error_msg = f"All retry attempts exhausted: {str(last_exception)}"
        _logger.error(
            "All retry attempts exhausted",
            extra={
                **log_context,
                "max_attempts": max_attempts,
                "error": str(last_exception),
            }
        )
        
        # Send Slack alert for critical API failure (AC: #9)
        # Only alert on critical failures (5xx, timeouts, connection errors), not rate limits
        try:
            is_critical_failure = (
                isinstance(last_exception, (httpx.HTTPStatusError, httpx.RequestError, 
                                          httpx.TimeoutException, ConnectionError, TimeoutError))
                and not (isinstance(last_exception, httpx.HTTPStatusError) 
                        and last_exception.response 
                        and last_exception.response.status_code == 429)  # Not rate limit
            )
            
            if is_critical_failure:
                alert_message = (
                    f"System failure: API failure for {DEEPSEEK_API_ENDPOINT} "
                    f"after {max_attempts} retries: {str(last_exception)}"
                )
                alert_context = {
                    "error_type": type(last_exception).__name__,
                    "error_message": str(last_exception),
                    "api_endpoint": DEEPSEEK_API_ENDPOINT,
                    "retry_count": max_attempts,
                }
                notifier = SlackNotifier()
                notifier.send_alert(level="error", message=alert_message, context=alert_context)
        except Exception as alert_error:
            # Don't let alert failures prevent error from being returned
            _logger.warning(
                f"Failed to send Slack alert for API failure: {str(alert_error)}",
                exc_info=True
            )
        
        return {
            "success": False,
            "error": error_msg,
            "roast_level": None,
            "process": None,
            "bean_species": None,
            "confidence": 0.0,
            "raw_response": "",
        }
    
    # Fallback (should never reach here)
    return {
        "success": False,
        "error": "Unknown error during P0 extraction",
        "roast_level": None,
        "process": None,
        "bean_species": None,
        "confidence": 0.0,
        "raw_response": "",
    }


# ============================================================================
# P1 Field Extraction (Epic 3 Story 3.2)
# ============================================================================

async def _check_cache_p1(cache_key: str) -> Optional[Dict]:
    """Check llm_cache table for cached P1 extraction response.
    
    Queries llm_cache table for existing cache entry: key = cache_key 
    and expires_at > now(). Returns cached response JSON or None if cache miss/expired.
    
    Args:
        cache_key: MD5 hash string cache key.
    
    Returns:
        Dictionary with cached P1 extraction result if found:
        {
            "flavor_notes": Optional[List[str]],
            "regions": Optional[List[str]],
            "tags": Optional[List[str]],
            "roast_style": Optional[str],
            "confidence": float,
            "raw_response": str,
        }
        None if cache miss or expired.
        
    Note:
        - Cache errors are handled gracefully (returns None, logs warning)
        - Cache lookup is fast (<100ms expected)
        - Only returns non-expired cache entries (expires_at > NOW())
    """
    try:
        supabase = get_client()
        
        # Query cache table for valid (non-expired) entry
        response = supabase.table("llm_cache").select("*").eq("key", cache_key).gt("expires_at", datetime.now(UTC).isoformat()).execute()
        
        # Check if cache hit
        if response.data and len(response.data) > 0:
            cache_entry = response.data[0]
            # Parse cached value (stored as JSON string)
            cached_value = json.loads(cache_entry["value"])
            return cached_value
        
        # Cache miss
        return None
        
    except Exception as e:
        # Cache errors are handled gracefully (don't block extraction)
        _logger.warning(
            "Cache lookup failed for P1 extraction",
            extra={
                "cache_key": cache_key,
                "error": str(e),
                "fallback": "api_call",
            }
        )
        return None


async def _store_cache_p1(cache_key: str, llm_response: Dict, ttl_days: int = 30) -> None:
    """Store P1 extraction LLM response in llm_cache table with 30-day TTL.
    
    Stores result asynchronously (doesn't block extraction).
    Cache errors are handled gracefully (logged, don't raise).
    
    Args:
        cache_key: MD5 hash string cache key.
        llm_response: LLM response dictionary:
            {
                "flavor_notes": Optional[List[str]],
                "regions": Optional[List[str]],
                "tags": Optional[List[str]],
                "roast_style": Optional[str],
                "confidence": float,
                "raw_response": str,
            }
        ttl_days: Cache TTL in days (default: 30 days).
        
    Note:
        - Cache storage is async (doesn't block extraction)
        - Cache errors are handled gracefully (log error, don't raise)
        - Stores result as JSON string in llm_cache.value column
        - Calculates expires_at as NOW() + ttl_days
    """
    try:
        supabase = get_client()
        
        # Calculate expiration time
        expires_at = datetime.now(UTC) + timedelta(days=ttl_days)
        
        # Store cache entry (upsert to handle duplicate keys)
        supabase.table("llm_cache").upsert({
            "key": cache_key,
            "value": json.dumps(llm_response),
            "expires_at": expires_at.isoformat(),
        }).execute()
        
        _logger.debug(
            "P1 extraction cache stored",
            extra={
                "cache_key": cache_key,
                "expires_at": expires_at.isoformat(),
            }
        )
        
    except Exception as e:
        # Cache storage errors are handled gracefully (don't block extraction)
        _logger.warning(
            "P1 extraction cache storage failed",
            extra={
                "cache_key": cache_key,
                "error": str(e),
            }
        )


async def _validate_and_upsert_flavor_notes(flavor_notes: Optional[List[str]]) -> List[str]:
    """Validate flavor notes against flavor_notes table and create if needed.
    
    For each flavor note in the list, checks if it exists in the flavor_notes table.
    If not found, creates it via rpc_upsert_flavor_note(). Returns list of validated
    flavor note names (or IDs if needed).
    
    Args:
        flavor_notes: Optional list of flavor note names (e.g., ["chocolate", "nutty"]).
    
    Returns:
        List of validated flavor note names (same as input if all valid).
        
    Note:
        - Handles None/empty lists gracefully (returns empty list)
        - Logs warnings for flavor note creation failures (doesn't fail extraction)
        - Uses rpc_upsert_flavor_note() from src.database.rpc_calls
        - Flavor notes are stored by name (key is normalized from name)
    """
    if not flavor_notes or len(flavor_notes) == 0:
        return []
    
    validated_notes = []
    
    for note_name in flavor_notes:
        if not note_name or not isinstance(note_name, str) or not note_name.strip():
            _logger.warning(
                "Invalid flavor note name (skipping)",
                extra={
                    "note_name": note_name,
                    "note_type": type(note_name).__name__,
                }
            )
            continue
        
        note_name_clean = note_name.strip()
        
        try:
            # Check if flavor note exists in flavor_notes table
            # Query strategy: Normalize input to lowercase, then query by key (exact match) first,
            # fallback to label (case-insensitive ILIKE) if key doesn't match.
            # This approach prioritizes performance (exact key match is fastest) while maintaining
            # flexibility for case variations in labels.
            supabase = get_client()
            note_name_normalized = note_name_clean.lower().strip()
            
            # Try key first (exact match, lowercase) - most performant
            key_response = supabase.table("flavor_notes").select("id, key, label").eq("key", note_name_normalized).execute()
            if key_response.data and len(key_response.data) > 0:
                response = key_response
            else:
                # Fallback: Try label (case-insensitive ILIKE) for flexibility
                # Note: ILIKE with % wildcards is slower but handles case variations
                response = supabase.table("flavor_notes").select("id, key, label").ilike("label", f"%{note_name_clean}%").execute()
            
            if response.data and len(response.data) > 0:
                # Flavor note exists
                validated_notes.append(note_name_clean)
                _logger.debug(
                    "Flavor note found in database",
                    extra={
                        "note_name": note_name_clean,
                        "flavor_note_id": response.data[0].get("id"),
                    }
                )
            else:
                # Flavor note doesn't exist - create it
                try:
                    from src.database.rpc_calls import rpc_upsert_flavor_note
                    
                    # Create flavor note (key is normalized from name, label is the name)
                    flavor_note_key = note_name_clean.lower().replace(" ", "_").replace("-", "_")
                    flavor_note_id = rpc_upsert_flavor_note(
                        key=flavor_note_key,
                        label=note_name_clean,
                        group_key=None  # No group key for now
                    )
                    validated_notes.append(note_name_clean)
                    _logger.info(
                        "Flavor note created",
                        extra={
                            "note_name": note_name_clean,
                            "flavor_note_id": flavor_note_id,
                            "flavor_note_key": flavor_note_key,
                        }
                    )
                except Exception as create_error:
                    # Flavor note creation failed - log warning but don't fail extraction
                    _logger.warning(
                        "Failed to create flavor note",
                        extra={
                            "note_name": note_name_clean,
                            "error": str(create_error),
                            "fallback": "skip_note",
                        }
                    )
                    # Still add to validated list (extraction continues)
                    validated_notes.append(note_name_clean)
                    
        except Exception as e:
            # Database lookup error - log warning but don't fail extraction
            _logger.warning(
                "Failed to validate flavor note",
                extra={
                    "note_name": note_name_clean,
                    "error": str(e),
                    "fallback": "skip_validation",
                }
            )
            # Still add to validated list (extraction continues)
            validated_notes.append(note_name_clean)
    
    return validated_notes


def _validate_p1_fields(extracted_data: Dict) -> Dict:
    """Validate P1 fields (flavor_notes, regions, tags, roast_style).
    
    Validates data types for P1 fields:
    - flavor_notes: List of strings (validated against flavor_notes table)
    - regions: List of strings (no enum validation, free-form text)
    - tags: List of strings (no enum validation, free-form text)
    - roast_style: Optional string (no enum validation, free-form text)
    
    Args:
        extracted_data: Dictionary with extracted P1 fields.
    
    Returns:
        Validated dictionary with same structure.
        
    Note:
        - Logs warnings for invalid data types (doesn't fail extraction)
        - Flavor notes are validated via _validate_and_upsert_flavor_notes() (async)
        - Other fields are validated for data types only (no enum validation)
    """
    validated = {}
    
    # Validate flavor_notes (must be list of strings or None)
    flavor_notes = extracted_data.get("flavor_notes")
    if flavor_notes is not None:
        if not isinstance(flavor_notes, list):
            _logger.warning(
                "Invalid flavor_notes type (expected list)",
                extra={
                    "flavor_notes_type": type(flavor_notes).__name__,
                    "flavor_notes_value": flavor_notes,
                }
            )
            validated["flavor_notes"] = None
        else:
            # Validate each item is a string
            valid_notes = []
            for note in flavor_notes:
                if isinstance(note, str) and note.strip():
                    valid_notes.append(note.strip())
                else:
                    _logger.warning(
                        "Invalid flavor note item (skipping)",
                        extra={
                            "note": note,
                            "note_type": type(note).__name__,
                        }
                    )
            validated["flavor_notes"] = valid_notes if valid_notes else None
    else:
        validated["flavor_notes"] = None
    
    # Validate regions (must be list of strings or None)
    regions = extracted_data.get("regions")
    if regions is not None:
        if not isinstance(regions, list):
            _logger.warning(
                "Invalid regions type (expected list)",
                extra={
                    "regions_type": type(regions).__name__,
                    "regions_value": regions,
                }
            )
            validated["regions"] = None
        else:
            # Validate each item is a string
            valid_regions = []
            for region in regions:
                if isinstance(region, str) and region.strip():
                    valid_regions.append(region.strip())
                else:
                    _logger.warning(
                        "Invalid region item (skipping)",
                        extra={
                            "region": region,
                            "region_type": type(region).__name__,
                        }
                    )
            validated["regions"] = valid_regions if valid_regions else None
    else:
        validated["regions"] = None
    
    # Validate tags (must be list of strings or None)
    tags = extracted_data.get("tags")
    if tags is not None:
        if not isinstance(tags, list):
            _logger.warning(
                "Invalid tags type (expected list)",
                extra={
                    "tags_type": type(tags).__name__,
                    "tags_value": tags,
                }
            )
            validated["tags"] = None
        else:
            # Validate each item is a string
            valid_tags = []
            for tag in tags:
                if isinstance(tag, str) and tag.strip():
                    valid_tags.append(tag.strip())
                else:
                    _logger.warning(
                        "Invalid tag item (skipping)",
                        extra={
                            "tag": tag,
                            "tag_type": type(tag).__name__,
                        }
                    )
            validated["tags"] = valid_tags if valid_tags else None
    else:
        validated["tags"] = None
    
    # Validate roast_style (must be string or None)
    roast_style = extracted_data.get("roast_style")
    if roast_style is not None:
        if not isinstance(roast_style, str) or not roast_style.strip():
            _logger.warning(
                "Invalid roast_style type (expected string)",
                extra={
                    "roast_style_type": type(roast_style).__name__,
                    "roast_style_value": roast_style,
                }
            )
            validated["roast_style"] = None
        else:
            validated["roast_style"] = roast_style.strip()
    else:
        validated["roast_style"] = None
    
    # Preserve confidence and raw_response if present
    if "confidence" in extracted_data:
        validated["confidence"] = extracted_data["confidence"]
    if "raw_response" in extracted_data:
        validated["raw_response"] = extracted_data["raw_response"]
    
    return validated


async def extract_p1_fields_fallback(
    markdown: str,
    product_name: str,
    product_description: str,
    artifact_id: str,
    existing_extraction: Optional[Dict] = None,
    roaster_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Dict:
    """Extract P1 fields (flavor notes, regions, tags, roast style) using LLM fallback extraction.
    
    This function implements fallback LLM extraction for P1 fields when primary 
    extraction (Epic 2) has gaps. It checks existing extraction from Epic 2 in 
    enrichments table, identifies missing fields, and only extracts missing fields 
    via direct DeepSeek LLM call. Merges fallback extraction with existing extraction.
    
    Extraction Flow:
    1. Check existing extraction from Epic 2 in enrichments table
    2. If existing extraction found: Parse llm_result JSON, identify missing fields
    3. If all fields present: Return existing extraction, skip LLM call
    4. If some fields missing: Extract only missing fields via direct DeepSeek LLM call
    5. Merge fallback extraction with existing extraction (preserves existing fields, adds missing ones)
    6. Validate extracted values (flavor notes against database, data types for others)
    7. Store enrichment in enrichments table
    8. Return merged extraction result
    
    Args:
        markdown: Markdown content from Epic 2 (first 2000 chars used, token-efficient).
        product_name: Product name from platform API.
        product_description: Product description from platform API (full text used).
        artifact_id: UUID string linking to scrape_artifacts.id.
        existing_extraction: Optional existing extraction dictionary (if already checked).
        roaster_id: Optional roaster ID for logging context.
        run_id: Optional run ID for logging context.
    
    Returns:
        Dictionary with the following structure:
        {
            "flavor_notes": Optional[List[str]],  # List of flavor note names or None
            "regions": Optional[List[str]],  # List of region strings or None
            "tags": Optional[List[str]],  # List of tag strings or None
            "roast_style": Optional[str],  # Optional string or None
            "confidence": float,  # 0.0-1.0, average of field confidences
            "raw_response": str,  # Raw LLM response
            "success": bool,  # True if extraction succeeded, False on error
            "error": Optional[str],  # Error message if success is False
        }
        
        On error, returns:
        {
            "success": False,
            "error": error_message,
            "flavor_notes": None,
            "regions": None,
            "tags": None,
            "roast_style": None,
            "confidence": 0.0,
            "raw_response": "",
        }
        
    Note:
        - Function only processes products where is_coffee = true (filtered in Epic 2)
        - Uses markdown content (not raw HTML) to reduce token costs by 40-60%
        - Checks LLM cache before API call (cache key: md5(markdown[:2000] + product_name + product_description[:500]))
        - Validates flavor notes against flavor_notes table (creates if doesn't exist)
        - Validates data types for other fields (no enum validation, free-form text)
        - Retries up to 3 times with exponential backoff (1s, 2s, 4s) for API failures
        - All errors are returned in response dict (never raises exceptions)
        - Cost target: <$0.01 per product (with caching, markdown usage)
        - Accuracy target: 80%+ for P1 fields
        
    Example:
        >>> result = await extract_p1_fields_fallback(
        ...     markdown="# Ethiopian Yirgacheffe\\n\\nFlavor notes: chocolate, nutty...",
        ...     product_name="Ethiopian Yirgacheffe",
        ...     product_description="Single origin coffee from Ethiopia",
        ...     artifact_id="123e4567-e89b-12d3-a456-426614174000"
        ... )
        >>> print(result["flavor_notes"])  # ["chocolate", "nutty"]
        >>> print(result["regions"])  # ["Ethiopia"]
        >>> print(result["tags"])  # ["single-origin", "organic"]
    """
    # Build logging context
    log_context = {}
    if roaster_id:
        log_context["roaster_id"] = roaster_id
    if run_id:
        log_context["run_id"] = run_id
    log_context["artifact_id"] = artifact_id
    log_context["product_name"] = product_name
    
    # Log extraction attempt
    _logger.info(
        "Extracting P1 fields",
        extra={
            **log_context,
            "status": "extracting",
        }
    )
    
    # Input validation
    # Note: is_coffee check should be done before calling this function (filtered in Epic 2)
    # We log a warning if markdown is missing, but don't fail
    if not markdown or not markdown.strip():
        _logger.warning(
            "Markdown content missing for P1 extraction",
            extra={
                **log_context,
            }
        )
        # Continue with empty markdown (will use product_name and description only)
        markdown = ""
    
    # Validate product_name and product_description are strings (handle None gracefully)
    product_name = product_name or ""
    product_description = product_description or ""
    
    # Validate artifact_id exists in scrape_artifacts table (log warning if not found, doesn't fail)
    try:
        supabase = get_client()
        artifact_check = supabase.table("scrape_artifacts").select("id").eq("id", artifact_id).execute()
        if not artifact_check.data or len(artifact_check.data) == 0:
            _logger.warning(
                "Artifact ID not found in scrape_artifacts table",
                extra={
                    **log_context,
                }
            )
    except Exception as e:
        _logger.warning(
            "Failed to validate artifact_id",
            extra={
                **log_context,
                "error": str(e),
            }
        )
    
    # Step 1: Check existing extraction from Epic 2
    if existing_extraction is None:
        # Use helper function for consistency with P0 extraction
        existing_extraction_data = check_existing_extraction(artifact_id, "p1_fields")
    else:
        existing_extraction_data = existing_extraction
    
    # If existing extraction found, parse and identify missing fields
    existing_fields = {}
    missing_fields = []
    p1_fields = ["flavor_notes", "regions", "tags", "roast_style"]
    
    if existing_extraction_data:
        # existing_extraction_data is already a dict
        existing_fields = {
            "flavor_notes": existing_extraction_data.get("flavor_notes"),
            "regions": existing_extraction_data.get("regions"),
            "tags": existing_extraction_data.get("tags"),
            "roast_style": existing_extraction_data.get("roast_style"),
        }
        
        # Identify missing fields (where value is None or empty list)
        for field in p1_fields:
            field_value = existing_fields.get(field)
            if field_value is None or (isinstance(field_value, list) and len(field_value) == 0):
                missing_fields.append(field)
        
        # If all fields present, return existing extraction
        if not missing_fields:
            # Get confidence from enrichment if available
            try:
                supabase = get_client()
                enrichment_response = supabase.table("enrichments").select("confidence_score").eq("artifact_id", artifact_id).eq("field", "p1_fields").execute()
                confidence = enrichment_response.data[0].get("confidence_score", 0.0) if enrichment_response.data else 0.0
            except Exception:
                confidence = existing_extraction_data.get("confidence", 0.0)
            
            _logger.info(
                "P1 fields already extracted, using existing extraction",
                extra={
                    **log_context,
                    "p1_flavor_notes": existing_fields.get("flavor_notes"),
                    "p1_regions": existing_fields.get("regions"),
                    "p1_tags": existing_fields.get("tags"),
                    "p1_roast_style": existing_fields.get("roast_style"),
                    "confidence": confidence,
                    "source": "existing",
                }
            )
            return {
                "flavor_notes": existing_fields.get("flavor_notes"),
                "regions": existing_fields.get("regions"),
                "tags": existing_fields.get("tags"),
                "roast_style": existing_fields.get("roast_style"),
                "confidence": confidence,
                "raw_response": json.dumps(existing_extraction_data) if isinstance(existing_extraction_data, dict) else str(existing_extraction_data),
                "success": True,
                "error": None,
            }
    else:
        # No existing extraction - all fields are missing
        missing_fields = p1_fields
    
    # Step 2: Generate cache key and check cache
    # Cache key: md5(f"p1_{markdown[:2000]}{product_name}{product_description[:500]}".encode()).hexdigest()
    # Prefix "p1_" ensures P0 and P1 cache entries don't collide
    markdown_truncated = markdown[:2000] if markdown else ""
    description_truncated = product_description[:500] if product_description else ""
    cache_input = f"p1_{markdown_truncated}{product_name}{description_truncated}".encode()
    cache_key = hashlib.md5(cache_input).hexdigest()
    
    cached_result = await _check_cache_p1(cache_key)
    if cached_result:
        # Cache hit - merge with existing extraction (if any)
        _logger.info(
            "P1 extraction cache hit",
            extra={
                **log_context,
                "cache_key": cache_key,
                "cache_hit": True,
            }
        )
        
        # Merge cached result with existing fields (preserve existing, add from cache)
        merged_result = {**existing_fields}
        # If no existing fields, use all fields from cache; otherwise only add missing fields
        if not existing_fields:
            # No existing extraction - use all fields from cache
            for field in p1_fields:
                if field in cached_result:
                    merged_result[field] = cached_result.get(field)
        else:
            # Existing extraction - only add missing fields from cache
            for field in missing_fields:
                if field in cached_result:
                    merged_result[field] = cached_result.get(field)
        
        # Validate P1 fields
        validated_result = _validate_p1_fields(merged_result)
        
        # Validate flavor notes against database (async)
        if validated_result.get("flavor_notes"):
            validated_result["flavor_notes"] = await _validate_and_upsert_flavor_notes(validated_result["flavor_notes"])
            if not validated_result["flavor_notes"]:
                validated_result["flavor_notes"] = None
        
        # Calculate confidence (average of field confidences, or use cached confidence)
        confidence = cached_result.get("confidence", 0.0)
        
        # Store enrichment (merged result)
        try:
            await _store_enrichment(
                artifact_id,
                "p1_fields",
                validated_result,
                confidence,
            )
        except Exception as e:
            _logger.warning(
                "Failed to store enrichment from cache",
                extra={
                    **log_context,
                    "error": str(e),
                }
            )
        
        _logger.info(
            "P1 fields extracted from cache",
            extra={
                **log_context,
                "p1_flavor_notes": validated_result.get("flavor_notes"),
                "p1_regions": validated_result.get("regions"),
                "p1_tags": validated_result.get("tags"),
                "p1_roast_style": validated_result.get("roast_style"),
                "confidence": confidence,
                "source": "cache",
            }
        )
        
        return {
            "flavor_notes": validated_result.get("flavor_notes"),
            "regions": validated_result.get("regions"),
            "tags": validated_result.get("tags"),
            "roast_style": validated_result.get("roast_style"),
            "confidence": confidence,
            "raw_response": cached_result.get("raw_response", ""),
            "success": True,
            "error": None,
        }
    
    # Step 3: Cache miss - call DeepSeek LLM API
    _logger.info(
        "P1 extraction cache miss, calling LLM API",
        extra={
            **log_context,
            "cache_key": cache_key,
            "cache_hit": False,
            "missing_fields": missing_fields if missing_fields else "all_fields",
        }
    )
    
    # Get API key
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        error_msg = "DEEPSEEK_API_KEY environment variable not set (required for P1 extraction)"
        _logger.error(
            "API key missing",
            extra={
                **log_context,
                "error": error_msg,
            }
        )
        return {
            "success": False,
            "error": error_msg,
            "flavor_notes": None,
            "regions": None,
            "tags": None,
            "roast_style": None,
            "confidence": 0.0,
            "raw_response": "",
        }
    
    # Build extraction prompt
    # If existing extraction, prompt to extract only missing fields
    if missing_fields:
        fields_to_extract = ", ".join(missing_fields)
        extraction_instruction = f"Extract only the following missing fields: {fields_to_extract}. Do not extract fields that are already known."
    else:
        extraction_instruction = "Extract all P1 fields: flavor_notes, regions, tags, roast_style."
    
    system_prompt = "You are a coffee product data extraction expert. Extract P1 fields (flavor notes, regions, tags, roast style) from product information."
    user_prompt = f"""Extract P1 fields (flavor notes, regions, tags, roast style) from this coffee product.

Product Name: {product_name}
Product Description: {product_description}
Markdown Content (first 2000 chars): {markdown_truncated}

{extraction_instruction}

Return your response as JSON with the following structure:
{{
    "flavor_notes": ["chocolate", "nutty", "caramel"] | null,  # List of flavor note strings or null
    "regions": ["Karnataka", "Kerala"] | null,  # List of region strings or null
    "tags": ["single-origin", "organic"] | null,  # List of tag strings or null
    "roast_style": "medium-dark" | null,  # Optional string or null
    "confidence": 0.0-1.0  # Confidence score for extraction
}}

If a field cannot be determined from the provided information, set it to null. For lists, return an empty array [] if no values found."""
    
    # Build request payload
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,  # Low temperature for consistent extraction
    }
    
    # Build request headers
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    # Retry logic with exponential backoff (async version)
    max_attempts = 3
    initial_delay = 1.0
    last_exception = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            # Make async HTTP request
            async with httpx.AsyncClient(timeout=DEEPSEEK_TIMEOUT) as client:
                response = await client.post(
                    DEEPSEEK_API_ENDPOINT,
                    json=payload,
                    headers=headers,
                )
                
                # Handle rate limit (HTTP 429)
                if response.status_code == 429:
                    if attempt < max_attempts:
                        delay = initial_delay * (2 ** (attempt - 1))
                        _logger.warning(
                            "Rate limited, retrying",
                            extra={
                                **log_context,
                                "attempt": attempt,
                                "delay": delay,
                                "status_code": 429,
                            }
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        error_msg = f"Rate limited after {max_attempts} attempts"
                        _logger.error(
                            "Rate limit exceeded",
                            extra={
                                **log_context,
                                "attempt": attempt,
                                "status_code": 429,
                            }
                        )
                        return {
                            "success": False,
                            "error": error_msg,
                            "flavor_notes": None,
                            "regions": None,
                            "tags": None,
                            "roast_style": None,
                            "confidence": 0.0,
                            "raw_response": "",
                        }
                
                # Raise for other HTTP errors
                response.raise_for_status()
                
                # Parse response JSON
                response_data = response.json()
                
                # Extract content from response
                content = response_data.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                if not content:
                    error_msg = "Empty response content from LLM API"
                    _logger.error(
                        "Empty response content",
                        extra={
                            **log_context,
                            "response_data": response_data,
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "flavor_notes": None,
                        "regions": None,
                        "tags": None,
                        "roast_style": None,
                        "confidence": 0.0,
                        "raw_response": "",
                    }
                
                # Parse JSON from content string
                try:
                    llm_result = json.loads(content)
                except json.JSONDecodeError as e:
                    error_msg = f"Invalid JSON response from LLM: {str(e)}"
                    _logger.error(
                        "Invalid JSON response",
                        extra={
                            **log_context,
                            "content": content[:200],  # Log first 200 chars
                            "error": str(e),
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "flavor_notes": None,
                        "regions": None,
                        "tags": None,
                        "roast_style": None,
                        "confidence": 0.0,
                        "raw_response": content,
                    }
                
                # Extract P1 fields from LLM response
                # If existing extraction, only extract missing fields
                extracted_fields = {}
                if missing_fields:
                    # Only extract missing fields
                    for field in missing_fields:
                        extracted_fields[field] = llm_result.get(field)
                else:
                    # Extract all fields
                    extracted_fields = {
                        "flavor_notes": llm_result.get("flavor_notes"),
                        "regions": llm_result.get("regions"),
                        "tags": llm_result.get("tags"),
                        "roast_style": llm_result.get("roast_style"),
                    }
                
                # Merge with existing extraction (preserve existing fields, add missing ones)
                # For lists, merge lists (combine unique values)
                merged_fields = {**existing_fields}
                for field, value in extracted_fields.items():
                    if value is not None:
                        if field in ["flavor_notes", "regions", "tags"] and isinstance(value, list):
                            # Merge lists (combine unique values)
                            existing_list = merged_fields.get(field) or []
                            if not isinstance(existing_list, list):
                                existing_list = []
                            # Combine and deduplicate
                            combined = list(set(existing_list + value))
                            merged_fields[field] = combined if combined else None
                        else:
                            # For non-list fields (roast_style), just use the new value
                            merged_fields[field] = value
                
                # Validate P1 fields
                validated_result = _validate_p1_fields(merged_fields)
                
                # Validate flavor notes against database (async)
                if validated_result.get("flavor_notes"):
                    validated_result["flavor_notes"] = await _validate_and_upsert_flavor_notes(validated_result["flavor_notes"])
                    if not validated_result["flavor_notes"]:
                        validated_result["flavor_notes"] = None
                
                # Calculate confidence (average of field confidences, or use LLM confidence)
                confidence = llm_result.get("confidence", 0.0)
                if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
                    confidence = 0.0
                
                # Store cache after API call
                await _store_cache_p1(cache_key, {
                    "flavor_notes": validated_result.get("flavor_notes"),
                    "regions": validated_result.get("regions"),
                    "tags": validated_result.get("tags"),
                    "roast_style": validated_result.get("roast_style"),
                    "confidence": confidence,
                    "raw_response": content,
                })
                
                # Store enrichment (merged result)
                try:
                    await _store_enrichment(
                        artifact_id,
                        "p1_fields",
                        validated_result,
                        confidence,
                    )
                except Exception as e:
                    _logger.warning(
                        "Failed to store enrichment after LLM extraction",
                        extra={
                            **log_context,
                            "error": str(e),
                        }
                    )
                
                # Log extraction results
                source = "fallback" if existing_fields else "new"
                _logger.info(
                    "P1 fields extracted",
                    extra={
                        **log_context,
                        "p1_flavor_notes": validated_result.get("flavor_notes"),
                        "p1_regions": validated_result.get("regions"),
                        "p1_tags": validated_result.get("tags"),
                        "p1_roast_style": validated_result.get("roast_style"),
                        "confidence": confidence,
                        "source": source,
                        "cache_stored": True,
                    }
                )
                
                # Log low confidence extractions as warnings
                if confidence < 0.7:
                    _logger.warning(
                        "Low confidence P1 extraction",
                        extra={
                            **log_context,
                            "confidence": confidence,
                            "p1_flavor_notes": validated_result.get("flavor_notes"),
                            "p1_regions": validated_result.get("regions"),
                            "p1_tags": validated_result.get("tags"),
                            "p1_roast_style": validated_result.get("roast_style"),
                        }
                    )
                
                # Return successful extraction result
                return {
                    "flavor_notes": validated_result.get("flavor_notes"),
                    "regions": validated_result.get("regions"),
                    "tags": validated_result.get("tags"),
                    "roast_style": validated_result.get("roast_style"),
                    "confidence": confidence,
                    "raw_response": content,
                    "success": True,
                    "error": None,
                }
                
        except httpx.HTTPStatusError as e:
            # HTTP error (non-429, already handled above)
            last_exception = e
            status_code = e.response.status_code if e.response else None
            
            # Check if retryable (5xx server errors)
            is_retryable = status_code is not None and 500 <= status_code < 600
            
            if not is_retryable or attempt >= max_attempts:
                error_dict = handle_api_error(e, {
                    **log_context,
                    "url": DEEPSEEK_API_ENDPOINT,
                })
                _logger.error(
                    "API error during P1 extraction",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "status_code": status_code,
                        "error": str(e),
                    }
                )
                return {
                    "success": False,
                    "error": error_dict.get("message", str(e)),
                    "flavor_notes": None,
                    "regions": None,
                    "tags": None,
                    "roast_style": None,
                    "confidence": 0.0,
                    "raw_response": "",
                }
            
            # Retry on 5xx errors
            delay = initial_delay * (2 ** (attempt - 1))
            _logger.warning(
                "Retrying after HTTP error",
                extra={
                    **log_context,
                    "attempt": attempt,
                    "delay": delay,
                    "status_code": status_code,
                }
            )
            await asyncio.sleep(delay)
            
        except (httpx.RequestError, httpx.TimeoutException, ConnectionError, TimeoutError) as e:
            # Network/connection errors (retryable)
            last_exception = e
            
            if attempt >= max_attempts:
                error_dict = handle_api_error(e, {
                    **log_context,
                    "url": DEEPSEEK_API_ENDPOINT,
                })
                _logger.error(
                    "Network error during P1 extraction",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "error": str(e),
                    }
                )
                return {
                    "success": False,
                    "error": error_dict.get("message", str(e)),
                    "flavor_notes": None,
                    "regions": None,
                    "tags": None,
                    "roast_style": None,
                    "confidence": 0.0,
                    "raw_response": "",
                }
            
            # Retry with exponential backoff
            delay = initial_delay * (2 ** (attempt - 1))
            _logger.warning(
                "Retrying after network error",
                extra={
                    **log_context,
                    "attempt": attempt,
                    "delay": delay,
                    "error": str(e),
                }
            )
            await asyncio.sleep(delay)
            
        except Exception as e:
            # Unexpected errors (not retryable)
            error_msg = f"Unexpected error during P1 extraction: {str(e)}"
            _logger.error(
                "Unexpected error during P1 extraction",
                extra={
                    **log_context,
                    "attempt": attempt,
                    "error": str(e),
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            return {
                "success": False,
                "error": error_msg,
                "flavor_notes": None,
                "regions": None,
                "tags": None,
                "roast_style": None,
                "confidence": 0.0,
                "raw_response": "",
            }
    
    # This should never be reached, but included for type safety
    if last_exception:
        error_msg = f"All retry attempts exhausted: {str(last_exception)}"
        _logger.error(
            "All retry attempts exhausted",
            extra={
                **log_context,
                "max_attempts": max_attempts,
                "error": str(last_exception),
            }
        )
        
        # Send Slack alert for critical API failure (AC: #9)
        # Only alert on critical failures (5xx, timeouts, connection errors), not rate limits
        try:
            is_critical_failure = (
                isinstance(last_exception, (httpx.HTTPStatusError, httpx.RequestError, 
                                          httpx.TimeoutException, ConnectionError, TimeoutError))
                and not (isinstance(last_exception, httpx.HTTPStatusError) 
                        and last_exception.response 
                        and last_exception.response.status_code == 429)  # Not rate limit
            )
            
            if is_critical_failure:
                alert_message = (
                    f"System failure: API failure for {DEEPSEEK_API_ENDPOINT} "
                    f"after {max_attempts} retries: {str(last_exception)}"
                )
                alert_context = {
                    "error_type": type(last_exception).__name__,
                    "error_message": str(last_exception),
                    "api_endpoint": DEEPSEEK_API_ENDPOINT,
                    "retry_count": max_attempts,
                }
                notifier = SlackNotifier()
                notifier.send_alert(level="error", message=alert_message, context=alert_context)
        except Exception as alert_error:
            # Don't let alert failures prevent error from being returned
            _logger.warning(
                f"Failed to send Slack alert for API failure: {str(alert_error)}",
                exc_info=True
            )
        
        return {
            "success": False,
            "error": error_msg,
            "flavor_notes": None,
            "regions": None,
            "tags": None,
            "roast_style": None,
            "confidence": 0.0,
            "raw_response": "",
        }
    
    # Fallback (should never reach here)
    return {
        "success": False,
        "error": "Unknown error during P1 extraction",
        "flavor_notes": None,
        "regions": None,
        "tags": None,
        "roast_style": None,
        "confidence": 0.0,
        "raw_response": "",
    }


async def _check_cache_p2(cache_key: str) -> Optional[Dict]:
    """Check llm_cache table for cached P2 extraction response.
    
    Queries llm_cache table for existing cache entry: key = cache_key 
    and expires_at > now(). Returns cached response JSON or None if cache miss/expired.
    
    Args:
        cache_key: MD5 hash string cache key.
    
    Returns:
        Dictionary with cached P2 extraction result if found:
        {
            "crop_year": Optional[int],
            "harvest_window": Optional[str],
            "sensory_params": Optional[Dict],
            "brew_methods": Optional[List[str]],
            "estates": Optional[List[str]],
            "altitude": Optional[int],
            "confidence": float,
            "raw_response": str,
        }
        None if cache miss or expired.
        
    Note:
        - Cache errors are handled gracefully (returns None, logs warning)
        - Cache lookup is fast (<100ms expected)
        - Only returns non-expired cache entries (expires_at > NOW())
    """
    try:
        supabase = get_client()
        
        # Query cache table for valid (non-expired) entry
        response = supabase.table("llm_cache").select("*").eq("key", cache_key).gt("expires_at", datetime.now(UTC).isoformat()).execute()
        
        # Check if cache hit
        if response.data and len(response.data) > 0:
            cache_entry = response.data[0]
            # Parse cached value (stored as JSON string)
            cached_value = json.loads(cache_entry["value"])
            return cached_value
        
        # Cache miss
        return None
        
    except Exception as e:
        # Cache errors are handled gracefully (don't block extraction)
        _logger.warning(
            "Cache lookup failed for P2 extraction",
            extra={
                "cache_key": cache_key,
                "error": str(e),
                "fallback": "api_call",
            }
        )
        return None


async def _store_cache_p2(cache_key: str, llm_response: Dict, ttl_days: int = 30) -> None:
    """Store P2 extraction LLM response in llm_cache table with 30-day TTL.
    
    Stores result asynchronously (doesn't block extraction).
    Cache errors are handled gracefully (logged, don't raise).
    
    Args:
        cache_key: MD5 hash string cache key.
        llm_response: LLM response dictionary:
            {
                "crop_year": Optional[int],
                "harvest_window": Optional[str],
                "sensory_params": Optional[Dict],
                "brew_methods": Optional[List[str]],
                "estates": Optional[List[str]],
                "altitude": Optional[int],
                "confidence": float,
                "raw_response": str,
            }
        ttl_days: Cache TTL in days (default: 30 days).
        
    Note:
        - Cache storage is async (doesn't block extraction)
        - Cache errors are handled gracefully (log error, don't raise)
        - Stores result as JSON string in llm_cache.value column
        - Calculates expires_at as NOW() + ttl_days
    """
    try:
        supabase = get_client()
        
        # Calculate expiration time
        expires_at = datetime.now(UTC) + timedelta(days=ttl_days)
        
        # Store cache entry (upsert to handle duplicate keys)
        supabase.table("llm_cache").upsert({
            "key": cache_key,
            "value": json.dumps(llm_response),
            "expires_at": expires_at.isoformat(),
        }).execute()
        
        _logger.debug(
            "P2 extraction cache stored",
            extra={
                "cache_key": cache_key,
                "expires_at": expires_at.isoformat(),
            }
        )
        
    except Exception as e:
        # Cache storage errors are handled gracefully (don't block extraction)
        _logger.warning(
            "P2 extraction cache storage failed",
            extra={
                "cache_key": cache_key,
                "error": str(e),
            }
        )


def _extract_brew_methods_from_variants(variants: Optional[List[Dict]], platform: str = "shopify") -> List[str]:
    """Extract brew methods from variant data (Shopify option2, WooCommerce attributes).
    
    Extracts brew methods from structured variant data, which is more reliable than
    LLM extraction from descriptions. Normalizes brew method names and filters
    out non-brew-method values.
    
    Args:
        variants: Optional list of variant dictionaries from platform adapters.
        platform: Platform name ("shopify" or "woocommerce").
    
    Returns:
        List of normalized brew method strings (e.g., ["espresso", "pour-over", "aeropress"]).
        
    Note:
        - Handles None/empty variants gracefully (returns empty list)
        - Normalizes brew method names (e.g., "pourover" → "pour-over")
        - Filters out non-brew-method values (e.g., "Whole Beans", weight values)
        - Deduplicates brew methods
        - Shopify: Extracts from variant.option2 field
        - WooCommerce: Extracts from variant attributes/options (platform-specific)
    """
    if not variants or len(variants) == 0:
        return []
    
    brew_methods = []
    
    for variant in variants:
        if not isinstance(variant, dict):
            continue
        
        # Extract brew method based on platform
        brew_method_value = None
        if platform.lower() == "shopify":
            # Shopify: Extract from option2 field
            brew_method_value = variant.get("option2")
        elif platform.lower() == "woocommerce":
            # WooCommerce: Extract from variant attributes/options
            # Check common attribute names for brew methods
            attributes = variant.get("attributes", {})
            if isinstance(attributes, dict):
                # Try common attribute keys
                for key in ["brew_method", "brewing_method", "method", "option2"]:
                    if key in attributes:
                        brew_method_value = attributes[key]
                        break
            # Also check options array
            if not brew_method_value:
                options = variant.get("options", [])
                if isinstance(options, list) and len(options) > 1:
                    # Second option is often brew method
                    brew_method_value = options[1] if len(options) > 1 else None
        
        if not brew_method_value or not isinstance(brew_method_value, str):
            continue
        
        # Normalize and split brew method values
        # Handle cases like "Inverted Aeropress / Pourover" → ["aeropress", "pour-over"]
        brew_method_value = brew_method_value.strip()
        
        # Split by common separators
        method_parts = re.split(r'\s*/\s*|\s*,\s*|\s+and\s+', brew_method_value, flags=re.IGNORECASE)
        
        for method_part in method_parts:
            method_part = method_part.strip()
            if not method_part:
                continue
            
            # Normalize brew method names
            normalized = _normalize_brew_method(method_part)
            if normalized:
                brew_methods.append(normalized)
    
    # Deduplicate while preserving order
    seen = set()
    unique_brew_methods = []
    for method in brew_methods:
        method_lower = method.lower()
        if method_lower not in seen:
            seen.add(method_lower)
            unique_brew_methods.append(method)
    
    return unique_brew_methods


def _normalize_brew_method(method: str) -> Optional[str]:
    """Normalize brew method name to standard format.
    
    Normalizes variations like "pourover" → "pour-over", "AeroPress" → "aeropress",
    and filters out non-brew-method values.
    
    Args:
        method: Raw brew method string from variant data.
    
    Returns:
        Normalized brew method string or None if not a valid brew method.
    """
    if not method or not isinstance(method, str):
        return None
    
    method = method.strip()
    if not method:
        return None
    
    # Filter out non-brew-method values
    non_brew_methods = [
        "whole beans", "whole bean", "beans", "ground", "coarse", "fine", "medium",
        "250g", "500g", "1kg", "250g", "500g", "1kg", "250 g", "500 g", "1 kg",
        "250gm", "500gm", "1kg", "250 gm", "500 gm", "1 kg",
    ]
    method_lower = method.lower()
    if method_lower in non_brew_methods:
        return None
    
    # Normalize common variations
    normalization_map = {
        "pourover": "pour-over",
        "pour over": "pour-over",
        "pour-over": "pour-over",
        "aeropress": "aeropress",
        "aero press": "aeropress",
        "aero-press": "aeropress",
        "french press": "french press",
        "cold brew": "cold brew",
        "cold-brew": "cold brew",
        "espresso": "espresso",
        "mokapot": "moka pot",
        "moka pot": "moka pot",
        "chemex": "chemex",
        "south indian filter": "south indian filter",
        "channi": "channi",
        "clever dripper": "clever dripper",
        "v60": "v60",
        "hario v60": "v60",
    }
    
    # Check exact match first
    if method_lower in normalization_map:
        return normalization_map[method_lower]
    
    # Check partial matches
    for key, value in normalization_map.items():
        if key in method_lower:
            return value
    
    # Return lowercase if no normalization found
    return method.lower()


def _validate_p2_fields(extracted_data: Dict) -> Dict:
    """Validate P2 fields (crop_year, harvest_window, sensory_params, brew_methods, estates, altitude).
    
    Validates data types for P2 fields:
    - crop_year: Integer or None
    - harvest_window: String or None
    - sensory_params: Dict with keys acidity, body, flavor (each 0.0-1.0 float) or None
    - brew_methods: List of strings or None
    - estates: List of strings or None
    - altitude: Integer or None
    
    Args:
        extracted_data: Dictionary with extracted P2 fields.
    
    Returns:
        Validated dictionary with same structure.
        
    Note:
        - Logs warnings for invalid data types (doesn't fail extraction)
        - All P2 fields are optional - None values are acceptable
        - No enum validation (free-form text for most fields)
    """
    validated = {}
    
    # Validate crop_year (must be integer or None)
    crop_year = extracted_data.get("crop_year")
    if crop_year is not None:
        if isinstance(crop_year, int):
            validated["crop_year"] = crop_year
        elif isinstance(crop_year, str) and crop_year.strip().isdigit():
            validated["crop_year"] = int(crop_year.strip())
        else:
            _logger.warning(
                "Invalid crop_year type (expected int)",
                extra={
                    "crop_year_type": type(crop_year).__name__,
                    "crop_year_value": crop_year,
                }
            )
            validated["crop_year"] = None
    else:
        validated["crop_year"] = None
    
    # Validate harvest_window (must be string or None)
    harvest_window = extracted_data.get("harvest_window")
    if harvest_window is not None:
        if isinstance(harvest_window, str) and harvest_window.strip():
            validated["harvest_window"] = harvest_window.strip()
        else:
            _logger.warning(
                "Invalid harvest_window type (expected string)",
                extra={
                    "harvest_window_type": type(harvest_window).__name__,
                    "harvest_window_value": harvest_window,
                }
            )
            validated["harvest_window"] = None
    else:
        validated["harvest_window"] = None
    
    # Validate sensory_params (must be dict with acidity, body, flavor or None)
    sensory_params = extracted_data.get("sensory_params")
    if sensory_params is not None:
        if isinstance(sensory_params, dict):
            validated_sensory = {}
            for key in ["acidity", "body", "flavor"]:
                value = sensory_params.get(key)
                if value is not None:
                    if isinstance(value, (int, float)) and 0.0 <= float(value) <= 1.0:
                        validated_sensory[key] = float(value)
                    else:
                        _logger.warning(
                            "Invalid sensory param value (expected 0.0-1.0 float)",
                            extra={
                                "key": key,
                                "value": value,
                                "value_type": type(value).__name__,
                            }
                        )
                        validated_sensory[key] = None
                else:
                    validated_sensory[key] = None
            validated["sensory_params"] = validated_sensory if any(v is not None for v in validated_sensory.values()) else None
        else:
            _logger.warning(
                "Invalid sensory_params type (expected dict)",
                extra={
                    "sensory_params_type": type(sensory_params).__name__,
                    "sensory_params_value": sensory_params,
                }
            )
            validated["sensory_params"] = None
    else:
        validated["sensory_params"] = None
    
    # Validate brew_methods (must be list of strings or None)
    brew_methods = extracted_data.get("brew_methods")
    if brew_methods is not None:
        if not isinstance(brew_methods, list):
            _logger.warning(
                "Invalid brew_methods type (expected list)",
                extra={
                    "brew_methods_type": type(brew_methods).__name__,
                    "brew_methods_value": brew_methods,
                }
            )
            validated["brew_methods"] = None
        else:
            # Validate each item is a string
            valid_methods = []
            for method in brew_methods:
                if isinstance(method, str) and method.strip():
                    valid_methods.append(method.strip())
                else:
                    _logger.warning(
                        "Invalid brew method item (skipping)",
                        extra={
                            "method": method,
                            "method_type": type(method).__name__,
                        }
                    )
            validated["brew_methods"] = valid_methods if valid_methods else None
    else:
        validated["brew_methods"] = None
    
    # Validate estates (must be list of strings or None)
    estates = extracted_data.get("estates")
    if estates is not None:
        if not isinstance(estates, list):
            _logger.warning(
                "Invalid estates type (expected list)",
                extra={
                    "estates_type": type(estates).__name__,
                    "estates_value": estates,
                }
            )
            validated["estates"] = None
        else:
            # Validate each item is a string
            valid_estates = []
            for estate in estates:
                if isinstance(estate, str) and estate.strip():
                    valid_estates.append(estate.strip())
                else:
                    _logger.warning(
                        "Invalid estate item (skipping)",
                        extra={
                            "estate": estate,
                            "estate_type": type(estate).__name__,
                        }
                    )
            validated["estates"] = valid_estates if valid_estates else None
    else:
        validated["estates"] = None
    
    # Validate altitude (must be integer or None)
    altitude = extracted_data.get("altitude")
    if altitude is not None:
        if isinstance(altitude, int):
            validated["altitude"] = altitude
        elif isinstance(altitude, str) and altitude.strip().isdigit():
            validated["altitude"] = int(altitude.strip())
        elif isinstance(altitude, (int, float)):
            validated["altitude"] = int(altitude)
        else:
            _logger.warning(
                "Invalid altitude type (expected int)",
                extra={
                    "altitude_type": type(altitude).__name__,
                    "altitude_value": altitude,
                }
            )
            validated["altitude"] = None
    else:
            validated["altitude"] = None
    
    return validated


async def extract_p2_fields_fallback(
    markdown: str,
    product_name: str,
    product_description: str,
    artifact_id: str,
    existing_extraction: Optional[Dict] = None,
    variants: Optional[List[Dict]] = None,
    roaster_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> Dict:
    """Extract P2 fields (crop_year, harvest_window, sensory_params, brew_methods, estates, altitude) using LLM fallback extraction.
    
    This function implements fallback LLM extraction for P2 fields when primary 
    extraction (Epic 2) has gaps. It checks existing extraction from Epic 2 in 
    enrichments table, identifies missing fields, and only extracts missing fields 
    via direct DeepSeek LLM call. Merges fallback extraction with existing extraction.
    
    For brew_methods, extracts from variant data first (structured, more reliable),
    then supplements with LLM extraction from descriptions.
    
    Extraction Flow:
    1. Check existing extraction from Epic 2 in enrichments table
    2. If existing extraction found: Parse llm_result JSON, identify missing fields
    3. Extract brew methods from variants (if provided) - structured, more reliable
    4. If all fields present: Return existing extraction, skip LLM call
    5. If some fields missing: Extract only missing fields via direct DeepSeek LLM call
    6. Merge variant-extracted brew methods with LLM-extracted brew methods (deduplicate)
    7. Merge fallback extraction with existing extraction (preserves existing fields, adds missing ones)
    8. Validate extracted values
    9. Store enrichment in enrichments table
    10. Return merged extraction result
    
    Args:
        markdown: Markdown content from Epic 2 (first 2000 chars used, token-efficient).
        product_name: Product name from platform API.
        product_description: Product description from platform API (full text used).
        artifact_id: UUID string linking to scrape_artifacts.id.
        existing_extraction: Optional existing extraction dictionary (if already checked).
        variants: Optional list of variant dictionaries from platform adapters (for brew method extraction).
        roaster_id: Optional roaster ID for logging context.
        run_id: Optional run ID for logging context.
    
    Returns:
        Dictionary with the following structure:
        {
            "crop_year": Optional[int],  # Integer or None
            "harvest_window": Optional[str],  # String or None
            "sensory_params": Optional[Dict],  # Dict with acidity, body, flavor (0.0-1.0) or None
            "brew_methods": Optional[List[str]],  # List of strings or None
            "estates": Optional[List[str]],  # List of strings or None
            "altitude": Optional[int],  # Integer (meters) or None
            "confidence": float,  # 0.0-1.0, average of field confidences
            "raw_response": str,  # Raw LLM response
            "success": bool,  # True if extraction succeeded, False on error
            "error": Optional[str],  # Error message if success is False
        }
        
        On error, returns:
        {
            "success": False,
            "error": error_message,
            "crop_year": None,
            "harvest_window": None,
            "sensory_params": None,
            "brew_methods": None,
            "estates": None,
            "altitude": None,
            "confidence": 0.0,
            "raw_response": "",
        }
        
    Note:
        - Function only processes products where is_coffee = true (filtered in Epic 2)
        - Uses markdown content (not raw HTML) to reduce token costs by 40-60%
        - Checks LLM cache before API call (cache key: md5(markdown[:2000] + product_name + product_description[:500]))
        - Extracts brew methods from variants first (structured, more reliable)
        - Validates extracted values (logs warnings for invalid values, doesn't fail)
        - Retries up to 3 times with exponential backoff (1s, 2s, 4s) for API failures
        - All errors are returned in response dict (never raises exceptions)
        - Cost target: <$0.01 per product (with caching, markdown usage)
        - P2 fields are optional - many may be None (acceptable and expected)
        - Lower priority than P0/P1 - can be deferred if cost concerns
        
    Example:
        >>> result = await extract_p2_fields_fallback(
        ...     markdown="# Ethiopian Yirgacheffe\\n\\nGrows at 1450 masl...",
        ...     product_name="Ethiopian Yirgacheffe",
        ...     product_description="Single origin coffee from Ethiopia",
        ...     artifact_id="123e4567-e89b-12d3-a456-426614174000",
        ...     variants=[{"option2": "Espresso"}]
        ... )
        >>> print(result["altitude"])  # 1450
        >>> print(result["brew_methods"])  # ["espresso"]
    """
    # Build logging context
    log_context = {}
    if roaster_id:
        log_context["roaster_id"] = roaster_id
    if run_id:
        log_context["run_id"] = run_id
    log_context["artifact_id"] = artifact_id
    log_context["product_name"] = product_name
    
    # Log extraction attempt
    _logger.info(
        "Extracting P2 fields",
        extra={
            **log_context,
            "status": "extracting",
        }
    )
    
    # Input validation
    # Note: is_coffee check should be done before calling this function (filtered in Epic 2)
    # We log a warning if markdown is missing, but don't fail
    if not markdown or not markdown.strip():
        _logger.warning(
            "Markdown content missing for P2 extraction",
            extra={
                **log_context,
            }
        )
        # Continue with empty markdown (will use product_name and description only)
        markdown = ""
    
    # Validate product_name and product_description are strings (handle None gracefully)
    product_name = product_name or ""
    product_description = product_description or ""
    
    # Validate artifact_id exists in scrape_artifacts table (log warning if not found, doesn't fail)
    try:
        supabase = get_client()
        artifact_check = supabase.table("scrape_artifacts").select("id").eq("id", artifact_id).execute()
        if not artifact_check.data or len(artifact_check.data) == 0:
            _logger.warning(
                "Artifact ID not found in scrape_artifacts table",
                extra={
                    **log_context,
                }
            )
    except Exception as e:
        _logger.warning(
            "Failed to validate artifact_id",
            extra={
                **log_context,
                "error": str(e),
            }
        )
    
    # Step 1: Extract brew methods from variants (if provided) - structured, more reliable
    variant_brew_methods = []
    if variants:
        # Detect platform from variant structure (default to shopify)
        platform = "shopify"  # Default
        if variants and len(variants) > 0:
            # Check if variant has WooCommerce structure
            first_variant = variants[0]
            if isinstance(first_variant, dict) and "attributes" in first_variant:
                platform = "woocommerce"
        
        variant_brew_methods = _extract_brew_methods_from_variants(variants, platform)
        if variant_brew_methods:
            _logger.info(
                "Extracted brew methods from variants",
                extra={
                    **log_context,
                    "variant_brew_methods": variant_brew_methods,
                    "platform": platform,
                }
            )
    
    # Step 2: Check existing extraction from Epic 2
    if existing_extraction is None:
        existing_extraction_data = check_existing_extraction(artifact_id, "p2_fields")
    else:
        existing_extraction_data = existing_extraction
    
    # If existing extraction found, parse and identify missing fields
    existing_fields = {}
    missing_fields = []
    p2_fields = ["crop_year", "harvest_window", "sensory_params", "brew_methods", "estates", "altitude"]
    
    if existing_extraction_data:
        existing_fields = {
            "crop_year": existing_extraction_data.get("crop_year"),
            "harvest_window": existing_extraction_data.get("harvest_window"),
            "sensory_params": existing_extraction_data.get("sensory_params"),
            "brew_methods": existing_extraction_data.get("brew_methods"),
            "estates": existing_extraction_data.get("estates"),
            "altitude": existing_extraction_data.get("altitude"),
        }
        
        # Identify missing fields (where value is None or empty list/dict)
        for field in p2_fields:
            field_value = existing_fields.get(field)
            if field_value is None or (isinstance(field_value, list) and len(field_value) == 0) or (isinstance(field_value, dict) and len(field_value) == 0):
                missing_fields.append(field)
        
        # For brew_methods: If variant-extracted methods exist, merge with existing
        if variant_brew_methods:
            existing_brew_methods = existing_fields.get("brew_methods") or []
            if isinstance(existing_brew_methods, list):
                # Merge and deduplicate
                all_brew_methods = list(set(existing_brew_methods + variant_brew_methods))
                existing_fields["brew_methods"] = all_brew_methods
                # Remove from missing if now present
                if "brew_methods" in missing_fields and all_brew_methods:
                    missing_fields.remove("brew_methods")
        
        # If all fields present, return existing extraction
        if not missing_fields:
            # Get confidence from enrichment if available
            try:
                supabase = get_client()
                enrichment_response = supabase.table("enrichments").select("confidence_score").eq("artifact_id", artifact_id).eq("field", "p2_fields").execute()
                confidence = enrichment_response.data[0].get("confidence_score", 0.0) if enrichment_response.data else existing_extraction_data.get("confidence", 0.0)
            except Exception:
                confidence = existing_extraction_data.get("confidence", 0.0)
            
            _logger.info(
                "P2 fields already extracted, using existing extraction",
                extra={
                    **log_context,
                    "p2_crop_year": existing_fields.get("crop_year"),
                    "p2_harvest_window": existing_fields.get("harvest_window"),
                    "p2_sensory_params": existing_fields.get("sensory_params"),
                    "p2_brew_methods": existing_fields.get("brew_methods"),
                    "p2_estates": existing_fields.get("estates"),
                    "p2_altitude": existing_fields.get("altitude"),
                    "confidence": confidence,
                    "source": "existing",
                }
            )
            return {
                "crop_year": existing_fields.get("crop_year"),
                "harvest_window": existing_fields.get("harvest_window"),
                "sensory_params": existing_fields.get("sensory_params"),
                "brew_methods": existing_fields.get("brew_methods"),
                "estates": existing_fields.get("estates"),
                "altitude": existing_fields.get("altitude"),
                "confidence": confidence,
                "raw_response": json.dumps(existing_extraction_data) if isinstance(existing_extraction_data, dict) else str(existing_extraction_data),
                "success": True,
                "error": None,
            }
    else:
        # No existing extraction - all fields are missing
        missing_fields = p2_fields
        # If variant brew methods exist, add them to existing_fields
        if variant_brew_methods:
            existing_fields["brew_methods"] = variant_brew_methods
            if "brew_methods" in missing_fields:
                missing_fields.remove("brew_methods")
    
    # Step 3: Generate cache key and check cache
    # Cache key: md5(f"p2_{markdown[:2000]}{product_name}{product_description[:500]}".encode()).hexdigest()
    # Prefix "p2_" ensures P0, P1, and P2 cache entries don't collide
    markdown_truncated = markdown[:2000] if markdown else ""
    description_truncated = product_description[:500] if product_description else ""
    cache_input = f"p2_{markdown_truncated}{product_name}{description_truncated}".encode()
    cache_key = hashlib.md5(cache_input).hexdigest()
    
    cached_result = await _check_cache_p2(cache_key)
    if cached_result:
        # Cache hit - merge with existing extraction (if any)
        _logger.info(
            "P2 extraction cache hit",
            extra={
                **log_context,
                "cache_key": cache_key,
                "cache_hit": True,
            }
        )
        
        # Merge cached result with existing fields (preserve existing, add from cache)
        merged_result = {**existing_fields}
        # If no existing fields, use all fields from cache; otherwise only add missing fields
        if not existing_fields:
            # No existing extraction - use all fields from cache
            for field in p2_fields:
                if field in cached_result:
                    merged_result[field] = cached_result.get(field)
        else:
            # Existing extraction - only add missing fields from cache
            for field in missing_fields:
                if field in cached_result:
                    merged_result[field] = cached_result.get(field)
        
        # Special handling for brew_methods: Merge variant-extracted with cached
        if variant_brew_methods:
            cached_brew_methods = merged_result.get("brew_methods") or []
            if isinstance(cached_brew_methods, list):
                all_brew_methods = list(set(cached_brew_methods + variant_brew_methods))
                merged_result["brew_methods"] = all_brew_methods
        
        # Validate P2 fields
        validated_result = _validate_p2_fields(merged_result)
        
        # Calculate confidence (average of field confidences, or use cached confidence)
        confidence = cached_result.get("confidence", 0.0)
        
        # Store enrichment (merged result)
        try:
            await _store_enrichment(
                artifact_id,
                "p2_fields",
                validated_result,
                confidence,
            )
        except Exception as e:
            _logger.warning(
                "Failed to store enrichment from cache",
                extra={
                    **log_context,
                    "error": str(e),
                }
            )
        
        _logger.info(
            "P2 fields extracted from cache",
            extra={
                **log_context,
                "p2_crop_year": validated_result.get("crop_year"),
                "p2_harvest_window": validated_result.get("harvest_window"),
                "p2_sensory_params": validated_result.get("sensory_params"),
                "p2_brew_methods": validated_result.get("brew_methods"),
                "p2_estates": validated_result.get("estates"),
                "p2_altitude": validated_result.get("altitude"),
                "confidence": confidence,
                "source": "cache",
            }
        )
        
        return {
            "crop_year": validated_result.get("crop_year"),
            "harvest_window": validated_result.get("harvest_window"),
            "sensory_params": validated_result.get("sensory_params"),
            "brew_methods": validated_result.get("brew_methods"),
            "estates": validated_result.get("estates"),
            "altitude": validated_result.get("altitude"),
            "confidence": confidence,
            "raw_response": cached_result.get("raw_response", ""),
            "success": True,
            "error": None,
        }
    
    # Step 4: Cache miss - call DeepSeek LLM API
    _logger.info(
        "P2 extraction cache miss, calling LLM API",
        extra={
            **log_context,
            "cache_key": cache_key,
            "cache_hit": False,
            "missing_fields": missing_fields if missing_fields else "all_fields",
            "variant_brew_methods": variant_brew_methods,
        }
    )
    
    # Get API key
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        error_msg = "DEEPSEEK_API_KEY environment variable not set (required for P2 extraction)"
        _logger.error(
            "API key missing",
            extra={
                **log_context,
                "error": error_msg,
            }
        )
        return {
            "success": False,
            "error": error_msg,
            "crop_year": None,
            "harvest_window": None,
            "sensory_params": None,
            "brew_methods": variant_brew_methods if variant_brew_methods else None,
            "estates": None,
            "altitude": None,
            "confidence": 0.0,
            "raw_response": "",
        }
    
    # Build extraction prompt
    # If existing extraction, prompt to extract only missing fields
    if missing_fields:
        fields_to_extract = ", ".join(missing_fields)
        extraction_instruction = f"Extract only the following missing fields: {fields_to_extract}. Do not extract fields that are already known."
    else:
        extraction_instruction = "Extract all P2 fields: crop_year, harvest_window, sensory_params, brew_methods, estates, altitude."
    
    # Special instruction for brew_methods if variant-extracted methods exist
    brew_method_instruction = ""
    if variant_brew_methods and "brew_methods" in missing_fields:
        brew_method_instruction = f"\n\n**Important:** Variant-extracted brew methods (already found): {', '.join(variant_brew_methods)}. Extract additional brew methods from the product description that are NOT already in this list. Complement, don't duplicate."
    elif variant_brew_methods:
        brew_method_instruction = f"\n\n**Note:** Variant-extracted brew methods (already found): {', '.join(variant_brew_methods)}. These are already extracted, so focus on other fields."
    
    system_prompt = "You are a coffee product data extraction expert. Extract P2 fields (crop_year, harvest_window, sensory_params, brew_methods, estates, altitude) from product information."
    user_prompt = f"""Extract P2 fields (crop_year, harvest_window, sensory_params, brew_methods, estates, altitude) from this coffee product.

Product Name: {product_name}
Product Description: {product_description}
Markdown Content (first 2000 chars): {markdown_truncated}

{extraction_instruction}

**Important Notes:**
- P2 fields are optional - many may be None (only extract when clearly available in the text)
- Extract altitude from phrases like "1450 masl" or "1050 MASL" or "1200 meters above sea level" → extract numeric value (integer)
- Extract estate names (e.g., "Salawara Estate", "Zoya Estate") - look for "Estate" suffix
- For brew_methods: Extract from product descriptions (e.g., "espresso, pourover, aeropress"){brew_method_instruction}
- For sensory_params: Infer scores from qualitative descriptions (e.g., "low acidity" → 0.3, "bright medium+ acidity" → 0.7)
- Crop year and harvest window are rarely mentioned - set to null if not found

Return your response as JSON with the following structure:
{{
    "crop_year": 2024 | null,  # Integer year or null
    "harvest_window": "January-March" | null,  # String or null
    "sensory_params": {{"acidity": 0.7, "body": 0.6, "flavor": 0.8}} | null,  # Dict with acidity, body, flavor (0.0-1.0) or null
    "brew_methods": ["espresso", "pour-over"] | null,  # List of strings or null
    "estates": ["Estate Name"] | null,  # List of strings or null
    "altitude": 1200 | null,  # Integer (meters) or null
    "confidence": 0.0-1.0  # Confidence score for extraction
}}

If a field cannot be determined from the provided information, set it to null. For lists, return an empty array [] if no values found."""
    
    # Build request payload
    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,  # Low temperature for consistent extraction
    }
    
    # Build request headers
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    # Retry logic with exponential backoff (async version)
    max_attempts = 3
    initial_delay = 1.0
    last_exception = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            # Make async HTTP request
            async with httpx.AsyncClient(timeout=DEEPSEEK_TIMEOUT) as client:
                response = await client.post(
                    DEEPSEEK_API_ENDPOINT,
                    json=payload,
                    headers=headers,
                )
                
                # Handle rate limit (HTTP 429)
                if response.status_code == 429:
                    if attempt < max_attempts:
                        delay = initial_delay * (2 ** (attempt - 1))
                        _logger.warning(
                            "Rate limited, retrying",
                            extra={
                                **log_context,
                                "attempt": attempt,
                                "delay": delay,
                                "status_code": 429,
                            }
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        error_msg = f"Rate limited after {max_attempts} attempts"
                        _logger.error(
                            "Rate limit exceeded",
                            extra={
                                **log_context,
                                "attempt": attempt,
                                "status_code": 429,
                            }
                        )
                        return {
                            "success": False,
                            "error": error_msg,
                            "crop_year": None,
                            "harvest_window": None,
                            "sensory_params": None,
                            "brew_methods": variant_brew_methods if variant_brew_methods else None,
                            "estates": None,
                            "altitude": None,
                            "confidence": 0.0,
                            "raw_response": "",
                        }
                
                # Raise for other HTTP errors
                response.raise_for_status()
                
                # Parse response JSON
                response_data = response.json()
                
                # Extract content from response
                content = response_data.get("choices", [{}])[0].get("message", {}).get("content", "")
                
                if not content:
                    error_msg = "Empty response content from LLM API"
                    _logger.error(
                        "Empty response content",
                        extra={
                            **log_context,
                            "response_data": response_data,
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "crop_year": None,
                        "harvest_window": None,
                        "sensory_params": None,
                        "brew_methods": variant_brew_methods if variant_brew_methods else None,
                        "estates": None,
                        "altitude": None,
                        "confidence": 0.0,
                        "raw_response": "",
                    }
                
                # Parse JSON from content string
                try:
                    # Try to extract JSON from markdown code blocks if present
                    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
                    if json_match:
                        llm_result = json.loads(json_match.group(1))
                    else:
                        # Try parsing the entire content as JSON
                        llm_result = json.loads(content)
                except json.JSONDecodeError as e:
                    error_msg = f"Failed to parse LLM response as JSON: {str(e)}"
                    _logger.error(
                        "JSON parse error",
                        extra={
                            **log_context,
                            "content": content,
                            "error": str(e),
                        }
                    )
                    return {
                        "success": False,
                        "error": error_msg,
                        "crop_year": None,
                        "harvest_window": None,
                        "sensory_params": None,
                        "brew_methods": variant_brew_methods if variant_brew_methods else None,
                        "estates": None,
                        "altitude": None,
                        "confidence": 0.0,
                        "raw_response": content,
                    }
                
                # Extract P2 fields from LLM response
                llm_extracted = {
                    "crop_year": llm_result.get("crop_year"),
                    "harvest_window": llm_result.get("harvest_window"),
                    "sensory_params": llm_result.get("sensory_params"),
                    "brew_methods": llm_result.get("brew_methods"),
                    "estates": llm_result.get("estates"),
                    "altitude": llm_result.get("altitude"),
                }
                
                # Merge variant-extracted brew methods with LLM-extracted brew methods
                if variant_brew_methods:
                    llm_brew_methods = llm_extracted.get("brew_methods") or []
                    if isinstance(llm_brew_methods, list):
                        # Merge and deduplicate
                        all_brew_methods = list(set(llm_brew_methods + variant_brew_methods))
                        llm_extracted["brew_methods"] = all_brew_methods
                    else:
                        llm_extracted["brew_methods"] = variant_brew_methods
                
                # Merge with existing extraction (preserve existing, add missing)
                merged_result = {**existing_fields}
                for field in missing_fields:
                    if field in llm_extracted:
                        merged_result[field] = llm_extracted.get(field)
                
                # Special handling: Always merge brew_methods if LLM extracted them and variants exist
                # This ensures variant and LLM brew methods are combined even if brew_methods wasn't in missing_fields
                if variant_brew_methods and "brew_methods" in llm_extracted:
                    existing_brew = merged_result.get("brew_methods") or []
                    llm_brew = llm_extracted.get("brew_methods") or []
                    if isinstance(existing_brew, list) and isinstance(llm_brew, list):
                        # Merge variant, existing, and LLM brew methods
                        all_brew_methods = list(set(variant_brew_methods + existing_brew + llm_brew))
                        merged_result["brew_methods"] = all_brew_methods
                    elif isinstance(llm_brew, list):
                        # Merge variant and LLM brew methods
                        all_brew_methods = list(set(variant_brew_methods + llm_brew))
                        merged_result["brew_methods"] = all_brew_methods
                
                # Validate P2 fields
                validated_result = _validate_p2_fields(merged_result)
                
                # Calculate confidence (average of field confidences, or use LLM confidence)
                confidence = llm_result.get("confidence", 0.0)
                
                # Store cache (async, doesn't block)
                cache_data = {
                    **validated_result,
                    "confidence": confidence,
                    "raw_response": content,
                }
                try:
                    await _store_cache_p2(cache_key, cache_data, ttl_days=30)
                except Exception as e:
                    _logger.warning(
                        "Failed to store cache",
                        extra={
                            **log_context,
                            "error": str(e),
                        }
                    )
                
                # Store enrichment
                try:
                    await _store_enrichment(
                        artifact_id,
                        "p2_fields",
                        validated_result,
                        confidence,
                    )
                except Exception as e:
                    _logger.warning(
                        "Failed to store enrichment",
                        extra={
                            **log_context,
                            "error": str(e),
                        }
                    )
                
                _logger.info(
                    "P2 fields extracted from LLM",
                    extra={
                        **log_context,
                        "p2_crop_year": validated_result.get("crop_year"),
                        "p2_harvest_window": validated_result.get("harvest_window"),
                        "p2_sensory_params": validated_result.get("sensory_params"),
                        "p2_brew_methods": validated_result.get("brew_methods"),
                        "p2_estates": validated_result.get("estates"),
                        "p2_altitude": validated_result.get("altitude"),
                        "confidence": confidence,
                        "source": "llm",
                        "variant_brew_methods": variant_brew_methods,
                    }
                )
                
                # Log low confidence warnings
                if confidence < 0.7:
                    _logger.warning(
                        "Low confidence P2 extraction",
                        extra={
                            **log_context,
                            "confidence": confidence,
                            "recommendation": "manual_review",
                        }
                    )
                
                return {
                    "crop_year": validated_result.get("crop_year"),
                    "harvest_window": validated_result.get("harvest_window"),
                    "sensory_params": validated_result.get("sensory_params"),
                    "brew_methods": validated_result.get("brew_methods"),
                    "estates": validated_result.get("estates"),
                    "altitude": validated_result.get("altitude"),
                    "confidence": confidence,
                    "raw_response": content,
                    "success": True,
                    "error": None,
                }
                
        except httpx.HTTPStatusError as e:
            last_exception = e
            if attempt < max_attempts:
                delay = initial_delay * (2 ** (attempt - 1))
                _logger.warning(
                    "HTTP error, retrying",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "delay": delay,
                        "status_code": e.response.status_code if e.response else None,
                        "error": str(e),
                    }
                )
                await asyncio.sleep(delay)
                continue
            else:
                error_msg = f"HTTP error after {max_attempts} attempts: {str(e)}"
                _logger.error(
                    "HTTP error exceeded retries",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "status_code": e.response.status_code if e.response else None,
                        "error": str(e),
                    }
                )
                return {
                    "success": False,
                    "error": error_msg,
                    "crop_year": None,
                    "harvest_window": None,
                    "sensory_params": None,
                    "brew_methods": variant_brew_methods if variant_brew_methods else None,
                    "estates": None,
                    "altitude": None,
                    "confidence": 0.0,
                    "raw_response": "",
                }
        
        except Exception as e:
            last_exception = e
            if attempt < max_attempts:
                delay = initial_delay * (2 ** (attempt - 1))
                _logger.warning(
                    "Error during P2 extraction, retrying",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "delay": delay,
                        "error": str(e),
                    }
                )
                await asyncio.sleep(delay)
                continue
            else:
                error_msg = f"Error after {max_attempts} attempts: {str(e)}"
                _logger.error(
                    "P2 extraction failed",
                    extra={
                        **log_context,
                        "attempt": attempt,
                        "error": str(e),
                    }
                )
                return {
                    "success": False,
                    "error": error_msg,
                    "crop_year": None,
                    "harvest_window": None,
                    "sensory_params": None,
                    "brew_methods": variant_brew_methods if variant_brew_methods else None,
                    "estates": None,
                    "altitude": None,
                    "confidence": 0.0,
                    "raw_response": "",
                }
    
    # Fallback (should never reach here)
    return {
        "success": False,
        "error": f"Unknown error during P2 extraction: {str(last_exception) if last_exception else 'No exception'}",
        "crop_year": None,
        "harvest_window": None,
        "sensory_params": None,
        "brew_methods": variant_brew_methods if variant_brew_methods else None,
        "estates": None,
        "altitude": None,
        "confidence": 0.0,
        "raw_response": "",
    }


async def apply_enrichments(coffee_id: str, artifact_id: str) -> Dict[str, Any]:
    """Apply LLM-extracted enrichments to a coffee record.
    
    Queries the enrichments table for enrichments linked to artifact_id where
    applied=False, parses llm_result JSON, identifies enrichment type (P0, P1, P2),
    and applies enrichment data to coffee record via RPC functions.
    
    **Enrichment Application Flow:**
    1. Query enrichments table for enrichments linked to artifact_id where applied=False
    2. Group enrichments by field type (p0_fields, p1_fields, p2_fields)
    3. Apply P0 fields first (critical fields: roast_level, process, bean_species)
    4. Apply P1 fields second (important fields: flavor_notes, regions, tags, roast_style)
    5. Apply P2 fields last (optional fields: altitude, sensory_params, metadata)
    6. Update enrichments.applied = True after successful application
    
    **Field Mappings:**
    - **P0 Fields:** roast_level → p_roast_level, process → p_process, bean_species → p_bean_species
    - **P1 Fields:** flavor_notes → rpc_upsert_flavor_note() + rpc_upsert_coffee_flavor_note(),
                     regions → p_region (first region), tags → p_tags, roast_style → p_roast_style_raw
    - **P2 Fields:** altitude → p_altitude, sensory_params → p_acidity/p_body/p_sweetness,
                     crop_year/harvest_window/estates/brew_methods → p_notes_raw JSON
    
    Args:
        coffee_id: Coffee ID (UUID string) for the coffee record to update.
        artifact_id: Artifact ID (UUID string) linking to scrape_artifacts.id.
    
    Returns:
        Dictionary with application results:
        {
            "coffee_id": coffee_id,
            "artifact_id": artifact_id,
            "enrichments_applied": count,
            "enrichments_skipped": count,
            "errors": [{"enrichment_id": id, "error": message, "field_type": "p0_fields"|"p1_fields"|"p2_fields"}]
        }
    
    Note:
        - Must be called after coffee record is created (Epic 4 Story 4.2)
        - Enrichment application failures are non-critical (data already stored in enrichments table)
        - Continues processing other enrichments if one fails
        - Logs errors with context but doesn't raise exceptions
    """
    from src.database.rpc_calls import (
        upsert_coffee,
        rpc_upsert_flavor_note,
        rpc_upsert_coffee_flavor_note,
    )
    
    # Initialize result tracking
    result = {
        "coffee_id": coffee_id,
        "artifact_id": artifact_id,
        "enrichments_applied": 0,
        "enrichments_skipped": 0,
        "errors": [],
    }
    
    # Input validation
    if not coffee_id or not artifact_id:
        _logger.warning(
            "Invalid input parameters for enrichment application",
            extra={
                "coffee_id": coffee_id,
                "artifact_id": artifact_id,
            }
        )
        result["errors"].append({
            "enrichment_id": None,
            "error": "coffee_id and artifact_id must be provided",
            "field_type": None,
        })
        return result
    
    try:
        # Validate coffee_id exists
        supabase = get_client()
        coffee_check = supabase.table("coffees").select("id").eq("id", coffee_id).limit(1).execute()
        if not coffee_check.data or len(coffee_check.data) == 0:
            _logger.warning(
                "Coffee record not found",
                extra={
                    "coffee_id": coffee_id,
                    "artifact_id": artifact_id,
                }
            )
            result["errors"].append({
                "enrichment_id": None,
                "error": f"Coffee record not found: {coffee_id}",
                "field_type": None,
            })
            return result
        
        # Validate artifact_id exists
        artifact_check = supabase.table("scrape_artifacts").select("id").eq("id", artifact_id).limit(1).execute()
        if not artifact_check.data or len(artifact_check.data) == 0:
            _logger.warning(
                "Artifact record not found",
                extra={
                    "coffee_id": coffee_id,
                    "artifact_id": artifact_id,
                }
            )
            result["errors"].append({
                "enrichment_id": None,
                "error": f"Artifact record not found: {artifact_id}",
                "field_type": None,
            })
            return result
        
        # Query enrichments table for enrichments linked to artifact_id where applied=False
        enrichments_response = supabase.table("enrichments").select("*").eq("artifact_id", artifact_id).eq("applied", False).execute()
        
        if not enrichments_response.data or len(enrichments_response.data) == 0:
            _logger.info(
                "No unapplied enrichments found",
                extra={
                    "coffee_id": coffee_id,
                    "artifact_id": artifact_id,
                }
            )
            return result
        
        # Group enrichments by field type
        enrichments_by_type = {
            "p0_fields": [],
            "p1_fields": [],
            "p2_fields": [],
        }
        
        for enrichment in enrichments_response.data:
            field_type = enrichment.get("field", "")
            if field_type in enrichments_by_type:
                enrichments_by_type[field_type].append(enrichment)
            else:
                _logger.warning(
                    "Unknown enrichment field type",
                    extra={
                        "coffee_id": coffee_id,
                        "artifact_id": artifact_id,
                        "enrichment_id": enrichment.get("enrichment_id"),
                        "field": field_type,
                    }
                )
                result["enrichments_skipped"] += 1
        
        # Apply enrichments in order: P0 → P1 → P2
        # P0 fields (critical)
        for enrichment in enrichments_by_type["p0_fields"]:
            try:
                await _apply_p0_enrichment(coffee_id, enrichment, result)
            except Exception as e:
                error_info = {
                    "enrichment_id": enrichment.get("enrichment_id"),
                    "error": str(e),
                    "field_type": "p0_fields",
                }
                result["errors"].append(error_info)
                _logger.error(
                    "Failed to apply P0 enrichment",
                    extra={
                        "coffee_id": coffee_id,
                        "artifact_id": artifact_id,
                        **error_info,
                    },
                    exc_info=True,
                )
        
        # P1 fields (important)
        for enrichment in enrichments_by_type["p1_fields"]:
            try:
                await _apply_p1_enrichment(coffee_id, enrichment, result)
            except Exception as e:
                error_info = {
                    "enrichment_id": enrichment.get("enrichment_id"),
                    "error": str(e),
                    "field_type": "p1_fields",
                }
                result["errors"].append(error_info)
                _logger.error(
                    "Failed to apply P1 enrichment",
                    extra={
                        "coffee_id": coffee_id,
                        "artifact_id": artifact_id,
                        **error_info,
                    },
                    exc_info=True,
                )
        
        # P2 fields (optional)
        for enrichment in enrichments_by_type["p2_fields"]:
            try:
                await _apply_p2_enrichment(coffee_id, enrichment, result)
            except Exception as e:
                error_info = {
                    "enrichment_id": enrichment.get("enrichment_id"),
                    "error": str(e),
                    "field_type": "p2_fields",
                }
                result["errors"].append(error_info)
                _logger.error(
                    "Failed to apply P2 enrichment",
                    extra={
                        "coffee_id": coffee_id,
                        "artifact_id": artifact_id,
                        **error_info,
                    },
                    exc_info=True,
                )
        
        # Log application summary
        _logger.info(
            "Enrichment application completed",
            extra={
                "coffee_id": coffee_id,
                "artifact_id": artifact_id,
                "enrichments_applied": result["enrichments_applied"],
                "enrichments_skipped": result["enrichments_skipped"],
                "errors_count": len(result["errors"]),
            }
        )
        
        return result
        
    except Exception as e:
        # Handle unexpected errors
        error_info = {
            "enrichment_id": None,
            "error": f"Unexpected error during enrichment application: {str(e)}",
            "field_type": None,
        }
        result["errors"].append(error_info)
        _logger.error(
            "Unexpected error during enrichment application",
            extra={
                "coffee_id": coffee_id,
                "artifact_id": artifact_id,
                **error_info,
            },
            exc_info=True,
        )
        return result


async def _apply_p0_enrichment(coffee_id: str, enrichment: Dict, result: Dict) -> None:
    """Apply P0 field enrichment to coffee record.
    
    Extracts P0 fields (roast_level, process, bean_species) from llm_result JSON,
    validates enum values, and calls rpc_upsert_coffee() with P0 field parameters.
    
    Args:
        coffee_id: Coffee ID (UUID string).
        enrichment: Enrichment record from enrichments table.
        result: Result dictionary to update with application status.
    """
    from src.database.rpc_calls import upsert_coffee
    
    enrichment_id = enrichment.get("enrichment_id")
    llm_result = enrichment.get("llm_result", {})
    
    # Extract P0 fields from llm_result JSON
    roast_level_raw = llm_result.get("roast_level")
    process_raw = llm_result.get("process")
    bean_species_raw = llm_result.get("bean_species")
    
    # Validate enum values and get validated versions
    roast_level = _validate_enum(roast_level_raw, "roast_level") if roast_level_raw is not None else None
    process = _validate_enum(process_raw, "process") if process_raw is not None else None
    bean_species = _validate_enum(bean_species_raw, "bean_species") if bean_species_raw is not None else None
    
    # Validate enrichment data structure
    validation_result = _validate_p0_enrichment({
        "roast_level": roast_level,
        "process": process,
        "bean_species": bean_species,
    })
    
    if not validation_result["valid"]:
        _logger.warning(
            "P0 enrichment validation failed",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "warnings": validation_result["warnings"],
                "skipped_fields": validation_result["skipped_fields"],
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    # Build RPC parameters with only non-None validated fields
    coffee_data = {}
    if roast_level is not None:
        coffee_data["p_roast_level"] = roast_level
    if process is not None:
        coffee_data["p_process"] = process
    if bean_species is not None:
        coffee_data["p_bean_species"] = bean_species
    
    # Skip if no fields to update
    if not coffee_data:
        _logger.info(
            "No P0 fields to apply (all None)",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    # Note: upsert_coffee requires many required parameters, but we're only updating
    # specific fields. We need to get existing coffee data first and merge.
    # For now, we'll call upsert_coffee with minimal required params + our updates.
    # This is a limitation - ideally we'd have a partial update function.
    # For this story, we'll assume coffee record already exists and we're just updating.
    
    # Get existing coffee data to merge
    supabase = get_client()
    existing_coffee = supabase.table("coffees").select("*").eq("id", coffee_id).limit(1).execute()
    
    if not existing_coffee.data or len(existing_coffee.data) == 0:
        _logger.warning(
            "Coffee record not found for P0 enrichment",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    existing = existing_coffee.data[0]
    
    # Merge existing data with P0 updates
    # Note: upsert_coffee requires all required parameters, so we need to pass them
    coffee_update = {
        "p_roaster_id": existing["roaster_id"],
        "p_platform_product_id": existing["platform_product_id"],
        "p_name": existing["name"],
        "p_slug": existing["slug"],
        "p_description_md": existing.get("description_md", ""),
        "p_direct_buy_url": existing.get("direct_buy_url", ""),
        "p_bean_species": coffee_data.get("p_bean_species", existing.get("bean_species", "arabica")),
        "p_process": coffee_data.get("p_process", existing.get("process", "washed")),
        "p_roast_level": coffee_data.get("p_roast_level", existing.get("roast_level", "medium")),
        "p_process_raw": existing.get("process_raw", ""),
        "p_roast_level_raw": existing.get("roast_level_raw", ""),
        "p_roast_style_raw": existing.get("roast_style_raw", ""),
    }
    
    # Add P0 field updates (override with enrichment data if provided)
    if roast_level is not None:
        coffee_update["p_roast_level"] = roast_level
    if process is not None:
        coffee_update["p_process"] = process
    if bean_species is not None:
        coffee_update["p_bean_species"] = bean_species
    
    try:
        # Call rpc_upsert_coffee() with P0 field parameters
        upsert_coffee(coffee_update)
        
        # Update enrichments.applied = True after successful application
        supabase.table("enrichments").update({"applied": True}).eq("enrichment_id", enrichment_id).execute()
        
        result["enrichments_applied"] += 1
        
        _logger.info(
            "P0 fields applied",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "fields": ["roast_level", "process", "bean_species"],
                "values": {
                    "roast_level": roast_level,
                    "process": process,
                    "bean_species": bean_species,
                },
            }
        )
    except Exception as e:
        _logger.error(
            "Failed to apply P0 enrichment via RPC",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "error": str(e),
            },
            exc_info=True,
        )
        raise


async def _apply_p1_enrichment(coffee_id: str, enrichment: Dict, result: Dict) -> None:
    """Apply P1 field enrichment to coffee record.
    
    Extracts P1 fields (flavor_notes, regions, tags, roast_style) from llm_result JSON
    and applies them to coffee record via RPC functions.
    
    Args:
        coffee_id: Coffee ID (UUID string).
        enrichment: Enrichment record from enrichments table.
        result: Result dictionary to update with application status.
    """
    from src.database.rpc_calls import (
        upsert_coffee,
        rpc_upsert_flavor_note,
        rpc_upsert_coffee_flavor_note,
    )
    
    enrichment_id = enrichment.get("enrichment_id")
    llm_result = enrichment.get("llm_result", {})
    
    # Extract P1 fields from llm_result JSON
    flavor_notes = llm_result.get("flavor_notes")
    regions = llm_result.get("regions")
    tags = llm_result.get("tags")
    roast_style = llm_result.get("roast_style")
    
    # Validate enrichment data
    validation_result = _validate_p1_enrichment({
        "flavor_notes": flavor_notes,
        "regions": regions,
        "tags": tags,
        "roast_style": roast_style,
    })
    
    if not validation_result["valid"]:
        _logger.warning(
            "P1 enrichment validation failed",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "warnings": validation_result["warnings"],
                "skipped_fields": validation_result["skipped_fields"],
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    # Get existing coffee data for merge
    supabase = get_client()
    existing_coffee = supabase.table("coffees").select("*").eq("id", coffee_id).limit(1).execute()
    
    if not existing_coffee.data or len(existing_coffee.data) == 0:
        _logger.warning(
            "Coffee record not found for P1 enrichment",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    existing = existing_coffee.data[0]
    
    # Apply flavor notes
    flavor_notes_added = 0
    if flavor_notes and isinstance(flavor_notes, list):
        flavor_notes_added = await _apply_flavor_notes(coffee_id, flavor_notes)
        _logger.info(
            "Flavor notes applied",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "flavor_notes_added": flavor_notes_added,
                "flavor_notes": flavor_notes,
            }
        )
    
    # Apply regions (extract first region)
    if regions and isinstance(regions, list) and len(regions) > 0:
        region_name = regions[0]
        coffee_update = {
            "p_roaster_id": existing["roaster_id"],
            "p_platform_product_id": existing["platform_product_id"],
            "p_name": existing["name"],
            "p_slug": existing["slug"],
            "p_description_md": existing.get("description_md", ""),
            "p_direct_buy_url": existing.get("direct_buy_url", ""),
            "p_bean_species": existing.get("bean_species", "arabica"),
            "p_process": existing.get("process", "washed"),
            "p_roast_level": existing.get("roast_level", "medium"),
            "p_process_raw": existing.get("process_raw", ""),
            "p_roast_level_raw": existing.get("roast_level_raw", ""),
            "p_roast_style_raw": existing.get("roast_style_raw", ""),
            "p_region": region_name,
        }
        try:
            upsert_coffee(coffee_update)
            _logger.info(
                "Region applied",
                extra={
                    "coffee_id": coffee_id,
                    "enrichment_id": enrichment_id,
                    "region": region_name,
                }
            )
        except Exception as e:
            _logger.error(
                "Failed to apply region",
                extra={
                    "coffee_id": coffee_id,
                    "enrichment_id": enrichment_id,
                    "region": region_name,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise
    
    # Apply tags
    if tags and isinstance(tags, list):
        coffee_update = {
            "p_roaster_id": existing["roaster_id"],
            "p_platform_product_id": existing["platform_product_id"],
            "p_name": existing["name"],
            "p_slug": existing["slug"],
            "p_description_md": existing.get("description_md", ""),
            "p_direct_buy_url": existing.get("direct_buy_url", ""),
            "p_bean_species": existing.get("bean_species", "arabica"),
            "p_process": existing.get("process", "washed"),
            "p_roast_level": existing.get("roast_level", "medium"),
            "p_process_raw": existing.get("process_raw", ""),
            "p_roast_level_raw": existing.get("roast_level_raw", ""),
            "p_roast_style_raw": existing.get("roast_style_raw", ""),
            "p_tags": tags,
        }
        try:
            upsert_coffee(coffee_update)
            _logger.info(
                "Tags applied",
                extra={
                    "coffee_id": coffee_id,
                    "enrichment_id": enrichment_id,
                    "tags": tags,
                }
            )
        except Exception as e:
            _logger.error(
                "Failed to apply tags",
                extra={
                    "coffee_id": coffee_id,
                    "enrichment_id": enrichment_id,
                    "tags": tags,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise
    
    # Apply roast style
    if roast_style and isinstance(roast_style, str):
        coffee_update = {
            "p_roaster_id": existing["roaster_id"],
            "p_platform_product_id": existing["platform_product_id"],
            "p_name": existing["name"],
            "p_slug": existing["slug"],
            "p_description_md": existing.get("description_md", ""),
            "p_direct_buy_url": existing.get("direct_buy_url", ""),
            "p_bean_species": existing.get("bean_species", "arabica"),
            "p_process": existing.get("process", "washed"),
            "p_roast_level": existing.get("roast_level", "medium"),
            "p_process_raw": existing.get("process_raw", ""),
            "p_roast_level_raw": existing.get("roast_level_raw", ""),
            "p_roast_style_raw": roast_style,
        }
        try:
            upsert_coffee(coffee_update)
            _logger.info(
                "Roast style applied",
                extra={
                    "coffee_id": coffee_id,
                    "enrichment_id": enrichment_id,
                    "roast_style": roast_style,
                }
            )
        except Exception as e:
            _logger.error(
                "Failed to apply roast style",
                extra={
                    "coffee_id": coffee_id,
                    "enrichment_id": enrichment_id,
                    "roast_style": roast_style,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise
    
    # Update enrichments.applied = True after successful application
    supabase.table("enrichments").update({"applied": True}).eq("enrichment_id", enrichment_id).execute()
    
    result["enrichments_applied"] += 1


async def _apply_p2_enrichment(coffee_id: str, enrichment: Dict, result: Dict) -> None:
    """Apply P2 field enrichment to coffee record.
    
    Extracts P2 fields (crop_year, harvest_window, sensory_params, brew_methods,
    estates, altitude) from llm_result JSON and applies them to coffee record.
    
    Args:
        coffee_id: Coffee ID (UUID string).
        enrichment: Enrichment record from enrichments table.
        result: Result dictionary to update with application status.
    """
    from src.database.rpc_calls import upsert_coffee
    
    enrichment_id = enrichment.get("enrichment_id")
    llm_result = enrichment.get("llm_result", {})
    
    # Extract P2 fields from llm_result JSON
    crop_year = llm_result.get("crop_year")
    harvest_window = llm_result.get("harvest_window")
    sensory_params = llm_result.get("sensory_params")
    brew_methods = llm_result.get("brew_methods")
    estates = llm_result.get("estates")
    altitude = llm_result.get("altitude")
    
    # Validate enrichment data
    validation_result = _validate_p2_enrichment({
        "crop_year": crop_year,
        "harvest_window": harvest_window,
        "sensory_params": sensory_params,
        "brew_methods": brew_methods,
        "estates": estates,
        "altitude": altitude,
    })
    
    if not validation_result["valid"]:
        _logger.warning(
            "P2 enrichment validation failed",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "warnings": validation_result["warnings"],
                "skipped_fields": validation_result["skipped_fields"],
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    # Get existing coffee data for merge
    supabase = get_client()
    existing_coffee = supabase.table("coffees").select("*").eq("id", coffee_id).limit(1).execute()
    
    if not existing_coffee.data or len(existing_coffee.data) == 0:
        _logger.warning(
            "Coffee record not found for P2 enrichment",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
            }
        )
        result["enrichments_skipped"] += 1
        return
    
    existing = existing_coffee.data[0]
    
    # Build base coffee update with required parameters
    coffee_update = {
        "p_roaster_id": existing["roaster_id"],
        "p_platform_product_id": existing["platform_product_id"],
        "p_name": existing["name"],
        "p_slug": existing["slug"],
        "p_description_md": existing.get("description_md", ""),
        "p_direct_buy_url": existing.get("direct_buy_url", ""),
        "p_bean_species": existing.get("bean_species", "arabica"),
        "p_process": existing.get("process", "washed"),
        "p_roast_level": existing.get("roast_level", "medium"),
        "p_process_raw": existing.get("process_raw", ""),
        "p_roast_level_raw": existing.get("roast_level_raw", ""),
        "p_roast_style_raw": existing.get("roast_style_raw", ""),
    }
    
    # Apply altitude
    if altitude is not None and isinstance(altitude, (int, float)):
        coffee_update["p_altitude"] = int(altitude)
        _logger.info(
            "Altitude applied",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "altitude": altitude,
            }
        )
    
    # Apply sensory params (convert 0.0-1.0 to 0-10 scale)
    if sensory_params and isinstance(sensory_params, dict):
        if "acidity" in sensory_params and sensory_params["acidity"] is not None:
            acidity_value = sensory_params["acidity"]
            if isinstance(acidity_value, (int, float)):
                # Convert from 0.0-1.0 to 0-10 scale if needed
                if 0.0 <= acidity_value <= 1.0:
                    coffee_update["p_acidity"] = int(acidity_value * 10)
                elif 0 <= acidity_value <= 10:
                    coffee_update["p_acidity"] = int(acidity_value)
        
        if "body" in sensory_params and sensory_params["body"] is not None:
            body_value = sensory_params["body"]
            if isinstance(body_value, (int, float)):
                # Convert from 0.0-1.0 to 0-10 scale if needed
                if 0.0 <= body_value <= 1.0:
                    coffee_update["p_body"] = int(body_value * 10)
                elif 0 <= body_value <= 10:
                    coffee_update["p_body"] = int(body_value)
        
        if "flavor" in sensory_params and sensory_params["flavor"] is not None:
            flavor_value = sensory_params["flavor"]
            if isinstance(flavor_value, (int, float)):
                # Convert from 0.0-1.0 to 0-10 scale if needed
                if 0.0 <= flavor_value <= 1.0:
                    coffee_update["p_sweetness"] = int(flavor_value * 10)
                elif 0 <= flavor_value <= 10:
                    coffee_update["p_sweetness"] = int(flavor_value)
        
        _logger.info(
            "Sensory params applied",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "sensory_params": sensory_params,
            }
        )
    
    # Prepare P2 metadata for p_notes_raw JSON
    p2_metadata = {}
    if crop_year is not None:
        p2_metadata["crop_year"] = crop_year
    if harvest_window is not None:
        p2_metadata["harvest_window"] = harvest_window
    if estates is not None and isinstance(estates, list):
        p2_metadata["estates"] = estates
    if brew_methods is not None and isinstance(brew_methods, list):
        p2_metadata["brew_methods"] = brew_methods
    
    # Merge with existing p_notes_raw if present
    existing_notes_raw = existing.get("notes_raw")
    if existing_notes_raw:
        if isinstance(existing_notes_raw, dict):
            p2_metadata = {**existing_notes_raw, **p2_metadata}
        elif isinstance(existing_notes_raw, str):
            try:
                existing_notes_raw_dict = json.loads(existing_notes_raw)
                p2_metadata = {**existing_notes_raw_dict, **p2_metadata}
            except json.JSONDecodeError:
                _logger.warning(
                    "Failed to parse existing notes_raw JSON",
                    extra={
                        "coffee_id": coffee_id,
                        "enrichment_id": enrichment_id,
                        "notes_raw": existing_notes_raw,
                    }
                )
    
    if p2_metadata:
        coffee_update["p_notes_raw"] = p2_metadata
        _logger.info(
            "P2 metadata stored in notes_raw",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "p2_metadata": p2_metadata,
            }
        )
    
    try:
        # Call rpc_upsert_coffee() with P2 field parameters
        upsert_coffee(coffee_update)
        
        # Update enrichments.applied = True after successful application
        supabase.table("enrichments").update({"applied": True}).eq("enrichment_id", enrichment_id).execute()
        
        result["enrichments_applied"] += 1
        
        _logger.info(
            "P2 fields applied",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "fields_applied": ["altitude", "sensory_params", "p2_metadata"],
            }
        )
    except Exception as e:
        _logger.error(
            "Failed to apply P2 enrichment via RPC",
            extra={
                "coffee_id": coffee_id,
                "enrichment_id": enrichment_id,
                "error": str(e),
            },
            exc_info=True,
        )
        raise


async def _apply_flavor_notes(coffee_id: str, flavor_notes: List[str]) -> int:
    """Apply flavor notes to coffee record.
    
    For each flavor note: normalizes name, calls rpc_upsert_flavor_note() to ensure
    flavor note exists, then calls rpc_upsert_coffee_flavor_note() to associate with coffee.
    
    Args:
        coffee_id: Coffee ID (UUID string).
        flavor_notes: List of flavor note names (strings).
    
    Returns:
        Number of flavor notes successfully associated.
    """
    from src.database.rpc_calls import (
        rpc_upsert_flavor_note,
        rpc_upsert_coffee_flavor_note,
    )
    
    notes_added = 0
    
    for note_name in flavor_notes:
        if not note_name or not isinstance(note_name, str):
            continue
        
        try:
            # Normalize flavor note name (lowercase, trim whitespace)
            note_name_clean = note_name.strip()
            note_name_normalized = note_name_clean.lower().replace(" ", "_").replace("-", "_")
            
            # Call rpc_upsert_flavor_note() to ensure flavor note exists
            flavor_note_id = rpc_upsert_flavor_note(
                key=note_name_normalized,
                label=note_name_clean,
                group_key=None
            )
            
            # Call rpc_upsert_coffee_flavor_note() to associate with coffee
            rpc_upsert_coffee_flavor_note(
                coffee_id=coffee_id,
                flavor_note_id=flavor_note_id
            )
            
            notes_added += 1
            
        except Exception as e:
            # Log error but continue with next flavor note
            _logger.warning(
                "Failed to apply flavor note",
                extra={
                    "coffee_id": coffee_id,
                    "note_name": note_name,
                    "error": str(e),
                },
                exc_info=True,
            )
            continue
    
    return notes_added


def _validate_p0_enrichment(enrichment_data: Dict) -> Dict[str, Any]:
    """Validate P0 enrichment data.
    
    Validates enum values for roast_level, process, bean_species against database enums.
    
    Args:
        enrichment_data: Dictionary with P0 fields (roast_level, process, bean_species).
    
    Returns:
        Dictionary with validation results:
        {
            "valid": bool,
            "warnings": [str],
            "skipped_fields": [str]
        }
    """
    warnings = []
    skipped_fields = []
    
    # Validate enum values
    roast_level = enrichment_data.get("roast_level")
    if roast_level is not None:
        validated_roast_level = _validate_enum(roast_level, "roast_level")
        if validated_roast_level is None and roast_level is not None:
            warnings.append(f"Invalid roast_level enum value: {roast_level}")
            skipped_fields.append("roast_level")
    
    process = enrichment_data.get("process")
    if process is not None:
        validated_process = _validate_enum(process, "process")
        if validated_process is None and process is not None:
            warnings.append(f"Invalid process enum value: {process}")
            skipped_fields.append("process")
    
    bean_species = enrichment_data.get("bean_species")
    if bean_species is not None:
        validated_bean_species = _validate_enum(bean_species, "bean_species")
        if validated_bean_species is None and bean_species is not None:
            warnings.append(f"Invalid bean_species enum value: {bean_species}")
            skipped_fields.append("bean_species")
    
    # Valid if at least one field is valid and not skipped
    valid = len([f for f in ["roast_level", "process", "bean_species"] if enrichment_data.get(f) is not None]) > 0 and len(skipped_fields) < 3
    
    return {
        "valid": valid,
        "warnings": warnings,
        "skipped_fields": skipped_fields,
    }


def _validate_p1_enrichment(enrichment_data: Dict) -> Dict[str, Any]:
    """Validate P1 enrichment data.
    
    Validates data types for flavor_notes, regions, tags, roast_style.
    
    Args:
        enrichment_data: Dictionary with P1 fields (flavor_notes, regions, tags, roast_style).
    
    Returns:
        Dictionary with validation results:
        {
            "valid": bool,
            "warnings": [str],
            "skipped_fields": [str]
        }
    """
    warnings = []
    skipped_fields = []
    
    # Validate flavor_notes (list of strings)
    flavor_notes = enrichment_data.get("flavor_notes")
    if flavor_notes is not None and not isinstance(flavor_notes, list):
        warnings.append(f"flavor_notes must be a list, got {type(flavor_notes).__name__}")
        skipped_fields.append("flavor_notes")
    
    # Validate regions (list of strings)
    regions = enrichment_data.get("regions")
    if regions is not None and not isinstance(regions, list):
        warnings.append(f"regions must be a list, got {type(regions).__name__}")
        skipped_fields.append("regions")
    
    # Validate tags (list of strings)
    tags = enrichment_data.get("tags")
    if tags is not None and not isinstance(tags, list):
        warnings.append(f"tags must be a list, got {type(tags).__name__}")
        skipped_fields.append("tags")
    
    # Validate roast_style (string)
    roast_style = enrichment_data.get("roast_style")
    if roast_style is not None and not isinstance(roast_style, str):
        warnings.append(f"roast_style must be a string, got {type(roast_style).__name__}")
        skipped_fields.append("roast_style")
    
    # Valid if at least one field is valid and not skipped
    valid = len([f for f in ["flavor_notes", "regions", "tags", "roast_style"] if enrichment_data.get(f) is not None]) > 0 and len(skipped_fields) < 4
    
    return {
        "valid": valid,
        "warnings": warnings,
        "skipped_fields": skipped_fields,
    }


def _validate_p2_enrichment(enrichment_data: Dict) -> Dict[str, Any]:
    """Validate P2 enrichment data.
    
    Validates data types and structure for crop_year, harvest_window, sensory_params,
    brew_methods, estates, altitude.
    
    Args:
        enrichment_data: Dictionary with P2 fields.
    
    Returns:
        Dictionary with validation results:
        {
            "valid": bool,
            "warnings": [str],
            "skipped_fields": [str]
        }
    """
    warnings = []
    skipped_fields = []
    
    # Validate crop_year (integer)
    crop_year = enrichment_data.get("crop_year")
    if crop_year is not None and not isinstance(crop_year, (int, float)):
        warnings.append(f"crop_year must be a number, got {type(crop_year).__name__}")
        skipped_fields.append("crop_year")
    
    # Validate harvest_window (string)
    harvest_window = enrichment_data.get("harvest_window")
    if harvest_window is not None and not isinstance(harvest_window, str):
        warnings.append(f"harvest_window must be a string, got {type(harvest_window).__name__}")
        skipped_fields.append("harvest_window")
    
    # Validate sensory_params (dict with expected keys, numeric values)
    sensory_params = enrichment_data.get("sensory_params")
    if sensory_params is not None:
        if not isinstance(sensory_params, dict):
            warnings.append(f"sensory_params must be a dict, got {type(sensory_params).__name__}")
            skipped_fields.append("sensory_params")
        else:
            # Validate sensory params structure
            for key, value in sensory_params.items():
                if value is not None and not isinstance(value, (int, float)):
                    warnings.append(f"sensory_params.{key} must be a number, got {type(value).__name__}")
    
    # Validate brew_methods (list of strings)
    brew_methods = enrichment_data.get("brew_methods")
    if brew_methods is not None and not isinstance(brew_methods, list):
        warnings.append(f"brew_methods must be a list, got {type(brew_methods).__name__}")
        skipped_fields.append("brew_methods")
    
    # Validate estates (list of strings)
    estates = enrichment_data.get("estates")
    if estates is not None and not isinstance(estates, list):
        warnings.append(f"estates must be a list, got {type(estates).__name__}")
        skipped_fields.append("estates")
    
    # Validate altitude (integer)
    altitude = enrichment_data.get("altitude")
    if altitude is not None and not isinstance(altitude, (int, float)):
        warnings.append(f"altitude must be a number, got {type(altitude).__name__}")
        skipped_fields.append("altitude")
    
    # Valid if at least one field is valid and not skipped
    valid = len([f for f in ["crop_year", "harvest_window", "sensory_params", "brew_methods", "estates", "altitude"] if enrichment_data.get(f) is not None]) > 0 and len(skipped_fields) < 6
    
    return {
        "valid": valid,
        "warnings": warnings,
        "skipped_fields": skipped_fields,
    }