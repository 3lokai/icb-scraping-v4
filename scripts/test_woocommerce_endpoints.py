#!/usr/bin/env python3
"""Test script to compare live WooCommerce API endpoints with sample files."""

import json
import requests
import time
from pathlib import Path
from typing import Dict, List, Any, Optional

def fetch_woocommerce_products(base_url: str, page: int = 1, per_page: int = 100) -> List[Dict[str, Any]]:
    """Fetch products from WooCommerce Store API /wp-json/wc/store/products endpoint."""
    url = f"{base_url}/wp-json/wc/store/products"
    params = {"page": page, "per_page": per_page}
    
    response = None
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()  # WooCommerce returns array directly, not wrapped
    except Exception as e:
        status_code = getattr(response, 'status_code', None) if response else None
        return [{"error": str(e), "status_code": status_code}]

def fetch_woocommerce_variations(base_url: str, product_id: int) -> List[Dict[str, Any]]:
    """Fetch variations for a variable product from WooCommerce Store API."""
    url = f"{base_url}/wp-json/wc/store/products/{product_id}/variations"
    
    response = None
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()  # Returns array of variations
    except Exception as e:
        status_code = getattr(response, 'status_code', None) if response else None
        return [{"error": str(e), "status_code": status_code}]

def load_sample_file(file_path: str) -> List[Dict[str, Any]]:
    """Load sample JSON file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        # Handle both array and wrapped formats
        if isinstance(data, list):
            return data
        elif isinstance(data, dict) and "products" in data:
            return data["products"]
        else:
            return []

def compare_structures(live_data: List[Dict], sample_data: List[Dict], site_name: str, base_url: str) -> None:
    """Compare live API response with sample file."""
    print(f"\n{'='*80}")
    print(f"COMPARISON: {site_name}")
    print(f"{'='*80}\n")
    
    # Check for errors
    if live_data and isinstance(live_data[0], dict) and "error" in live_data[0]:
        print(f"❌ ERROR fetching live data: {live_data[0]['error']}")
        return
    
    live_products = live_data if isinstance(live_data, list) else []
    sample_products = sample_data if isinstance(sample_data, list) else []
    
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
    print(f"   Live Name:         {live_first.get('name', 'N/A')[:50]}...")
    print(f"   Sample Name:      {sample_first.get('name', 'N/A')[:50]}...")
    print(f"   Live Type:        {live_first.get('type', 'N/A')}")
    print(f"   Sample Type:      {sample_first.get('type', 'N/A')}")
    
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
    
    # Check critical fields for Story 1.4
    critical_fields = ['id', 'name', 'slug', 'description', 'short_description', 'type', 'variations', 'images', 'permalink']
    print(f"\n🎯 Critical Fields (Story 1.4 requirements):")
    for field in critical_fields:
        live_has = field in live_first
        sample_has = field in sample_first
        status = "✅" if (live_has and sample_has) else "❌"
        print(f"   {status} {field}: Live={live_has}, Sample={sample_has}")
    
    # Check for slug field (used for URL construction)
    if 'slug' in live_first:
        print(f"\n   📝 Slug: '{live_first.get('slug')}'")
    elif 'permalink' in live_first:
        # Extract slug from permalink
        permalink = live_first.get('permalink', '')
        slug = permalink.rstrip('/').split('/')[-1] if permalink else None
        print(f"\n   📝 Permalink: '{permalink}' (slug: '{slug}')")
    
    # Compare variations structure (for variable products)
    if live_first.get('type') == 'variable' or sample_first.get('type') == 'variable':
        print(f"\n📦 Variable Product Detected:")
        live_variations = live_first.get('variations', [])
        sample_variations = sample_first.get('variations', [])
        
        print(f"   Live variations array length:   {len(live_variations) if isinstance(live_variations, list) else 'N/A'}")
        print(f"   Sample variations array length: {len(sample_variations) if isinstance(sample_variations, list) else 'N/A'}")
        
        # Check if variations endpoint is accessible
        product_id = live_first.get('id')
        if product_id:
            print(f"\n   🔍 Testing variations endpoint for product ID {product_id}...")
            time.sleep(1)  # Rate limiting: 1 req/sec
            variations_data = fetch_woocommerce_variations(base_url, product_id)
            
            if variations_data and not (isinstance(variations_data[0], dict) and "error" in variations_data[0]):
                print(f"   ✅ Variations endpoint accessible: {len(variations_data)} variations found")
                if variations_data:
                    first_var = variations_data[0]
                    print(f"   📋 First variation fields: {sorted(first_var.keys())[:10]}...")
                    # Check for price field (should be in paise)
                    if 'price' in first_var:
                        price_paise = first_var['price']
                        price_inr = float(price_paise) / 100.0 if price_paise else None
                        print(f"   💰 Price example: {price_paise} paise = ₹{price_inr:.2f} INR")
            else:
                error_msg = variations_data[0].get('error', 'Unknown error') if variations_data else 'No data'
                print(f"   ❌ Variations endpoint error: {error_msg}")
    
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
            
            # Check for 'src' field (required for Story 1.4)
            if 'src' in live_images[0] and 'src' in sample_images[0]:
                print(f"   ✅ 'src' field present in both")
                print(f"   📝 Example src: {live_images[0]['src'][:60]}...")
            else:
                print(f"   ❌ 'src' field missing!")
    
    # Check price structure (WooCommerce stores in paise)
    if 'prices' in live_first:
        prices = live_first.get('prices', {})
        price_paise = prices.get('price', '0')
        if price_paise:
            try:
                price_inr = float(price_paise) / 100.0
                print(f"\n💰 Price Structure:")
                print(f"   Price in paise: {price_paise}")
                print(f"   Price in INR:   ₹{price_inr:.2f}")
                print(f"   ✅ Price conversion: {price_paise} / 100 = {price_inr:.2f}")
            except (ValueError, TypeError):
                print(f"\n💰 Price Structure:")
                print(f"   ⚠️  Could not parse price: {price_paise}")
    elif 'price' in live_first:
        # Some WooCommerce APIs might have price directly
        price_paise = live_first.get('price', '0')
        try:
            price_inr = float(price_paise) / 100.0
            print(f"\n💰 Price Structure:")
            print(f"   Price in paise: {price_paise}")
            print(f"   Price in INR:   ₹{price_inr:.2f}")
        except (ValueError, TypeError):
            print(f"\n💰 Price Structure:")
            print(f"   ⚠️  Could not parse price: {price_paise}")
    
    # Check pagination support
    print(f"\n📄 Pagination:")
    print(f"   Testing page 2...")
    time.sleep(1)  # Rate limiting
    page2_data = fetch_woocommerce_products(base_url, page=2, per_page=100)
    if page2_data and not (isinstance(page2_data[0], dict) and "error" in page2_data[0]):
        print(f"   ✅ Pagination works: Page 2 returned {len(page2_data)} products")
        if len(page2_data) == 0:
            print(f"   📝 Empty page 2 indicates end of pagination")
    else:
        error_msg = page2_data[0].get('error', 'Unknown error') if page2_data else 'No data'
        print(f"   ⚠️  Page 2 error: {error_msg}")

def main():
    """Main test function."""
    print("🧪 Testing WooCommerce API Endpoints")
    print("=" * 80)
    
    # Test Baba Beans Coffee (from sample file)
    print("\n1️⃣  Testing Baba Beans Coffee...")
    baba_beans_url = "https://babasbeanscoffee.com"
    baba_beans_live = fetch_woocommerce_products(baba_beans_url, page=1, per_page=100)
    baba_beans_sample = load_sample_file("samples/woocommerce/bababeans-woocommerce.json")
    compare_structures(baba_beans_live, baba_beans_sample, "Baba Beans Coffee", baba_beans_url)
    
    print("\n" + "=" * 80)
    print("✅ Test Complete")
    print("\n💡 Notes:")
    print("   - WooCommerce Store API uses /wp-json/wc/store/products endpoint (public, no auth)")
    print("   - Pagination: ?page={page}&per_page=100")
    print("   - Variable products need separate /variations endpoint call")
    print("   - Prices are stored in paise (divide by 100 for INR)")
    print("   - Store API uses prices.price structure (not direct price field)")
    print("   - Rate limit: 1 request/second recommended")

if __name__ == "__main__":
    main()

