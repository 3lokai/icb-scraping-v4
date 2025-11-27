"""Test P0 and P1 field extraction on sample data.

This script loads sample products from the samples folder and tests
both P0 field extraction (roast level, process, bean species) and
P1 field extraction (flavor notes, regions, tags, roast style) on them.
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from crawl4ai import DefaultMarkdownGenerator
    from crawl4ai.content_filter_strategy import PruningContentFilter
    from bs4 import BeautifulSoup
    CRAWL4AI_AVAILABLE = True
except ImportError:
    CRAWL4AI_AVAILABLE = False
    print("Warning: Crawl4ai not available, using fallback markdown conversion")

from src.extractors.llm_extractor import (
    extract_p0_fields_fallback,
    extract_p1_fields_fallback,
)


def load_sample_products(sample_file: Path) -> List[Dict]:
    """Load products from sample JSON file."""
    with open(sample_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Handle different JSON structures
    if isinstance(data, list):
        return data
    elif isinstance(data, dict) and "products" in data:
        return data["products"]
    else:
        return [data]


def extract_product_info(product: Dict, platform: str) -> Dict:
    """Extract product information from sample data."""
    if platform == "shopify":
        return {
            "id": str(product.get("id", "")),
            "name": product.get("title", ""),
            "description": product.get("body_html", ""),
            "vendor": product.get("vendor", ""),
            "product_type": product.get("product_type", ""),
            "handle": product.get("handle", ""),
        }
    elif platform == "woocommerce":
        return {
            "id": str(product.get("id", "")),
            "name": product.get("name", ""),
            "description": product.get("description", "") or product.get("short_description", ""),
            "type": product.get("type", ""),
            "permalink": product.get("permalink", ""),
        }
    else:
        return {}


def html_to_markdown_crawl4ai(html: str) -> str:
    """Convert HTML to markdown using Crawl4ai's markdown generator.
    
    This uses the same DefaultMarkdownGenerator with PruningContentFilter
    that production uses in Crawl4aiClient, ensuring test results match production.
    """
    if not html:
        return ""
    
    # If Crawl4ai is not available, use fallback
    if not CRAWL4AI_AVAILABLE:
        return html_to_markdown_simple_fallback(html)
    
    try:
        # Use the same markdown generator as Crawl4aiClient
        markdown_generator = DefaultMarkdownGenerator(
            content_filter=PruningContentFilter()
        )
        
        # Parse HTML with BeautifulSoup (same as Crawl4ai does internally)
        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove excluded tags (same as Crawl4aiClient config)
        excluded_tags = ['script', 'style', 'nav', 'footer', 'header']
        for tag in excluded_tags:
            for element in soup.find_all(tag):
                element.decompose()
        
        # Generate markdown using Crawl4ai's generator
        # The generate_markdown method takes HTML string and returns markdown
        markdown_result = markdown_generator.generate_markdown(
            input_html=str(soup),
            base_url="",
            content_filter=PruningContentFilter()
        )
        
        # Extract markdown string (handle different return types)
        if hasattr(markdown_result, 'raw_markdown') and markdown_result.raw_markdown:
            return markdown_result.raw_markdown
        elif hasattr(markdown_result, 'fit_markdown') and markdown_result.fit_markdown:
            return markdown_result.fit_markdown
        elif isinstance(markdown_result, str):
            return markdown_result
        else:
            return str(markdown_result) if markdown_result else ""
            
    except Exception as e:
        # Fallback to simple conversion if Crawl4ai fails
        print(f"Warning: Crawl4ai markdown generation failed: {e}, using fallback")
        return html_to_markdown_simple_fallback(html)


def html_to_markdown_simple_fallback(html: str) -> str:
    """Fallback HTML to markdown conversion (simple regex-based).
    
    Used only if Crawl4ai markdown generation fails.
    """
    if not html:
        return ""
    
    import re
    # Remove script and style tags
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
    
    # Convert common HTML tags to markdown
    html = re.sub(r'<h1[^>]*>(.*?)</h1>', r'# \1\n\n', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<h2[^>]*>(.*?)</h2>', r'## \1\n\n', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<h3[^>]*>(.*?)</h3>', r'### \1\n\n', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<p[^>]*>(.*?)</p>', r'\1\n\n', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<br[^>]*>', r'\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<strong[^>]*>(.*?)</strong>', r'**\1**', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<em[^>]*>(.*?)</em>', r'*\1*', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<li[^>]*>(.*?)</li>', r'- \1\n', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<ul[^>]*>', r'\n', html, flags=re.IGNORECASE)
    html = re.sub(r'</ul>', r'\n', html, flags=re.IGNORECASE)
    
    # Remove remaining HTML tags
    html = re.sub(r'<[^>]+>', '', html)
    
    # Decode HTML entities
    html = html.replace('&amp;', '&')
    html = html.replace('&lt;', '<')
    html = html.replace('&gt;', '>')
    html = html.replace('&quot;', '"')
    html = html.replace('&#8217;', "'")
    html = html.replace('&#8211;', '-')
    html = html.replace('&#8212;', '—')
    html = html.replace('&nbsp;', ' ')
    
    # Clean up whitespace
    html = re.sub(r'\n\s*\n\s*\n+', '\n\n', html)
    html = html.strip()
    
    return html


async def test_p0_extraction_on_product(
    product_info: Dict,
    artifact_id: str,
    platform: str,
) -> Dict:
    """Test P0 extraction on a single product."""
    product_name = product_info.get("name", "")
    product_description = product_info.get("description", "")
    
    # Convert HTML description to markdown using Crawl4ai (same as production)
    markdown = html_to_markdown_crawl4ai(product_description)
    
    # If no markdown, use product name and description as fallback
    if not markdown.strip():
        markdown = f"# {product_name}\n\n{product_description}"
    
    print(f"\n{'='*80}")
    print(f"Testing P0 Extraction: {product_name}")
    print(f"Platform: {platform}")
    print(f"Product ID: {product_info.get('id', 'N/A')}")
    print(f"{'='*80}")
    print(f"Description (first 200 chars): {product_description[:200]}...")
    print(f"Markdown (first 500 chars): {markdown[:500]}...")
    
    try:
        result = await extract_p0_fields_fallback(
            markdown=markdown,
            product_name=product_name,
            product_description=product_description,
            artifact_id=artifact_id,
            roaster_id=None,
            run_id=None,
        )
        
        print(f"\nP0 Extraction Result:")
        print(f"  Success: {result.get('success')}")
        if result.get('success'):
            print(f"  Roast Level: {result.get('roast_level')}")
            print(f"  Process: {result.get('process')}")
            print(f"  Bean Species: {result.get('bean_species')}")
            print(f"  Confidence: {result.get('confidence', 0.0):.2f}")
            print(f"  Source: {result.get('source', 'unknown')}")
        else:
            print(f"  Error: {result.get('error')}")
        
        return result
        
    except Exception as e:
        print(f"\n❌ Error during P0 extraction: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e),
            "roast_level": None,
            "process": None,
            "bean_species": None,
        }


async def test_p1_extraction_on_product(
    product_info: Dict,
    artifact_id: str,
    platform: str,
) -> Dict:
    """Test P1 extraction on a single product."""
    product_name = product_info.get("name", "")
    product_description = product_info.get("description", "")
    
    # Convert HTML description to markdown using Crawl4ai (same as production)
    markdown = html_to_markdown_crawl4ai(product_description)
    
    # If no markdown, use product name and description as fallback
    if not markdown.strip():
        markdown = f"# {product_name}\n\n{product_description}"
    
    print(f"\n{'='*80}")
    print(f"Testing P1 Extraction: {product_name}")
    print(f"Platform: {platform}")
    print(f"Product ID: {product_info.get('id', 'N/A')}")
    print(f"{'='*80}")
    print(f"Description (first 200 chars): {product_description[:200]}...")
    print(f"Markdown (first 500 chars): {markdown[:500]}...")
    
    try:
        result = await extract_p1_fields_fallback(
            markdown=markdown,
            product_name=product_name,
            product_description=product_description,
            artifact_id=artifact_id,
            roaster_id=None,
            run_id=None,
        )
        
        print(f"\nP1 Extraction Result:")
        print(f"  Success: {result.get('success')}")
        if result.get('success'):
            print(f"  Flavor Notes: {result.get('flavor_notes')}")
            print(f"  Regions: {result.get('regions')}")
            print(f"  Tags: {result.get('tags')}")
            print(f"  Roast Style: {result.get('roast_style')}")
            print(f"  Confidence: {result.get('confidence', 0.0):.2f}")
            print(f"  Raw Response (first 200 chars): {result.get('raw_response', '')[:200]}")
        else:
            print(f"  Error: {result.get('error')}")
        
        return result
        
    except Exception as e:
        print(f"\n❌ Error during P1 extraction: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "error": str(e),
            "flavor_notes": None,
            "regions": None,
            "tags": None,
            "roast_style": None,
        }


async def test_samples():
    """Test P0 and P1 extraction on all sample products."""
    samples_dir = project_root / "samples"
    
    # Check if DEEPSEEK_API_KEY is set
    if not os.getenv("DEEPSEEK_API_KEY"):
        print("⚠️  Warning: DEEPSEEK_API_KEY not set. Extraction will fail for cache misses.")
        print("   Set the environment variable to test with actual LLM API calls.")
    
    results = []
    
    # Test Shopify samples
    shopify_dir = samples_dir / "shopify"
    if shopify_dir.exists():
        print(f"\n{'#'*80}")
        print(f"Testing Shopify Samples")
        print(f"{'#'*80}")
        
        for sample_file in shopify_dir.glob("*.json"):
            print(f"\n📁 Loading: {sample_file.name}")
            products = load_sample_products(sample_file)
            print(f"   Found {len(products)} products")
            
            for product in products[:5]:  # Limit to first 5 products per file for testing
                product_info = extract_product_info(product, "shopify")
                artifact_id = str(uuid4())
                
                # Test P0 extraction
                p0_result = await test_p0_extraction_on_product(
                    product_info,
                    artifact_id,
                    "shopify",
                )
                
                # Test P1 extraction (use same artifact_id to test gap-filling)
                p1_result = await test_p1_extraction_on_product(
                    product_info,
                    artifact_id,
                    "shopify",
                )
                
                results.append({
                    "platform": "shopify",
                    "file": sample_file.name,
                    "product_name": product_info.get("name"),
                    "p0_result": p0_result,
                    "p1_result": p1_result,
                })
    
    # Test WooCommerce samples
    woocommerce_dir = samples_dir / "woocommerce"
    if woocommerce_dir.exists():
        print(f"\n{'#'*80}")
        print(f"Testing WooCommerce Samples")
        print(f"{'#'*80}")
        
        for sample_file in woocommerce_dir.glob("*.json"):
            print(f"\n📁 Loading: {sample_file.name}")
            products = load_sample_products(sample_file)
            print(f"   Found {len(products)} products")
            
            for product in products[:5]:  # Limit to first 5 products per file for testing
                product_info = extract_product_info(product, "woocommerce")
                artifact_id = str(uuid4())
                
                # Test P0 extraction
                p0_result = await test_p0_extraction_on_product(
                    product_info,
                    artifact_id,
                    "woocommerce",
                )
                
                # Test P1 extraction (use same artifact_id to test gap-filling)
                p1_result = await test_p1_extraction_on_product(
                    product_info,
                    artifact_id,
                    "woocommerce",
                )
                
                results.append({
                    "platform": "woocommerce",
                    "file": sample_file.name,
                    "product_name": product_info.get("name"),
                    "p0_result": p0_result,
                    "p1_result": p1_result,
                })
    
    # Summary
    print(f"\n{'#'*80}")
    print(f"Summary")
    print(f"{'#'*80}")
    
    total = len(results)
    p0_successful = sum(1 for r in results if r["p0_result"].get("success"))
    p0_failed = total - p0_successful
    p1_successful = sum(1 for r in results if r["p1_result"].get("success"))
    p1_failed = total - p1_successful
    
    print(f"Total products tested: {total}")
    print(f"\nP0 Field Extraction:")
    print(f"  Successful: {p0_successful}")
    print(f"  Failed: {p0_failed}")
    print(f"\nP1 Field Extraction:")
    print(f"  Successful: {p1_successful}")
    print(f"  Failed: {p1_failed}")
    
    if p0_successful > 0:
        print(f"\n{'='*80}")
        print(f"Successful P0 Extractions:")
        print(f"{'='*80}")
        for r in results:
            if r["p0_result"].get("success"):
                print(f"  ✓ {r['product_name']}")
                print(f"    Roast Level: {r['p0_result'].get('roast_level')}")
                print(f"    Process: {r['p0_result'].get('process')}")
                print(f"    Bean Species: {r['p0_result'].get('bean_species')}")
                print(f"    Confidence: {r['p0_result'].get('confidence', 0.0):.2f}")
    
    if p1_successful > 0:
        print(f"\n{'='*80}")
        print(f"Successful P1 Extractions:")
        print(f"{'='*80}")
        for r in results:
            if r["p1_result"].get("success"):
                print(f"  ✓ {r['product_name']}")
                print(f"    Flavor Notes: {r['p1_result'].get('flavor_notes')}")
                print(f"    Regions: {r['p1_result'].get('regions')}")
                print(f"    Tags: {r['p1_result'].get('tags')}")
                print(f"    Roast Style: {r['p1_result'].get('roast_style')}")
                print(f"    Confidence: {r['p1_result'].get('confidence', 0.0):.2f}")
    
    if p0_failed > 0:
        print(f"\n{'='*80}")
        print(f"Failed P0 Extractions:")
        print(f"{'='*80}")
        for r in results:
            if not r["p0_result"].get("success"):
                print(f"  ✗ {r['product_name']}")
                print(f"    Error: {r['p0_result'].get('error', 'Unknown error')}")
    
    if p1_failed > 0:
        print(f"\n{'='*80}")
        print(f"Failed P1 Extractions:")
        print(f"{'='*80}")
        for r in results:
            if not r["p1_result"].get("success"):
                print(f"  ✗ {r['product_name']}")
                print(f"    Error: {r['p1_result'].get('error', 'Unknown error')}")
    
    return results


if __name__ == "__main__":
    asyncio.run(test_samples())

