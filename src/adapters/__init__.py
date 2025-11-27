"""Platform adapter implementations (Shopify, WooCommerce)"""

from src.adapters.base import BaseAdapter, Product
from src.adapters.shopify import ShopifyAdapter
from src.adapters.woocommerce import WooCommerceAdapter

__all__ = ["BaseAdapter", "Product", "ShopifyAdapter", "WooCommerceAdapter"]

