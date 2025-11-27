"""Supabase client and RPC function wrappers"""

from src.database.rpc_calls import (
    finish_scrape_run,
    insert_price,
    record_artifact,
    start_scrape_run,
    upsert_coffee,
    upsert_coffee_image,
    upsert_variant,
)
from src.database.supabase_client import get_client

__all__ = [
    "get_client",
    "start_scrape_run",
    "finish_scrape_run",
    "upsert_coffee",
    "upsert_variant",
    "upsert_coffee_image",
    "insert_price",
    "record_artifact",
]

