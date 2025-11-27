#!/usr/bin/env python3
"""Test script to compare live Shopify API endpoints with sample files."""

import json
import requests
from pathlib import Path
from typing import Dict, List, Any

def fetch_shopify_products(base_url: str) -> Dict[str, Any]:
    """Fetch products from Shopify /products.json endpoint."""
    url = f"{base_url}/products.json"
    response = None
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        status_code = getattr(response, 'status_code', None) if response else None
        return {"error": str(e), "status_code": status_code}

def load_sample_file(file_path: str) -> Dict[str, Any]:
    """Load sample JSON file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def compare_structures(live_data: Dict, sample_data: Dict, site_name: str) -> None:
    """Compare live API response with sample file."""
    print(f"\n{'='*80}")
    print(f"COMPARISON: {site_name}")
    print(f"{'='*80}\n")
    
    # Check for errors
    if "error" in live_data:
        print(f"❌ ERROR fetching live data: {live_data['error']}")
        return
    
    live_products = live_data.get("products", [])
    sample_products = sample_data.get("products", [])
    
    print(f"📊 Product Count:")
    print(f"   Live API:    {len(live_products)} products")
    print(f"   Sample File: {len(sample_products)} products")
    
    if not live_products:
        print("⚠️  No products in live response!")
        return
    
    if not sample_products:
        print("⚠️  No products in sample file!")
        return
    
    # Compare first product structure
    live_first = live_products[0]
    sample_first = sample_products[0]
    
    print(f"\n🔍 First Product Comparison:")
    print(f"   Live Product ID:   {live_first.get('id')}")
    print(f"   Sample Product ID: {sample_first.get('id')}")
    print(f"   Live Title:        {live_first.get('title', 'N/A')[:50]}...")
    print(f"   Sample Title:      {sample_first.get('title', 'N/A')[:50]}...")
    
    # Compare field presence
    live_keys = set(live_first.keys())
    sample_keys = set(sample_first.keys())
    
    print(f"\n📋 Field Comparison:")
    print(f"   Live fields:    {len(live_keys)}")
    print(f"   Sample fields:  {len(sample_keys)}")
    
    missing_in_sample = live_keys - sample_keys
    missing_in_live = sample_keys - live_keys
    common_fields = live_keys & sample_keys
    
    if missing_in_sample:
        print(f"\n   ⚠️  Fields in LIVE but NOT in SAMPLE: {sorted(missing_in_sample)}")
    if missing_in_live:
        print(f"\n   ⚠️  Fields in SAMPLE but NOT in LIVE: {sorted(missing_in_live)}")
    if common_fields:
        print(f"\n   ✅ Common fields ({len(common_fields)}): {sorted(common_fields)[:15]}...")
    
    # Check critical fields for Story 1.3
    critical_fields = ['id', 'title', 'handle', 'body_html', 'variants', 'images']
    print(f"\n🎯 Critical Fields (Story 1.3 requirements):")
    for field in critical_fields:
        live_has = field in live_first
        sample_has = field in sample_first
        status = "✅" if (live_has and sample_has) else "❌"
        print(f"   {status} {field}: Live={live_has}, Sample={sample_has}")
    
    # Compare variants structure
    if 'variants' in live_first and 'variants' in sample_first:
        live_variants = live_first['variants']
        sample_variants = sample_first['variants']
        print(f"\n📦 Variants:")
        print(f"   Live:   {len(live_variants)} variants")
        print(f"   Sample: {len(sample_variants)} variants")
        
        if live_variants and sample_variants:
            live_variant_keys = set(live_variants[0].keys())
            sample_variant_keys = set(sample_variants[0].keys())
            print(f"   Live variant fields:   {sorted(live_variant_keys)}")
            print(f"   Sample variant fields: {sorted(sample_variant_keys)}")
    
    # Compare images structure
    if 'images' in live_first and 'images' in sample_first:
        live_images = live_first['images']
        sample_images = sample_first['images']
        print(f"\n🖼️  Images:")
        print(f"   Live:   {len(live_images)} images")
        print(f"   Sample: {len(sample_images)} images")
        
        if live_images and sample_images:
            live_image_keys = set(live_images[0].keys())
            sample_image_keys = set(sample_images[0].keys())
            print(f"   Live image fields:   {sorted(live_image_keys)}")
            print(f"   Sample image fields: {sorted(sample_image_keys)}")
            
            # Check for 'src' field (required for Story 1.3)
            if 'src' in live_images[0] and 'src' in sample_images[0]:
                print(f"   ✅ 'src' field present in both")
            else:
                print(f"   ❌ 'src' field missing!")

def main():
    """Main test function."""
    print("🧪 Testing Shopify API Endpoints")
    print("=" * 80)
    
    # Test Blue Tokai Coffee
    print("\n1️⃣  Testing Blue Tokai Coffee...")
    blue_tokai_url = "https://bluetokaicoffee.com"
    blue_tokai_live = fetch_shopify_products(blue_tokai_url)
    blue_tokai_sample = load_sample_file("samples/shopify/bluetokaicoffee-shopify.json")
    compare_structures(blue_tokai_live, blue_tokai_sample, "Blue Tokai Coffee")
    
    # Test Rossette Coffee (note: double 's' in rossette)
    print("\n2️⃣  Testing Rossette Coffee...")
    # Try common domain variations
    rossette_urls = [
        "https://rossettecoffee.com",
        "https://www.rossettecoffee.com",
        "https://rosettecoffee.com",  # Fallback: try single 's' variant
    ]
    
    rossette_live = None
    rossette_url_used = None
    
    for url in rossette_urls:
        print(f"   Trying: {url}...")
        result = fetch_shopify_products(url)
        if "error" not in result:
            rossette_live = result
            rossette_url_used = url
            print(f"   ✅ Success!")
            break
        else:
            print(f"   ❌ Failed: {result.get('error', 'Unknown error')}")
    
    if rossette_live:
        rossette_sample = load_sample_file("samples/shopify/rosettecoffee-shopify.json")
        compare_structures(rossette_live, rossette_sample, f"Rossette Coffee ({rossette_url_used})")
    else:
        print("\n⚠️  Could not fetch Rossette Coffee data from any URL")
    
    print("\n" + "=" * 80)
    print("✅ Test Complete")

if __name__ == "__main__":
    main()

