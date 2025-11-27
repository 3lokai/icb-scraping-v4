# Technical Specifications - ICB Scraping System
**Date:** 2024-12-19  
**Version:** 1.0  
**Status:** Ready for Implementation

---

## 1. System Architecture

### 1.1 Technology Stack

- **Language:** Python 3.11+
- **Database:** Supabase (PostgreSQL)
- **LLM:** DeepSeek API
- **HTML Scraping:** Crawl4ai
- **Scheduler:** APScheduler (simple scheduler)
- **Monitoring:** Streamlit
- **Notifications:** Slack Webhook
- **Storage:** Local filesystem (HTML artifacts)

### 1.2 Project Structure

```
icb-scraping-v4/
├── src/
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py              # Base adapter interface
│   │   ├── shopify.py           # Shopify adapter
│   │   └── woocommerce.py       # WooCommerce adapter
│   ├── extractors/
│   │   ├── __init__.py
│   │   ├── llm_extractor.py    # DeepSeek LLM extraction
│   │   ├── html_parser.py      # HTML parsing utilities
│   │   └── normalizers.py      # Data normalization
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── crawl4ai_client.py  # Crawl4ai integration
│   │   └── html_verifier.py    # HTML verification logic
│   ├── database/
│   │   ├── __init__.py
│   │   ├── supabase_client.py  # Supabase connection
│   │   └── rpc_calls.py        # RPC function wrappers
│   ├── scheduler/
│   │   ├── __init__.py
│   │   ├── scraper_scheduler.py # APScheduler setup
│   │   └── cadence_manager.py  # Cadence logic
│   ├── orchestrator/
│   │   ├── __init__.py
│   │   ├── scraping_orchestrator.py # Main orchestration
│   │   └── run_manager.py      # Run lifecycle management
│   ├── notifications/
│   │   ├── __init__.py
│   │   └── slack.py            # Slack webhook integration
│   └── utils/
│       ├── __init__.py
│       ├── logging.py          # Logging setup
│       ├── errors.py           # Custom exceptions
│       └── validators.py       # Data validation
├── dashboard/
│   ├── streamlit_app.py        # Main Streamlit app
│   ├── pages/
│   │   ├── overview.py
│   │   ├── runs.py
│   │   ├── roasters.py
│   │   ├── errors.py
│   │   ├── warnings.py
│   │   └── logs.py
│   └── components/
│       ├── metrics.py
│       ├── tables.py
│       └── forms.py
├── storage/
│   └── artifacts/              # HTML artifacts (1 month retention)
├── config/
│   ├── config.yaml             # Configuration file
│   └── .env.example            # Environment variables template
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
├── requirements.txt
└── README.md
```

---

## 2. Platform Adapters

### 2.1 Base Adapter Interface

```python
# src/adapters/base.py
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from dataclasses import dataclass

@dataclass
class Product:
    platform_product_id: str
    name: str
    handle: str
    description_html: str
    vendor: str
    product_type: str
    tags: List[str]
    variants: List['Variant']
    images: List['Image']
    direct_buy_url: str

@dataclass
class Variant:
    platform_variant_id: str
    sku: Optional[str]
    weight_g: int
    grind: Optional[str]
    price: float
    compare_at_price: Optional[float]
    in_stock: bool
    stock_qty: Optional[int]

@dataclass
class Image:
    url: str
    alt: Optional[str]
    width: Optional[int]
    height: Optional[int]
    sort_order: int

class BaseAdapter(ABC):
    """Base class for platform adapters."""
    
    @abstractmethod
    def discover_products(self, base_url: str) -> List[Product]:
        """Discover all products from API endpoint."""
        pass
    
    @abstractmethod
    def get_product_html_url(self, product: Product) -> str:
        """Get HTML page URL for product verification."""
        pass
    
    @abstractmethod
    def normalize_variant(self, variant_data: Dict) -> Variant:
        """Normalize variant data to standard format."""
        pass
```

### 2.2 Shopify Adapter

```python
# src/adapters/shopify.py
import requests
from typing import List, Dict
from .base import BaseAdapter, Product, Variant, Image
from ..utils.normalizers import parse_weight, map_grind, normalize_price

class ShopifyAdapter(BaseAdapter):
    """Shopify platform adapter."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.products_endpoint = f"{self.base_url}/products.json"
    
    def discover_products(self, base_url: str) -> List[Product]:
        """Fetch products from Shopify /products.json endpoint."""
        response = requests.get(self.products_endpoint)
        response.raise_for_status()
        data = response.json()
        
        products = []
        for product_data in data.get('products', []):
            product = self._parse_product(product_data)
            products.append(product)
        
        return products
    
    def _parse_product(self, data: Dict) -> Product:
        """Parse Shopify product JSON to Product object."""
        variants = [self._parse_variant(v) for v in data.get('variants', [])]
        images = [self._parse_image(img, idx) for idx, img in enumerate(data.get('images', []))]
        
        return Product(
            platform_product_id=str(data['id']),
            name=data['title'],
            handle=data['handle'],
            description_html=data.get('body_html', ''),
            vendor=data.get('vendor', ''),
            product_type=data.get('product_type', ''),
            tags=data.get('tags', []),
            variants=variants,
            images=images,
            direct_buy_url=f"{self.base_url}/products/{data['handle']}"
        )
    
    def _parse_variant(self, data: Dict) -> Variant:
        """Parse Shopify variant JSON to Variant object."""
        # Extract weight
        weight_g = data.get('grams', 0)
        if weight_g == 0:
            # Parse from option1 (e.g., "250g" -> 250)
            weight_g = parse_weight(data.get('option1', ''))
        
        # Extract grind
        grind = map_grind(data.get('option2'))
        
        # Extract price
        price = normalize_price(data.get('price', '0'))
        compare_at_price = normalize_price(data.get('compare_at_price')) if data.get('compare_at_price') else None
        
        return Variant(
            platform_variant_id=str(data['id']),
            sku=data.get('sku'),
            weight_g=weight_g,
            grind=grind,
            price=price,
            compare_at_price=compare_at_price,
            in_stock=data.get('available', False),
            stock_qty=None  # Not available in Shopify API
        )
    
    def _parse_image(self, data: Dict, index: int) -> Image:
        """Parse Shopify image JSON to Image object."""
        return Image(
            url=data['src'],
            alt=None,  # Not in Shopify API
            width=data.get('width'),
            height=data.get('height'),
            sort_order=data.get('position', index + 1)
        )
    
    def get_product_html_url(self, product: Product) -> str:
        """Get HTML page URL for product."""
        return f"{self.base_url}/products/{product.handle}"
    
    def normalize_variant(self, variant_data: Dict) -> Variant:
        """Normalize variant data."""
        return self._parse_variant(variant_data)
```

### 2.3 WooCommerce Adapter

```python
# src/adapters/woocommerce.py
import requests
from typing import List, Dict, Optional
from .base import BaseAdapter, Product, Variant, Image
from ..utils.normalizers import parse_weight, map_grind, normalize_price_woocommerce

class WooCommerceAdapter(BaseAdapter):
    """WooCommerce platform adapter."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.products_endpoint = f"{self.base_url}/wp-json/wc/v3/products"
    
    def discover_products(self, base_url: str) -> List[Product]:
        """Fetch products from WooCommerce REST API."""
        products = []
        page = 1
        per_page = 100
        
        while True:
            params = {'page': page, 'per_page': per_page}
            response = requests.get(self.products_endpoint, params=params)
            response.raise_for_status()
            data = response.json()
            
            if not data:
                break
            
            for product_data in data:
                product = self._parse_product(product_data)
                products.append(product)
            
            if len(data) < per_page:
                break
            
            page += 1
        
        return products
    
    def _parse_product(self, data: Dict) -> Product:
        """Parse WooCommerce product JSON to Product object."""
        # Fetch variations if variable product
        variants = []
        if data.get('type') == 'variable' and data.get('variations'):
            variants = self._fetch_variations(data['id'], data.get('variations', []))
        else:
            # Simple product - create single variant
            variants = [self._parse_simple_variant(data)]
        
        images = [self._parse_image(img, idx) for idx, img in enumerate(data.get('images', []))]
        
        return Product(
            platform_product_id=str(data['id']),
            name=data['name'],
            handle=self._extract_slug(data.get('permalink', '')),
            description_html=data.get('short_description', '') + data.get('description', ''),
            vendor='',  # Not in WooCommerce API
            product_type=data.get('type', ''),
            tags=[tag.get('name') for tag in data.get('tags', [])],
            variants=variants,
            images=images,
            direct_buy_url=data.get('permalink', '')
        )
    
    def _fetch_variations(self, product_id: int, variation_ids: List[int]) -> List[Variant]:
        """Fetch variation details from WooCommerce API."""
        variants = []
        for var_id in variation_ids:
            endpoint = f"{self.products_endpoint}/{product_id}/variations/{var_id}"
            response = requests.get(endpoint)
            if response.status_code == 200:
                var_data = response.json()
                variant = self._parse_variation(var_data)
                variants.append(variant)
        return variants
    
    def _parse_variation(self, data: Dict) -> Variant:
        """Parse WooCommerce variation JSON to Variant object."""
        # Extract grind from attributes
        grind = None
        for attr in data.get('attributes', []):
            if 'grind' in attr.get('name', '').lower():
                grind = map_grind(attr.get('value'))
                break
        
        # Extract weight (may need HTML parsing)
        weight_g = 0  # Will be extracted from HTML or LLM
        
        # Extract price (WooCommerce uses paise)
        price = normalize_price_woocommerce(data.get('price', '0'))
        regular_price = normalize_price_woocommerce(data.get('regular_price', '0'))
        sale_price = normalize_price_woocommerce(data.get('sale_price'))
        
        # Determine current price
        current_price = sale_price if sale_price else price
        compare_at_price = regular_price if sale_price else None
        
        return Variant(
            platform_variant_id=str(data['id']),
            sku=data.get('sku'),
            weight_g=weight_g,
            grind=grind,
            price=current_price,
            compare_at_price=compare_at_price,
            in_stock=data.get('stock_status') == 'instock',
            stock_qty=data.get('stock_quantity')
        )
    
    def _parse_simple_variant(self, data: Dict) -> Variant:
        """Parse simple product as single variant."""
        price = normalize_price_woocommerce(data.get('prices', {}).get('price', '0'))
        regular_price = normalize_price_woocommerce(data.get('prices', {}).get('regular_price', '0'))
        sale_price = normalize_price_woocommerce(data.get('prices', {}).get('sale_price'))
        
        current_price = sale_price if sale_price else price
        compare_at_price = regular_price if sale_price else None
        
        return Variant(
            platform_variant_id=str(data['id']),
            sku=data.get('sku'),
            weight_g=0,  # Will be extracted from HTML
            grind=None,  # Will be extracted from HTML
            price=current_price,
            compare_at_price=compare_at_price,
            in_stock=data.get('is_in_stock', False),
            stock_qty=None
        )
    
    def _parse_image(self, data: Dict, index: int) -> Image:
        """Parse WooCommerce image JSON to Image object."""
        return Image(
            url=data['src'],
            alt=data.get('alt', ''),
            width=None,  # Not in WooCommerce API
            height=None,
            sort_order=index + 1
        )
    
    def _extract_slug(self, permalink: str) -> str:
        """Extract slug from permalink."""
        # e.g., "https://example.com/product/slug/" -> "slug"
        parts = permalink.rstrip('/').split('/')
        return parts[-1] if parts else ''
    
    def get_product_html_url(self, product: Product) -> str:
        """Get HTML page URL for product."""
        return product.direct_buy_url
    
    def normalize_variant(self, variant_data: Dict) -> Variant:
        """Normalize variant data."""
        return self._parse_variation(variant_data)
```

---

## 3. Data Normalizers

### 3.1 Weight Parser

```python
# src/utils/normalizers.py
import re
from typing import Optional

def parse_weight(text: str) -> int:
    """Parse weight from text (e.g., '250g', '1kg', '500 grams')."""
    if not text:
        return 0
    
    # Remove whitespace and convert to lowercase
    text = text.strip().lower()
    
    # Patterns: "250g", "1kg", "500 grams", "1.5kg"
    patterns = [
        (r'(\d+\.?\d*)\s*kgs?', lambda m: int(float(m.group(1)) * 1000)),
        (r'(\d+\.?\d*)\s*grams?', lambda m: int(float(m.group(1)))),
        (r'(\d+\.?\d*)\s*g(?!\w)', lambda m: int(float(m.group(1)))),
    ]
    
    for pattern, converter in patterns:
        match = re.search(pattern, text)
        if match:
            return converter(match)
    
    return 0

def map_grind(raw_grind: Optional[str]) -> Optional[str]:
    """Map raw grind text to grind_enum value."""
    if not raw_grind:
        return None
    
    grind_lower = raw_grind.lower().strip()
    
    mapping = {
        'whole bean': 'whole',
        'whole beans': 'whole',
        'whole': 'whole',
        'aeropress': 'aeropress',
        'aero press': 'aeropress',
        'coffee filter': 'coffee filter',
        'filter': 'filter',
        'espresso': 'espresso',
        'french press': 'french press',
        'cold brew': 'cold_brew',
        'cold-brew': 'cold_brew',
        'channi': 'channi',
        'moka pot': 'moka pot',
        'syphon': 'syphon',
        'pour over': 'pour over',
    }
    
    return mapping.get(grind_lower, 'other')

def normalize_price(price_str: str) -> float:
    """Normalize Shopify price string to float."""
    if not price_str:
        return 0.0
    return float(price_str.replace(',', ''))

def normalize_price_woocommerce(price_str: str) -> float:
    """Normalize WooCommerce price (paise) to INR float."""
    if not price_str:
        return 0.0
    # WooCommerce prices are in paise, divide by 100
    return float(price_str) / 100.0
```

---

## 4. LLM Extractor (DeepSeek)

### 4.1 DeepSeek Integration

```python
# src/extractors/llm_extractor.py
import os
import json
from typing import Dict, Optional
from deepseek import DeepSeek
from ..database.supabase_client import get_supabase_client

class LLMExtractor:
    """DeepSeek LLM extractor for unstructured data."""
    
    def __init__(self):
        self.client = DeepSeek(api_key=os.getenv('DEEPSEEK_API_KEY'))
        self.supabase = get_supabase_client()
    
    def extract_product_data(self, html: str, api_data: Optional[Dict] = None) -> Dict:
        """Extract structured product data from HTML using DeepSeek."""
        # Check cache first
        cache_key = self._generate_cache_key(html, api_data)
        cached_result = self._get_from_cache(cache_key)
        if cached_result:
            return cached_result
        
        # Build prompt
        prompt = self._build_extraction_prompt(html, api_data)
        
        # Call DeepSeek API
        response = self.client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "You are a coffee product data extraction expert."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,  # Low temperature for consistent extraction
        )
        
        # Parse response
        result = json.loads(response.choices[0].message.content)
        
        # Store in cache
        self._store_in_cache(cache_key, result)
        
        # Store enrichment record
        self._store_enrichment(html, result)
        
        return result
    
    def _build_extraction_prompt(self, html: str, api_data: Optional[Dict]) -> str:
        """Build extraction prompt for DeepSeek."""
        prompt = f"""
Extract coffee product information from this HTML page.

Required fields (P0):
- roast_level: light/light_medium/medium/medium_dark/dark
- process: washed/natural/honey/pulped_natural/monsooned/wet_hulled/anaerobic/carbonic_maceration/double_fermented/experimental/other
- bean_species: arabica/robusta/liberica/blend/...
- decaf: boolean
- is_limited: boolean

Important fields (P1):
- crop_year: number (e.g., 2024)
- harvest_window: string (e.g., "Jan-Mar")
- roast_level_raw: original text
- roast_style_raw: original text
- process_raw: original text
- varieties: array of strings
- tags: array of strings
- regions: array of objects with name and percentage
- flavor_notes: array of strings

Optional fields (P2):
- sensory_params: object with acidity, sweetness, body, bitterness, aftertaste, clarity (0-10)
- brew_methods: array of strings
- estates: array of objects with name and percentage
- altitude: object with min_m and max_m

HTML Content:
{html[:5000]}  # Limit HTML length

API Data (if available):
{json.dumps(api_data, indent=2) if api_data else 'None'}

Return JSON matching this structure:
{{
  "roast_level": "medium",
  "process": "washed",
  "bean_species": "arabica",
  "decaf": false,
  "is_limited": false,
  "crop_year": 2024,
  "harvest_window": "Jan-Mar",
  "roast_level_raw": "Medium Roast",
  "process_raw": "Washed Process",
  "varieties": ["SL34", "Bourbon"],
  "tags": ["single-origin", "medium-roast"],
  "regions": [{{"name": "Chikmagalur", "pct": 100}}],
  "flavor_notes": ["chocolate", "nutty", "dried fruits"],
  "sensory_params": {{
    "acidity": 6.5,
    "sweetness": 7.0,
    "body": 8.0
  }},
  "brew_methods": ["espresso", "aeropress", "french press"]
}}
"""
        return prompt
    
    def _generate_cache_key(self, html: str, api_data: Optional[Dict]) -> str:
        """Generate cache key for HTML + API data."""
        import hashlib
        content = html[:1000] + (json.dumps(api_data) if api_data else '')
        return hashlib.md5(content.encode()).hexdigest()
    
    def _get_from_cache(self, cache_key: str) -> Optional[Dict]:
        """Get cached LLM result."""
        result = self.supabase.table('llm_cache').select('value').eq('key', cache_key).execute()
        if result.data:
            return json.loads(result.data[0]['value'])
        return None
    
    def _store_in_cache(self, cache_key: str, result: Dict):
        """Store LLM result in cache."""
        from datetime import datetime, timedelta
        expires_at = datetime.now() + timedelta(days=30)  # 30-day cache
        
        self.supabase.table('llm_cache').upsert({
            'key': cache_key,
            'value': json.dumps(result),
            'expires_at': expires_at.isoformat()
        }).execute()
    
    def _store_enrichment(self, html: str, result: Dict):
        """Store enrichment record."""
        # This would be called after artifact is created
        # Implementation depends on artifact_id availability
        pass
```

---

## 5. Crawl4ai Integration

### 5.1 HTML Scraper

```python
# src/scrapers/crawl4ai_client.py
import os
from typing import Dict, Optional
from crawl4ai import AsyncWebCrawler
import asyncio

class Crawl4aiClient:
    """Crawl4ai client for HTML scraping."""
    
    def __init__(self):
        self.crawler = AsyncWebCrawler()
    
    async def fetch_html(self, url: str) -> Dict[str, any]:
        """Fetch HTML content from URL."""
        try:
            result = await self.crawler.arun(url=url)
            
            return {
                'html': result.markdown or result.html,
                'status_code': result.status_code,
                'success': result.success,
                'url': url
            }
        except Exception as e:
            return {
                'html': None,
                'status_code': 0,
                'success': False,
                'error': str(e),
                'url': url
            }
    
    def fetch_html_sync(self, url: str) -> Dict[str, any]:
        """Synchronous wrapper for fetch_html."""
        return asyncio.run(self.fetch_html(url))
```

### 5.2 HTML Verifier

```python
# src/scrapers/html_verifier.py
from typing import Dict, Optional
from bs4 import BeautifulSoup

class HTMLVerifier:
    """Verify product availability from HTML."""
    
    def verify_product_active(self, html: str, product_name: str) -> Dict[str, any]:
        """Verify product is active/available on page."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # Check for "Sold Out", "Unavailable", "Out of Stock" indicators
        unavailable_indicators = [
            'sold out',
            'out of stock',
            'unavailable',
            'not available',
            'coming soon'
        ]
        
        page_text = soup.get_text().lower()
        is_unavailable = any(indicator in page_text for indicator in unavailable_indicators)
        
        # Check for product title match
        title_found = product_name.lower() in page_text
        
        # Check for price element
        price_elements = soup.find_all(['span', 'div'], class_=lambda x: x and 'price' in x.lower())
        has_price = len(price_elements) > 0
        
        return {
            'is_active': not is_unavailable and title_found,
            'is_unavailable': is_unavailable,
            'title_found': title_found,
            'has_price': has_price,
            'confidence': 'high' if title_found and has_price else 'medium'
        }
```

---

## 6. Database Integration

### 6.1 Supabase Client

```python
# src/database/supabase_client.py
import os
from supabase import create_client, Client

_supabase_client: Optional[Client] = None

def get_supabase_client() -> Client:
    """Get or create Supabase client."""
    global _supabase_client
    if _supabase_client is None:
        url = os.getenv('SUPABASE_URL')
        key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        _supabase_client = create_client(url, key)
    return _supabase_client
```

### 6.2 RPC Wrappers

```python
# src/database/rpc_calls.py
from typing import Dict, Optional, List
from .supabase_client import get_supabase_client

class RPCCalls:
    """Wrapper for Supabase RPC functions."""
    
    def __init__(self):
        self.supabase = get_supabase_client()
    
    def upsert_coffee(self, coffee_data: Dict) -> str:
        """Upsert coffee using rpc_upsert_coffee."""
        result = self.supabase.rpc('rpc_upsert_coffee', coffee_data).execute()
        return result.data
    
    def upsert_variant(self, variant_data: Dict) -> str:
        """Upsert variant using rpc_upsert_variant."""
        result = self.supabase.rpc('rpc_upsert_variant', variant_data).execute()
        return result.data
    
    def insert_price(self, price_data: Dict) -> str:
        """Insert price using rpc_insert_price."""
        result = self.supabase.rpc('rpc_insert_price', price_data).execute()
        return result.data
    
    def upsert_coffee_image(self, image_data: Dict) -> str:
        """Upsert coffee image using rpc_upsert_coffee_image."""
        result = self.supabase.rpc('rpc_upsert_coffee_image', image_data).execute()
        return result.data
    
    def scrape_run_start(self, source_id: str) -> str:
        """Start scrape run using rpc_scrape_run_start."""
        result = self.supabase.rpc('rpc_scrape_run_start', {'p_source_id': source_id}).execute()
        return result.data
    
    def scrape_run_finish(self, run_id: str, status: str, stats: Dict):
        """Finish scrape run using rpc_scrape_run_finish."""
        self.supabase.rpc('rpc_scrape_run_finish', {
            'p_run_id': run_id,
            'p_status': status,
            'p_stats': stats
        }).execute()
```

---

## 7. Scheduler (APScheduler)

### 7.1 Scraper Scheduler

```python
# src/scheduler/scraper_scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class ScraperScheduler:
    """Simple scheduler for scraping cadences."""
    
    def __init__(self, orchestrator):
        self.scheduler = BackgroundScheduler()
        self.orchestrator = orchestrator
    
    def start(self):
        """Start the scheduler."""
        # Monthly full cadence (1st of month at 2 AM)
        self.scheduler.add_job(
            self._run_full_cadence,
            trigger=CronTrigger(day=1, hour=2, minute=0),
            id='full_cadence',
            name='Monthly Full Cadence'
        )
        
        # Weekly price cadence (Monday at 3 AM)
        self.scheduler.add_job(
            self._run_price_cadence,
            trigger=CronTrigger(day_of_week='mon', hour=3, minute=0),
            id='price_cadence',
            name='Weekly Price Cadence'
        )
        
        self.scheduler.start()
        logger.info("Scheduler started")
    
    def _run_full_cadence(self):
        """Run monthly full cadence."""
        logger.info("Starting monthly full cadence run")
        self.orchestrator.run_full_cadence()
    
    def _run_price_cadence(self):
        """Run weekly price cadence."""
        logger.info("Starting weekly price cadence run")
        self.orchestrator.run_price_cadence()
    
    def stop(self):
        """Stop the scheduler."""
        self.scheduler.shutdown()
```

---

## 8. Slack Notifications

### 8.1 Slack Integration

```python
# src/notifications/slack.py
import os
import requests
from typing import Dict, Optional
import logging

logger = logging.getLogger(__name__)

class SlackNotifier:
    """Slack webhook notifier."""
    
    def __init__(self):
        self.webhook_url = os.getenv('SLACK_WEBHOOK_URL')
    
    def send_alert(self, message: str, level: str = 'error', context: Optional[Dict] = None):
        """Send alert to Slack."""
        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured")
            return
        
        color_map = {
            'error': '#FF0000',
            'warning': '#FFA500',
            'info': '#36A64F'
        }
        
        payload = {
            'attachments': [{
                'color': color_map.get(level, '#808080'),
                'title': f'Scraping System - {level.upper()}',
                'text': message,
                'fields': self._format_context(context) if context else [],
                'ts': int(datetime.now().timestamp())
            }]
        }
        
        try:
            response = requests.post(self.webhook_url, json=payload)
            response.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")
    
    def _format_context(self, context: Dict) -> List[Dict]:
        """Format context as Slack fields."""
        fields = []
        for key, value in context.items():
            fields.append({
                'title': key,
                'value': str(value),
                'short': True
            })
        return fields
```

---

## 9. Streamlit Dashboard

### 9.1 Main App Structure

```python
# dashboard/streamlit_app.py
import streamlit as st
from pages import overview, runs, roasters, errors, warnings, logs

st.set_page_config(
    page_title="ICB Scraping System",
    page_icon="☕",
    layout="wide"
)

# Sidebar navigation
page = st.sidebar.selectbox(
    "Navigation",
    ["Overview", "Runs", "Roasters", "Errors", "Warnings", "Logs"]
)

# Route to page
if page == "Overview":
    overview.show()
elif page == "Runs":
    runs.show()
elif page == "Roasters":
    roasters.show()
elif page == "Errors":
    errors.show()
elif page == "Warnings":
    warnings.show()
elif page == "Logs":
    logs.show()
```

### 9.2 Manual Correction Feature

```python
# dashboard/pages/roasters.py
import streamlit as st
from database.supabase_client import get_supabase_client

def show():
    st.title("Roasters")
    
    supabase = get_supabase_client()
    
    # Fetch roasters
    roasters_data = supabase.table('roasters').select('*').execute().data
    
    # Display table with edit capability
    for roaster in roasters_data:
        with st.expander(roaster['name']):
            col1, col2 = st.columns(2)
            
            with col1:
                st.write(f"**Platform:** {roaster['platform']}")
                st.write(f"**Status:** {roaster['is_active']}")
            
            with col2:
                if st.button(f"Edit {roaster['name']}", key=f"edit_{roaster['id']}"):
                    st.session_state[f"editing_{roaster['id']}"] = True
            
            # Edit form
            if st.session_state.get(f"editing_{roaster['id']}"):
                with st.form(f"form_{roaster['id']}"):
                    name = st.text_input("Name", value=roaster['name'])
                    website = st.text_input("Website", value=roaster['website'])
                    is_active = st.checkbox("Active", value=roaster['is_active'])
                    
                    submitted = st.form_submit_button("Save")
                    if submitted:
                        supabase.table('roasters').update({
                            'name': name,
                            'website': website,
                            'is_active': is_active
                        }).eq('id', roaster['id']).execute()
                        st.success("Updated!")
                        st.session_state[f"editing_{roaster['id']}"] = False
                        st.rerun()
```

---

## 10. Configuration

### 10.1 Config File

```yaml
# config/config.yaml
scraping:
  concurrency:
    default: 3
    shopify: 2
    woocommerce: 1
  
  rate_limits:
    shopify:
      delay_seconds: 0.5
    woocommerce:
      delay_seconds: 2.0
  
  retention:
    html_artifacts_days: 30

llm:
  provider: deepseek
  model: deepseek-chat
  temperature: 0.1
  max_tokens: 2000

notifications:
  slack:
    enabled: true
    webhook_url: ${SLACK_WEBHOOK_URL}

scheduler:
  full_cadence:
    day: 1
    hour: 2
    minute: 0
  
  price_cadence:
    day_of_week: mon
    hour: 3
    minute: 0
```

---

## 11. Environment Variables

```bash
# .env.example
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
DEEPSEEK_API_KEY=your-deepseek-api-key
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/your/webhook/url
```

---

## 12. Implementation Checklist

- [ ] Set up project structure
- [ ] Implement base adapter interface
- [ ] Implement Shopify adapter
- [ ] Implement WooCommerce adapter
- [ ] Create data normalizers
- [ ] Integrate DeepSeek LLM
- [ ] Integrate Crawl4ai
- [ ] Build HTML verifier
- [ ] Create database RPC wrappers
- [ ] Build scraping orchestrator
- [ ] Implement scheduler
- [ ] Add Slack notifications
- [ ] Build Streamlit dashboard
- [ ] Add manual correction features
- [ ] Implement artifact storage (1 month retention)
- [ ] Add error handling and logging
- [ ] Write tests
- [ ] Create documentation

---

**Document Status:** Complete - Ready for Implementation  
**Next Steps:** Begin Phase 1 implementation (Foundation)

