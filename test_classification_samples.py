"""
Test coffee classification parser against sample data from samples directory.

This script tests the classification parser against real product data from:
- samples/shopify/bluetokaicoffee-shopify.json
- samples/shopify/rosettecoffee-shopify.json
- samples/woocommerce/bababeans-woocommerce.json
"""

import json
import asyncio
import sys
from pathlib import Path
from typing import Dict, List, Any
from collections import defaultdict

# Add parent directory to path to import from icb-backend-v3 if needed
sys.path.insert(0, str(Path(__file__).parent.parent / "icb-backend-v3"))

try:
    from src.parser.coffee_classification_parser import CoffeeClassificationParser, ClassificationResult
    USE_BACKEND_V3_PARSER = True
    print("✓ Using icb-backend-v3 CoffeeClassificationParser")
except ImportError:
    print("⚠ icb-backend-v3 parser not found, using icb-scraping-v4 classify_coffee_product")
    USE_BACKEND_V3_PARSER = False
    from src.extractors.llm_extractor import classify_coffee_product


def load_shopify_sample(file_path: Path) -> List[Dict[str, Any]]:
    """Load Shopify sample JSON file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data.get('products', [])


def load_woocommerce_sample(file_path: Path) -> List[Dict[str, Any]]:
    """Load WooCommerce sample JSON file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def extract_shopify_product_data(product: Dict[str, Any]) -> Dict[str, Any]:
    """Extract relevant data from Shopify product for classification."""
    # Extract description from body_html (first 500 chars)
    body_html = product.get('body_html', '')
    # Simple HTML tag removal (basic)
    description = body_html.replace('<p>', '').replace('</p>', '').replace('<br>', ' ').replace('<br/>', ' ')
    description = description.replace('<strong>', '').replace('</strong>', '')
    description = ' '.join(description.split())[:500]  # First 500 chars
    
    return {
        'title': product.get('title', ''),
        'product_type': product.get('product_type', ''),
        'tags': product.get('tags', []),
        'description': description,
        'vendor': product.get('vendor', ''),
        'id': product.get('id')
    }


def extract_woocommerce_product_data(product: Dict[str, Any]) -> Dict[str, Any]:
    """Extract relevant data from WooCommerce product for classification."""
    short_desc = product.get('short_description', '')
    # Simple HTML tag removal
    description = short_desc.replace('<p>', '').replace('</p>', '').replace('<br>', ' ').replace('<br/>', ' ')
    description = ' '.join(description.split())[:500]  # First 500 chars
    
    categories = product.get('categories', [])
    category_names = [cat.get('name', '') for cat in categories if isinstance(cat, dict)]
    
    tags = product.get('tags', [])
    tag_names = [tag.get('name', '') for tag in tags if isinstance(tag, dict)]
    
    return {
        'name': product.get('name', ''),
        'type': product.get('type', ''),
        'categories': category_names,
        'tags': tag_names,
        'description': description,
        'id': product.get('id')
    }


async def test_classification_backend_v3(parser: CoffeeClassificationParser, product_data: Dict[str, Any], platform: str) -> ClassificationResult:
    """Test classification using icb-backend-v3 parser."""
    # Prepare product data in the format expected by the parser
    if platform == 'shopify':
        product = {
            'title': product_data.get('title', ''),
            'product_type': product_data.get('product_type', ''),
            'tags': product_data.get('tags', [])
        }
    else:  # woocommerce
        product = {
            'name': product_data.get('name', ''),
            'type': product_data.get('type', ''),
            'categories': [{'name': cat} for cat in product_data.get('categories', [])],
            'tags': [{'name': tag} for tag in product_data.get('tags', [])],
            'short_description': product_data.get('description', '')
        }
    
    return await parser.classify_product(product, platform)


async def test_classification_scraping_v4(product_data: Dict[str, Any], platform: str) -> Dict[str, Any]:
    """Test classification using icb-scraping-v4 function."""
    if platform == 'shopify':
        name = product_data.get('title', '')
        description = product_data.get('description', '')
    else:  # woocommerce
        name = product_data.get('name', '')
        description = product_data.get('description', '')
    
    return await classify_coffee_product(
        product_name=name,
        product_description=description
    )


async def test_samples():
    """Test classification against all sample files."""
    samples_dir = Path(__file__).parent / 'samples'
    
    results = {
        'shopify': defaultdict(list),
        'woocommerce': defaultdict(list)
    }
    
    stats = {
        'total': 0,
        'coffee': 0,
        'equipment': 0,
        'errors': 0,
        'by_method': defaultdict(int),
        'by_confidence': defaultdict(int)
    }
    
    # Initialize parser if using backend-v3
    parser = None
    if USE_BACKEND_V3_PARSER:
        parser = CoffeeClassificationParser()
    
    print("\n" + "="*80)
    print("COFFEE CLASSIFICATION TEST - SAMPLE DATA")
    print("="*80 + "\n")
    
    # Test Shopify samples
    shopify_dir = samples_dir / 'shopify'
    for sample_file in shopify_dir.glob('*.json'):
        print(f"\n📦 Testing Shopify sample: {sample_file.name}")
        products = load_shopify_sample(sample_file)
        print(f"   Found {len(products)} products")
        
        for product in products:
            product_data = extract_shopify_product_data(product)
            stats['total'] += 1
            
            try:
                if USE_BACKEND_V3_PARSER:
                    result = await test_classification_backend_v3(parser, product_data, 'shopify')
                    is_coffee = result.is_coffee
                    confidence = result.confidence
                    method = result.method
                    reasoning = result.reasoning
                else:
                    result = await test_classification_scraping_v4(product_data, 'shopify')
                    is_coffee = result.get('is_coffee', False)
                    confidence = result.get('confidence', 0.0)
                    method = result.get('reason', 'unknown')
                    reasoning = result.get('reason', '')
                
                stats['by_method'][method] += 1
                confidence_bucket = f"{int(confidence * 10) * 10}%"
                stats['by_confidence'][confidence_bucket] += 1
                
                if is_coffee:
                    stats['coffee'] += 1
                    results['shopify']['coffee'].append({
                        'name': product_data.get('title', 'N/A'),
                        'confidence': confidence,
                        'method': method
                    })
                else:
                    stats['equipment'] += 1
                    results['shopify']['equipment'].append({
                        'name': product_data.get('title', 'N/A'),
                        'confidence': confidence,
                        'method': method
                    })
                
                # Print first few results for each file
                if len(results['shopify']['coffee']) + len(results['shopify']['equipment']) <= 5:
                    status = "☕ COFFEE" if is_coffee else "🔧 EQUIPMENT"
                    print(f"   {status}: {product_data.get('title', 'N/A')[:50]}... (conf: {confidence:.2f}, method: {method})")
                    
            except Exception as e:
                stats['errors'] += 1
                print(f"   ❌ ERROR classifying {product_data.get('title', 'N/A')}: {e}")
    
    # Test WooCommerce samples
    woocommerce_dir = samples_dir / 'woocommerce'
    for sample_file in woocommerce_dir.glob('*.json'):
        print(f"\n📦 Testing WooCommerce sample: {sample_file.name}")
        products = load_woocommerce_sample(sample_file)
        print(f"   Found {len(products)} products")
        
        for product in products:
            product_data = extract_woocommerce_product_data(product)
            stats['total'] += 1
            
            try:
                if USE_BACKEND_V3_PARSER:
                    result = await test_classification_backend_v3(parser, product_data, 'woo')
                    is_coffee = result.is_coffee
                    confidence = result.confidence
                    method = result.method
                    reasoning = result.reasoning
                else:
                    result = await test_classification_scraping_v4(product_data, 'woocommerce')
                    is_coffee = result.get('is_coffee', False)
                    confidence = result.get('confidence', 0.0)
                    method = result.get('reason', 'unknown')
                    reasoning = result.get('reason', '')
                
                stats['by_method'][method] += 1
                confidence_bucket = f"{int(confidence * 10) * 10}%"
                stats['by_confidence'][confidence_bucket] += 1
                
                if is_coffee:
                    stats['coffee'] += 1
                    results['woocommerce']['coffee'].append({
                        'name': product_data.get('name', 'N/A'),
                        'confidence': confidence,
                        'method': method
                    })
                else:
                    stats['equipment'] += 1
                    results['woocommerce']['equipment'].append({
                        'name': product_data.get('name', 'N/A'),
                        'confidence': confidence,
                        'method': method
                    })
                
                # Print first few results for each file
                if len(results['woocommerce']['coffee']) + len(results['woocommerce']['equipment']) <= 5:
                    status = "☕ COFFEE" if is_coffee else "🔧 EQUIPMENT"
                    print(f"   {status}: {product_data.get('name', 'N/A')[:50]}... (conf: {confidence:.2f}, method: {method})")
                    
            except Exception as e:
                stats['errors'] += 1
                print(f"   ❌ ERROR classifying {product_data.get('name', 'N/A')}: {e}")
    
    # Print summary
    print("\n" + "="*80)
    print("CLASSIFICATION SUMMARY")
    print("="*80)
    print(f"\nTotal Products Tested: {stats['total']}")
    print(f"☕ Classified as Coffee: {stats['coffee']} ({stats['coffee']/stats['total']*100:.1f}%)")
    print(f"🔧 Classified as Equipment: {stats['equipment']} ({stats['equipment']/stats['total']*100:.1f}%)")
    print(f"❌ Errors: {stats['errors']}")
    
    print(f"\n📊 Classification Methods:")
    for method, count in sorted(stats['by_method'].items(), key=lambda x: -x[1]):
        print(f"   {method}: {count} ({count/stats['total']*100:.1f}%)")
    
    print(f"\n📊 Confidence Distribution:")
    for bucket in sorted(stats['by_confidence'].keys(), key=lambda x: int(x.replace('%', ''))):
        count = stats['by_confidence'][bucket]
        print(f"   {bucket}: {count} ({count/stats['total']*100:.1f}%)")
    
    # Show some examples
    print(f"\n☕ Sample Coffee Products (first 10):")
    all_coffee = results['shopify']['coffee'] + results['woocommerce']['coffee']
    for item in all_coffee[:10]:
        print(f"   - {item['name'][:60]}... (conf: {item['confidence']:.2f}, method: {item['method']})")
    
    print(f"\n🔧 Sample Equipment Products (first 10):")
    all_equipment = results['shopify']['equipment'] + results['woocommerce']['equipment']
    for item in all_equipment[:10]:
        print(f"   - {item['name'][:60]}... (conf: {item['confidence']:.2f}, method: {item['method']})")
    
    print("\n" + "="*80)
    print("TEST COMPLETE")
    print("="*80 + "\n")


if __name__ == "__main__":
    asyncio.run(test_samples())

