# API Structure Analysis - Shopify & WooCommerce
**Date:** 2024-12-19  
**Based on:** Sample API responses from actual roaster websites

---

## Shopify API Structure

### Endpoint
```
GET {base_url}/products.json
```

### Response Structure
```json
{
  "products": [
    {
      "id": 7291034370103,                    // Platform product ID
      "title": "Meghmalhar Gift Hamper",      // Product name
      "handle": "meghmalhar-gift-hamper",      // URL slug
      "body_html": "<p>Description...</p>",   // HTML description
      "published_at": "2025-09-17T12:06:11+05:30",
      "created_at": "2025-06-16T12:08:29+05:30",
      "updated_at": "2025-09-18T00:33:11+05:30",
      "vendor": "Blue Tokai Coffee Roasters", // Roaster name
      "product_type": "Single Estate Coffee", // Product category
      "tags": ["coffeeonly", "medium-roast", "TAX_5"],
      "variants": [
        {
          "id": 41710635548727,               // Platform variant ID
          "title": "250g / Whole Bean",       // Variant title (weight + grind)
          "option1": "250g",                  // Size option
          "option2": "Whole Bean",            // Grind option
          "option3": null,                    // Third option (if exists)
          "sku": null,                        // SKU (may be null)
          "available": true,                  // Stock status
          "price": "700.00",                  // Current price (string, INR)
          "grams": 250,                       // Weight in grams
          "compare_at_price": null,           // MSRP/Original price
          "position": 1,
          "product_id": 7291034370103
        }
      ],
      "images": [
        {
          "id": 34291052937271,
          "src": "https://cdn.shopify.com/...", // Image URL
          "width": 900,
          "height": 1200,
          "position": 1
        }
      ],
      "options": [
        {
          "name": "Size",                      // Option name
          "position": 1,
          "values": ["75g", "250g", "500g", "1kg"]
        },
        {
          "name": "Grind",
          "position": 2,
          "values": ["Whole Bean", "Aeropress", "Coffee Filter", ...]
        }
      ]
    }
  ]
}
```

### Key Observations

1. **Product Identification:**
   - `id`: Numeric product ID (use as `platform_product_id`)
   - `handle`: URL-friendly slug (use for HTML page URL: `{base_url}/products/{handle}`)

2. **Variant Structure:**
   - `variants[].id`: Numeric variant ID (use as `platform_variant_id`)
   - `variants[].title`: Contains weight and grind (e.g., "250g / Whole Bean")
   - `variants[].option1`: Usually weight (e.g., "250g", "500g", "1kg")
   - `variants[].option2`: Usually grind type (e.g., "Whole Bean", "Aeropress")
   - `variants[].grams`: Weight in grams (already normalized!)
   - `variants[].available`: Boolean stock status
   - `variants[].price`: String price in INR (needs conversion to float)

3. **Weight Extraction:**
   - Primary: Use `variants[].grams` (already in grams)
   - Fallback: Parse `option1` (e.g., "250g" → 250)
   - Note: Some variants have `grams: 0` - need to parse from `option1`

4. **Grind Extraction:**
   - Primary: Use `option2` value
   - Map to `grind_enum`: "Whole Bean" → "whole", "Aeropress" → "aeropress", etc.
   - Fallback: Parse from `variants[].title` if `option2` is null

5. **Price Structure:**
   - `price`: Current price (string, needs float conversion)
   - `compare_at_price`: MSRP/original price (null if no sale)
   - All prices are in INR (no currency conversion needed)

6. **Stock Status:**
   - `variants[].available`: Boolean (true = in stock)
   - No `stock_qty` in API - need to check HTML page

---

## WooCommerce API Structure

### Endpoint
```
GET {base_url}/wp-json/wc/v3/products
```

### Response Structure
```json
[
  {
    "id": 3382,                              // Platform product ID
    "name": "Hustler",                       // Product name
    "parent": 0,                             // 0 = parent product
    "type": "variable",                      // "simple" or "variable"
    "permalink": "https://babasbeanscoffee.com/product/hustler/",
    "sku": "",
    "short_description": "<p>Region : Coorg...</p>",
    "description": "",
    "on_sale": false,
    "prices": {
      "currency_code": "INR",
      "currency_symbol": "₹",
      "price": "29000",                      // Price in paise (290.00 INR)
      "regular_price": "29000",
      "sale_price": "29000"
    },
    "price_html": "<span>₹290.00</span>",
    "images": [
      {
        "id": 3925,
        "src": "https://babasbeanscoffee.com/wp-content/...",
        "alt": ""
      }
    ],
    "categories": [
      {
        "id": 71,
        "name": "COLD BREW",
        "slug": "cold-brew"
      }
    ],
    "tags": [],
    "attributes": [
      {
        "id": 1,
        "name": "Grind Size",
        "taxonomy": "pa_grind-size",
        "has_variations": true,
        "terms": [
          {
            "id": 43,
            "name": "Aero press",
            "slug": "aero-press"
          },
          {
            "id": 44,
            "name": "Cold brew",
            "slug": "cold-brew"
          },
          {
            "id": 49,
            "name": "Whole Beans",
            "slug": "whole-beans"
          }
        ]
      }
    ],
    "variations": [
      {
        "id": 3974,                          // Variation ID
        "attributes": [
          {
            "name": "Grind Size",
            "value": "aero-press"
          }
        ]
      }
    ],
    "is_in_stock": false,                    // Stock status
    "is_purchasable": true
  }
]
```

### Key Observations

1. **Product Identification:**
   - `id`: Numeric product ID (use as `platform_product_id`)
   - `permalink`: Full product URL (use for HTML page)
   - `type`: "simple" (single variant) or "variable" (multiple variants)

2. **Variable Products:**
   - `variations[]`: Array of variation objects
   - Each variation has `id` and `attributes[]` array
   - Need to fetch individual variation details for price/stock:
     ```
     GET {base_url}/wp-json/wc/v3/products/{product_id}/variations/{variation_id}
     ```

3. **Price Structure:**
   - **IMPORTANT:** Prices are in paise (smallest currency unit)
   - `price: "29000"` = ₹290.00 (divide by 100)
   - `regular_price`: Regular price in paise
   - `sale_price`: Sale price in paise (if on sale)

4. **Weight Extraction:**
   - Not in main product API response
   - Need to check:
     - Variation details API response
     - HTML page (product description, variant selector)

5. **Grind Extraction:**
   - `attributes[]` array contains attribute definitions
   - Look for attribute with `name: "Grind Size"` or similar
   - `terms[]` array contains available grind options
   - Variation `attributes[].value` contains selected grind

6. **Stock Status:**
   - `is_in_stock`: Boolean (product-level)
   - Variation-level stock: Check variation details API

---

## Data Mapping Specifications

### Shopify → Database Mapping

| Shopify Field | Database Field | Transformation |
|--------------|----------------|----------------|
| `product.id` | `coffees.platform_product_id` | Convert to string |
| `product.title` | `coffees.name` | Direct |
| `product.handle` | `coffees.slug` | Direct (may need roaster prefix) |
| `product.body_html` | `coffees.description_md` | HTML to Markdown conversion |
| `product.vendor` | `roasters.name` | Match/create roaster |
| `product.product_type` | `coffees.tags[]` | Add to tags array |
| `product.tags[]` | `coffees.tags[]` | Direct |
| `variant.id` | `variants.platform_variant_id` | Convert to string |
| `variant.option1` | `variants.weight_g` | Parse weight (e.g., "250g" → 250) |
| `variant.grams` | `variants.weight_g` | Use if > 0, else parse option1 |
| `variant.option2` | `variants.grind` | Map to grind_enum |
| `variant.price` | `variants.price_current` | Convert string to float |
| `variant.compare_at_price` | `variants.compare_at_price` | Convert string to float (nullable) |
| `variant.available` | `variants.in_stock` | Direct boolean |
| `variant.sku` | `variants.sku` | Direct (nullable) |
| `image.src` | `coffee_images.url` | Direct |
| `image.position` | `coffee_images.sort_order` | Direct |

### WooCommerce → Database Mapping

| WooCommerce Field | Database Field | Transformation |
|-------------------|----------------|----------------|
| `product.id` | `coffees.platform_product_id` | Convert to string |
| `product.name` | `coffees.name` | Direct |
| `product.permalink` | `coffees.direct_buy_url` | Extract slug for HTML URL |
| `product.short_description` | `coffees.description_md` | HTML to Markdown conversion |
| `product.prices.price` | `variants.price_current` | Divide by 100 (paise → INR) |
| `product.prices.regular_price` | `variants.compare_at_price` | Divide by 100 (paise → INR) |
| `product.prices.sale_price` | `variants.price_current` (if on_sale) | Divide by 100 |
| `product.is_in_stock` | `variants.in_stock` | Direct boolean |
| `variation.id` | `variants.platform_variant_id` | Convert to string |
| `variation.attributes[].value` | `variants.grind` | Map slug to grind_enum |
| `image.src` | `coffee_images.url` | Direct |

---

## Extraction Challenges & Solutions

### Challenge 1: Weight Not Always Available
**Shopify:** Some variants have `grams: 0`  
**WooCommerce:** Weight not in main API response

**Solution:**
1. Parse from variant title/option1 (e.g., "250g" → 250)
2. Check HTML page for weight information
3. Use LLM to extract from product description

### Challenge 2: Grind Type Variations
**Shopify:** `option2` may be null or have non-standard values  
**WooCommerce:** Grind in `attributes[].value` as slug (e.g., "aero-press")

**Solution:**
1. Create mapping dictionary for common variations
2. Use LLM to normalize grind types
3. Fallback to "other" if cannot determine

### Challenge 3: Stock Quantity
**Shopify:** Only `available` boolean, no quantity  
**WooCommerce:** Only `is_in_stock` boolean

**Solution:**
1. Check HTML page for stock quantity
2. Use `stock_qty: null` if not available
3. Set `in_stock` based on boolean from API

### Challenge 4: Price Format Differences
**Shopify:** Price as string in INR (e.g., "700.00")  
**WooCommerce:** Price as string in paise (e.g., "29000" = ₹290.00)

**Solution:**
1. Shopify: Convert string to float directly
2. WooCommerce: Divide by 100 before storing
3. Always store in INR (no currency conversion needed)

### Challenge 5: Variant Details (WooCommerce)
**WooCommerce:** Need separate API call for each variation

**Solution:**
1. Fetch variation list from product API
2. Batch fetch variation details: `/products/{id}/variations/{variation_id}`
3. Cache variation details to reduce API calls

---

## API Rate Limiting Considerations

### Shopify
- **Public API:** `/products.json` - No rate limit (but be respectful)
- **Storefront API:** 2 requests/second (if using GraphQL)
- **Recommendation:** Add 0.5s delay between requests

### WooCommerce
- **REST API:** Varies by hosting provider
- **Typical:** 10-30 requests/minute
- **Recommendation:** Add 2-3s delay between requests
- **Batch requests:** Use `?per_page=100` to reduce calls

---

## HTML Page Verification

### Shopify Product Page
```
URL: {base_url}/products/{handle}
Structure: Standard Shopify product page
Verification: Check for:
  - Product title matches API
  - Product is not "Sold Out" or "Unavailable"
  - Price matches API (within tolerance)
```

### WooCommerce Product Page
```
URL: {permalink} (from API)
Structure: Standard WooCommerce product page
Verification: Check for:
  - Product title matches API
  - "Out of stock" badge not present
  - Price matches API (within tolerance)
```

---

## Next Steps

1. **Create Platform Adapters:**
   - `ShopifyAdapter`: Parse `/products.json` response
   - `WooCommerceAdapter`: Parse `/wp-json/wc/v3/products` response

2. **Implement Data Normalization:**
   - Weight parsing (handle "250g", "1kg", etc.)
   - Grind type mapping (normalize variations)
   - Price conversion (handle paise for WooCommerce)

3. **Build HTML Verification:**
   - Use Crawl4ai to fetch product pages
   - Verify product availability
   - Extract additional data not in API

4. **LLM Extraction:**
   - Extract missing datapoints from HTML
   - Normalize unstructured data
   - Fill gaps in API data

