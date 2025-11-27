"""Scraping orchestrator for ICB Scraping System v4.

This module provides the ScrapingOrchestrator class that coordinates the complete
scraping workflow: product discovery, classification, HTML fetching, LLM extraction,
data normalization, and database storage.

The orchestrator coordinates all components (adapters, scrapers, extractors, database)
but doesn't implement the logic itself - it orchestrates calls to existing functions.
"""

from typing import Dict, Optional, List, Any

from src.adapters.base import Product
from src.adapters.shopify import ShopifyAdapter
from src.adapters.woocommerce import WooCommerceAdapter
from src.database.rpc_calls import start_scrape_run, finish_scrape_run, insert_price
from src.database.supabase_client import get_client
from src.extractors.classification_storage import store_classification_result
from src.extractors.llm_extractor import (
    classify_coffee_product,
    extract_p0_fields_fallback,
    extract_p1_fields_fallback,
    extract_p2_fields_fallback,
)
from src.extractors.normalizers import normalize_variants
from src.orchestrator.run_manager import (
    create_coffee_record,
    create_variant_records_with_prices,
    associate_images,
    associate_flavor_notes,
)
from src.scrapers.crawl4ai_client import Crawl4aiClient
from src.scrapers.html_verifier import HTMLVerifier
from src.storage.artifact_storage import ArtifactStorage
from src.notifications.slack import SlackNotifier
from src.utils.errors import DatabaseError
from src.utils.logging import get_logger

# Module-level logger
_logger = get_logger(__name__)

# Valid run types
VALID_RUN_TYPES = ["full_cadence", "price_cadence", "single_roaster", "manual"]

# Valid platforms
VALID_PLATFORMS = ["shopify", "woocommerce"]


class ScrapingOrchestrator:
    """Orchestrates the complete scraping workflow.
    
    Coordinates all components: adapters, scrapers, extractors, database.
    Doesn't implement the logic itself, but orchestrates calls to existing functions.
    """

    def __init__(self):
        """Initialize the orchestrator."""
        self.crawl4ai_client = Crawl4aiClient()
        self.artifact_storage = ArtifactStorage()
        self.html_verifier = HTMLVerifier()

    async def run_scrape(self, source_id: str, run_type: str, run_id: Optional[str] = None) -> Dict:
        """Run a complete scraping workflow for a product source.
        
        **Workflow Steps:**
        1. Start run: Create run record via RPC
        2. Get product source: Query product_sources table
        3. Discover products: Use adapter to discover products
        4. For each product:
           a. Classify as coffee/non-coffee (before HTML fetching)
           b. If non-coffee: Store classification, skip processing
           c. If coffee (full cadence): Full processing workflow
           d. If price-only run: Only update prices
        5. Finish run: Update run record with stats and status
        
        **Run Types:**
        - `"full_cadence"`: Full processing (classification, HTML, LLM, storage, images)
        - `"price_cadence"`: Price-only processing (skip HTML, classification, LLM, images)
        - `"single_roaster"`: Full processing for single roaster
        - `"manual"`: Full processing triggered manually
        
        Args:
            source_id: Product source ID (UUID string) that references product_sources.id.
            run_type: Run type string, must be one of: "full_cadence", "price_cadence",
                "single_roaster", "manual".
            run_id: Optional run ID (UUID string). If provided, uses this existing run_id
                instead of creating a new run record. Used by manual triggers to reuse
                the run record created before orchestrator execution.
        
        Returns:
            Dictionary with the following structure:
            {
                "run_id": str,  # Run ID (UUID string)
                "status": str,  # Run status: "ok", "partial", "fail"
                "stats": Dict,  # Statistics dictionary
            }
        
        Raises:
            ValueError: If run_type is invalid, platform is invalid, or required fields are missing.
            DatabaseError: If critical database operations fail.
        
        Example:
            >>> orchestrator = ScrapingOrchestrator()
            >>> result = await orchestrator.run_scrape(
            ...     source_id="550e8400-e29b-41d4-a716-446655440000",
            ...     run_type="full_cadence"
            ... )
            >>> print(result)
            {
                "run_id": "660e8400-e29b-41d4-a716-446655440001",
                "status": "ok",
                "stats": {
                    "products_found": 50,
                    "coffee_products": 45,
                    "non_coffee_filtered": 5,
                    "price_updates": 0,
                    "errors": 0
                }
            }
        """
        # Initialize statistics
        stats = {
            "products_found": 0,
            "coffee_products": 0,
            "non_coffee_filtered": 0,
            "price_updates": 0,
            "missing_products": 0,  # Track products not found in database (price cadence only)
            "errors": 0,
        }
        
        run_id: Optional[str] = None
        status = "fail"  # Default to fail, update on success
        
        try:
            # Validate run_type before starting run (prevents creating run records for invalid types)
            if run_type not in VALID_RUN_TYPES:
                error_msg = f"Invalid run_type: {run_type}. Must be one of: {VALID_RUN_TYPES}"
                _logger.error(error_msg, extra={"source_id": source_id, "run_type": run_type})
                raise ValueError(error_msg)
            
            # Step 1: Start run (or use existing run_id)
            if run_id is None:
                # Create new run record
                _logger.info(
                    "Starting scrape run",
                    extra={"source_id": source_id, "run_type": run_type}
                )
                
                try:
                    run_id = start_scrape_run(source_id)
                    
                    # Validate run_id
                    if not run_id or not isinstance(run_id, str) or not run_id.strip():
                        error_msg = f"Invalid run_id returned from start_scrape_run: {run_id}"
                        _logger.error(error_msg, extra={"source_id": source_id})
                        raise DatabaseError(error_msg)
                    
                    _logger.info(
                        "Scrape run started",
                        extra={
                            "source_id": source_id,
                            "run_id": run_id,
                            "run_type": run_type
                        }
                    )
                except Exception as e:
                    error_msg = f"Failed to start scrape run: {str(e)}"
                    _logger.error(error_msg, extra={"source_id": source_id}, exc_info=True)
                    raise DatabaseError(error_msg) from e
            else:
                # Use existing run_id (provided by manual trigger)
                _logger.info(
                    "Using existing scrape run",
                    extra={
                        "source_id": source_id,
                        "run_id": run_id,
                        "run_type": run_type
                    }
                )
                
                # Validate run_id format
                if not isinstance(run_id, str) or not run_id.strip():
                    error_msg = f"Invalid run_id provided: {run_id}"
                    _logger.error(error_msg, extra={"source_id": source_id, "run_id": run_id})
                    raise ValueError(error_msg)
            
            # Step 2: Get product source
            try:
                supabase = get_client()
                response = (
                    supabase.table("product_sources")
                    .select("roaster_id, base_url, products_endpoint, platform")
                    .eq("id", source_id)
                    .execute()
                )
                
                if not response.data or len(response.data) == 0:
                    error_msg = f"Product source not found for source_id: {source_id}"
                    _logger.error(error_msg, extra={"source_id": source_id})
                    raise ValueError(error_msg)
                
                product_source = response.data[0]
                roaster_id = product_source.get("roaster_id")
                base_url = product_source.get("base_url")
                products_endpoint = product_source.get("products_endpoint")
                platform = product_source.get("platform")
                
                # Validate required fields
                required_fields = {
                    "roaster_id": roaster_id,
                    "base_url": base_url,
                    "products_endpoint": products_endpoint,
                    "platform": platform,
                }
                
                missing_fields = [
                    field for field, value in required_fields.items() if not value
                ]
                
                if missing_fields:
                    error_msg = f"Missing required fields in product source: {missing_fields}"
                    _logger.error(
                        error_msg,
                        extra={"source_id": source_id, "missing_fields": missing_fields}
                    )
                    raise ValueError(error_msg)
                
                # Validate platform
                if platform not in VALID_PLATFORMS:
                    error_msg = f"Invalid platform: {platform}. Must be one of: {VALID_PLATFORMS}"
                    _logger.error(
                        error_msg,
                        extra={"source_id": source_id, "platform": platform}
                    )
                    raise ValueError(error_msg)
                
                _logger.info(
                    "Product source retrieved",
                    extra={
                        "source_id": source_id,
                        "roaster_id": roaster_id,
                        "platform": platform,
                        "base_url": base_url,
                    }
                )
            except ValueError:
                # Re-raise ValueError as-is
                raise
            except Exception as e:
                error_msg = f"Failed to get product source: {str(e)}"
                _logger.error(error_msg, extra={"source_id": source_id}, exc_info=True)
                raise DatabaseError(error_msg) from e
            
            # Step 3: Discover products
            try:
                # Instantiate adapter based on platform
                if platform == "shopify":
                    adapter = ShopifyAdapter()
                elif platform == "woocommerce":
                    adapter = WooCommerceAdapter()
                else:
                    # This should never happen due to validation above, but include for safety
                    error_msg = f"Unsupported platform: {platform}"
                    _logger.error(error_msg, extra={"source_id": source_id, "platform": platform})
                    raise ValueError(error_msg)
                
                # Discover products
                products = adapter.discover_products(base_url, products_endpoint)
                
                if not isinstance(products, list):
                    error_msg = f"Adapter.discover_products returned non-list: {type(products)}"
                    _logger.error(error_msg, extra={"source_id": source_id, "platform": platform})
                    raise ValueError(error_msg)
                
                stats["products_found"] = len(products)
                
                _logger.info(
                    "Products discovered",
                    extra={
                        "products_found": len(products),
                        "source_id": source_id,
                        "platform": platform,
                    }
                )
            except ValueError:
                # Re-raise ValueError as-is
                raise
            except Exception as e:
                error_msg = f"Failed to discover products: {str(e)}"
                _logger.error(
                    error_msg,
                    extra={"source_id": source_id, "platform": platform},
                    exc_info=True
                )
                # Adapter errors are critical - set status to fail and return early
                status = "fail"
                stats["errors"] += 1
                raise DatabaseError(error_msg) from e
            
            # Step 4: Process each product
            for product in products:
                try:
                    await self._process_product(
                        product=product,
                        roaster_id=roaster_id,
                        run_id=run_id,
                        run_type=run_type,
                        platform=platform,
                        stats=stats,
                    )
                except Exception as e:
                    # Log error but continue with next product
                    stats["errors"] += 1
                    _logger.error(
                        "Product processing failed",
                        extra={
                            "product_id": getattr(product, "platform_product_id", "unknown"),
                            "run_id": run_id,
                            "error": str(e),
                            "error_type": type(e).__name__,
                        },
                        exc_info=True
                    )
                    # Continue with next product (don't stop processing)
            
            # Step 5: Finish run
            # Determine status based on error count
            if stats["errors"] == 0:
                status = "ok"
            elif stats["errors"] < stats["products_found"]:
                # Some errors but run completed
                status = "partial"
            else:
                # All products failed (critical failure)
                status = "fail"
            
            try:
                finish_scrape_run(run_id, stats, status)
                
                # Log missing products for price cadence runs (AC: #4)
                if run_type == "price_cadence" and stats.get("missing_products", 0) > 0:
                    _logger.info(
                        "Price cadence missing products summary",
                        extra={
                            "run_id": run_id,
                            "missing_products": stats["missing_products"],
                        }
                    )
                
                _logger.info(
                    "Scrape run finished",
                    extra={
                        "run_id": run_id,
                        "status": status,
                        "stats": stats,
                    }
                )
            except Exception as e:
                error_msg = f"Failed to finish scrape run: {str(e)}"
                _logger.error(
                    error_msg,
                    extra={"run_id": run_id, "stats": stats, "status": status},
                    exc_info=True
                )
                # Don't raise - run is complete, just log the error
            
            # Send Slack alerts for critical errors (AC: #6, #7)
            try:
                # Get roaster name for alert message (fallback to roaster_id if query fails)
                roaster_name = str(roaster_id)  # Default to roaster_id
                try:
                    supabase = get_client()
                    roaster_response = (
                        supabase.table("roasters")
                        .select("name")
                        .eq("id", roaster_id)
                        .limit(1)
                        .execute()
                    )
                    if roaster_response.data and len(roaster_response.data) > 0:
                        roaster_name = roaster_response.data[0].get("name", str(roaster_id))
                except Exception:
                    # If roaster name query fails, use roaster_id as fallback
                    pass
                
                # Calculate error rate
                error_rate = 0.0
                if stats.get("products_found", 0) > 0:
                    error_rate = (stats.get("errors", 0) / stats.get("products_found", 1)) * 100
                
                # Check for run failure (AC: #6)
                if status == "fail":
                    alert_message = (
                        f"Run failed: {run_id} for roaster {roaster_name} "
                        f"with {stats.get('errors', 0)} errors ({error_rate:.2f}% error rate)"
                    )
                    alert_context = {
                        "run_id": run_id,
                        "roaster_id": roaster_id,
                        "error_count": stats.get("errors", 0),
                        "products_found": stats.get("products_found", 0),
                        "error_rate": error_rate,
                    }
                    notifier = SlackNotifier()
                    notifier.send_alert(level="error", message=alert_message, context=alert_context)
                
                # Check for high error rate (AC: #7) - even if status is "partial"
                if error_rate > 10.0:
                    alert_message = (
                        f"High error rate: {run_id} for roaster {roaster_name} "
                        f"has {error_rate:.2f}% error rate "
                        f"({stats.get('errors', 0)} errors / {stats.get('products_found', 0)} products)"
                    )
                    alert_context = {
                        "run_id": run_id,
                        "roaster_id": roaster_id,
                        "error_count": stats.get("errors", 0),
                        "products_found": stats.get("products_found", 0),
                        "error_rate": error_rate,
                    }
                    notifier = SlackNotifier()
                    notifier.send_alert(level="error", message=alert_message, context=alert_context)
            except Exception as e:
                # Don't let alert failures crash the orchestrator
                _logger.warning(
                    f"Failed to send Slack alert: {str(e)}",
                    extra={"run_id": run_id, "roaster_id": roaster_id},
                    exc_info=True
                )
            
            return {
                "run_id": run_id,
                "status": status,
                "stats": stats,
            }
            
        except (ValueError, DatabaseError):
            # Re-raise validation and database errors as-is
            raise
        except Exception as e:
            # Unexpected error - log and set status to fail
            error_msg = f"Unexpected error in run_scrape: {str(e)}"
            _logger.error(
                error_msg,
                extra={"source_id": source_id, "run_type": run_type},
                exc_info=True
            )
            
            # Try to finish run with fail status if we have a run_id
            if run_id:
                try:
                    finish_scrape_run(run_id, stats, "fail")
                except Exception:
                    # Ignore errors when finishing failed run
                    pass
            
            raise DatabaseError(error_msg) from e

    async def _process_product(
        self,
        product: Product,
        roaster_id: str,
        run_id: str,
        run_type: str,
        platform: str,
        stats: Dict,
    ) -> None:
        """Process a single product through the workflow.
        
        Handles classification, HTML fetching, LLM extraction, data normalization,
        and database storage based on run_type.
        
        Args:
            product: Product dataclass instance from adapter.
            roaster_id: Roaster ID (UUID string).
            run_id: Run ID (UUID string).
            run_type: Run type string.
            platform: Platform identifier.
            stats: Statistics dictionary (modified in-place).
        """
        product_id = getattr(product, "platform_product_id", "unknown")
        product_name = getattr(product, "name", "")
        product_description = getattr(product, "description", "")
        
        # Step 4a: Classification (only for non-price-only runs)
        if run_type == "price_cadence":
            # Price-only run: Skip classification, process prices directly
            await self._process_price_only(product, roaster_id, run_id, stats)
            return
        
        # Classification happens BEFORE HTML fetching (critical for performance)
        try:
            classification_result = await classify_coffee_product(
                product_name=product_name,
                product_description=product_description,
                roaster_id=roaster_id,
                product_id=product_id,
                run_id=run_id,
                platform_product_id=product_id,
            )
            
            if not classification_result.get("success", False):
                error_msg = classification_result.get("error", "Unknown classification error")
                _logger.warning(
                    "Classification failed",
                    extra={
                        "product_id": product_id,
                        "error": error_msg,
                        "run_id": run_id,
                    }
                )
                # Treat classification failure as non-coffee (safe fallback)
                classification_result["is_coffee"] = False
                classification_result["confidence"] = 0.0
            
            is_coffee = classification_result.get("is_coffee", False)
            confidence = classification_result.get("confidence", 0.0)
            
            _logger.info(
                "Product classified",
                extra={
                    "product_id": product_id,
                    "is_coffee": is_coffee,
                    "confidence": confidence,
                    "run_id": run_id,
                }
            )
        except Exception as e:
            _logger.error(
                "Classification error",
                extra={
                    "product_id": product_id,
                    "error": str(e),
                    "run_id": run_id,
                },
                exc_info=True
            )
            # Treat classification error as non-coffee (safe fallback)
            is_coffee = False
            confidence = 0.0
            classification_result = {
                "is_coffee": False,
                "confidence": 0.0,
                "success": False,
                "error": str(e),
            }
            # Increment error counter for classification errors
            stats["errors"] += 1
        
        # Step 4b: Non-coffee handling
        if not is_coffee:
            try:
                # Store classification result only
                product_context = {}
                await store_classification_result(
                    product_context=product_context,
                    classification_result=classification_result,
                    roaster_id=roaster_id,
                    run_id=run_id,
                    platform_product_id=product_id,
                )
                
                stats["non_coffee_filtered"] += 1
                
                _logger.info(
                    "Non-coffee product skipped",
                    extra={
                        "product_id": product_id,
                        "action": "skipped_non_coffee",
                        "run_id": run_id,
                    }
                )
            except Exception as e:
                _logger.error(
                    "Failed to store classification for non-coffee product",
                    extra={
                        "product_id": product_id,
                        "error": str(e),
                        "run_id": run_id,
                    },
                    exc_info=True
                )
                # Continue - classification storage failure is non-critical
            
            return
        
        # Step 4c: Coffee processing (full cadence)
        try:
            # Execute workflow sequence
            # 1. Fetch HTML via Crawl4ai
            html_result = await self.crawl4ai_client.fetch_html(
                url=getattr(product, "url", ""),
                is_coffee=True,
                roaster_id=roaster_id,
                product_id=product_id,
                run_id=run_id,
            )
            
            if not html_result.get("success", False):
                error_msg = html_result.get("error", "Unknown HTML fetch error")
                _logger.error(
                    "HTML fetch failed",
                    extra={
                        "product_id": product_id,
                        "error": error_msg,
                        "run_id": run_id,
                    }
                )
                raise Exception(f"HTML fetch failed: {error_msg}")
            
            html_content = html_result.get("html", "")
            markdown = html_result.get("markdown", "")
            status_code = html_result.get("status_code", 0)
            
            # 2. Store artifact in Supabase Storage
            artifact_id = await self.artifact_storage.store_artifact(
                html_content=html_content,
                url=getattr(product, "url", ""),
                run_id=run_id,
                roaster_id=roaster_id,
                product_id=product_id,
                http_status=status_code,
            )
            
            # 3. Verify availability
            availability = self.html_verifier.verify_availability(
                html_content=html_content,
                url=getattr(product, "url", ""),
                status_code=status_code,
            )
            
            # 4. Extract P0/P1/P2 fields via LLM
            enrichments = {}
            
            # P0 fields
            p0_result = await extract_p0_fields_fallback(
                markdown=markdown,
                product_name=product_name,
                product_description=product_description,
                artifact_id=artifact_id,
                roaster_id=roaster_id,
                run_id=run_id,
            )
            if p0_result.get("success", False):
                enrichments.update({
                    "roast_level": p0_result.get("roast_level"),
                    "process": p0_result.get("process"),
                    "bean_species": p0_result.get("bean_species"),
                })
            
            # P1 fields
            p1_result = await extract_p1_fields_fallback(
                markdown=markdown,
                product_name=product_name,
                product_description=product_description,
                artifact_id=artifact_id,
                roaster_id=roaster_id,
                run_id=run_id,
            )
            if p1_result.get("success", False):
                enrichments.update({
                    "flavor_notes": p1_result.get("flavor_notes", []),
                    "origin_country": p1_result.get("origin_country"),
                    "origin_region": p1_result.get("origin_region"),
                    "altitude": p1_result.get("altitude"),
                })
            
            # P2 fields
            p2_result = await extract_p2_fields_fallback(
                markdown=markdown,
                product_name=product_name,
                product_description=product_description,
                artifact_id=artifact_id,
                roaster_id=roaster_id,
                run_id=run_id,
            )
            if p2_result.get("success", False):
                enrichments.update({
                    "certifications": p2_result.get("certifications", []),
                    "harvest_date": p2_result.get("harvest_date"),
                    "processing_method": p2_result.get("processing_method"),
                })
            
            # 5. Normalize variant data
            variants_data = getattr(product, "variants", [])
            normalized_variants = normalize_variants(variants_data, platform)
            
            # 6. Create coffee record
            # enrichments must be a dict (can be empty), not None
            coffee_id = await create_coffee_record(
                product=product,
                roaster_id=roaster_id,
                classification=classification_result,
                availability=availability,
                enrichments=enrichments if enrichments else {},
            )
            
            if not coffee_id:
                _logger.warning(
                    "Coffee record creation returned None",
                    extra={
                        "product_id": product_id,
                        "run_id": run_id,
                    }
                )
                return
            
            # 7. Create variant records with prices
            variant_ids = await create_variant_records_with_prices(
                coffee_id=coffee_id,
                variants=normalized_variants,
                availability=availability,
            )
            
            # 8. Store price history (already done in create_variant_records_with_prices)
            # No additional step needed
            
            # 9. Associate images (only for full cadence, not price-only)
            # Guard: Skip image processing for price_cadence runs to improve performance.
            # Price cadence runs only update prices and should complete in <2 hours.
            # Image processing (ImageKit upload, deduplication) is skipped entirely.
            # See Story 7.2: Price-Only Runs Skip Image Processing (AC: #1)
            if run_type != "price_cadence":
                images = getattr(product, "images", [])
                if images:
                    await associate_images(
                        coffee_id=coffee_id,
                        images=images,
                        run_type=run_type,
                    )
            else:
                # Skip image processing for price-only runs (AC: #1)
                # This guard prevents associate_images() from being called during price cadence runs,
                # ensuring no ImageKit API calls or database queries for image deduplication are made.
                _logger.info(
                    "Skipping image processing for price-only run",
                    extra={
                        "run_id": run_id,
                        "run_type": "price_cadence",
                    }
                )
            
            # 10. Associate flavor notes
            flavor_notes = enrichments.get("flavor_notes", [])
            if flavor_notes:
                await associate_flavor_notes(
                    coffee_id=coffee_id,
                    flavor_notes=flavor_notes,
                )
            
            stats["coffee_products"] += 1
            
            _logger.info(
                "Coffee product processed",
                extra={
                    "product_id": product_id,
                    "coffee_id": coffee_id,
                    "variants_created": len(variant_ids),
                    "run_id": run_id,
                }
            )
            
        except Exception as e:
            _logger.error(
                "Coffee processing failed",
                extra={
                    "product_id": product_id,
                    "error": str(e),
                    "run_id": run_id,
                },
                exc_info=True
            )
            # Re-raise to be caught by caller and increment error counter
            raise

    async def _process_price_only(
        self,
        product: Product,
        roaster_id: str,
        run_id: str,
        stats: Dict,
    ) -> None:
        """Process price-only updates for a product.
        
        Skips HTML fetching, classification, LLM extraction, and image processing.
        Only updates prices for existing products.
        
        Args:
            product: Product dataclass instance from adapter.
            roaster_id: Roaster ID (UUID string).
            run_id: Run ID (UUID string).
            stats: Statistics dictionary (modified in-place).
        """
        product_id = getattr(product, "platform_product_id", "unknown")
        
        try:
            # Get existing coffee record
            supabase = get_client()
            coffee_response = (
                supabase.table("coffees")
                .select("id")
                .eq("platform_product_id", product_id)
                .eq("roaster_id", roaster_id)
                .execute()
            )
            
            if not coffee_response.data or len(coffee_response.data) == 0:
                # Product doesn't exist - ignore (not marked discontinued)
                # Track missing products for statistics (AC: #3, #4)
                stats["missing_products"] += 1
                _logger.debug(
                    "Product not found in database, skipping price update",
                    extra={
                        "product_id": product_id,
                        "run_id": run_id,
                    }
                )
                return
            
            coffee_id = coffee_response.data[0].get("id")
            
            # Get existing variants for this coffee (include price_current for comparison)
            variants_response = (
                supabase.table("variants")
                .select("id, platform_variant_id, price_current")
                .eq("coffee_id", coffee_id)
                .execute()
            )
            
            if not variants_response.data:
                # No variants found - nothing to update
                return
            
            # Create mapping of platform_variant_id to variant_id and price_current
            variant_map = {
                variant.get("platform_variant_id"): {
                    "id": variant.get("id"),
                    "price_current": variant.get("price_current")
                }
                for variant in variants_response.data
                if variant.get("platform_variant_id")
            }
            
            # Extract price data from product variants
            product_variants = getattr(product, "variants", [])
            price_updates_count = 0
            price_changes_count = 0
            
            for variant in product_variants:
                platform_variant_id = str(variant.get("id", ""))
                variant_info = variant_map.get(platform_variant_id)
                
                if not variant_info:
                    # Variant doesn't exist - skip
                    continue
                
                variant_id = variant_info.get("id")
                old_price = variant_info.get("price_current")
                
                # Extract price
                price = variant.get("price")
                if price is None:
                    continue
                
                # Normalize price (convert to float if string)
                try:
                    if isinstance(price, str):
                        price = float(price)
                    elif not isinstance(price, (int, float)):
                        continue
                except (ValueError, TypeError):
                    continue
                
                # Extract currency (default to INR)
                currency = variant.get("currency", "INR")
                
                # Extract compare_at_price if available
                compare_at_price = variant.get("compare_at_price")
                if compare_at_price and isinstance(compare_at_price, str):
                    try:
                        compare_at_price = float(compare_at_price)
                    except (ValueError, TypeError):
                        compare_at_price = None
                
                # Compare new price with old price (AC: #4)
                price_changed = False
                if old_price is not None:
                    # Compare prices (handle float comparison)
                    if abs(float(price) - float(old_price)) > 0.01:  # Allow small floating point differences
                        price_changed = True
                else:
                    # No old price - treat as change (first price update)
                    price_changed = True
                
                # Update price history
                try:
                    price_data = {
                        "variant_id": variant_id,
                        "price": price,
                        "currency": currency,
                    }
                    if compare_at_price:
                        price_data["compare_at_price"] = compare_at_price
                    
                    insert_price(price_data)
                    price_updates_count += 1
                    
                    # Log price change only when price actually changes (AC: #4)
                    if price_changed:
                        price_changes_count += 1
                        _logger.info(
                            "Price change detected",
                            extra={
                                "variant_id": variant_id,
                                "old_price": old_price,
                                "new_price": price,
                                "product_id": product_id,
                                "run_id": run_id,
                            }
                        )
                except Exception as e:
                    _logger.error(
                        "Failed to update price",
                        extra={
                            "variant_id": variant_id,
                            "product_id": product_id,
                            "error": str(e),
                            "run_id": run_id,
                        },
                        exc_info=True
                    )
                    # Continue with next variant
            
            if price_updates_count > 0:
                stats["price_updates"] += price_updates_count
                
                _logger.info(
                    "Price update completed",
                    extra={
                        "product_id": product_id,
                        "variants_updated": price_updates_count,
                        "price_changes": price_changes_count,
                        "run_id": run_id,
                    }
                )
            
        except Exception as e:
            _logger.error(
                "Price-only processing failed",
                extra={
                    "product_id": product_id,
                    "error": str(e),
                    "run_id": run_id,
                },
                exc_info=True
            )
            # Re-raise to be caught by caller and increment error counter
            raise

