# Getting Started: Triggering Scraping Runs

**Project:** ICB Scraping System v4  
**Last Updated:** 2025-01-28  
**Status:** Production Ready

---

## Overview

This guide explains how to configure roasters and trigger scraping runs for the ICB Scraping System v4. The system supports both manual runs (on-demand) and scheduled runs (automatic cadences).

**Key Concepts:**
- **Roasters**: Coffee roaster businesses stored in the `roasters` table
- **Product Sources**: Scraping endpoint configurations in the `product_sources` table (links roasters to their API endpoints)
- **Scraping Runs**: Individual execution instances tracked in the `scrape_runs` table
- **Run Types**: `full_cadence`, `price_cadence`, `single_roaster`, `manual`

---

## Prerequisites

Before you can start scraping, ensure you have:

1. **Environment Setup**
   - Python 3.11+ installed
   - Virtual environment activated
   - All dependencies installed (`pip install -r requirements.txt`)
   - Crawl4ai browser dependencies installed (`crawl4ai-setup`)

2. **Environment Variables**
   - `SUPABASE_URL`: Your Supabase project URL
   - `SUPABASE_SERVICE_ROLE_KEY`: Your Supabase service role key
   - `DEEPSEEK_API_KEY`: DeepSeek API key for LLM extraction
   - `IMAGEKIT_PUBLIC_KEY`, `IMAGEKIT_PRIVATE_KEY`, `IMAGEKIT_URL_ENDPOINT`: (Optional) For ImageKit CDN integration
   - `SLACK_WEBHOOK_URL`: (Optional) For error alerts

3. **Database Setup**
   - Supabase project configured
   - Database schema migrated
   - RPC functions created

---

## Step 1: Configure Roasters in Database

Before you can scrape a roaster's website, you need to set up the roaster and product source records in the database.

### 1.1 Create Roaster Record

Insert a record into the `roasters` table:

```sql
INSERT INTO roasters (
    id,
    name,
    slug,
    website,
    platform,
    is_active,
    hq_city,
    hq_state,
    hq_country
) VALUES (
    gen_random_uuid(),  -- or use a specific UUID
    'Example Roaster',
    'example-roaster',
    'https://example-roaster.com',
    'shopify',  -- or 'woocommerce'
    true,
    'Mumbai',
    'Maharashtra',
    'India'
) RETURNING id;
```

**Required Fields:**
- `name`: Roaster business name
- `slug`: URL-friendly identifier (lowercase, hyphens)
- `website`: Roaster website URL
- `platform`: Either `'shopify'` or `'woocommerce'`
- `is_active`: Set to `true` to enable scraping

**Optional Fields:**
- `hq_city`, `hq_state`, `hq_country`: Location information
- `default_concurrency`: Number of concurrent requests (default: 1)
- `use_llm`: Whether to use LLM extraction (default: true)
- `full_cadence`: Full scraping cadence schedule
- `price_cadence`: Price-only scraping cadence schedule

### 1.2 Create Product Source Record

After creating the roaster, create a product source record that links the roaster to its scraping endpoint:

```sql
INSERT INTO product_sources (
    id,
    roaster_id,
    base_url,
    platform,
    products_endpoint
) VALUES (
    gen_random_uuid(),
    '<roaster_id_from_step_1>',  -- Use the roaster ID from step 1
    'https://example-roaster.com',  -- Base URL of the roaster website
    'shopify',  -- Must match roaster.platform
    '/products.json'  -- Shopify endpoint
) RETURNING id;
```

**For Shopify Roasters:**
- `base_url`: Roaster website URL (e.g., `https://example-roaster.com`)
- `products_endpoint`: `/products.json`
- `platform`: `'shopify'`

**For WooCommerce Roasters:**
- `base_url`: Roaster website URL (e.g., `https://example-roaster.com`)
- `products_endpoint`: `/wp-json/wc/v3/products`
- `platform`: `'woocommerce'`

**Important:** The `product_sources` table is what the scraping system uses to find scraping endpoints. The `source_id` (not `roaster_id`) is used to start scraping runs.

---

## Step 2: Trigger Manual Scraping Runs

You can trigger scraping runs manually in two ways: via the Streamlit dashboard or programmatically.

### 2.1 Via Streamlit Dashboard (Recommended)

The easiest way to trigger a manual run is through the Streamlit dashboard:

1. **Start the Dashboard:**
   ```bash
   streamlit run dashboard/streamlit_app.py
   ```

2. **Navigate to Roasters Page:**
   - Open the dashboard in your browser (usually `http://localhost:8501`)
   - Click on "Roasters" in the sidebar

3. **Find Your Roaster:**
   - Use the search bar or filters to find the roaster you want to scrape
   - Click on the roaster row to view details

4. **Trigger Run:**
   - Click the "Trigger Run" button
   - The system will:
     - Create a run record in `scrape_runs` table
     - Start the scraping orchestrator asynchronously
     - Return a `run_id` immediately
   - You'll see a success message with the `run_id`

5. **Monitor Progress:**
   - Navigate to "Runs" page to see run status
   - Click on the run to see detailed statistics
   - Check "Errors" page if any issues occur

**Dashboard Features:**
- **Overview Page**: System metrics and recent runs
- **Runs Page**: Filterable run history with expandable details
- **Roasters Page**: Roaster list with manual trigger buttons
- **Errors Page**: Error log with filters and pattern detection
- **Warnings Page**: Data quality warnings
- **Logs Page**: Real-time log viewer

### 2.2 Programmatically (Python)

You can also trigger runs programmatically using the `trigger_manual_run()` function:

```python
import asyncio
from src.orchestrator.run_manager import trigger_manual_run

async def main():
    # Replace with your actual roaster_id (UUID string)
    roaster_id = "550e8400-e29b-41d4-a716-446655440000"
    
    # Trigger manual run
    run_id = await trigger_manual_run(
        roaster_id=roaster_id,
        user_id="user-123"  # Optional: for audit trail
    )
    
    print(f"Run triggered: {run_id}")
    print("Run is executing asynchronously in the background")

# Run the async function
asyncio.run(main())
```

**Function Details:**
- **Location**: `src/orchestrator/run_manager.py`
- **Function**: `async def trigger_manual_run(roaster_id: str, user_id: Optional[str] = None) -> str`
- **Returns**: `run_id` (UUID string) immediately (before execution completes)
- **Execution**: Run executes asynchronously in the background
- **Run Type**: Automatically set to `"single_roaster"`

**What Happens:**
1. Validates `roaster_id` input
2. Queries `product_sources` table to find `source_id` for the roaster
3. Creates a run record via `rpc_scrape_run_start(source_id)`
4. Triggers orchestrator with `run_type="single_roaster"`
5. Returns `run_id` immediately (doesn't wait for completion)

---

## Step 3: Scheduled Runs (Automatic Cadences)

The system supports automatic scheduled runs using APScheduler. Scheduled runs execute automatically without manual intervention.

### 3.1 Start the Scheduler

To enable scheduled runs, you need to start the scheduler service:

```python
import asyncio
from src.scheduler.scraper_scheduler import ScraperScheduler

async def main():
    # Initialize scheduler
    scheduler = ScraperScheduler(timezone="UTC")
    
    # Set up cadence jobs
    scheduler.setup_cadences()
    
    # Start scheduler
    scheduler.start()
    
    print("Scheduler started. Press Ctrl+C to stop.")
    
    # Keep the script running
    try:
        await asyncio.Event().wait()  # Wait indefinitely
    except KeyboardInterrupt:
        print("Stopping scheduler...")
        scheduler.stop()

asyncio.run(main())
```

**Scheduled Cadences:**
- **Monthly Full Cadence**: Runs on the 1st of each month at 2 AM UTC
  - Processes all active roasters
  - Full processing: classification, HTML scraping, LLM extraction, image upload
  - Run type: `"full_cadence"`
  
- **Weekly Price Cadence**: Runs every Monday at 3 AM UTC
  - Processes all active roasters
  - Price-only processing: skips HTML scraping, LLM extraction, image processing
  - Only updates prices for existing products
  - Run type: `"price_cadence"`

### 3.2 Scheduler Behavior

**Full Cadence Runs:**
- Discovers all products from API
- Classifies products as coffee vs non-coffee
- Fetches HTML pages for coffee products
- Extracts data using LLM
- Uploads images to ImageKit CDN
- Stores all data in database
- Completes in <24 hours for 120-150 roasters

**Price Cadence Runs:**
- Discovers products from API
- Only checks prices (no HTML fetching)
- Only updates prices for existing products
- Skips image processing entirely
- Completes in <2 hours for all roasters

**Active Sources:**
- Scheduler queries `product_sources` table for all active sources
- Each source gets its own run record
- Runs execute concurrently (controlled by concurrency manager)

---

## Step 4: Monitor Scraping Runs

### 4.1 Via Dashboard

**Runs Page:**
- View all scraping runs with filters (date, status, roaster, run type)
- Expandable run details show:
  - Run statistics (products found, coffee products, errors)
  - Start/finish timestamps
  - Run status (`ok`, `partial`, `fail`)
  - Run type (`full_cadence`, `price_cadence`, `single_roaster`, `manual`)

**Overview Page:**
- System metrics (active roasters, products, runs today, errors today)
- Recent runs table
- Quick action buttons

**Errors Page:**
- Error log with filters (date, level, roaster, type, pattern, severity)
- Pattern detection and categorization
- Error grouping options
- Enhanced error parsing with pattern matching

**Logs Page:**
- Real-time log viewer
- Filter by level, roaster, run
- Search functionality
- Export capability

### 4.2 Programmatically

Query run status from the database:

```python
from src.database.supabase_client import get_client

def get_run_status(run_id: str):
    """Get run status and statistics."""
    supabase = get_client()
    
    response = supabase.table("scrape_runs").select(
        "id, started_at, finished_at, status, stats_json, run_type"
    ).eq("id", run_id).execute()
    
    if response.data:
        run = response.data[0]
        return {
            "run_id": run["id"],
            "status": run["status"],  # 'ok', 'partial', 'fail', or None (in progress)
            "started_at": run["started_at"],
            "finished_at": run.get("finished_at"),
            "stats": run.get("stats_json", {}),
            "run_type": run.get("run_type")
        }
    return None

# Example usage
run_status = get_run_status("660e8400-e29b-41d4-a716-446655440001")
print(run_status)
```

**Run Status Values:**
- `None`: Run is in progress (no status set yet)
- `"ok"`: Run completed successfully
- `"partial"`: Run completed with some errors
- `"fail"`: Run failed completely

---

## Step 5: Understanding Run Types

The system supports four run types:

### 5.1 Full Cadence (`"full_cadence"`)

**When:** Monthly scheduled runs (1st of month at 2 AM UTC)

**What It Does:**
- Discovers all products from API
- Classifies products as coffee vs non-coffee (using LLM on API data)
- Fetches HTML pages for coffee products only
- Extracts structured data using LLM (P0, P1, P2 fields)
- Normalizes and validates data
- Stores coffee records, variants, images, prices, flavor notes
- Uploads images to ImageKit CDN (with URL-based deduplication)
- Tracks errors and warnings

**Duration:** <24 hours for 120-150 roasters

### 5.2 Price Cadence (`"price_cadence"`)

**When:** Weekly scheduled runs (Monday at 3 AM UTC)

**What It Does:**
- Discovers products from API
- Only checks prices (no HTML fetching)
- Only updates prices for existing products
- Skips: HTML scraping, LLM extraction, image processing
- Updates `prices` table and `variants.price_current`

**Duration:** <2 hours for all roasters

**Optimization:** Three-layer guard pattern prevents image processing during price cadence runs.

### 5.3 Single Roaster (`"single_roaster"`)

**When:** Manual trigger for specific roaster

**What It Does:**
- Same as full cadence, but for one roaster only
- Triggered via dashboard or `trigger_manual_run()` function
- Useful for testing or updating specific roasters

### 5.4 Manual (`"manual"`)

**When:** Manual trigger (legacy/alternative)

**What It Does:**
- Same as single roaster
- Alternative run type for manual triggers

---

## Step 6: Troubleshooting

### 6.1 Run Not Starting

**Problem:** Manual run trigger returns `run_id` but run doesn't execute.

**Solutions:**
1. Check that `roaster_id` exists in `roasters` table
2. Verify `product_sources` record exists for the roaster
3. Check logs for orchestrator errors
4. Verify environment variables are set correctly
5. Check database connection

**Debug:**
```python
from src.database.supabase_client import get_client

# Check if roaster exists
supabase = get_client()
roaster = supabase.table("roasters").select("id, name").eq("id", roaster_id).execute()

# Check if product source exists
source = supabase.table("product_sources").select("id, roaster_id, base_url").eq("roaster_id", roaster_id).execute()
```

### 6.2 Run Failing

**Problem:** Run status is `"fail"` or `"partial"`.

**Solutions:**
1. Check "Errors" page in dashboard for error details
2. Review run statistics in "Runs" page
3. Check logs for specific error messages
4. Verify API endpoints are accessible
5. Check rate limiting issues

**Common Issues:**
- **API endpoint not accessible**: Verify `base_url` and `products_endpoint` in `product_sources`
- **Rate limiting**: System respects rate limits, but may need delays
- **Platform changes**: Shopify/WooCommerce API changes may break adapters
- **LLM extraction failures**: Check `DEEPSEEK_API_KEY` and API quota

### 6.3 No Products Found

**Problem:** Run completes but no products are discovered.

**Solutions:**
1. Verify API endpoint is correct:
   - Shopify: `https://example.com/products.json`
   - WooCommerce: `https://example.com/wp-json/wc/v3/products`
2. Test API endpoint manually in browser
3. Check if roaster website is accessible
4. Verify `platform` field matches actual platform
5. Check for API authentication requirements (system only supports public APIs)

### 6.4 Image Upload Failures

**Problem:** Images not uploading to ImageKit.

**Solutions:**
1. Verify ImageKit credentials are set:
   - `IMAGEKIT_PUBLIC_KEY`
   - `IMAGEKIT_PRIVATE_KEY`
   - `IMAGEKIT_URL_ENDPOINT`
2. Check ImageKit API quota
3. Review logs for ImageKit upload errors
4. System falls back to original URLs if ImageKit upload fails

### 6.5 Scheduler Not Running

**Problem:** Scheduled runs not executing.

**Solutions:**
1. Verify scheduler service is running
2. Check scheduler logs for errors
3. Verify timezone settings (default: UTC)
4. Check APScheduler job status
5. Ensure database connection is available

---

## Step 7: Best Practices

### 7.1 Roaster Configuration

- **Set `is_active = true`** only for roasters you want to scrape
- **Verify API endpoints** before adding roasters
- **Test with manual run** before enabling scheduled runs
- **Monitor first few runs** to ensure data quality

### 7.2 Run Management

- **Use manual runs** for testing new roasters
- **Monitor full cadence runs** for the first month
- **Check error logs** regularly
- **Review price cadence runs** for accuracy

### 7.3 Performance

- **Full cadence runs** take <24 hours for 120-150 roasters
- **Price cadence runs** take <2 hours for all roasters
- **Concurrent processing** is controlled per platform
- **Rate limiting** is respected automatically

### 7.4 Data Quality

- **Review warnings page** for data quality issues
- **Use manual corrections** for edge cases
- **Monitor classification accuracy** (should be 98%+)
- **Check extraction accuracy** (should be 95%+ for P0 fields)

---

## Quick Reference

### Manual Run Trigger (Dashboard)
1. Start dashboard: `streamlit run dashboard/streamlit_app.py`
2. Navigate to "Roasters" page
3. Find roaster and click "Trigger Run"

### Manual Run Trigger (Python)
```python
from src.orchestrator.run_manager import trigger_manual_run
import asyncio

run_id = asyncio.run(trigger_manual_run(roaster_id="<uuid>"))
```

### Start Scheduler
```python
from src.scheduler.scraper_scheduler import ScraperScheduler
import asyncio

scheduler = ScraperScheduler()
scheduler.setup_cadences()
scheduler.start()
```

### Check Run Status
```python
from src.database.supabase_client import get_client

supabase = get_client()
run = supabase.table("scrape_runs").select("*").eq("id", run_id).execute()
```

---

## Additional Resources

- **Architecture Documentation**: `docs/architecture.md`
- **Database Schema**: `docs/db/tables.md`
- **Product Requirements**: `docs/prd.md`
- **Technical Specifications**: `docs/sprint-artifacts/tech-spec-epic-*.md`

---

## Support

For issues and questions:
1. Check error logs in dashboard
2. Review troubleshooting section above
3. Check project documentation
4. Review code comments in source files

---

**Document Version:** 1.0  
**Last Updated:** 2025-01-28  
**Project Status:** Production Ready (All 8 Epics Complete)

